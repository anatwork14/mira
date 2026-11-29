"""Milestone A Vertical Slice End-to-End Qualification (D00-D22)."""
from __future__ import annotations

import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DAEMON_BIN = ROOT / "native" / "target" / "debug" / "mira-daemon"
NATIVE_HOST_BIN = ROOT / "native" / "target" / "debug" / "mira-native-host"
MCP_BIN = ROOT / "native" / "target" / "debug" / "mira-mcp-server"
TOKEN = "mira-local-dev-token"


def ipc_call(sock_path: str, client_id: str, token: str, method: str, params: dict) -> dict:
    req = json.dumps({
        "request_id": f"qa-{method}",
        "client_id": client_id,
        "token": token,
        "method": method,
        "params": params,
    }).encode("utf-8")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(5.0)
        s.connect(sock_path)
        s.sendall(struct.pack(">I", len(req)) + req)
        raw_len = s.recv(4)
        assert len(raw_len) == 4, "short IPC header"
        (length,) = struct.unpack(">I", raw_len)
        buf = b""
        while len(buf) < length:
            chunk = s.recv(length - len(buf))
            if not chunk:
                break
            buf += chunk
        return json.loads(buf.decode("utf-8"))


def native_host_call(sock_path: str, method: str, params: dict) -> dict:
    env = {**os.environ, "MIRA_IPC_SOCKET": sock_path, "MIRA_IPC_TOKEN": TOKEN}
    payload = json.dumps({"request_id": "nm-qa", "method": method, "params": params}).encode("utf-8")
    framed = struct.pack("=I", len(payload)) + payload
    proc = subprocess.run([str(NATIVE_HOST_BIN)], input=framed, capture_output=True, env=env, timeout=10)
    assert proc.returncode == 0, f"native host failed: {proc.stderr.decode()}"
    (out_len,) = struct.unpack("=I", proc.stdout[:4])
    return json.loads(proc.stdout[4 : 4 + out_len].decode("utf-8"))


def mcp_session_call(sock_path: str) -> dict:
    env = {**os.environ, "MIRA_IPC_SOCKET": sock_path, "MIRA_IPC_TOKEN": TOKEN}
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "mira-qa", "version": "1.0"},
        }},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
            "name": "mira_check_domain", "arguments": {"target": "target.local"},
        }},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {
            "name": "mira_get_runtime_status", "arguments": {},
        }},
    ]
    stdin_data = "".join(json.dumps(m) + "\n" for m in msgs).encode("utf-8")
    proc = subprocess.run([str(MCP_BIN)], input=stdin_data, capture_output=True, env=env, timeout=10)
    assert proc.returncode == 0, f"mcp server failed: {proc.stderr.decode()}"
    lines = [json.loads(line) for line in proc.stdout.decode("utf-8").splitlines() if line.strip()]
    by_id = {m.get("id"): m for m in lines if "id" in m}
    return by_id


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        sock_path = str(Path(tmp) / "mira-daemon.sock")
        env = {**os.environ, "MIRA_IPC_SOCKET": sock_path, "MIRA_IPC_TOKEN": TOKEN, "MIRA_CORE_URL": "http://127.0.0.1:8088"}
        daemon = subprocess.Popen([str(DAEMON_BIN)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for _ in range(30):
                if Path(sock_path).exists():
                    break
                time.sleep(0.1)
            assert Path(sock_path).exists(), "mira-daemon socket did not appear"

            # 1. Desktop IPC assessment
            d_stat = ipc_call(sock_path, "mira-desktop", TOKEN, "daemon.status", {})
            assert d_stat["ok"] and d_stat["result"]["core_reachable"] is True
            d_trust = ipc_call(sock_path, "mira-desktop", TOKEN, "trust.assess", {"scope": "https://target.local"})
            assert d_trust["ok"]

            # 2. Browser Native Messaging assessment
            b_trust = native_host_call(sock_path, "trust.assess", {"scope": "https://target.local"})
            assert b_trust["ok"]

            # 3. MCP Server stdio session (initialize, tools/list, tools/call)
            mcp = mcp_session_call(sock_path)
            tools = mcp[2]["result"]["tools"]
            assert len(tools) == 13, f"expected 13 MCP tools, got {len(tools)}"
            m_trust = json.loads(mcp[3]["result"]["content"][0]["text"])
            m_status = json.loads(mcp[4]["result"]["content"][0]["text"])
            assert m_status["core_reachable"] is True

            # 4. Parity check across Desktop, Browser, MCP
            d_prof = d_trust["result"]["profile"]
            b_prof = b_trust["result"]["profile"]
            m_prof = m_trust["profile"]
            assert d_prof["status"] == b_prof["status"] == m_prof["status"]
            d_score = d_prof.get("trust_score", d_prof.get("score"))
            b_score = b_prof.get("trust_score", b_prof.get("score"))
            m_score = m_prof.get("trust_score", m_prof.get("score"))
            assert d_score == b_score == m_score

            # 5. Unauthorized IPC & scope escalation rejected
            unauth = ipc_call(sock_path, "mira-desktop", "bad-token", "daemon.status", {})
            assert not unauth["ok"] and "UNAUTHORIZED" in unauth["error"]
            esc = ipc_call(sock_path, "mira-mcp-server", TOKEN, "protection.pause", {})
            assert not esc["ok"] and "missing capability scope" in esc["error"]

            # 6. Protection pause/resume without killing daemon/MCP
            p_res = ipc_call(sock_path, "mira-desktop", TOKEN, "protection.pause", {})
            assert p_res["ok"] and p_res["result"]["protection_active"] is False
            r_res = ipc_call(sock_path, "mira-desktop", TOKEN, "protection.resume", {})
            assert r_res["ok"] and r_res["result"]["protection_active"] is True

            print(json.dumps({
                "status": "VERTICAL_SLICE_PASS",
                "mcp_tools_count": len(tools),
                "core_kb_revision": m_status["knowledge_health"]["knowledge_revision"],
                "e5_status": m_status["knowledge_health"]["e5_status"],
                "parity_target_local": {
                    "desktop": d_prof["status"],
                    "browser": b_prof["status"],
                    "mcp": m_prof["status"],
                    "trust_score": d_score,
                },
            }, indent=2))
            return 0
        finally:
            daemon.terminate()
            daemon.wait(timeout=5)


if __name__ == "__main__":
    sys.exit(main())
