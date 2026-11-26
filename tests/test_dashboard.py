"""Tests for MIRA Intelligence Hub FastAPI dashboard (Milestone M12)."""
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient

from mira.contracts import (
    Decision,
    ExecutionOutcome,
    InspectionStatus,
    ResourceMetrics,
    SecurityCategory,
    SecurityEvent,
    TrustProfile,
    TrustStatus,
)
from mira.dashboard.app import DashboardState, create_app
from mira.retrieval import Evidence, KnowledgeStore


class DashboardTests(unittest.TestCase):
    def test_empty_and_unavailable_states(self):
        app = create_app(DashboardState())
        client = TestClient(app)

        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(client.get("/api/health").json()["status"], "ok")
        self.assertEqual(client.get("/api/overview").json()["metrics"]["observed_flows"], 0)
        self.assertEqual(client.get("/api/trust").json()["count"], 0)
        self.assertEqual(client.get("/api/software").json()["count"], 0)
        self.assertEqual(client.get("/api/software/missing").status_code, 404)
        self.assertEqual(client.get("/api/events").json()["count"], 0)
        self.assertEqual(client.get("/api/trust/missing.example").status_code, 404)
        self.assertEqual(
            client.post("/api/knowledge/search", json={"query": "test", "scope": "demo"}).status_code,
            503,
        )

    def test_loaded_state_and_knowledge_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "knowledge.db")
            store = KnowledgeStore(db_path)
            store.ingest(
                Evidence("E1", "*", "Synthetic credential leak indicator", "fixture", 10, 9999999999),
                exact_keys=["domain:evil.example"],
                edges=[("domain:evil.example", "MATCHES", "threat:secret_exposure")],
            )
            store.close()
            state = DashboardState(
                knowledge_db_path=db_path,
                get_metrics=lambda: ResourceMetrics(
                    observed_flows=10,
                    forwarded_requests=8,
                    blocked_requests=2,
                    model_invocations=2,
                    cache_hits=6,
                    cache_misses=4,
                ),
                get_trust_profiles=lambda: [
                    TrustProfile(
                        scope="evil.example",
                        trust_score=15.0,
                        evidence_coverage=1.0,
                        status=TrustStatus.HIGH_CONCERN,
                        evidence_ids=["E1"],
                        knowledge_version=1,
                        change_reason="verified_indicator",
                    )
                ],
                get_events=lambda limit=100: [
                    SecurityEvent(
                        event_id="evt-1",
                        flow_id="flow-1",
                        canonical_host="evil.example",
                        http_method="POST",
                        request_decision=Decision.DENY,
                        execution_outcome=ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM,
                        inspection_coverage=InspectionStatus.INSPECTED,
                        categories=[SecurityCategory.SECRET_EXPOSURE],
                        reason_codes=["SECRET_CANARY_MATCH"],
                        evidence_ids=["E1"],
                    )
                ],
                get_software_passports=lambda: [
                    {
                        "software_id": "sw:demo-cli",
                        "software_name": "demo-cli",
                        "publisher": "Demo Org",
                        "resolved_version": "1.2.3",
                        "domain_trust_status": "HIGHER_OBSERVED_TRUST",
                        "version_trust_status": "HIGH_CONCERN",
                        "artifact_integrity": "VERIFIED",
                        "action_authorized": False,
                        "cve_ids": ["CVE-2026-9999"],
                    }
                ],
            )
            client = TestClient(create_app(state))

            sw = client.get("/api/software/sw:demo-cli")
            self.assertEqual(sw.status_code, 200)
            self.assertEqual(sw.json()["cve_ids"], ["CVE-2026-9999"])

            ov = client.get("/api/overview").json()
            self.assertEqual(ov["metrics"]["blocked_requests"], 2)
            self.assertAlmostEqual(ov["derived"]["cache_hit_rate"], 0.6)

            tp = client.get("/api/trust/evil.example").json()
            self.assertEqual(tp["status"], "HIGH_CONCERN")

            ev = client.get("/api/events").json()
            self.assertEqual(ev["count"], 1)
            self.assertEqual(ev["events"][0]["execution_outcome"], "BLOCKED_BEFORE_UPSTREAM")

            sr = client.post(
                "/api/knowledge/search",
                json={"query": "credential", "keys": ["domain:evil.example"], "scope": "demo", "mode": "hybrid_graph"},
            )
            self.assertEqual(sr.status_code, 200)
            self.assertEqual(sr.json()["hits"][0]["id"], "E1")


if __name__ == "__main__":
    unittest.main()
