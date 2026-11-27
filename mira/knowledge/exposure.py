"""Continuous Exposure Analyzer (Phase 8 — Milestone K07).

Matches newly verified evidence -> reverse relationships -> inventory ->
compatible historical observations (metadata only, never raw payloads) ->
ExposureFinding. Strictly distinguishes whitelist, download, installed,
vulnerability, exposure, and compromise.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Iterable, Literal, Mapping, Optional

from mira.contracts import (
    ExposureClassification,
    ExposureFinding,
    SecurityEvidence,
)


@dataclass(frozen=True)
class InventoryItem:
    """Metadata-only software/asset inventory record."""

    resource_id: str
    entity_id: str
    version: str = "UNKNOWN"
    state: Literal["whitelisted", "downloaded", "installed"] = "installed"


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
        if evidence.verification_state != "verified" or evidence.expires_at <= ts:
            return []

        affected_ver_set = {v.strip() for v in affected_versions if v and v.strip()}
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

            if item.state == "installed":
                if affected_ver_set and item.version in affected_ver_set:
                    classification = ExposureClassification.CONFIRMED_APPLICABLE
                    mitigation = f"Upgrade or patch installed {item.entity_id}@{item.version}; exposure does not confirm compromise."
                elif affected_ver_set and item.version != "UNKNOWN":
                    classification = ExposureClassification.NOT_APPLICABLE
                    mitigation = f"Installed {item.entity_id}@{item.version} is outside affected versions."
                else:
                    classification = ExposureClassification.UNKNOWN
                    mitigation = f"Verify installed version of {item.entity_id} before remediation."
                installed_confirmed = True
            else:
                # whitelisted or downloaded (not confirmed installed)
                if affected_ver_set and item.version != "UNKNOWN" and item.version not in affected_ver_set:
                    classification = ExposureClassification.NOT_APPLICABLE
                    mitigation = f"{item.state.capitalize()} {item.entity_id}@{item.version} is not in affected versions."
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

        # Entities seen only in historical observations (not in current inventory)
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
