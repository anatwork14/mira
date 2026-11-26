"""Security Inbox and Incident Timeline grouping (Phase 6B — Milestone T08).

Groups related security events, observations, and temporal signals without
claiming that temporal correlation proves a successful attack, and never
automatically replays blocked actions.
"""
from __future__ import annotations

import hashlib
from collections import defaultdict
from typing import Literal, Optional

from mira.contracts import (
    Decision,
    ExecutionOutcome,
    ObservationEvent,
    SecurityCase,
    SecurityEvent,
    TemporalSignal,
)

ReviewStatus = Literal["pending-review", "resolved", "rejected", "unknown"]


class SecurityInbox:
    """In-memory / queryable case builder and review state store for Security Inbox."""

    def __init__(self) -> None:
        self._review_states: dict[str, ReviewStatus] = {}

    def set_review_status(self, case_id: str, status: ReviewStatus) -> None:
        if status not in ("pending-review", "resolved", "rejected", "unknown"):
            raise ValueError(f"invalid review status: {status}")
        self._review_states[case_id] = status

    def build_cases(
        self,
        events: list[SecurityEvent],
        *,
        observations: Optional[list[ObservationEvent]] = None,
        signals: Optional[list[TemporalSignal]] = None,
    ) -> list[SecurityCase]:
        obs_by_flow = {o.flow_id: o for o in (observations or [])}
        sig_by_session: dict[str, list[TemporalSignal]] = defaultdict(list)
        for s in signals or []:
            sig_by_session[s.session_id].append(s)

        groups: dict[tuple[str, str], list[SecurityEvent]] = defaultdict(list)
        for ev in events:
            obs = obs_by_flow.get(ev.flow_id)
            sess_scope = obs.session_id if obs else "unscoped"
            groups[(sess_scope, ev.canonical_host)].append(ev)

        cases: list[SecurityCase] = []
        for (sess_scope, host), grp in sorted(groups.items()):
            # Only surface cases with non-ALLOW decisions, findings, or temporal signals
            sess_signals = sig_by_session.get(sess_scope, []) if sess_scope != "unscoped" else []
            has_finding = any(
                ev.request_decision in (Decision.DENY, Decision.WARN)
                or ev.response_decision in (Decision.DENY, Decision.WARN)
                or bool(ev.reason_codes)
                for ev in grp
            )
            if not has_finding and not sess_signals:
                continue

            cid = "case-" + hashlib.sha256(f"{sess_scope}|{host}".encode()).hexdigest()[:10]
            flow_ids = [ev.flow_id for ev in grp]
            ev_ids = sorted({eid for ev in grp for eid in ev.evidence_ids})
            reasons = sorted({r for ev in grp for r in ev.reason_codes})
            outcomes = [ev.execution_outcome for ev in grp]

            timeline = [
                {
                    "timestamp": ev.timestamp.isoformat(),
                    "flow_id": ev.flow_id,
                    "method": ev.http_method,
                    "request_decision": ev.request_decision.value if ev.request_decision else None,
                    "response_decision": ev.response_decision.value if ev.response_decision else None,
                    "outcome": ev.execution_outcome.value,
                    "reasons": ev.reason_codes,
                }
                for ev in grp
            ]
            for s in sess_signals:
                timeline.append(
                    {
                        "timestamp": s.observed_at,
                        "pattern_id": s.pattern_id,
                        "severity": s.severity,
                        "summary": s.summary,
                    }
                )

            # Epistemic distinction: temporal correlation alone is SUSPICION, not CONFIRMED_INCIDENT
            if any(
                ev.request_decision == Decision.DENY or ev.response_decision == Decision.DENY
                for ev in grp
            ):
                epistemic: Literal[
                    "OBSERVATION", "SUSPICION", "POLICY_VIOLATION", "VERIFIED_EVIDENCE", "CONFIRMED_INCIDENT"
                ] = "POLICY_VIOLATION"
            elif ev_ids:
                epistemic = "VERIFIED_EVIDENCE"
            elif sess_signals or any(
                ev.request_decision == Decision.WARN or ev.response_decision == Decision.WARN
                for ev in grp
            ):
                epistemic = "SUSPICION"
            else:
                epistemic = "OBSERVATION"

            safe_step = next((ev.safe_resolution for ev in grp if ev.safe_resolution), "Review policy & evidence before retrying a compliant action.")
            cases.append(
                SecurityCase(
                    case_id=cid,
                    session_scope=sess_scope,
                    destination_scope=host,
                    flow_ids=flow_ids,
                    timeline=timeline,
                    verified_evidence_ids=ev_ids,
                    findings=reasons + [s.pattern_id for s in sess_signals],
                    execution_outcomes=outcomes,
                    trust_context="HIGH_CONCERN" if epistemic == "POLICY_VIOLATION" else "UNKNOWN",
                    epistemic_label=epistemic,
                    review_status=self._review_states.get(cid, "pending-review"),
                    safe_next_step=safe_step,
                )
            )
        return cases
