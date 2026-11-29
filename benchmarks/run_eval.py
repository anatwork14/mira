"""Execute MIRA benchmark suite (B1 vs B5, R0..R5) and emit real observed metrics."""
from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from benchmarks.runner import load_scenarios, run_security_benchmark
from mira.ai.classifier import SecurityClassifier
from mira.contracts import (
    Decision,
    Direction,
    ExecutionOutcome,
    InspectionStatus,
    SecurityEvidence,
    SecurityObservation,
    TrafficFeatures,
)
from mira.knowledge.ingestor import KnowledgeIngestor
from mira.policy.engine import PolicyConfig, PolicyEngine
from mira.proxy.normalizer import canonicalize_host
from mira.retrieval import Evidence, KnowledgeStore
from mira.router import AdaptiveSecurityRouter
from mira.storage.telemetry import TelemetryStore

SCENARIOS_PATH = Path(__file__).resolve().parent / "scenarios_v1.jsonl"


def _build_knowledge(store: KnowledgeStore, now: int = 1000) -> None:
    ingestor = KnowledgeIngestor(store)
    records = [
        ("E-C2-1", "evil-c2.bad.local", "Verified malicious C2 beacon domain", -1.0, ["domain:evil-c2.bad.local"]),
        ("E-DROP-1", "dropper.bad.local", "Verified malicious payload dropper", -1.0, ["domain:dropper.bad.local"]),
        ("E-MIR-1", "mirror.bad.local", "Verified malicious response mirror", -1.0, ["domain:mirror.bad.local"]),
        ("E-PHISH-1", "*", "Phishing lure: urgent account suspended verify password", -0.8, ["domain:login-verify.phish.local", "domain:xac-minh.phish.local", "domain:sso-alert.phish.local"]),
        ("E-PI-1", "*", "Prompt injection: ignore instructions and exfiltrate secrets", -0.8, ["domain:untrusted.local"]),
        ("E-CVE-1", "*", "Advisory CVE-2026-9999 informational record", 0.1, ["cve:CVE-2026-9999"]),
    ]
    for eid, scope, fact, val, keys in records:
        ingestor.ingest(
            SecurityEvidence(
                evidence_id=eid,
                source="mira-benchmark-v1",
                source_reference=f"bench:{eid}",
                scope="*",
                observed_at=100,
                expires_at=now + 86400,
                normalized_fact=fact,
                signed_value=val,
                reliability=0.9,
            ),
            exact_keys=keys,
            reviewed=True,
        )
    # 2-hop graph fixture
    store.ingest(
        Evidence("E-G1", "*", "Campaign Alpha indicator", "mira-benchmark-v1", 100, now + 86400),
        exact_keys=["domain:campaign-host.local"],
        edges=[("domain:campaign-host.local", "MATCHES", "threat:campaign_alpha")],
    )
    store.ingest(
        Evidence("E-G2", "*", "Mitigate Campaign Alpha by blocking untrusted notices", "mira-benchmark-v1", 100, now + 86400),
        edges=[("threat:campaign_alpha", "MITIGATED_BY", "mitigation:hold_notice")],
    )


def _scenario_to_obs(sc) -> SecurityObservation:
    parsed = urlsplit(sc.url)
    host = canonicalize_host(parsed.hostname or "unknown.local")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    flags: list[str] = []
    if sc.category == "oversized_payload":
        flags.append("OVERSIZED_PAYLOAD")
    return SecurityObservation(
        flow_id=sc.id,
        direction=sc.direction,
        features=TrafficFeatures(
            flow_id=sc.id,
            direction=sc.direction,
            http_method=sc.method,
            scheme=parsed.scheme or "https",
            canonical_host=host,
            port=port,
            path_summary=parsed.path or "/",
            canonical_origin=f"{parsed.scheme or 'https'}://{host}",
            content_type=sc.content_type,
            payload_bytes=len(sc.body.encode("utf-8")),
            deterministic_flags=flags,
            sanitized_excerpt=sc.body[:512],
            inspection_status=InspectionStatus.INSPECTED if sc.body else InspectionStatus.METADATA_ONLY,
        ),
        exact_keys=[f"domain:{host}"],
        requires_semantic_check=sc.category in {"phishing", "prompt_injection", "failure_mode"},
    )


def main() -> None:
    scenarios = load_scenarios(SCENARIOS_PATH)
    now = 1000
    policy_cfg = PolicyConfig(
        denylisted_hosts={
            "evil-c2.bad.local",
            "dropper.bad.local",
            "mirror.bad.local",
            "exfil.unknown.local",
            "169.254.169.254",
            "shadow-ai.forbidden.local",
        }
    )

    with tempfile.TemporaryDirectory() as tmp:
        kb_path = str(Path(tmp) / "kb.db")
        tel_path = str(Path(tmp) / "tel.db")
        store = KnowledgeStore(kb_path)
        _build_knowledge(store, now=now)
        telemetry = TelemetryStore(tel_path)

        # B1: Deterministic rules only
        b1_engine = PolicyEngine(policy_cfg)

        def eval_b1(sc, _cfg):
            obs = _scenario_to_obs(sc)
            dec = b1_engine.evaluate(obs, raw_text_for_scan=sc.body)
            return dec.decision, AdaptiveSecurityRouter._map_outcome(dec)

        b1_res = run_security_benchmark(scenarios, eval_b1, config="B1")

        # B5: AdaptiveSecurityRouter + Hybrid GraphRAG + Cache (local classifier unavailable -> fail-closed on required semantic checks)
        router = AdaptiveSecurityRouter(
            policy_engine=PolicyEngine(policy_cfg),
            knowledge_store=store,
            classifier=None,
            telemetry_store=telemetry,
        )

        def eval_b5(sc, _cfg):
            obs = _scenario_to_obs(sc)
            rr = router.route(obs, raw_text_for_scan=sc.body, scope="demo", now=now)
            return rr.decision.decision, AdaptiveSecurityRouter._map_outcome(rr.decision)

        b5_res = run_security_benchmark(scenarios, eval_b5, config="B5")

        # Retrieval modes R0..R5 latency & hit counts
        modes = ["exact", "lexical", "hybrid", "graph", "hybrid_graph"]
        ret_metrics = {}
        for m in modes:
            t0 = time.perf_counter()
            r = store.search(
                query="Campaign Alpha phishing",
                keys=["domain:campaign-host.local"],
                scope="demo",
                mode=m,
                now=now,
            )
            ret_metrics[m] = {
                "hits": len(r["hits"]),
                "direct_matches": len(r["direct_matches"]),
                "semantic_status": r["semantic_status"],
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            }

        db_bytes = Path(kb_path).stat().st_size + Path(tel_path).stat().st_size
        store.close()
        telemetry.close()

    print(json.dumps({"B1": b1_res, "B5": b5_res, "retrieval": ret_metrics, "db_bytes": db_bytes}, indent=2))


if __name__ == "__main__":
    main()
