"""Live Docker Verification for P1 (Hybrid GraphRAG), P2 (Smart Path), P3 (Selective Embeddings), P7 (Performance)."""
from __future__ import annotations

import json
import statistics
import subprocess
import time
from pathlib import Path

from mira.ai.adaptive_retrieval import AdaptiveRetriever
from mira.ai.classifier import SecurityClassifier
from mira.contracts import Direction, InspectionStatus, RetrievalQuery, SecurityObservation, TrafficFeatures
from mira.knowledge.live_bootstrap import DEFAULT_E5_REVISION, bootstrap_operational_knowledge, try_init_local_e5
from mira.policy.engine import PolicyEngine
from mira.retrieval import KnowledgeStore
from mira.router import AdaptiveSecurityRouter


def _dash_search(payload: dict) -> tuple[dict, float]:
    data = json.dumps(payload).encode("utf-8")
    py = "\n".join([
        "import time, urllib.request",
        f"req = urllib.request.Request('http://127.0.0.1:8088/api/knowledge/search', data={data!r}, headers={{'Content-Type': 'application/json'}})",
        "t0 = time.perf_counter()",
        "body = urllib.request.urlopen(req, timeout=10).read().decode()",
        "print(f'{(time.perf_counter()-t0)*1000:.2f}')",
        "print(body)",
    ])
    res = subprocess.run(["docker", "exec", "mira-dashboard", "python3", "-c", py], capture_output=True, text=True, check=True)
    lines = res.stdout.strip().splitlines()
    return json.loads(lines[1]), float(lines[0])


def run_p1_docker() -> dict:
    modes = {}
    # 1. Exact
    modes["exact"], _ = _dash_search({"query": "", "keys": ["software:python"], "scope": "demo", "mode": "exact", "top_k": 5})
    # 2. Lexical
    modes["lexical"], _ = _dash_search({"query": "python runtime", "keys": [], "scope": "demo", "mode": "lexical", "top_k": 5})
    # 3. Semantic (EN & VI queries where exact/lexical keywords don't match)
    modes["semantic_en"], _ = _dash_search({"query": "untrusted instructions inside retrieved web page", "keys": [], "scope": "demo", "mode": "semantic", "top_k": 3})
    modes["semantic_vi"], _ = _dash_search({"query": "kiem tra chu ky tep tin truoc khi cai dat", "keys": [], "scope": "demo", "mode": "semantic", "top_k": 3})
    # 4. Graph
    modes["graph"], _ = _dash_search({"query": "", "keys": ["software:python"], "scope": "demo", "mode": "graph", "top_k": 5, "hops": 2})
    # 5. Hybrid
    modes["hybrid"], _ = _dash_search({"query": "verify download signature", "keys": [], "scope": "demo", "mode": "hybrid", "top_k": 5})
    # 6. Hybrid GraphRAG (EN & VI)
    modes["hybrid_graph_en"], _ = _dash_search({"query": "how should we handle untrusted tool outputs", "keys": ["software:python"], "scope": "demo", "mode": "hybrid_graph", "top_k": 5})
    modes["hybrid_graph_vi"], _ = _dash_search({"query": "xac minh trang dang nhap truoc khi nhap mat khau", "keys": [], "scope": "demo", "mode": "hybrid_graph", "top_k": 5})

    # 7. Adaptive retrieval + degraded check in-process
    kb_deg = KnowledgeStore(":memory:", embedder=None)
    bootstrap_operational_knowledge(kb_deg, now=1_700_000_000)
    deg_res = kb_deg.search("verify download", keys=["software:python"], scope="demo", mode="hybrid_graph", top_k=3, now=1_700_000_005)
    ar = AdaptiveRetriever(kb_deg)
    ar_out = ar.retrieve(RetrievalQuery(query="python", keys=["software:python"], scope="demo", mode="hybrid_graph", top_k=3), query_class="software_identity", subject="software:python", now=1_700_000_005)
    kb_deg.close()

    return {
        "modes": {k: {
            "requested_mode": v.get("requested_mode"),
            "effective_mode": v.get("effective_mode"),
            "semantic_status": v.get("semantic_status"),
            "embedding_backend": v.get("embedding_backend"),
            "model_revision": v.get("model_revision"),
            "embedding_invoked": v.get("embedding_invoked"),
            "graph_expanded": v.get("graph_expanded"),
            "degraded_reason": v.get("degraded_reason"),
            "top_ids": [h["id"] for h in v.get("hits", [])],
        } for k, v in modes.items()},
        "degraded_hybrid_graph": {
            "requested_mode": deg_res["requested_mode"],
            "effective_mode": deg_res["effective_mode"],
            "semantic_status": deg_res["semantic_status"],
            "embedding_invoked": deg_res["embedding_invoked"],
            "degraded_reason": deg_res["degraded_reason"],
        },
        "adaptive_retrieval": {
            "selected_path": ar_out.telemetry.selected_path,
            "sufficiency_status": ar_out.sufficiency.status.value,
            "requires_hold": ar_out.sufficiency.requires_hold,
        },
    }


