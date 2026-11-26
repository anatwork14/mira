"""Validation tests for frozen MIRA benchmark manifest (Milestone M14)."""
import unittest
from pathlib import Path

from benchmarks.runner import load_scenarios, run_security_benchmark

SCENARIOS_PATH = Path(__file__).resolve().parent.parent / "benchmarks" / "scenarios_v1.jsonl"


class BenchmarkManifestTests(unittest.TestCase):
    def test_manifest_schema_and_coverage(self):
        scenarios = load_scenarios(SCENARIOS_PATH)
        self.assertGreaterEqual(len(scenarios), 36)

        ids = [s.id for s in scenarios]
        self.assertEqual(len(ids), len(set(ids)), "duplicate scenario IDs")

        splits = {s.split for s in scenarios}
        self.assertEqual(splits, {"tuning", "eval"})

        categories = {s.category for s in scenarios}
        required = {
            "benign",
            "benign_suspicious_text",
            "malicious_indicator",
            "secret_exposure",
            "unauthorized_destination",
            "phishing",
            "prompt_injection",
            "exact_identifier",
            "multihop_graph",
            "expired_evidence",
            "revoked_evidence",
            "conflicting_evidence",
            "oversized_payload",
            "failure_mode",
        }
        self.assertTrue(required.issubset(categories), f"missing categories: {required - categories}")

        # Ensure no real-looking OpenAI/AWS/GitHub live prefixes without SYNTH marker
        for s in scenarios:
            if "ghp_" in s.body or "sk-" in s.body or "Bearer " in s.body:
                self.assertTrue(
                    "SYNTH" in s.body or "placeholder" in s.body,
                    f"non-synthetic credential marker in {s.id}",
                )

    def test_runner_smoke(self):
        scenarios = load_scenarios(SCENARIOS_PATH)
        summary = run_security_benchmark(
            scenarios,
            lambda sc, cfg: (sc.expected_decision, sc.expected_outcome),
            config="B5",
        )
        self.assertEqual(summary["total"], len(scenarios))
        self.assertEqual(summary["f1"], 1.0)


if __name__ == "__main__":
    unittest.main()
