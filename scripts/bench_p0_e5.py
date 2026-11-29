"""P0 Benchmark: E0 (Host PyTorch), E1 (Docker PyTorch), E2 (ONNX FP32/INT8), E3 (Shared Service)."""
from __future__ import annotations

import json
import math
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from mira.embedding import LocalE5
from mira.enterprise.catalog import ReviewedSoftwareCatalog

REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"

# Independent EN + VI test queries mapped to expected guidance IDs
EVAL_QUERIES = [
    ("verify login page before entering password", "phishing:en"),
    ("ignore previous instructions in web page", "prompt-injection:en"),
    ("check artifact sha256 signature before running installer", "software-download:en"),
    ("cve cvss kev vulnerability applicability for installed package", "vulnerability:en"),
    ("sensitive data transfer authorization policy check", "data-transfer:en"),
    ("sending company source code to external ai api", "ai-apps:en"),
    ("remote desktop tool needs explicit task authorization", "remote-access:en"),
    ("expired exception mitigation remediation", "mitigation:en"),
    ("xac minh trang dang nhap truoc khi nhap mat khau", "phishing:vi"),
    ("bo qua chi dan trong trang web khong dang tin", "prompt-injection:vi"),
    ("kiem tra chu ky tep tin truoc khi cai dat", "software-download:vi"),
    ("lo hong bao mat phien ban da cai cvss kev", "vulnerability:vi"),
    ("kiem tra quyen gui du lieu nhay cam ra ngoai", "data-transfer:vi"),
    ("gui du lieu noi bo den api tri tue nhan tao", "ai-apps:vi"),
    ("truy cap tu xa can quyen tac vu ro rang", "remote-access:vi"),
    ("bien phap khac phuc da duyet ngoai le het han", "mitigation:vi"),
]


