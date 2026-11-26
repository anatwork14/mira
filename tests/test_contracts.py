"""Serialization and invariant tests for MIRA shared contracts (Milestone M01)."""
import unittest
from mira.contracts import (
    AssessmentLabel,
    Decision,
    Direction,
    ExecutionOutcome,
    ExecutionReceipt,
    InspectionStatus,
    PolicyDecision,
    ResourceMetrics,
    RetrievalMode,
    RetrievalQuery,
    RetrievalResult,
    SecurityAssessment,
    SecurityCategory,
    SecurityEvent,
    SecurityEvidence,
    SecurityObservation,
    SoftwareTrustBreakdown,
    TrafficFeatures,
    TrafficFlow,
    TrustProfile,
    TrustStatus,
    VulnerabilityAssessment,
    VulnerabilityStatus,
    DownloadFeatures,
    EntityResolutionResult,
)


class ContractTests(unittest.TestCase):
    def test_enums_and_warn_never_allow(self):
        warn_decision = PolicyDecision(
            decision=Decision.WARN,
            direction=Direction.REQUEST,
            categories=[SecurityCategory.SENSITIVE_DATA_TRANSFER],
            reason_codes=["WARN_HOLD_REQUIRED"],
            inspection_coverage=InspectionStatus.INSPECTED,
            requires_hold=True,
        )
        self.assertTrue(warn_decision.effective_blocks_flow())
        self.assertNotEqual(warn_decision.decision, Decision.ALLOW)

        allow_decision = PolicyDecision(
            decision=Decision.ALLOW,
            direction=Direction.RESPONSE,
            inspection_coverage=InspectionStatus.INSPECTED,
        )
        self.assertFalse(allow_decision.effective_blocks_flow())

    def test_flow_request_response_distinction(self):
        flow = TrafficFlow(
            flow_id="flow-001",
            canonical_host="target.local",
            canonical_origin="https://target.local:8443",
            http_method="POST",
            request_observed=True,
            request_inspected=True,
            request_forwarded=False,
            request_blocked=True,
            response_observed=False,
            response_inspected=False,
            response_delivered=False,
            response_withheld=False,
            inspection_coverage=InspectionStatus.INSPECTED,
            request_decision=Decision.DENY,
            decision_reason="SECRET_EXPOSURE_DETECTED",
            execution_outcome=ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM,
        )
        raw = flow.model_dump_json()
        restored = TrafficFlow.model_validate_json(raw)
        self.assertTrue(restored.request_blocked)
        self.assertFalse(restored.request_forwarded)
        self.assertFalse(restored.response_observed)
        self.assertEqual(restored.execution_outcome, ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM)

    def test_all_contract_models_roundtrip(self):
        feat = TrafficFeatures(
            flow_id="flow-002",
            direction=Direction.REQUEST,
            http_method="GET",
            scheme="https",
            canonical_host="api.example.test",
            port=443,
            canonical_origin="https://api.example.test",
            inspection_status=InspectionStatus.METADATA_ONLY,
        )
        obs = SecurityObservation(
            flow_id="flow-002",
            direction=Direction.REQUEST,
            features=feat,
            exact_keys=["domain:api.example.test"],
        )
        ev = SecurityEvidence(
            evidence_id="E1",
            source="synthetic",
            observed_at=100,
            expires_at=9999,
            normalized_fact="Synthetic indicator",
            signed_value=-0.8,
        )
        rq = RetrievalQuery(query="phishing", keys=["domain:api.example.test"], mode=RetrievalMode.HYBRID_GRAPH)
        rr = RetrievalResult(semantic_status="ready", version=1)
        tp = TrustProfile(scope="api.example.test", status=TrustStatus.UNKNOWN)
        sa = SecurityAssessment(
            risk=SecurityCategory.PROMPT_INJECTION,
            assessment=AssessmentLabel.SUSPICIOUS,
            evidence_ids=["E1"],
            reason_code="UNTRUSTED_INSTRUCTION",
        )
        rc = ExecutionReceipt(
            receipt_id="rcpt-1",
            flow_id="flow-002",
            direction=Direction.RESPONSE,
            canonical_host="api.example.test",
            http_method="GET",
            decision=Decision.DENY,
            execution_outcome=ExecutionOutcome.WITHHELD_FROM_CLIENT,
            inspection_coverage=InspectionStatus.INSPECTED,
            policy_version="0.1.0",
            knowledge_version=1,
            model_version="qwen3.5-0.8b-q4_k_m",
        )
        se = SecurityEvent(
            event_id="evt-1",
            flow_id="flow-002",
            canonical_host="api.example.test",
            http_method="GET",
            execution_outcome=ExecutionOutcome.WITHHELD_FROM_CLIENT,
            inspection_coverage=InspectionStatus.INSPECTED,
        )
        rm = ResourceMetrics(observed_flows=1, withheld_responses=1)

        for model in (feat, obs, ev, rq, rr, tp, sa, rc, se, rm):
            dumped = model.model_dump_json()
            reloaded = type(model).model_validate_json(dumped)
            self.assertEqual(reloaded, model)

    def test_phase6a_software_contracts_roundtrip(self):
        df = DownloadFeatures(is_download=True, filename="tool-1.2.3.tar.gz", mime_type="application/gzip")
        er = EntityResolutionResult(canonical_host="pkg.safe.local", software_id="sw:tool", software_name="tool", resolved_version="1.2.3", resolution_method="exact", identity_verified=True)
        va = VulnerabilityAssessment(software_id="sw:tool", version="1.2.3", status=VulnerabilityStatus.CONFIRMED_AFFECTED, cve_ids=["CVE-2026-9999"], cvss_score=7.5, epss_score=0.42, in_kev=True, fixed_versions=["1.2.4"])
        stb = SoftwareTrustBreakdown(
            domain_trust=TrustProfile(scope="pkg.safe.local", status=TrustStatus.HIGHER_OBSERVED_TRUST),
            software_version_trust=TrustProfile(scope="sw:tool@1.2.3", status=TrustStatus.HIGH_CONCERN),
            artifact_integrity="VERIFIED",
            action_authorized=False,
            decision=Decision.DENY,
            policy_reasons=["KNOWN_VULNERABLE_VERSION"],
        )
        for model in (df, er, va, stb):
            reloaded = type(model).model_validate_json(model.model_dump_json())
            self.assertEqual(reloaded, model)


if __name__ == "__main__":
    unittest.main()
