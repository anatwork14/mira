"""Context-aware software policy engine (Phase 6A — Milestone U08).

Invariants:
- Domain Trust, Software Version Trust, Artifact Integrity, and Action
  Authorization are kept strictly separate (never averaged into one score).
- Hard-deny rules (hash mismatch, KEV, confirmed affected version, denied
  publisher, unofficial source, department/OS/version-range violation) cannot
  be bypassed by high Domain Trust or Software Version Trust.
- Unknown software, unknown vulnerability applicability, missing install
  approval, or unverified artifacts default to WARN (hold/block) — never ALLOW.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal, Optional

from mira.contracts import (
    Decision,
    Direction,
    DownloadFeatures,
    EntityResolutionResult,
    InspectionStatus,
    PolicyDecision,
    SecurityCategory,
    SoftwareTrustBreakdown,
    TrustProfile,
    TrustStatus,
    VulnerabilityAssessment,
    VulnerabilityStatus,
)


def _parse_version_tuple(ver: str) -> Optional[tuple[int, ...]]:
    """Parse numeric dot-separated version prefix (e.g. '3.11.4' -> (3, 11, 4))."""
    m = re.match(r"^v?(\d+(?:\.\d+)*)", (ver or "").strip())
    if not m:
        return None
    return tuple(int(p) for p in m.group(1).split("."))


def _version_in_range(ver: str, min_ver: str, max_ver: str) -> Optional[bool]:
    vt = _parse_version_tuple(ver)
    lo = _parse_version_tuple(min_ver)
    hi = _parse_version_tuple(max_ver)
    if vt is None or lo is None or hi is None:
        return None
    max_len = max(len(vt), len(lo), len(hi))
    vt += (0,) * (max_len - len(vt))
    lo += (0,) * (max_len - len(lo))
    hi += (0,) * (max_len - len(hi))
    return lo <= vt <= hi


@dataclass(frozen=True)
class SoftwareContext:
    """Organizational and endpoint context for a software download/install action."""

    department: str = "general"
    target_os: str = "macos"
    action: Literal["download", "install"] = "download"
    approved_install_ticket: Optional[str] = None
    expected_sha256: Optional[str] = None


@dataclass
class SoftwarePolicyConfig:
    """Deterministic enterprise software authorization rules."""

    policy_version: str = "0.2.0-6a"
    require_official_source: bool = True
    allowed_publishers: set[str] = field(default_factory=set)
    denied_publishers: set[str] = field(default_factory=set)
    department_allowed_software: dict[str, set[str]] = field(default_factory=dict)
    allowed_os_by_software: dict[str, set[str]] = field(default_factory=dict)
    approved_version_ranges: dict[str, tuple[str, str]] = field(default_factory=dict)
    block_kev: bool = True
    block_confirmed_affected: bool = True
    require_install_approval: bool = True
    require_artifact_verification: bool = True


class SoftwarePolicyEngine:
    """Authoritative context-aware software policy engine (U08)."""

    def __init__(self, config: Optional[SoftwarePolicyConfig] = None) -> None:
        self.config = config or SoftwarePolicyConfig()

    def evaluate(
        self,
        *,
        download: DownloadFeatures,
        entity: EntityResolutionResult,
        vulnerability: VulnerabilityAssessment,
        domain_trust: TrustProfile,
        software_version_trust: TrustProfile,
        context: Optional[SoftwareContext] = None,
        direction: Direction = Direction.RESPONSE,
        knowledge_version: int = 0,
    ) -> tuple[SoftwareTrustBreakdown, PolicyDecision]:
        """Evaluate software download/install and return strictly separated breakdown + decision."""
        ctx = context or SoftwareContext()
        deny_reasons: list[str] = []
        warn_reasons: list[str] = []
        categories: list[SecurityCategory] = []
        matched_rules: list[str] = []
        ev_ids: list[str] = list(
            dict.fromkeys(
                list(entity.evidence_ids)
                + list(vulnerability.evidence_ids)
                + list(domain_trust.evidence_ids)
                + list(software_version_trust.evidence_ids)
            )
        )

        # ------------------------------------------------------------------
        # 1. Artifact Integrity Dimension (strictly separate from trust)
        # ------------------------------------------------------------------
        artifact_integrity: Literal["VERIFIED", "UNVERIFIED", "MISMATCH", "UNKNOWN"] = "UNKNOWN"
        if download.is_download:
            if ctx.expected_sha256 and download.artifact_sha256:
                if ctx.expected_sha256.strip().lower() == download.artifact_sha256.strip().lower():
                    artifact_integrity = "VERIFIED"
                else:
                    artifact_integrity = "MISMATCH"
            else:
                artifact_integrity = "UNVERIFIED"

        # ------------------------------------------------------------------
        # 2. Hard-Deny Checks (cannot be bypassed by high trust)
        # ------------------------------------------------------------------
        if artifact_integrity == "MISMATCH":
            deny_reasons.append("DENY_ARTIFACT_HASH_MISMATCH")
            matched_rules.append("RULE_SW_ARTIFACT_HASH")
            categories.append(SecurityCategory.MALICIOUS_INDICATOR)

        if domain_trust.status == TrustStatus.OVERRIDDEN_MALICIOUS:
            deny_reasons.append("DENY_DOMAIN_OVERRIDDEN_MALICIOUS")
            matched_rules.append("RULE_SW_DOMAIN_MALICIOUS")
            if SecurityCategory.MALICIOUS_INDICATOR not in categories:
                categories.append(SecurityCategory.MALICIOUS_INDICATOR)

        if software_version_trust.status == TrustStatus.OVERRIDDEN_MALICIOUS:
            deny_reasons.append("DENY_SOFTWARE_OVERRIDDEN_MALICIOUS")
            matched_rules.append("RULE_SW_VERSION_MALICIOUS")
            if SecurityCategory.MALICIOUS_INDICATOR not in categories:
                categories.append(SecurityCategory.MALICIOUS_INDICATOR)

        pub = entity.publisher.strip().lower()
        if pub and pub != "unknown" and pub in {p.lower() for p in self.config.denied_publishers}:
            deny_reasons.append("DENY_PUBLISHER_DENIED")
            matched_rules.append(f"RULE_SW_PUBLISHER_DENY:{pub}")
            categories.append(SecurityCategory.UNAUTHORIZED_DESTINATION)

        if (
            self.config.allowed_publishers
            and pub
            and pub != "unknown"
            and pub not in {p.lower() for p in self.config.allowed_publishers}
        ):
            deny_reasons.append("DENY_PUBLISHER_NOT_ALLOWED")
            matched_rules.append("RULE_SW_PUBLISHER_ALLOWLIST")
            if SecurityCategory.UNAUTHORIZED_DESTINATION not in categories:
                categories.append(SecurityCategory.UNAUTHORIZED_DESTINATION)

        if self.config.require_official_source and entity.identity_verified and not entity.official_source:
            deny_reasons.append("DENY_UNOFFICIAL_SOURCE")
            matched_rules.append("RULE_SW_OFFICIAL_SOURCE")
            if SecurityCategory.UNAUTHORIZED_DESTINATION not in categories:
                categories.append(SecurityCategory.UNAUTHORIZED_DESTINATION)

        if self.config.block_kev and vulnerability.in_kev:
            deny_reasons.append("DENY_KNOWN_EXPLOITED_VULNERABILITY")
            matched_rules.append("RULE_SW_KEV")
            if SecurityCategory.MALICIOUS_INDICATOR not in categories:
                categories.append(SecurityCategory.MALICIOUS_INDICATOR)

        if self.config.block_confirmed_affected and vulnerability.status == VulnerabilityStatus.CONFIRMED_AFFECTED:
            deny_reasons.append("DENY_CONFIRMED_VULNERABLE_VERSION")
            matched_rules.append("RULE_SW_CONFIRMED_AFFECTED")
            if SecurityCategory.MALICIOUS_INDICATOR not in categories:
                categories.append(SecurityCategory.MALICIOUS_INDICATOR)

        sw_id = (entity.software_id or "").strip().lower()
        dept = ctx.department.strip().lower()
        if sw_id and dept in self.config.department_allowed_software:
            allowed_sw = {s.lower() for s in self.config.department_allowed_software[dept]}
            if sw_id not in allowed_sw:
                deny_reasons.append("DENY_DEPARTMENT_NOT_ELIGIBLE")
                matched_rules.append(f"RULE_SW_DEPT:{dept}")
                if SecurityCategory.UNAUTHORIZED_DESTINATION not in categories:
                    categories.append(SecurityCategory.UNAUTHORIZED_DESTINATION)

        if sw_id and sw_id in self.config.allowed_os_by_software:
            allowed_os = {o.lower() for o in self.config.allowed_os_by_software[sw_id]}
            if ctx.target_os.strip().lower() not in allowed_os:
                deny_reasons.append("DENY_OS_NOT_ALLOWED")
                matched_rules.append(f"RULE_SW_OS:{ctx.target_os.lower()}")
                if SecurityCategory.UNAUTHORIZED_DESTINATION not in categories:
                    categories.append(SecurityCategory.UNAUTHORIZED_DESTINATION)

        if sw_id and sw_id in self.config.approved_version_ranges:
            lo, hi = self.config.approved_version_ranges[sw_id]
            in_range = _version_in_range(entity.resolved_version, lo, hi)
            if in_range is False:
                deny_reasons.append("DENY_VERSION_OUT_OF_APPROVED_RANGE")
                matched_rules.append(f"RULE_SW_VERSION_RANGE:{lo}..{hi}")
                if SecurityCategory.SUSPICIOUS_CONTENT not in categories:
                    categories.append(SecurityCategory.SUSPICIOUS_CONTENT)

        # ------------------------------------------------------------------
        # 3. Warn / Hold Checks (never silently become ALLOW)
        # ------------------------------------------------------------------
        if not entity.identity_verified or not entity.software_id or entity.software_name == "UNKNOWN":
            warn_reasons.append("WARN_UNKNOWN_SOFTWARE")
            matched_rules.append("RULE_SW_UNKNOWN_IDENTITY")
            if SecurityCategory.SUSPICIOUS_CONTENT not in categories:
                categories.append(SecurityCategory.SUSPICIOUS_CONTENT)

        if vulnerability.status in (
            VulnerabilityStatus.UNKNOWN_VERSION,
            VulnerabilityStatus.UNKNOWN_APPLICABILITY,
            VulnerabilityStatus.INSUFFICIENT_EVIDENCE,
        ):
            warn_reasons.append(f"WARN_VULNERABILITY_{vulnerability.status.value}")
            matched_rules.append("RULE_SW_VULN_UNKNOWN")

        if ctx.action == "install" and self.config.require_install_approval and not ctx.approved_install_ticket:
            warn_reasons.append("WARN_INSTALL_APPROVAL_REQUIRED")
            matched_rules.append("RULE_SW_INSTALL_APPROVAL")

        if download.is_download and self.config.require_artifact_verification and artifact_integrity != "VERIFIED":
            warn_reasons.append("WARN_ARTIFACT_UNVERIFIED")
            matched_rules.append("RULE_SW_ARTIFACT_VERIFY")

        # ------------------------------------------------------------------
        # 4. Final Decision & Strictly Separated Breakdown
        # ------------------------------------------------------------------
        if deny_reasons:
            decision_val = Decision.DENY
            reasons = deny_reasons
            requires_hold = False
            safe_res = "Software action denied by context-aware policy."
        elif warn_reasons:
            decision_val = Decision.WARN
            reasons = warn_reasons
            requires_hold = True
            safe_res = "Software action held for review (WARN blocks unapproved continuation)."
        else:
            decision_val = Decision.ALLOW
            reasons = ["ALLOW_SOFTWARE_AUTHORIZED"]
            requires_hold = False
            safe_res = "Software action authorized by context-aware policy."

        breakdown = SoftwareTrustBreakdown(
            domain_trust=domain_trust,
            software_version_trust=software_version_trust,
            artifact_integrity=artifact_integrity,
            action_authorized=(decision_val == Decision.ALLOW),
            decision=decision_val,
            policy_reasons=reasons,
        )
        policy_decision = PolicyDecision(
            decision=decision_val,
            direction=direction,
            categories=categories,
            reason_codes=reasons,
            matched_rule_ids=matched_rules,
            evidence_ids=ev_ids,
            inspection_coverage=InspectionStatus.INSPECTED if download.is_download else InspectionStatus.METADATA_ONLY,
            policy_version=self.config.policy_version,
            knowledge_version=knowledge_version,
            model_version="none",
            requires_hold=requires_hold,
            safe_resolution=safe_res,
        )
        return breakdown, policy_decision
