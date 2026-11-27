"""Continuous Exposure Analyzer (Phase 8 — Milestone K07).

Matches newly verified, active (observed_at <= now < expires_at) evidence ->
reverse relationships -> inventory -> compatible historical observations
(metadata only, never raw payloads) -> ExposureFinding.
Uses normalized SemVer / PEP 440 version comparison and returns UNKNOWN for
unsupported or incomplete version evidence instead of false NOT_APPLICABLE.
"""
from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass
from typing import Iterable, Literal, Mapping, Optional

from mira.contracts import (
    ExposureClassification,
    ExposureFinding,
    SecurityEvidence,
)

_NORM_VER_RE = re.compile(r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:[-.]?(a|b|rc|alpha|beta)(\d*))?$")
_SEMVER_ECO_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")
_PRE_CANON = {"alpha": "a", "a": "a", "beta": "b", "b": "b", "rc": "rc"}
_SUPPORTED_ECOSYSTEMS = frozenset({"", "pypi", "npm", "cargo", "semver"})


def _normalize_version(ver: str, ecosystem: str = "") -> Optional[object]:
    """Dispatch version normalization by ecosystem (PEP 440 vs SemVer). Returns None if unsupported."""
    v = (ver or "").strip()
    eco = (ecosystem or "").strip().lower()
    if not v or v.lower() == "unknown" or eco not in _SUPPORTED_ECOSYSTEMS:
        return None
    if eco in {"npm", "cargo", "semver"}:
        # SemVer ignores +build metadata ('1.0.0+build1' == '1.0.0+build2')
        m = _SEMVER_ECO_RE.fullmatch(v)
        if not m:
            return None
        return ("semver", int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4) or "")
    try:
        from packaging.version import InvalidVersion, Version

        try:
            return Version(v)
        except InvalidVersion:
            return None
    except ImportError:
        m = _NORM_VER_RE.fullmatch(v.lower())
        if not m:
            return None
        major = int(m.group(1))
        minor = int(m.group(2) or 0)
        patch = int(m.group(3) or 0)
        pre_tag = _PRE_CANON.get(m.group(4) or "", "")
        pre_num = int(m.group(5) or 0) if pre_tag else 0
        return (major, minor, patch, 0 if pre_tag else 1, pre_tag, pre_num)


@dataclass(frozen=True)
class InventoryItem:
    """Metadata-only software/asset inventory record."""

    resource_id: str
    entity_id: str
    version: str = "UNKNOWN"
    state: Literal["whitelisted", "downloaded", "installed"] = "installed"
    ecosystem: str = ""


@dataclass(frozen=True)
class HistoricalObservationSummary:
    """Sanitized historical observation summary (never raw payloads)."""

    entity_id: str
    version: str = "UNKNOWN"
    observed_count: int = 1
    last_observed_at: int = 0


class ContinuousExposureAnalyzer:
    """Evaluates continuous exposure when newly verified evidence arrives (K07)."""

    def analyze(
        self,
        *,
        evidence: SecurityEvidence,
        affected_entity_id: str,
        affected_versions: Iterable[str] = (),
        reverse_entity_map: Optional[Mapping[str, Iterable[str]]] = None,
        inventory: Iterable[InventoryItem] = (),
        history: Iterable[HistoricalObservationSummary] = (),
        now: Optional[int] = None,
    ) -> list[ExposureFinding]:
        """Produce ExposureFindings for affected entities without claiming compromise."""
        ts = int(time.time()) if now is None else int(now)
        # P1 #7: Require observed_at <= now < expires_at (reject future-dated or expired evidence)
        if evidence.verification_state != "verified" or not (evidence.observed_at <= ts < evidence.expires_at):
            return []

        raw_affected = [v.strip() for v in affected_versions if v and v.strip()]
        target_entities = {affected_entity_id}
        if reverse_entity_map and affected_entity_id in reverse_entity_map:
            target_entities.update(reverse_entity_map[affected_entity_id])

        hist_by_entity: dict[str, list[HistoricalObservationSummary]] = {}
        for h in history:
            if h.entity_id in target_entities:
                hist_by_entity.setdefault(h.entity_id, []).append(h)

        findings: list[ExposureFinding] = []
        matched_entities: set[str] = set()

        for item in inventory:
            if item.entity_id not in target_entities:
                continue
            matched_entities.add(item.entity_id)
            hist_count = sum(h.observed_count for h in hist_by_entity.get(item.entity_id, ()))

            norm_affected: set[object] = set()
            affected_unparseable = False
            for v in raw_affected:
                nv = _normalize_version(v, item.ecosystem)
                if nv is None:
                    affected_unparseable = True
                else:
                    norm_affected.add(nv)
            norm_item_ver = _normalize_version(item.version, item.ecosystem)

            if item.state == "installed":
                if norm_item_ver is not None and norm_item_ver in norm_affected:
                    classification = ExposureClassification.CONFIRMED_APPLICABLE
                    mitigation = f"Upgrade or patch installed {item.entity_id}@{item.version}; exposure does not confirm compromise."
                elif norm_item_ver is None or not norm_affected or affected_unparseable:
                    # P1 #8: Unsupported/incomplete version evidence -> UNKNOWN (never false NOT_APPLICABLE)
                    classification = ExposureClassification.UNKNOWN
                    mitigation = f"Verify installed version of {item.entity_id} before remediation."
                else:
                    classification = ExposureClassification.NOT_APPLICABLE
                    mitigation = f"Installed {item.entity_id}@{item.version} is outside affected versions."
                installed_confirmed = True
            else:
                if norm_item_ver is not None and norm_affected and not affected_unparseable and norm_item_ver not in norm_affected:
                    classification = ExposureClassification.NOT_APPLICABLE
                    mitigation = f"{item.state.capitalize()} {item.entity_id}@{item.version} is not in affected versions."
                elif norm_item_ver is None and not norm_affected:
                    classification = ExposureClassification.UNKNOWN
                    mitigation = f"Verify version of {item.state} asset {item.entity_id}."
                else:
                    classification = ExposureClassification.POTENTIALLY_APPLICABLE
                    mitigation = f"Review {item.state} asset {item.entity_id}; not confirmed installed."
                installed_confirmed = False

            findings.append(
                ExposureFinding(
                    finding_id=f"exp-{uuid.uuid4().hex[:12]}",
                    evidence_id=evidence.evidence_id,
                    entity_id=item.entity_id,
                    resource_id=item.resource_id,
                    classification=classification,
                    observed_history_count=hist_count,
                    installed_confirmed=installed_confirmed,
                    trust_reassessed=True,
                    recommended_mitigation=mitigation,
                    created_at=ts,
                )
            )

        for eid, hlist in hist_by_entity.items():
            if eid in matched_entities:
                continue
            hist_count = sum(h.observed_count for h in hlist)
            findings.append(
                ExposureFinding(
                    finding_id=f"exp-{uuid.uuid4().hex[:12]}",
                    evidence_id=evidence.evidence_id,
                    entity_id=eid,
                    resource_id="",
                    classification=ExposureClassification.POTENTIALLY_APPLICABLE,
                    observed_history_count=hist_count,
                    installed_confirmed=False,
                    trust_reassessed=True,
                    recommended_mitigation=f"Historical observations exist for {eid}; verify whether still present.",
                    created_at=ts,
                )
            )

        return findings
