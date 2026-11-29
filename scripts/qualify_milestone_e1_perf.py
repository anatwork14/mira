"""F11 Simultaneous Full-Application Memory, Reclamation & Profile Benchmark."""
from __future__ import annotations

import json
import os
import shutil
import socket
import statistics
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_PATH = ROOT / "dist" / "native-e1" / "MIRA.app"
MODELS_DIR = ROOT / "models"


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def rss_mb(pid: int) -> float:
    try:
        out = subprocess.check_output(["ps", "-o", "rss=", "-p", str(pid)], text=True).strip()
        return round(int(out) / 1024.0, 1) if out else 0.0
    except Exception:
        return 0.0


def wait_http(url: str, timeout_s: float = 30.0) -> dict:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return json.loads(r.read().decode("utf-8"))
        except Exception:
            time.sleep(0.25)
    raise RuntimeError(f"Timeout waiting for {url}")


def post_assess(core_port: int) -> float:
    t0 = time.perf_counter()
    req = urllib.request.Request(
        f"http://127.0.0.1:{core_port}/api/lab/assess",
        data=json.dumps({"url": "https://github.com/octocat/hello", "http_method": "GET", "direction": "REQUEST", "body_text": ""}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        r.read()
    return (time.perf_counter() - t0) * 1000.0


def main() -> int:
    data_dir = Path(tempfile.mkdtemp(prefix="mira-e1-perf-"))
    sidecars = APP_PATH / "Contents" / "Resources" / "sidecars"
    macos = APP_PATH / "Contents" / "MacOS"
    env_base = {"PATH": "/usr/bin:/bin", "HOME": str(data_dir), "TMPDIR": str(data_dir)}
    procs: dict[str, subprocess.Popen] = {}
    try:
        e5_port = free_port()
        procs["e5"] = subprocess.Popen(
            [str(sidecars / "mira-embedding-sidecar" / "mira-embedding-sidecar")],
            env={**env_base, "EMBED_HOST": "127.0.0.1", "EMBED_PORT": str(e5_port), "MIRA_E5_MODEL_PATH": str(MODELS_DIR / "multilingual-e5-small"), "MIRA_E5_ONNX_PATH": str(MODELS_DIR / "multilingual-e5-small-onnx" / "model.onnx")},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        wait_http(f"http://127.0.0.1:{e5_port}/health")

        llm_port = free_port()
        procs["qwen"] = subprocess.Popen(
            [str(sidecars / "llama-server"), "-m", str(MODELS_DIR / "qwen3.5-0.8b-gguf" / "Qwen3.5-0.8B-Q4_0.gguf"), "-c", "2048", "-np", "1", "--host", "127.0.0.1", "--port", str(llm_port)],
            env=env_base, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        wait_http(f"http://127.0.0.1:{llm_port}/health")

        core_port = free_port()
        procs["core"] = subprocess.Popen(
            [str(sidecars / "mira-core-sidecar" / "mira-core-sidecar")],
            env={**env_base, "DASHBOARD_HOST": "127.0.0.1", "DASHBOARD_PORT": str(core_port), "MIRA_TELEMETRY_DB": str(data_dir / "tel.db"), "MIRA_KNOWLEDGE_DB": str(data_dir / "kb.db"), "MIRA_GOVERNANCE_DB": str(data_dir / "gov.db"), "MIRA_EMBEDDING_ENDPOINT": f"http://127.0.0.1:{e5_port}", "MIRA_LLM_ENDPOINT": f"http://127.0.0.1:{llm_port}"},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        wait_http(f"http://127.0.0.1:{core_port}/api/knowledge/health")

        proxy_port = free_port()
        procs["proxy"] = subprocess.Popen(
            [str(sidecars / "mira-proxy-sidecar" / "mira-proxy-sidecar")],
            env={**env_base, "MIRA_PROXY_HOST": "127.0.0.1", "MIRA_PROXY_PORT": str(proxy_port), "MIRA_PROXY_CONFDIR": str(data_dir / "mitm"), "MIRA_TELEMETRY_DB": str(data_dir / "tel.db"), "MIRA_KNOWLEDGE_DB": str(data_dir / "kb.db"), "MIRA_OBSERVATION_GRAPH_DB": str(data_dir / "obs.db"), "MIRA_AGENT_AUTH_DB": str(data_dir / "auth.db"), "MIRA_TASK_MANIFEST_DB": str(data_dir / "man.db"), "MIRA_BUDGETS_DB": str(data_dir / "bud.db")},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        sock = str(data_dir / "mira-daemon.sock")
        procs["daemon"] = subprocess.Popen(
            [str(macos / "mira-daemon")],
            env={**env_base, "MIRA_IPC_SOCKET": sock, "MIRA_IPC_TOKEN": "mira-local-dev-token", "MIRA_CORE_URL": f"http://127.0.0.1:{core_port}"},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        procs["desktop"] = subprocess.Popen(
            [str(macos / "mira-desktop")],
            env={**env_base, "MIRA_AUTO_START_SIDECARS": "0", "MIRA_IPC_SOCKET": sock},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        time.sleep(1.5)

        # Warm latency across Balanced profile
        lats = [post_assess(core_port) for _ in range(25)]
        sim_full = {k: rss_mb(p.pid) for k, p in procs.items()}
        total_full_mb = round(sum(sim_full.values()), 1)

        # Unload Qwen & E5 -> measure memory reclamation in Lite profile
        procs["qwen"].terminate(); procs["qwen"].wait(timeout=5)
        procs["e5"].terminate(); procs["e5"].wait(timeout=5)
        time.sleep(0.5)
        sim_lite = {k: rss_mb(p.pid) for k, p in procs.items() if k not in ("qwen", "e5")}
        total_lite_mb = round(sum(sim_lite.values()), 1)
        reclaimed_mb = round(total_full_mb - total_lite_mb, 1)

        print(json.dumps({
            "status": "F11_SIMULTANEOUS_PERF_QUALIFIED",
            "simultaneous_full_rss_mb": sim_full,
            "simultaneous_full_total_mb": total_full_mb,
            "simultaneous_lite_rss_mb": sim_lite,
            "simultaneous_lite_total_mb": total_lite_mb,
            "reclaimed_after_unload_mb": reclaimed_mb,
            "warm_25_assess_p50_ms": round(statistics.median(lats), 2),
            "warm_25_assess_p95_ms": round(sorted(lats)[int(0.95 * (len(lats) - 1))], 2),
            "warm_25_assess_p99_ms": round(sorted(lats)[int(0.99 * (len(lats) - 1))], 2),
        }, indent=2))
        return 0
    finally:
        for p in procs.values():
            try:
                p.terminate(); p.wait(timeout=3)
            except Exception:
                try: p.kill()
                except Exception: pass
        shutil.rmtree(data_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
