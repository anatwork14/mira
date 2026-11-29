"""Policy Flight Simulator — shadow evaluation without active enforcement changes (Phase 6B — T09).

Historical replay evaluates retained sanitized metadata only (never resends network traffic).
Returns UNKNOWN when required features are absent rather than inventing counterfactuals.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from mira.contracts import (
    Decision,
    Direction,
    InspectionStatus,
    PolicySimDiff,
    SecurityEvent,
    SecurityObservation,
    TrafficFeatures,
)
from mira.policy.engine import PolicyConfig, PolicyEngine


@dataclass(frozen=True)
class PolicySimSummary:
    total: int
    unchanged: int
    newly_denied: int
    newly_held: int
    newly_allowed: int
    unknown: int
    affected_destinations: list[str]
    diffs: list[PolicySimDiff]


class PolicySimulator:
    """Shadow policy evaluator over retained SecurityEvent metadata."""

    def simulate(
        self,
        events: list[SecurityEvent],
        candidate_config: PolicyConfig,
    ) -> PolicySimSummary:
        engine = PolicyEngine(candidate_config)
        diffs: list[PolicySimDiff] = []
        unchanged = newly_denied = newly_held = newly_allowed = unknown = 0
        affected: set[str] = set()

        for ev in events:
            current = ev.response_decision or ev.request_decision
            if current is None or ev.inspection_coverage == InspectionStatus.NOT_INSPECTED:
                unknown += 1
                diffs.append(
                    PolicySimDiff(
                        flow_id=ev.flow_id,
                        canonical_host=ev.canonical_host,
                        current_decision=current,
                        candidate_decision=None,
                        change_type="UNKNOWN",
                        missing_features=["inspection_coverage_or_current_decision"],
                    )
                )
                continue

            direction = Direction.RESPONSE if ev.response_decision is not None else Direction.REQUEST
            obs = SecurityObservation(
                flow_id=ev.flow_id,
                direction=direction,
                features=TrafficFeatures(
                    flow_id=ev.flow_id,
                    direction=direction,
                    http_method=ev.http_method,
                    scheme="https",
                    canonical_host=ev.canonical_host,
                    port=443,
                    canonical_origin=f"https://{ev.canonical_host}",
                    content_type=ev.content_type,
                    status_code=ev.status_code,
                    inspection_status=ev.inspection_coverage,
                ),
                matched_rule_ids=list(ev.matched_rule_ids),
                categories=list(ev.categories),
            )
            cand = engine.evaluate(obs, evidence_ids=ev.evidence_ids).decision

            if cand == current:
                change = "UNCHANGED"
                unchanged += 1
            elif cand == Decision.DENY:
                change = "NEWLY_DENIED"
                newly_denied += 1
                affected.add(ev.canonical_host)
            elif cand == Decision.WARN:
                change = "NEWLY_HELD"
                newly_held += 1
                affected.add(ev.canonical_host)
            else:
                change = "NEWLY_ALLOWED"
                newly_allowed += 1
                affected.add(ev.canonical_host)

            diffs.append(
                PolicySimDiff(
                    flow_id=ev.flow_id,
                    canonical_host=ev.canonical_host,
                    current_decision=current,
                    candidate_decision=cand,
                    change_type=change,
                )
            )

        return PolicySimSummary(
            total=len(events),
            unchanged=unchanged,
            newly_denied=newly_denied,
            newly_held=newly_held,
            newly_allowed=newly_allowed,
            unknown=unknown,
            affected_destinations=sorted(affected),
            diffs=diffs,
        )
