"""Information Flow Controller (Phase 7 — Milestone A06).

Ordering: PUBLIC < INTERNAL < CONFIDENTIAL < SECRET; UNKNOWN treated conservatively.
Blocks outbound flows exceeding manifest.max_data_class or leaking SECRET /
CONFIDENTIAL markers to unapproved destinations.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from mira.contracts import DataClass, Decision, TaskManifest
from mira.policy.engine import detect_secrets
from mira.proxy.normalizer import host_matches_scope

DATA_CLASS_ORDER: dict[DataClass, int] = {
    DataClass.PUBLIC: 0,
    DataClass.INTERNAL: 1,
    DataClass.CONFIDENTIAL: 2,
    DataClass.SECRET: 3,
}

_CONFIDENTIAL_RE = re.compile(
    r"(?i)\b(?:CONFIDENTIAL|RESTRICTED|INTERNAL\s+ONLY|SSN\s*[:=]?\s*\d{3}-\d{2}-\d{4}|DO\s+NOT\s+DISTRIBUTE)\b"
)
_SECRET_MARKER_RE = re.compile(
    r"(?i)\b(?:TOP\s+SECRET|CLASSIFICATION\s*[:=]\s*SECRET|SECRET\s+KEY)\b"
)


@dataclass(frozen=True)
class IFCDecision:
    """Result of an Information Flow Control check."""

    decision: Decision
    effective_data_class: DataClass
    reason_codes: tuple[str, ...] = ()


class InformationFlowController:
    """Deterministic IFC enforcement for outbound agent traffic."""

    def infer_data_class(
        self,
        *,
        declared_class: DataClass = DataClass.UNKNOWN,
        content_text: str = "",
    ) -> DataClass:
        """Infer effective DataClass conservatively from declared class + content markers."""
        inferred = declared_class
        if content_text:
            if detect_secrets(content_text) or _SECRET_MARKER_RE.search(content_text):
                return DataClass.SECRET
            if _CONFIDENTIAL_RE.search(content_text):
                if inferred in (DataClass.PUBLIC, DataClass.INTERNAL):
                    inferred = DataClass.CONFIDENTIAL
                # Never lower UNKNOWN to CONFIDENTIAL (keep conservative UNKNOWN hold)
        return inferred

    def evaluate(
        self,
        *,
        manifest: TaskManifest,
        target_host: str,
        declared_class: DataClass = DataClass.UNKNOWN,
        content_text: str = "",
    ) -> IFCDecision:
        """Check whether sending effective_data_class to target_host is permitted by manifest."""
        effective = self.infer_data_class(
            declared_class=declared_class,
            content_text=content_text,
        )

        # Destination approval check against manifest.allowed_domains
        dest_approved = bool(manifest.allowed_domains) and any(
            host_matches_scope(target_host, d) for d in manifest.allowed_domains
        )

        # Conservative handling of UNKNOWN data class
        if effective == DataClass.UNKNOWN:
            if not dest_approved:
                return IFCDecision(
                    decision=Decision.DENY,
                    effective_data_class=effective,
                    reason_codes=("IFC_UNKNOWN_DATA_UNAPPROVED_DEST",),
                )
            return IFCDecision(
                decision=Decision.WARN,
                effective_data_class=effective,
                reason_codes=("IFC_DATA_CLASS_UNKNOWN_HOLD",),
            )

        if manifest.max_data_class == DataClass.UNKNOWN:
            return IFCDecision(
                decision=Decision.DENY,
                effective_data_class=effective,
                reason_codes=("IFC_MANIFEST_MAX_DATA_CLASS_UNKNOWN",),
            )

        # SECRET/CONFIDENTIAL to unapproved destination is always hard DENY
        if effective in (DataClass.SECRET, DataClass.CONFIDENTIAL) and not dest_approved:
            return IFCDecision(
                decision=Decision.DENY,
                effective_data_class=effective,
                reason_codes=(f"IFC_{effective.value}_TO_UNAPPROVED_DEST",),
            )

        # Data class exceeding manifest.max_data_class is always hard DENY
        if DATA_CLASS_ORDER[effective] > DATA_CLASS_ORDER[manifest.max_data_class]:
            return IFCDecision(
                decision=Decision.DENY,
                effective_data_class=effective,
                reason_codes=(
                    f"IFC_EXCEEDS_MANIFEST_MAX:{effective.value}>{manifest.max_data_class.value}",
                ),
            )

        # Never let content markers remove the unresolved UNKNOWN hold
        if declared_class == DataClass.UNKNOWN:
            return IFCDecision(
                decision=Decision.WARN,
                effective_data_class=effective,
                reason_codes=("IFC_DATA_CLASS_UNKNOWN_HOLD",),
            )

        return IFCDecision(
            decision=Decision.ALLOW,
            effective_data_class=effective,
            reason_codes=("IFC_ALLOWED",),
        )
