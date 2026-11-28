"""Milestone D Clean Docker-Free Native Qualification (D16-D22)."""
from __future__ import annotations

import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DMG_PATH = ROOT / "dist" / "native" / "MIRA-0.9.0-desktop-preview-macos-arm64.dmg"


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def ipc_call(sock_path: str, method: str, params: dict) -> dict:
    req = json.dumps({
        "request_id": f"d22-{method}",
        "client_id": "mira-desktop",
        "token": "mira-local-dev-token",
        "method": method,
        "params": params,
    }).encode("utf-8")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(5.0)
        s.connect(sock_path)
        s.sendall(struct.pack(">I", len(req)) + req)
        (length,) = struct.unpack(">I", s.recv(4))
        buf = b""
        while len(buf) < length:
            buf += s.recv(length - len(buf))
        return json.loads(buf.decode("utf-8"))


def main() -> int:
    # 1. Ensure Docker stack is completely stopped (zero containers running)
    subprocess.run(["docker", "compose", "down"], cwd=str(ROOT / "docker"), capture_output=True)
    ps = subprocess.check_output(["docker", "ps", "-q", "--filter", "name=mira-"], text=True).strip()
    assert ps == "", f"Docker containers still running: {ps}"

    # 2. Mount DMG, install MIRA.app to clean temp dir, and unmount DMG
    mnt = Path(tempfile.mkdtemp(prefix="mira-dmg-mnt-"))
    install_dir = Path(tempfile.mkdtemp(prefix="mira-native-app-"))
    data_dir = Path(tempfile.mkdtemp(prefix="mira-native-data-"))
    try:
        subprocess.run(["hdiutil", "attach", str(DMG_PATH), "-mountpoint", str(mnt), "-nobrowse", "-quiet"], check=True)
        app_dst = install_dir / "MIRA.app"
        shutil.copytree(mnt / "MIRA.app", app_dst, symlinks=True)
        subprocess.run(["hdiutil", "detach", str(mnt), "-quiet"], check=True)

        # 3. Audit app bundle cleanliness & ARM64 binary architecture
        macos_dir = app_dst / "Contents" / "MacOS"
        res_dir = app_dst / "Contents" / "Resources"
        for b in ["mira-desktop", "mira-daemon", "mira-native-host", "mira-mcp-server", "mira-mcp-gateway", "mira-mcp-synthetic-upstream"]:
            f_out = subprocess.check_output(["file", str(macos_dir / b)], text=True)
            assert "arm64" in f_out, f"{b} not arm64: {f_out}"
        assert not (res_dir / "dist" / "node_modules").exists()
        assert not (res_dir / ".git").exists()

        # 4. Launch installed MIRA.app GUI briefly
        gui = subprocess.Popen([str(macos_dir / "mira-desktop")], cwd=str(install_dir), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        time.sleep(2.0)
        gui_ok = gui.poll() is None
        gui.terminate()
        gui.wait(timeout=5)
        assert gui_ok, "installed MIRA.app exited prematurely"

        # 5. Start packaged Python Core (Lite mode, Docker-free) + installed mira-daemon
        port = free_port()
        core_env = {
            **os.environ,
            "PYTHONPATH": str(res_dir / "core"),
            "MIRA_TELEMETRY_DB": str(data_dir / "telemetry.db"),
            "MIRA_KNOWLEDGE_DB": str(data_dir / "knowledge.db"),
            "MIRA_GOVERNANCE_DB": str(data_dir / "governance.db"),
        }
        core_proc = subprocess.Popen(
            [sys.executable, "-c", f"import uvicorn; from mira.runtime import create_live_dashboard_app; app = create_live_dashboard_app(telemetry_db_path={str(data_dir/'telemetry.db')!r}, knowledge_db_path={str(data_dir/'knowledge.db')!r}); uvicorn.run(app, host='127.0.0.1', port={port}, log_level='warning')"],
            cwd=str(data_dir),
            env=core_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        sock = str(data_dir / "mira-daemon.sock")
        daemon_env = {**os.environ, "MIRA_IPC_SOCKET": sock, "MIRA_IPC_TOKEN": "mira-local-dev-token", "MIRA_CORE_URL": f"http://127.0.0.1:{port}"}
        daemon = None
        try:
            # Wait for packaged Core HTTP
            import urllib.request
            for _ in range(40):
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/knowledge/health", timeout=1) as r:
                        if r.status == 200:
                            break
                except Exception:
                    time.sleep(0.25)

            daemon = subprocess.Popen([str(macos_dir / "mira-daemon")], cwd=str(data_dir), env=daemon_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            for _ in range(30):
                if Path(sock).exists():
                    break
                time.sleep(0.1)
            assert Path(sock).exists(), "installed mira-daemon socket missing"

            st = ipc_call(sock, "daemon.status", {})
            assert st["ok"] and st["result"]["core_reachable"] is True
            dnr = ipc_call(sock, "browser.rules.get", {})
            assert dnr["ok"] and len(dnr["result"]["rules"]) == 1

            # Verify installed mira-mcp-server & mira-mcp-gateway work Docker-free
            mcp_msgs = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "d22", "version": "1"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "mira_get_runtime_status", "arguments": {}}},
            ]
            mcp_p = subprocess.run([str(macos_dir / "mira-mcp-server")], input=("".join(json.dumps(m) + "\n" for m in mcp_msgs)).encode(), capture_output=True, env=daemon_env, timeout=10)
            assert mcp_p.returncode == 0
            mcp_out = [json.loads(l) for l in mcp_p.stdout.decode().splitlines() if l.strip()]
            rt_status = json.loads(mcp_out[-1]["result"]["content"][0]["text"])
            assert rt_status["core_reachable"] is True

            print(json.dumps({
                "status": "LOCAL_DEVELOPMENT_PACKAGE_ONLY",
                "docker_running_containers": 0,
                "dmg_verified": True,
                "installed_app_launched": gui_ok,
                "packaged_core_kb_rev": rt_status["knowledge_health"]["knowledge_revision"],
                "dnr_rules_compiled": len(dnr["result"]["rules"]),
            }, indent=2))
            return 0
        finally:
            if daemon:
                daemon.terminate()
                daemon.wait(timeout=5)
            core_proc.terminate()
            core_proc.wait(timeout=5)
    finally:
        shutil.rmtree(mnt, ignore_errors=True)
        shutil.rmtree(install_dir, ignore_errors=True)
        shutil.rmtree(data_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
