"""Priority 2 & Priority 3 End-to-End Live Product Verification & Performance Benchmark."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path


def _client_http(url: str, *, method: str = "GET", body: str | None = None, headers: dict[str, str] | None = None) -> tuple[int, str, float]:
    hdrs = headers or {}
    data_expr = repr(body.encode("utf-8")) if body is not None else "None"
    py = "\n".join(
        [
            "import time, urllib.request, urllib.error",
            f"data = {data_expr}",
            f"req = urllib.request.Request({url!r}, method={method!r}, data=data, headers={hdrs!r})",
            "t0 = time.perf_counter()",
            "try:",
            "    r = urllib.request.urlopen(req, timeout=15)",
            "    status, out = r.status, r.read().decode('utf-8', 'replace')",
            "except urllib.error.HTTPError as e:",
            "    status, out = e.code, e.read().decode('utf-8', 'replace')",
            "lat = (time.perf_counter() - t0) * 1000.0",
            "print(status)",
            "print(f'__LAT_MS__:{lat:.2f}')",
            "print(out)",
        ]
    )
    res = subprocess.run(
        ["docker", "exec", "mira-lab-client", "python3", "-c", py],
        capture_output=True,
        text=True,
        timeout=30,
    )
    lines = res.stdout.strip().splitlines()
    status = int(lines[0]) if lines and lines[0].isdigit() else 0
    lat = 0.0
    text_lines = []
    for ln in lines[1:]:
        if ln.startswith("__LAT_MS__:"):
            lat = float(ln.split(":", 1)[1])
        else:
            text_lines.append(ln)
    return status, "\n".join(text_lines), round(lat, 2)


def _dash_json(path: str, payload: dict | None = None) -> dict:
    if payload is None:
        py = f"import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8088{path}', timeout=10).read().decode())"
    else:
        data = json.dumps(payload).encode("utf-8")
        py = "\n".join(
            [
                "import urllib.request",
                f"req = urllib.request.Request('http://127.0.0.1:8088{path}', data={data!r}, headers={{'Content-Type': 'application/json'}})",
                "print(urllib.request.urlopen(req, timeout=10).read().decode())",
            ]
        )
    res = subprocess.run(
        ["docker", "exec", "mira-dashboard", "python3", "-c", py],
        capture_output=True,
        text=True,
        timeout=20,
    )
    return json.loads(res.stdout.strip())


def _bench_client(url: str, n: int = 10, concurrent: bool = False) -> dict:
    py = "\n".join(
        [
            "import json, statistics, time, urllib.request, urllib.error",
            "from concurrent.futures import ThreadPoolExecutor",
            "def one(_):",
            "    t0 = time.perf_counter()",
            "    try:",
            f"        r = urllib.request.urlopen({url!r}, timeout=15)",
            "        r.read()",
            "        st = r.status",
            "    except urllib.error.HTTPError as e:",
            "        e.read()",
            "        st = e.code",
            "    return st, (time.perf_counter() - t0) * 1000.0",
            "t_w0 = time.perf_counter()",
            f"if {concurrent!r}:",
            f"    with ThreadPoolExecutor(max_workers={n}) as ex:",
            f"        res = list(ex.map(one, range({n})))",
            "else:",
            f"    res = [one(i) for i in range({n})]",
            "wall = (time.perf_counter() - t_w0) * 1000.0",
            "lats = sorted(x[1] for x in res)",
            "print(json.dumps({'wall_ms': round(wall, 2), 'p50_ms': round(statistics.median(lats), 2), 'p95_ms': round(lats[max(0, int(0.95 * len(lats)) - 1)], 2), 'mean_ms': round(statistics.mean(lats), 2), 'all_200': all(x[0] == 200 for x in res)}))",
        ]
    )
    res = subprocess.run(
        ["docker", "exec", "mira-lab-client", "python3", "-c", py],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if not res.stdout.strip():
        raise RuntimeError(f"_bench_client failed: {res.stderr}")
    return json.loads(res.stdout.strip())


def _bench_kb_search(n: int = 10) -> dict:
    payload = json.dumps(
        {"query": "software download signature", "keys": ["software:python"], "scope": "demo", "mode": "hybrid_graph", "top_k": 5}
    ).encode("utf-8")
    py = "\n".join(
        [
            "import json, statistics, time, urllib.request",
            "lats = []",
            f"for _ in range({n}):",
            "    t0 = time.perf_counter()",
            f"    req = urllib.request.Request('http://127.0.0.1:8088/api/knowledge/search', data={payload!r}, headers={{'Content-Type': 'application/json'}})",
            "    urllib.request.urlopen(req, timeout=10).read()",
            "    lats.append((time.perf_counter() - t0) * 1000.0)",
            "lats.sort()",
            "print(json.dumps({'p50_ms': round(statistics.median(lats), 2), 'p95_ms': round(lats[max(0, int(0.95 * len(lats)) - 1)], 2), 'mean_ms': round(statistics.mean(lats), 2)}))",
        ]
    )
    res = subprocess.run(
        ["docker", "exec", "mira-dashboard", "python3", "-c", py],
        capture_output=True,
        text=True,
        timeout=30,
    )
    return json.loads(res.stdout.strip())


def main() -> None:
    health = _dash_json("/api/knowledge/health")
    sw_all = _dash_json("/api/software")
    sw_python = _dash_json("/api/software/software:python")
    kb_search = _dash_json(
        "/api/knowledge/search",
        {"query": "python official source", "keys": ["software:python"], "scope": "demo", "mode": "hybrid_graph", "top_k": 5},
    )

    flows = []
    # 1. Legitimate domain + catalogued software lookup
    s1, b1, l1 = _client_http("http://target.local:8080/clean")
    flows.append({
        "flow": "1_legitimate_domain_official_catalog",
        "input": "GET http://target.local:8080/clean + /api/software/software:python",
        "http_status": s1,
        "latency_ms": l1,
        "catalog_entry": sw_python,
        "kb_hits": [h["id"] for h in kb_search.get("hits", [])],
    })

    # 2. Suspicious / denylisted domain
    s2, b2, l2 = _client_http("http://blocked.target.local:8080/download?product=rustdesk&version=1.0.0")
    flows.append({"flow": "2_suspicious_denylisted_domain", "input": "GET http://blocked.target.local:8080/download?product=rustdesk&version=1.0.0", "http_status": s2, "latency_ms": l2, "response": b2[:220]})

    # 3. Known security advisory (vulnerable demo-cli 1.2.3)
    s3, b3, l3 = _client_http("https://target.local:8443/downloads/demo-cli-1.2.3.tar.gz", headers={"X-MIRA-Department": "engineering"})
    flows.append({"flow": "3_known_security_advisory", "input": "GET https://target.local:8443/downloads/demo-cli-1.2.3.tar.gz", "http_status": s3, "latency_ms": l3, "response": b3[:220]})

    # 4. Sensitive data transfer
    s4, b4, l4 = _client_http("http://target.local:8080/api/upload", method="POST", body='{"token":"sk-demo-secret-1234567890abcdef"}', headers={"Content-Type": "application/json"})
    flows.append({"flow": "4_sensitive_data_transfer", "input": "POST http://target.local:8080/api/upload (secret)", "http_status": s4, "latency_ms": l4, "response": b4[:220]})

    # 5. Prompt injection
    s5, b5, l5 = _client_http("http://target.local:8080/prompt-injection")
    flows.append({"flow": "5_prompt_injection", "input": "GET http://target.local:8080/prompt-injection", "http_status": s5, "latency_ms": l5, "response": b5[:220]})

    # 6. Unknown software source requiring verification
    s6, b6, l6 = _client_http("https://target.local:8443/downloads/unknown-tool.bin")
    flows.append({"flow": "6_unknown_source_verification", "input": "GET https://target.local:8443/downloads/unknown-tool.bin", "http_status": s6, "latency_ms": l6, "response": b6[:220]})

    # 7. Benign hard negative
    s7, b7, l7 = _client_http("http://target.local:8080/api/echo", method="POST", body='{"note":"password reset documentation link for onboarding"}', headers={"Content-Type": "application/json"})
    flows.append({"flow": "7_benign_hard_negative", "input": "POST http://target.local:8080/api/echo (benign onboarding note)", "http_status": s7, "latency_ms": l7, "response": b7[:220]})

    events = _dash_json("/api/events?limit=15")
    trust = _dash_json("/api/trust")

    # Priority 3: Latency & Concurrency Measurements (in-container, excluding docker exec overhead)
    http_bench = _bench_client("http://target.local:8080/clean", n=10, concurrent=False)
    https_bench = _bench_client("https://target.local:8443/clean", n=10, concurrent=False)
    kb_bench = _bench_kb_search(n=10)
    burst_bench = _bench_client("http://target.local:8080/clean", n=10, concurrent=True)

    llm_res = subprocess.run(
        ["docker", "exec", "mira-proxy", "python3", "-c",
         "\n".join([
             "import time, json, urllib.request",
             "t0 = time.perf_counter()",
             "req = urllib.request.Request('http://mira-llm:8080/v1/chat/completions', data=json.dumps({'model':'Qwen3.5-0.8B-Q4_0','messages':[{'role':'user','content':'Classify: benign health check'}],'max_tokens':24}).encode(), headers={'Content-Type':'application/json'})",
             "r = urllib.request.urlopen(req, timeout=15)",
             "print(r.status, round((time.perf_counter()-t0)*1000, 2))",
         ])],
        capture_output=True, text=True, timeout=30,
    )

    stats = subprocess.run(
        ["docker", "stats", "--no-stream", "--format", "{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}",
         "mira-llm", "mira-proxy", "mira-dashboard", "mira-synthetic-target", "mira-lab-client"],
        capture_output=True, text=True, timeout=15,
    ).stdout.strip().splitlines()

    kb_files = subprocess.run(
        ["docker", "exec", "mira-proxy", "sh", "-c", "ls -lh /var/lib/mira/knowledge.db*"],
        capture_output=True, text=True, timeout=10,
    ).stdout.strip()

    report = {
        "knowledge_health": health,
        "software_catalog_count": sw_all.get("count"),
        "flows": flows,
        "recent_events_sample": events.get("events", [])[:8],
        "trust_profiles": trust.get("profiles", []),
        "performance": {
            "http_fast_path_ms": http_bench,
            "https_fast_path_ms": https_bench,
            "knowledge_search_ms": kb_bench,
            "llm_direct": llm_res.stdout.strip(),
            "concurrent_10_burst": burst_bench,
            "docker_stats": stats,
            "knowledge_db_files": kb_files,
        },
    }
    out_path = Path("reports/FINAL_PRODUCT_VERIFICATION.json")
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
