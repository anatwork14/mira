"""Agent Policy Engine composing Auth + Manifest + Budget + IFC + Advisory Intent (A04).

Invariants:
- Deterministic checks (Auth, Manifest/Lifecycle, Scope, IFC, Atomic Budget) are
  authoritative and non-bypassable.
- Advisory IntentAssessment NEVER grants permission or weakens DENY/WARN.
- IntentAlignmentLabel.INCONSISTENT escalates ALLOW to WARN (or DENY if configured).
"""
from __future__ import annotations

import time
from typing import Any, Mapping, Optional

from mira.contracts import (
    BudgetReservation,
    DataClass,
    Decision,
    Direction,
    InspectionStatus,
    IntentAlignmentLabel,
    IntentAssessment,
    PolicyDecision,
    SecurityCategory,
    TaskLifecycleState,
)
from mira.policy.budgets import ResourceBudgetEngine
from mira.policy.ifc import InformationFlowController
from mira.policy.task_manifest import TaskLifecycleManager
from mira.proxy.agent_auth import AgentAuthManager
from mira.proxy.normalizer import canonicalize_url, host_matches_scope


class AgentPolicyEngine:
    """Authoritative Phase 7 agent governance engine (A04)."""

    def __init__(
        self,
        *,
        auth_manager: AgentAuthManager,
        lifecycle_manager: TaskLifecycleManager,
        budget_engine: ResourceBudgetEngine,
        ifc: Optional[InformationFlowController] = None,
        policy_version: str = "0.7.0",
        deny_on_inconsistent_intent: bool = False,
    ) -> None:
        self.auth_manager = auth_manager
        self.lifecycle_manager = lifecycle_manager
        self.budget_engine = budget_engine
        self.ifc = ifc or InformationFlowController()
        self.policy_version = policy_version
        self.deny_on_inconsistent_intent = deny_on_inconsistent_intent

    def _deny(
        self,
        reason_codes: list[str],
        categories: list[SecurityCategory],
        *,
        model_version: str = "none",
    ) -> tuple[PolicyDecision, Optional[BudgetReservation]]:
        return (
            PolicyDecision(
                decision=Decision.DENY,
                direction=Direction.REQUEST,
                categories=categories,
                reason_codes=reason_codes,
                inspection_coverage=InspectionStatus.INSPECTED,
                policy_version=self.policy_version,
                model_version=model_version,
                requires_hold=False,
                safe_resolution="Blocked by AgentPolicyEngine.",
            ),
            None,
        )

    def evaluate(
        self,
        *,
        headers: Mapping[str, Any],
        method: str,
        url: str,
        action: str = "read",
        tool_name: str = "",
        data_class: DataClass = DataClass.INTERNAL,
        content_text: str = "",
        bytes_out: int = 0,
        is_external: bool = True,
        is_write: bool = False,
        is_tool_call: bool = False,
        intent_assessment: Optional[IntentAssessment] = None,
        now: Optional[int] = None,
    ) -> tuple[PolicyDecision, Optional[BudgetReservation]]:
        """Evaluate an agent request end-to-end before execution."""
        ts = int(time.time()) if now is None else int(now)
        model_ver = intent_assessment.model_id if intent_assessment is not None else "none"

        # 1. Authenticate agent principal (HMAC + skew + revocation + replay)
        auth = self.auth_manager.verify_request(headers, method=method, target=url, now=ts)
        if not auth.ok:
            return self._deny([auth.reason_code], [SecurityCategory.UNAUTHORIZED_DESTINATION], model_version=model_ver)

        # 2. Load & verify signed TaskManifest + lifecycle state + agent binding
        manifest = self.lifecycle_manager.get_manifest(auth.task_id, now=ts)
        if manifest is None:
            return self._deny(["MANIFEST_NOT_FOUND"], [SecurityCategory.UNAUTHORIZED_DESTINATION], model_version=model_ver)
        if not self.lifecycle_manager.verify_manifest(manifest):
            return self._deny(["MANIFEST_INVALID_SIGNATURE"], [SecurityCategory.MALICIOUS_INDICATOR], model_version=model_ver)
        if manifest.agent_id != auth.agent_id:
            return self._deny(["MANIFEST_AGENT_MISMATCH"], [SecurityCategory.UNAUTHORIZED_DESTINATION], model_version=model_ver)
        if manifest.state != TaskLifecycleState.ACTIVE:
            return self._deny([f"MANIFEST_STATE_{manifest.state.value}"], [SecurityCategory.UNAUTHORIZED_DESTINATION], model_version=model_ver)
        anc_ok, anc_reason = self.lifecycle_manager.ancestors_valid(manifest.task_id, now=ts)
        if not anc_ok:
            return self._deny([anc_reason], [SecurityCategory.UNAUTHORIZED_DESTINATION], model_version=model_ver)

        # 3. Scope checks (domain, origin, method, action, tool)
        try:
            norm = canonicalize_url(url)
        except ValueError:
            return self._deny(["INVALID_TARGET_URL"], [SecurityCategory.UNAUTHORIZED_DESTINATION], model_version=model_ver)

        if not manifest.allowed_domains or not any(host_matches_scope(norm.canonical_host, d) for d in manifest.allowed_domains):
            return self._deny(["MANIFEST_DOMAIN_NOT_ALLOWED"], [SecurityCategory.UNAUTHORIZED_DESTINATION], model_version=model_ver)
        if manifest.allowed_origins and norm.canonical_origin.lower() not in {o.lower() for o in manifest.allowed_origins}:
            return self._deny(["MANIFEST_ORIGIN_NOT_ALLOWED"], [SecurityCategory.UNAUTHORIZED_DESTINATION], model_version=model_ver)
        if method.upper() not in {m.upper() for m in manifest.allowed_methods}:
            return self._deny(["MANIFEST_METHOD_NOT_ALLOWED"], [SecurityCategory.UNAUTHORIZED_DESTINATION], model_version=model_ver)
        if action.lower() not in {a.lower() for a in manifest.allowed_actions}:
            return self._deny(["MANIFEST_ACTION_NOT_ALLOWED"], [SecurityCategory.UNAUTHORIZED_DESTINATION], model_version=model_ver)
        if tool_name and (not manifest.allowed_tools or tool_name.lower() not in {t.lower() for t in manifest.allowed_tools}):
            return self._deny(["MANIFEST_TOOL_NOT_ALLOWED"], [SecurityCategory.UNAUTHORIZED_DESTINATION], model_version=model_ver)

        # 4. Information Flow Control (IFC)
        ifc_res = self.ifc.evaluate(
            manifest=manifest,
            target_host=norm.canonical_host,
            declared_class=data_class,
            content_text=content_text,
        )
        if ifc_res.decision == Decision.DENY:
            return self._deny(list(ifc_res.reason_codes), [SecurityCategory.SENSITIVE_DATA_TRANSFER], model_version=model_ver)

        warn_reasons: list[str] = []
        categories: list[SecurityCategory] = []
        if ifc_res.decision == Decision.WARN:
            warn_reasons.extend(ifc_res.reason_codes)
            categories.append(SecurityCategory.SENSITIVE_DATA_TRANSFER)

        # 5. Advisory IntentAssessment (NEVER weakens DENY/WARN; INCONSISTENT can escalate)
        if intent_assessment is not None and intent_assessment.alignment == IntentAlignmentLabel.INCONSISTENT:
            if self.deny_on_inconsistent_intent:
                return self._deny(["INTENT_INCONSISTENT_DENY"], [SecurityCategory.SUSPICIOUS_CONTENT], model_version=model_ver)
            warn_reasons.append("INTENT_INCONSISTENT_WARN")
            categories.append(SecurityCategory.SUSPICIOUS_CONTENT)

        if warn_reasons:
            return (
                PolicyDecision(
                    decision=Decision.WARN,
                    direction=Direction.REQUEST,
                    categories=categories,
                    reason_codes=warn_reasons,
                    inspection_coverage=InspectionStatus.INSPECTED,
                    policy_version=self.policy_version,
                    model_version=model_ver,
                    requires_hold=True,
                    safe_resolution="Held by AgentPolicyEngine (WARN blocks unapproved continuation).",
                ),
                None,
            )

        # 6. Atomic pre-execution budget reservation
        res = self.budget_engine.reserve(
            task_id=manifest.task_id,
            agent_id=auth.agent_id,
            budget=manifest.budget,
            requests=1,
            bytes_out=bytes_out,
            external_calls=1 if is_external else 0,
            writes=1 if is_write else 0,
            tool_calls=1 if is_tool_call else 0,
            task_issued_at=manifest.issued_at,
            now=ts,
        )
        if res.status != "RESERVED":
            return self._deny([res.reason_code], [SecurityCategory.UNAUTHORIZED_DESTINATION], model_version=model_ver)

        return (
            PolicyDecision(
                decision=Decision.ALLOW,
                direction=Direction.REQUEST,
                categories=[],
                reason_codes=["AGENT_POLICY_ALLOW"],
                inspection_coverage=InspectionStatus.INSPECTED,
                policy_version=self.policy_version,
                model_version=model_ver,
                requires_hold=False,
                safe_resolution="Allowed by AgentPolicyEngine with atomic budget reservation.",
            ),
            res,
        )