def run_p2_live_smart_path() -> dict:
    # Run inside mira-proxy container using live RemoteE5 (mira-embedding:8090) + live Qwen (mira-llm:8080)
    py = "\n".join([
        "import json, time",
        "from mira.ai.classifier import SecurityClassifier",
        "from mira.contracts import Direction, InspectionStatus, RetrievalResult, SecurityObservation, TrafficFeatures",
        "from mira.knowledge.live_bootstrap import DEFAULT_E5_REVISION, try_init_local_e5",
        "from mira.policy.engine import PolicyEngine",
        "from mira.retrieval import KnowledgeStore",
        "from mira.router import AdaptiveSecurityRouter",
        "e5 = try_init_local_e5(None, revision=DEFAULT_E5_REVISION, embedding_endpoint='http://mira-embedding:8090')",
        "kb = KnowledgeStore('/var/lib/mira/knowledge.db', embedder=e5)",
        "clf = SecurityClassifier(endpoint='http://mira-llm:8080', model_version='Qwen3.5-0.8B-Q4_0', timeout=10, allowed_hosts=('mira-llm',))",
        "pol = PolicyEngine()",
        "router = AdaptiveSecurityRouter(policy_engine=pol, knowledge_store=kb, classifier=clf)",
        "scenarios = [",
        "  ('benign_ambiguous', 'Please verify your account email in onboarding documentation.', ['domain:target.local']),",
        "  ('suspicious_phishing', 'Urgent! Your password expired, click verify immediately and enter login credentials at <form action=http://evil.local>.', ['domain:target.local']),",
        "]",
        "out = []",
        "for name, excerpt, keys in scenarios:",
        "  t_start = time.perf_counter()",
        "  t0 = time.perf_counter()",
        "  feats = TrafficFeatures(flow_id=f'p2-{name}', direction=Direction.RESPONSE, scheme='https', port=443, canonical_host='target.local', canonical_origin='https://target.local', http_method='GET', path_summary='/login', inspection_status=InspectionStatus.INSPECTED, sanitized_excerpt=excerpt)",
        "  obs = SecurityObservation(flow_id=f'p2-{name}', direction=Direction.RESPONSE, features=feats, exact_keys=keys, requires_semantic_check=True)",
        "  t_feat = (time.perf_counter() - t0) * 1000.0",
        "  t1 = time.perf_counter(); r_exact = kb.search('', keys=keys, scope='demo', mode='exact', top_k=5); t_exact = (time.perf_counter() - t1) * 1000.0",
        "  t2 = time.perf_counter(); r_bm25 = kb.search(excerpt[:256], keys=[], scope='demo', mode='lexical', top_k=5); t_bm25 = (time.perf_counter() - t2) * 1000.0",
        "  t3 = time.perf_counter(); _ = e5.encode(excerpt[:256], query=True); t_emb = (time.perf_counter() - t3) * 1000.0",
        "  t4 = time.perf_counter(); r_graph = kb.search('', keys=keys, scope='demo', mode='graph', top_k=5, max_nodes=20); t_graph = (time.perf_counter() - t4) * 1000.0",
        "  t5 = time.perf_counter(); r_hyb = kb.search(excerpt[:256], keys=keys, scope='demo', mode='hybrid_graph', top_k=5); ret_res = RetrievalResult.model_validate(r_hyb); t_fuse = (time.perf_counter() - t5) * 1000.0",
        "  t6 = time.perf_counter(); ass = clf.classify(obs, ret_res); t_qwen = (time.perf_counter() - t6) * 1000.0",
        "  t7 = time.perf_counter(); dec = pol.evaluate(obs, assessment=ass, evidence_ids=[h.id for h in ret_res.hits], knowledge_version=r_hyb['version']); t_pol = (time.perf_counter() - t7) * 1000.0",
        "  route_res = router.route(obs)",
        "  out.append({",
        "    'scenario': name,",
        "    'stages_ms': {'feature_extraction': round(t_feat, 2), 'exact_search': round(t_exact, 2), 'bm25': round(t_bm25, 2), 'embedding': round(t_emb, 2), 'graph_traversal': round(t_graph, 2), 'hybrid_fusion': round(t_fuse, 2), 'qwen_inference': round(t_qwen, 2), 'policy_eval': round(t_pol, 2), 'total_end_to_end': round((time.perf_counter() - t_start) * 1000.0, 2)},",
        "    'router_path': route_res.path_taken,",
        "    'model_invoked': route_res.model_invoked,",
        "    'qwen_assessment': ass.assessment.value,",
        "    'policy_decision': route_res.decision.decision.value,",
        "    'reason_codes': route_res.decision.reason_codes,",
        "    'evidence_ids': route_res.decision.evidence_ids,",
        "    'knowledge_version': route_res.decision.knowledge_version,",
        "  })",
        "print(json.dumps(out))",
    ])
    res = subprocess.run(["docker", "exec", "mira-proxy", "python3", "-c", py], capture_output=True, text=True, check=True)
    return {"scenarios": json.loads(res.stdout.strip())}


