"""Validation tests for frozen MIRA benchmark manifest (Milestone M14)."""
import re
import unittest
from pathlib import Path

from benchmarks.runner import (
    RETRIEVAL_CONFIGS,
    SECURITY_CONFIGS,
    load_scenarios,
    run_retrieval_benchmark,
    run_security_benchmark,
    validate_config,
)

SCENARIOS_PATH = Path(__file__).resolve().parent.parent / "benchmarks" / "scenarios_v1.jsonl"

# Real-format secret shapes. Any match must be explicitly marked synthetic.
REAL_SECRET_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),
]


class BenchmarkManifestTests(unittest.TestCase):
    def test_splits_are_disjoint(self):
        scenarios = load_scenarios(SCENARIOS_PATH)
        tuning = [s for s in scenarios if s.split == "tuning"]
        evaluation = [s for s in scenarios if s.split == "eval"]
        self.assertTrue(tuning and evaluation)
        self.assertEqual({s.id for s in tuning} & {s.id for s in evaluation}, set())
        self.assertEqual({(s.url, s.body) for s in tuning} & {(s.url, s.body) for s in evaluation}, set())
        self.assertEqual({s.url for s in tuning} & {s.url for s in evaluation}, set())

    def test_no_real_secret_shapes(self):
        for s in load_scenarios(SCENARIOS_PATH):
            for pattern in REAL_SECRET_PATTERNS:
                if pattern.search(s.body):
                    self.assertIn("SYNTH", s.body, f"real-looking secret without synthetic marker in {s.id}")

    def test_config_identifiers(self):
        for cfg in SECURITY_CONFIGS + RETRIEVAL_CONFIGS:
            self.assertEqual(validate_config(cfg), cfg)
        with self.assertRaises(ValueError):
            validate_config("B9")
        with self.assertRaises(NotImplementedError):
            run_retrieval_benchmark("R0")
        with self.assertRaises(ValueError):
            run_retrieval_benchmark("B0")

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
