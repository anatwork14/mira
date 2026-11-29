"""Tests for Phase 6B Security Inbox (T08) and Policy Flight Simulator (T09)."""
import unittest

from mira.contracts import (
    Decision,
    ExecutionOutcome,
    InspectionStatus,
    SecurityCategory,
    SecurityEvent,
    TemporalSignal,
)
from mira.dashboard.inbox import SecurityInbox
from mira.policy.engine import PolicyConfig
from mira.policy.simulator import PolicySimulator


class InboxAndSimulatorTests(unittest.TestCase):
    def test_security_inbox_grouping_and_review_states(self):
        events = [
            SecurityEvent(
                event_id="e1",
                flow_id="f1",
                canonical_host="evil.local",
                http_method="POST",
                request_decision=Decision.DENY,
                execution_outcome=ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM,
                inspection_coverage=InspectionStatus.INSPECTED,
                categories=[SecurityCategory.SECRET_EXPOSURE],
                reason_codes=["SECRET_CANARY_MATCH"],
                evidence_ids=["E1"],
            ),
            SecurityEvent(
                event_id="e2",
                flow_id="f2",
                canonical_host="safe.local",
                http_method="GET",
                request_decision=Decision.ALLOW,
                execution_outcome=ExecutionOutcome.FORWARDED,
                inspection_coverage=InspectionStatus.INSPECTED,
            ),
        ]
        inbox = SecurityInbox()
        cases = inbox.build_cases(events)
        self.assertEqual(len(cases), 1)
        c = cases[0]
        self.assertEqual(c.epistemic_label, "POLICY_VIOLATION")
        self.assertEqual(c.review_status, "pending-review")

        inbox.set_review_status(c.case_id, "resolved")
        cases_after = inbox.build_cases(events)
        self.assertEqual(cases_after[0].review_status, "resolved")

    def test_temporal_signal_alone_is_suspicion_not_confirmed_incident(self):
        events = [
            SecurityEvent(
                event_id="e1",
                flow_id="f1",
                canonical_host="maybe.local",
                http_method="GET",
                response_decision=Decision.WARN,
                execution_outcome=ExecutionOutcome.WITHHELD_FROM_CLIENT,
                inspection_coverage=InspectionStatus.INSPECTED,
                reason_codes=["WARN_HOLD"],
            )
        ]
        sig = TemporalSignal(
            pattern_id="TEMP_UNUSUAL_SEQUENCE",
            session_id="unscoped",
            severity="MEDIUM",
            evidence_flow_ids=["f1"],
            summary="Sequence risk signal",
            observed_at=100,
            expires_at=400,
        )
        cases = SecurityInbox().build_cases(events, signals=[sig])
        self.assertEqual(cases[0].epistemic_label, "SUSPICION")

    def test_policy_simulator_shadow_diff_and_unknown(self):
        events = [
            SecurityEvent(
                event_id="e1",
                flow_id="f1",
                canonical_host="new-blocked.local",
                http_method="GET",
                request_decision=Decision.ALLOW,
                execution_outcome=ExecutionOutcome.FORWARDED,
                inspection_coverage=InspectionStatus.INSPECTED,
            ),
            SecurityEvent(
                event_id="e2",
                flow_id="f2",
                canonical_host="blind.local",
                http_method="GET",
                request_decision=None,
                execution_outcome=ExecutionOutcome.PASSTHROUGH_UNSUPPORTED,
                inspection_coverage=InspectionStatus.NOT_INSPECTED,
            ),
        ]
        sim = PolicySimulator()
        res = sim.simulate(events, PolicyConfig(denylisted_hosts={"new-blocked.local"}))
        self.assertEqual(res.total, 2)
        self.assertEqual(res.newly_denied, 1)
        self.assertEqual(res.unknown, 1)
        self.assertEqual(res.affected_destinations, ["new-blocked.local"])


if __name__ == "__main__":
    unittest.main()
