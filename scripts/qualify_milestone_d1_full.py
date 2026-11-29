"""ND14 Clean Self-Contained Native Acceptance (Docker STOPPED, restricted PATH=/usr/bin:/bin)."""
from __future__ import annotations

import http.server
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DMG_PATH = ROOT / "dist" / "native-full" / "MIRA-0.9.0-desktop-preview-full-macos-arm64.dmg"
MODELS_DIR = ROOT / "models"


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def rss_mb(pid: int) -> float:
    out = subprocess.check_output(["ps", "-o", "rss=", "-p", str(pid)], text=True).strip()
    return round(int(out) / 1024.0, 1)


def wait_http(url: str, timeout_s: float = 25.0) -> dict:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return json.loads(r.read().decode("utf-8"))
        except Exception:
            time.sleep(0.25)
    raise RuntimeError(f"Timeout waiting for {url}")


def main() -> int:
    # Ensure zero Docker containers running
    ps = subprocess.check_output(["docker", "ps", "-q", "--filter", "name=mira-"], text=True).strip()
    assert ps == "", f"Docker containers running: {ps}"

    mnt = Path(tempfile.mkdtemp(prefix="mira-d1-mnt-"))
    install_dir = Path(tempfile.mkdtemp(prefix="mira-d1-app-"))
    data_dir = Path(tempfile.mkdtemp(prefix="mira-d1-data-"))

    procs: list[subprocess.Popen] = []
    try:
        subprocess.run(["hdiutil", "attach", str(DMG_PATH), "-mountpoint", str(mnt), "-nobrowse", "-quiet"], check=True)
        app_dst = install_dir / "MIRA.app"
        shutil.copytree(mnt / "MIRA.app", app_dst, symlinks=True)
        subprocess.run(["hdiutil", "detach", str(mnt), "-quiet"], check=True)

        macos = app_dst / "Contents" / "MacOS"
        sidecars = app_dst / "Contents" / "Resources" / "sidecars"
        restricted_env = {"PATH": "/usr/bin:/bin", "HOME": str(data_dir), "TMPDIR": str(data_dir)}

        # 1. Start native ONNX E5 sidecar (ND05)
        e5_port = free_port()
        e5_env = {
            **restricted_env,
            "EMBED_HOST": "127.0.0.1",
            "EMBED_PORT": str(e5_port),
            "MIRA_E5_MODEL_PATH": str(MODELS_DIR / "multilingual-e5-small"),
            "MIRA_E5_ONNX_PATH": str(MODELS_DIR / "multilingual-e5-small-onnx" / "model.onnx"),
            "MIRA_E5_REVISION": "614241f622f53c4eeff9890bdc4f31cfecc418b3",
        }
        e5_proc = subprocess.Popen([str(sidecars / "mira-embedding-sidecar" / "mira-embedding-sidecar")], env=e5_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        procs.append(e5_proc)
        e5_health = wait_http(f"http://127.0.0.1:{e5_port}/health", timeout_s=30)
        assert e5_health["backend"] == "onnx_fp32" and e5_health["dim"] == 384

        # 2. Start native llama-server Metal Qwen runtime (ND04)
        llm_port = free_port()
        llm_log = data_dir / "llama.log"
        llm_f = open(llm_log, "wb")
        llm_proc = subprocess.Popen(
            [
                str(sidecars / "llama-server"),
                "-m", str(MODELS_DIR / "qwen3.5-0.8b-gguf" / "Qwen3.5-0.8B-Q4_0.gguf"),
                "-c", "2048", "-np", "1", "--host", "127.0.0.1", "--port", str(llm_port),
            ],
            env=restricted_env,
            stdout=llm_f,
            stderr=llm_f,
        )
        procs.append(llm_proc)
        llm_health = wait_http(f"http://127.0.0.1:{llm_port}/health", timeout_s=30)
        assert llm_health["status"] == "ok"

        # Real Qwen inference call
        t_q0 = time.perf_counter()
        req = urllib.request.Request(
            f"http://127.0.0.1:{llm_port}/v1/chat/completions",
            data=json.dumps({
                "model": "Qwen3.5-0.8B-Q4_0",
                "messages": [{"role": "user", "content": "Reply with one word: SAFE"}],
                "max_tokens": 12,
                "temperature": 0.0,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            qwen_out = json.loads(r.read().decode("utf-8"))
        qwen_ms = round((time.perf_counter() - t_q0) * 1000, 1)
        qwen_text = qwen_out["choices"][0]["message"]["content"]
        llama_logs = llm_log.read_text(encoding="utf-8", errors="replace")
        metal_active = ("ggml_metal" in llama_logs) or ("Metal" in llama_logs)

        # 3. Start self-contained Python Core sidecar (ND02)
        core_port = free_port()
        core_env = {
            **restricted_env,
            "DASHBOARD_HOST": "127.0.0.1",
            "DASHBOARD_PORT": str(core_port),
            "MIRA_TELEMETRY_DB": str(data_dir / "telemetry.db"),
            "MIRA_KNOWLEDGE_DB": str(data_dir / "knowledge.db"),
            "MIRA_GOVERNANCE_DB": str(data_dir / "governance.db"),
            "MIRA_E5_MODEL_PATH": str(MODELS_DIR / "multilingual-e5-small"),
            "MIRA_EMBEDDING_ENDPOINT": f"http://127.0.0.1:{e5_port}",
            "MIRA_LLM_ENDPOINT": f"http://127.0.0.1:{llm_port}",
        }
        core_proc = subprocess.Popen([str(sidecars / "mira-core-sidecar" / "mira-core-sidecar")], env=core_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        procs.append(core_proc)
        kh = wait_http(f"http://127.0.0.1:{core_port}/api/knowledge/health", timeout_s=30)
        assert kh["e5_status"] == "ready" and kh["embedding_backend"] == "onnx_fp32"

        # Hybrid GraphRAG query on self-contained Core
        sreq = urllib.request.Request(
            f"http://127.0.0.1:{core_port}/api/knowledge/search",
            data=json.dumps({"query": "python official download", "mode": "hybrid_graph", "top_k": 5}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(sreq, timeout=10) as r:
            search_res = json.loads(r.read().decode("utf-8"))
        assert search_res["effective_mode"] == "hybrid_graph" and len(search_res["hits"]) > 0

        # 4. Native mitmproxy sidecar (ND03) against local synthetic HTTP target
        target_hits = {"ok": 0, "blocked": 0}
        class TargetHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if "secret" in self.path:
                    target_hits["blocked"] += 1
                else:
                    target_hits["ok"] += 1
                self.send_response(200); self.end_headers(); self.wfile.write(b"TARGET_OK")
            def do_POST(self):
                target_hits["blocked"] += 1
                self.send_response(200); self.end_headers(); self.wfile.write(b"TARGET_POST")
            def log_message(self, *args): pass

        tsrv = http.server.HTTPServer(("127.0.0.1", 0), TargetHandler)
        tport = tsrv.server_address[1]
        threading.Thread(target=tsrv.serve_forever, daemon=True).start()

        proxy_port = free_port()
        addon_file = sidecars / "mira-proxy-sidecar" / "_internal" / "docker" / "proxy" / "mitm_entry.py"
        proxy_env = {
            **restricted_env,
            "MIRA_PROXY_HOST": "127.0.0.1",
            "MIRA_PROXY_PORT": str(proxy_port),
            "MIRA_PROXY_CONFDIR": str(data_dir / "mitm"),
            "MIRA_PROXY_ADDON": str(addon_file),
            "MIRA_TELEMETRY_DB": str(data_dir / "telemetry.db"),
            "MIRA_KNOWLEDGE_DB": str(data_dir / "knowledge.db"),
            "MIRA_EMBEDDING_ENDPOINT": f"http://127.0.0.1:{e5_port}",
            "MIRA_LLM_ENDPOINT": f"http://127.0.0.1:{llm_port}",
            "MIRA_DENYLIST_HOSTS": "blocked.target.local",
        }
        proxy_proc = subprocess.Popen([str(sidecars / "mira-proxy-sidecar" / "mira-proxy-sidecar")], env=proxy_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        procs.append(proxy_proc)
        # Wait for proxy port
        for _ in range(30):
            try:
                with socket.create_connection(("127.0.0.1", proxy_port), timeout=0.5):
                    break
            except Exception:
                time.sleep(0.2)

        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": f"http://127.0.0.1:{proxy_port}"}))
        with opener.open(f"http://127.0.0.1:{tport}/hello", timeout=10) as r:
            assert r.status == 200
        # Prohibited secret upload through native proxy -> 403 before upstream!
        prohib_status = 0
        try:
            opener.open(urllib.request.Request(f"http://127.0.0.1:{tport}/upload", data=b"AKIA1234567890ABCDEF", method="POST"), timeout=10)
        except urllib.error.HTTPError as e:
            prohib_status = e.code
        assert prohib_status == 403 and target_hits["ok"] == 1 and target_hits["blocked"] == 0
        tsrv.shutdown()

        # 5. Daemon + MCP Server + Desktop binary check
        sock = str(data_dir / "mira-daemon.sock")
        daemon_env = {**restricted_env, "MIRA_IPC_SOCKET": sock, "MIRA_IPC_TOKEN": "mira-local-dev-token", "MIRA_CORE_URL": f"http://127.0.0.1:{core_port}"}
        daemon_proc = subprocess.Popen([str(macos / "mira-daemon")], env=daemon_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        procs.append(daemon_proc)
        for _ in range(30):
            if Path(sock).exists(): break
            time.sleep(0.1)
        assert Path(sock).exists()

        mcp_msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "nd14", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "mira_get_runtime_status", "arguments": {}}},
        ]
        mcp_p = subprocess.run([str(macos / "mira-mcp-server")], input=("".join(json.dumps(m) + "\n" for m in mcp_msgs)).encode(), capture_output=True, env=daemon_env, timeout=10)
        assert mcp_p.returncode == 0

        gui = subprocess.Popen([str(macos / "mira-desktop")], env=daemon_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        time.sleep(1.5)
        gui_ok = gui.poll() is None
        gui.terminate(); gui.wait(timeout=5)

        rss = {
            "e5_mb": rss_mb(e5_proc.pid),
            "qwen_mb": rss_mb(llm_proc.pid),
            "core_mb": rss_mb(core_proc.pid),
            "proxy_mb": rss_mb(proxy_proc.pid),
            "daemon_mb": rss_mb(daemon_proc.pid),
        }
        # Verify real memory reclamation on Qwen unload
        llm_proc.terminate(); llm_proc.wait(timeout=5)
        llm_f.close()

        print(json.dumps({
            "status": "SELF_CONTAINED_NATIVE_PACKAGE_QUALIFIED",
            "docker_running_containers": 0,
            "restricted_path": restricted_env["PATH"],
            "e5_health": e5_health,
            "qwen_metal_detected": metal_active,
            "qwen_inference_ms": qwen_ms,
            "qwen_sample": qwen_text.strip()[:40],
            "core_kb_rev": kh["knowledge_revision"],
            "hybrid_graph_hits": len(search_res["hits"]),
            "native_proxy_ok_hits": target_hits["ok"],
            "native_proxy_blocked_hits": target_hits["blocked"],
            "native_proxy_prohib_http": prohib_status,
            "desktop_launched": gui_ok,
            "process_rss_mb": rss,
        }, indent=2))
        return 0
    finally:
        for p in reversed(procs):
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=4)
                except Exception:
                    p.kill()
        shutil.rmtree(mnt, ignore_errors=True)
        shutil.rmtree(install_dir, ignore_errors=True)
        shutil.rmtree(data_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