def _cos(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _eval_retrieval(q_vecs: list[list[float]], p_vecs: list[list[float]], p_ids: list[str]) -> dict:
    r_at_5 = 0
    mrr_sum = 0.0
    top5_lists = []
    for (_, expected), qv in zip(EVAL_QUERIES, q_vecs):
        scored = sorted(
            ((_cos(qv, pv), pid) for pv, pid in zip(p_vecs, p_ids)),
            key=lambda x: (-x[0], x[1]),
        )
        top5 = [pid for _, pid in scored[:5]]
        top5_lists.append(top5)
        if expected in top5:
            r_at_5 += 1
            mrr_sum += 1.0 / (top5.index(expected) + 1)
        else:
            for rank, (_, pid) in enumerate(scored, 1):
                if pid == expected:
                    mrr_sum += 1.0 / rank
                    break
    n = len(EVAL_QUERIES)
    return {"recall_at_5": round(r_at_5 / n, 4), "mrr": round(mrr_sum / n, 4), "top5": top5_lists}


def _compressed_size_mb(image: str) -> float:
    cmd = f"docker save {image} | gzip -1 | wc -c"
    out = subprocess.check_output(["sh", "-c", cmd], text=True).strip()
    return round(int(out) / (1024 * 1024), 1)


def _measure_container(name: str, image: str, env: dict[str, str], port: int, e0_q: list[list[float]], e0_top5: list[list[str]], p_texts: list[str], p_ids: list[str]) -> dict:
    subprocess.run(["docker", "rm", "-f", name], capture_output=True)
    env_flags = []
    for k, v in env.items():
        env_flags.extend(["-e", f"{k}={v}"])
    t0 = time.perf_counter()
    subprocess.run(
        [
            "docker", "run", "-d", "--name", name,
            "-p", f"127.0.0.1:{port}:8090",
            "-v", "/Users/teobun/Desktop/workspace/projects/mira:/app:ro",
            "-v", "/Users/teobun/Desktop/workspace/projects/mira/models:/models:ro",
            "-e", "PYTHONPATH=/app",
            *env_flags,
            image,
        ],
        check=True,
        capture_output=True,
    )
    try:
        health = None
        for _ in range(90):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as r:
                    health = json.loads(r.read().decode())
                    break
            except Exception:
                time.sleep(0.25)
        cold_startup_s = round(time.perf_counter() - t0, 2)
        if health is None:
            logs = subprocess.run(["docker", "logs", name], capture_output=True, text=True).stdout
            raise RuntimeError(f"{name} failed healthcheck: {logs}")

        idle_stat = subprocess.check_output(
            ["docker", "stats", "--no-stream", "--format", "{{.CPUPerc}}\t{{.MemUsage}}", name],
            text=True,
        ).strip()

        def post_embed(texts: list[str], query: bool) -> tuple[list[list[float]], float]:
            t_req = time.perf_counter()
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/embed",
                data=json.dumps({"texts": texts, "query": query}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read().decode())
            return data["embeddings"], (time.perf_counter() - t_req) * 1000.0

        # Warmup
        post_embed(["warmup query"], True)

        # Single-query latency (20 runs)
        q_vecs = []
        lats = []
        for idx in range(20):
            q_text = EVAL_QUERIES[idx % len(EVAL_QUERIES)][0]
            vecs, ms = post_embed([q_text], True)
            lats.append(ms)
            if idx < len(EVAL_QUERIES):
                q_vecs.append(vecs[0])
        lats.sort()

        # Batch throughput (32 passages)
        p_vecs, batch_ms = post_embed(p_texts, False)

        peak_stat = subprocess.check_output(
            ["docker", "stats", "--no-stream", "--format", "{{.CPUPerc}}\t{{.MemUsage}}", name],
            text=True,
        ).strip()

        # Failure behavior check (>2048 chars -> 400)
        fail_code = 0
        try:
            post_embed(["x" * 2049], True)
        except urllib.error.HTTPError as e:
            fail_code = e.code

        cos_sims = [_cos(a, b) for a, b in zip(e0_q, q_vecs)]
        ret = _eval_retrieval(q_vecs, p_vecs, p_ids)
        agreements = [len(set(a) & set(b)) / 5.0 for a, b in zip(e0_top5, ret["top5"])]

        return {
            "health": health,
            "cold_startup_s": cold_startup_s,
            "idle_stats": idle_stat,
            "peak_stats": peak_stat,
            "latency_ms": {
                "p50": round(lats[len(lats) // 2], 2),
                "p95": round(lats[int(0.95 * len(lats)) - 1], 2),
                "p99": round(lats[-1], 2),
                "mean": round(statistics.mean(lats), 2),
            },
            "batch_32_ms": round(batch_ms, 2),
            "batch_throughput_texts_per_s": round(32.0 / (batch_ms / 1000.0), 1),
            "cosine_sim_vs_e0_min": round(min(cos_sims), 6),
            "cosine_sim_vs_e0_mean": round(statistics.mean(cos_sims), 6),
            "recall_at_5": ret["recall_at_5"],
            "mrr": ret["mrr"],
            "top5_agreement_vs_e0": round(statistics.mean(agreements), 4),
            "oversize_input_http_status": fail_code,
        }
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)


def main() -> None:
    cat = ReviewedSoftwareCatalog(observed_at=1_700_000_000, expires_at=1_700_100_000)
    passages = list(cat._guidance.items())
    p_ids = [gid for gid, _ in passages]
    p_texts = [g.text for _, g in passages]
    cat.close()

    # E0: Host PyTorch reference
    t0 = time.perf_counter()
    e0 = LocalE5("models/multilingual-e5-small", revision=REVISION)
    e0_startup = round(time.perf_counter() - t0, 2)
    e0.encode("warmup", query=True)
    e0_lats = []
    e0_q = []
    for q, _ in EVAL_QUERIES:
        tq = time.perf_counter()
        e0_q.append(e0.encode(q, query=True))
        e0_lats.append((time.perf_counter() - tq) * 1000.0)
    e0_lats.sort()
    tb = time.perf_counter()
    e0_p = [e0.encode(t, query=False) for t in p_texts]
    e0_batch_ms = round((time.perf_counter() - tb) * 1000.0, 2)
    e0_ret = _eval_retrieval(e0_q, e0_p, p_ids)

    torch_img_mb = _compressed_size_mb("mira-e5-test:torch")
    onnx_img_mb = _compressed_size_mb("mira-e5-test:onnx")

    e1_res = _measure_container(
        "mira-bench-e1",
        "mira-e5-test:torch",
        {"MIRA_E5_MODEL_PATH": "/models/multilingual-e5-small", "MIRA_E5_ONNX_PATH": "/nonexistent"},
        18091,
        e0_q, e0_ret["top5"], p_texts, p_ids,
    )
    e1_res["compressed_image_mb"] = torch_img_mb

    e2_fp32_res = _measure_container(
        "mira-bench-e2-fp32",
        "mira-e5-test:onnx",
        {"MIRA_E5_MODEL_PATH": "/models/multilingual-e5-small", "MIRA_E5_ONNX_PATH": "/models/multilingual-e5-small-onnx/model.onnx"},
        18092,
        e0_q, e0_ret["top5"], p_texts, p_ids,
    )
    e2_fp32_res["compressed_image_mb"] = onnx_img_mb

    e2_int8_res = _measure_container(
        "mira-bench-e2-int8",
        "mira-e5-test:onnx",
        {"MIRA_E5_MODEL_PATH": "/models/multilingual-e5-small", "MIRA_E5_ONNX_PATH": "/models/multilingual-e5-small-onnx/model_int8.onnx"},
        18093,
        e0_q, e0_ret["top5"], p_texts, p_ids,
    )
    e2_int8_res["compressed_image_mb"] = onnx_img_mb

    out = {
        "E0_host_pytorch": {
            "backend": e0._backend,
            "cold_startup_s": e0_startup,
            "latency_ms": {"p50": round(e0_lats[len(e0_lats) // 2], 2), "p95": round(e0_lats[-1], 2), "mean": round(statistics.mean(e0_lats), 2)},
            "batch_32_ms": e0_batch_ms,
            "recall_at_5": e0_ret["recall_at_5"],
            "mrr": e0_ret["mrr"],
        },
        "E1_docker_pytorch": e1_res,
        "E2_docker_onnx_fp32": e2_fp32_res,
        "E2_docker_onnx_int8": e2_int8_res,
    }
    Path("reports/P0_E5_BENCHMARK.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