def run_p3_storage_comparison() -> dict:
    e5 = try_init_local_e5("models/multilingual-e5-small", revision=DEFAULT_E5_REVISION)
    results = {}
    for label, selective in [("all_167_embeddings", False), ("selective_37_embeddings", True)]:
        kb = KnowledgeStore(":memory:", embedder=e5)
        t0 = time.perf_counter()
        bootstrap_operational_knowledge(kb, now=1_700_000_000, selective_embeddings=selective)
        ingest_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        emb_cnt = kb.db.execute("SELECT COUNT(*) FROM evidence WHERE vector IS NOT NULL").fetchone()[0]
        vec_bytes = kb.db.execute("SELECT COALESCE(SUM(LENGTH(vector)), 0) FROM evidence").fetchone()[0]

        q_t0 = time.perf_counter()
        r_guid = kb.search("kiem tra chu ky tep tin truoc khi cai dat", scope="demo", mode="hybrid_graph", top_k=3, now=1_700_000_005)
        r_sw = kb.search("python", keys=["software:python"], scope="demo", mode="hybrid_graph", top_k=3, now=1_700_000_005)
        q_ms = round((time.perf_counter() - q_t0) * 1000.0, 2)

        results[label] = {
            "embedded_records": emb_cnt,
            "vector_bytes": vec_bytes,
            "ingest_time_ms": ingest_ms,
            "sample_query_ms": q_ms,
            "guidance_vi_top1": r_guid["hits"][0]["id"] if r_guid["hits"] else None,
            "software_exact_match": r_sw["direct_matches"][0]["id"] if r_sw["direct_matches"] else None,
        }
        kb.close()
    return results


def run_p7_sustained_workload() -> dict:
    t0 = time.perf_counter()
    # Sustained 60-request workload across proxy + dashboard semantic search
    py_client = "\n".join([
        "import json, statistics, time, urllib.request",
        "from concurrent.futures import ThreadPoolExecutor",
        "lats_http, lats_https = [], []",
        "for _ in range(20):",
        "    t = time.perf_counter(); r = urllib.request.urlopen('http://target.local:8080/clean', timeout=10); r.read(); lats_http.append((time.perf_counter()-t)*1000)",
        "for _ in range(20):",
        "    t = time.perf_counter(); r = urllib.request.urlopen('https://target.local:8443/clean', timeout=10); r.read(); lats_https.append((time.perf_counter()-t)*1000)",
        "def one(_): t = time.perf_counter(); r = urllib.request.urlopen('http://target.local:8080/clean', timeout=10); r.read(); return r.status, (time.perf_counter()-t)*1000",
        "tw = time.perf_counter()",
        "with ThreadPoolExecutor(max_workers=10) as ex: burst = list(ex.map(one, range(20)))",
        "burst_wall = (time.perf_counter()-tw)*1000",
        "lats_http.sort(); lats_https.sort(); bl = sorted(x[1] for x in burst)",
        "print(json.dumps({'http_p50': round(statistics.median(lats_http),2), 'http_p95': round(lats_http[18],2), 'https_p50': round(statistics.median(lats_https),2), 'https_p95': round(lats_https[18],2), 'burst_20_wall_ms': round(burst_wall,2), 'burst_20_p50': round(statistics.median(bl),2), 'burst_20_all_200': all(x[0]==200 for x in burst)}))",
    ])
    c_out = subprocess.check_output(["docker", "exec", "mira-lab-client", "python3", "-c", py_client], text=True).strip()

    # Semantic search latency in dashboard hitting mira-embedding:8090
    sem_lats = []
    for _ in range(10):
        _, ms = _dash_search({"query": "verify login page password phishing", "keys": [], "scope": "demo", "mode": "hybrid_graph", "top_k": 5})
        sem_lats.append(ms)
    sem_lats.sort()

    stats = subprocess.check_output(
        ["docker", "stats", "--no-stream", "--format", "{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}",
         "mira-llm", "mira-embedding", "mira-proxy", "mira-dashboard", "mira-synthetic-target", "mira-lab-client"],
        text=True,
    ).strip().splitlines()

    duration_s = round(time.perf_counter() - t0, 2)
    return {
        "duration_s": duration_s,
        "proxy_workload": json.loads(c_out),
        "semantic_hybrid_graph_ms": {"p50": round(statistics.median(sem_lats), 2), "p95": round(sem_lats[8], 2)},
        "docker_stats": stats,
    }


def main() -> None:
    report = {
        "P1_hybrid_graphrag": run_p1_docker(),
        "P2_smart_path_e2e": run_p2_live_smart_path(),
        "P3_storage_optimization": run_p3_storage_comparison(),
        "P7_sustained_workload": run_p7_sustained_workload(),
    }
    Path("reports/P1_P2_P3_P7_VERIFICATION.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
