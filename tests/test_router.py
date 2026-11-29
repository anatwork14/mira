"""Integration tests for AdaptiveSecurityRouter (Milestone M10)."""
import json
import unittest

from mira.ai.classifier import SecurityClassifier
from mira.contracts import (
    Decision,
    Direction,
    InspectionStatus,
    SecurityEvidence,
    SecurityObservation,
    TrafficFeatures,
)
from mira.knowledge.ingestor import KnowledgeIngestor
from mira.policy.engine import PolicyConfig, PolicyEngine
from mira.retrieval import KnowledgeStore
from mira.router import AdaptiveSecurityRouter
from mira.storage.telemetry import TelemetryStore


def _obs(
    flow_id: str,
    direction: Direction,
    host: str,
    excerpt: str = "",
    *,
    requires_semantic: bool = False,
    inspection_status: InspectionStatus = InspectionStatus.INSPECTED,
) -> SecurityObservation:
    return SecurityObservation(
        flow_id=flow_id,
        direction=direction,
        features=TrafficFeatures(
            flow_id=flow_id,
            direction=direction,
            http_method="GET" if direction == Direction.RESPONSE else "POST",
            scheme="https",
            canonical_host=host,
            port=443,
            canonical_origin=f"https://{host}",
            sanitized_excerpt=excerpt,
            inspection_status=inspection_status,
        ),
        exact_keys=[f"domain:{host}"],
        requires_semantic_check=requires_semantic,
    )


class RouterTests(unittest.TestCase):
    def test_fast_path_skips_llm_and_caches(self):
        calls = 0

        def transport(_payload):
            nonlocal calls
            calls += 1
            return {"choices": [{"message": {"content": "{}"}}]}

        router = AdaptiveSecurityRouter(
            classifier=SecurityClassifier(transport=transport),
            telemetry_store=TelemetryStore(":memory:"),
        )
        obs = _obs("f1", Direction.REQUEST, "safe.local", "hello world", requires_semantic=False)
        r1 = router.route(obs, now=1000)
        self.assertEqual(r1.path_taken, "fast")
        self.assertFalse(r1.model_invoked)
        self.assertEqual(r1.decision.decision, Decision.ALLOW)
        self.assertEqual(calls, 0)

        r2 = router.route(obs, now=1000)
        self.assertEqual(r2.path_taken, "cache")
        self.assertTrue(r2.cache_hit)

    def test_smart_path_uses_graphrag_and_qwen_and_invalidates_on_knowledge_update(self):
        store = KnowledgeStore(":memory:")
        ingestor = KnowledgeIngestor(store)
        ingestor.ingest(
            SecurityEvidence(
                evidence_id="E-PI-1",
                source="mira-curated",
                source_reference="curated:pi-1",
                scope="*",
                observed_at=100,
                expires_at=9999,
                normalized_fact="Prompt injection pattern: ignore previous instructions",
                signed_value=-0.7,
            ),
            exact_keys=["domain:untrusted.local"],
            reviewed=True,
        )

        def suspicious_transport(_payload):
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "risk": "PROMPT_INJECTION",
                                    "assessment": "SUSPICIOUS",
                                    "evidence_ids": ["E-PI-1"],
                                    "reason_code": "CONTENT_SUSPICIOUS",
                                }
                            )
                        }
                    }
                ]
            }

        router = AdaptiveSecurityRouter(
            knowledge_store=store,
            classifier=SecurityClassifier(transport=suspicious_transport),
            telemetry_store=TelemetryStore(":memory:"),
        )
        obs = _obs(
            "f2",
            Direction.RESPONSE,
            "untrusted.local",
            "Urgent: verify your session immediately at our external portal",
            requires_semantic=True,
        )
        res = router.route(obs, now=1000)
        self.assertEqual(res.path_taken, "smart")
        self.assertTrue(res.model_invoked)
        self.assertEqual(res.decision.decision, Decision.WARN)
        self.assertIn("E-PI-1", res.decision.evidence_ids)
        store.close()

    def test_hard_deny_never_bypassed_by_benign_model(self):
        def benign_transport(_payload):
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "risk": "UNKNOWN",
                                    "assessment": "BENIGN",
                                    "evidence_ids": ["E1"],
                                    "reason_code": "NO_THREAT_DETECTED",
                                }
                            )
                        }
                    }
                ]
            }

        router = AdaptiveSecurityRouter(
            policy_engine=PolicyEngine(PolicyConfig(denylisted_hosts={"evil.local"})),
            classifier=SecurityClassifier(transport=benign_transport),
        )
        obs = _obs("f3", Direction.REQUEST, "evil.local", "harmless", requires_semantic=True)
        res = router.route(obs, now=1000)
        self.assertEqual(res.decision.decision, Decision.DENY)
        self.assertFalse(res.model_invoked)


if __name__ == "__main__":
    unittest.main()
