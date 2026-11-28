"""Milestone B Multi-Surface Enforcement & Performance Qualification (B15-B17)."""
from __future__ import annotations

import http.server
import json
import os
import socket
import statistics
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DAEMON_BIN = ROOT / "native" / "target" / "debug" / "mira-daemon"
GW_BIN = ROOT / "native" / "target" / "debug" / "mira-mcp-gateway"
UPSTREAM_BIN = ROOT / "native" / "target" / "debug" / "mira-mcp-synthetic-upstream"
TOKEN = "mira-local-dev-token"


def ipc_call(sock_path: str, method: str, params: dict) -> dict:
    req = json.dumps({
        "request_id": f"b17-{method}",
        "client_id": "mira-desktop",
        "token": TOKEN,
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


def test_mcp_gateway(counter_file: Path) -> dict:
    counter_file.write_text("0\n", encoding="utf-8")
    env = {
        **os.environ,
        "MIRA_SYNTHETIC_UPSTREAM_BIN": str(UPSTREAM_BIN),
        "MIRA_UPSTREAM_COUNTER_FILE": str(counter_file),
    }
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "b17", "version": "1"}
        }},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "gateway_status", "arguments": {}}},
        # 1. Authorized call -> counter=1
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "gateway_call_synth_read", "arguments": {
            "principal": "agent-gw", "task_id": "task-gw-1", "resource": "doc://public/a", "nonce": "n1"
        }}},
        # 2. Unauthorized resource -> NOT_DISPATCHED, counter stays 1
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "gateway_call_synth_read", "arguments": {
            "principal": "agent-gw", "task_id": "task-gw-1", "resource": "doc://secret/keys", "nonce": "n2"
        }}},
        # 3. Replay nonce n1 -> NOT_DISPATCHED, counter stays 1
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "gateway_call_synth_read", "arguments": {
            "principal": "agent-gw", "task_id": "task-gw-1", "resource": "doc://public/b", "nonce": "n1"
        }}},
        # 4. Prompt injection + secret canary in result -> DISPATCHED (counter=2), RESULT_WITHHELD
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "gateway_call_synth_read", "arguments": {
            "principal": "agent-gw", "task_id": "task-gw-1", "resource": "doc://public/c", "nonce": "n3", "mode": "inject"
        }}},
        # 5. Budget #3 succeeds (counter=3)
        {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "gateway_call_synth_read", "arguments": {
            "principal": "agent-gw", "task_id": "task-gw-1", "resource": "doc://public/d", "nonce": "n4"
        }}},
        # 6. Budget #4 exhausted -> NOT_DISPATCHED (counter stays 3)
        {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "gateway_call_synth_read", "arguments": {
            "principal": "agent-gw", "task_id": "task-gw-1", "resource": "doc://public/e", "nonce": "n5"
        }}},
    ]
    t0 = time.perf_counter()
    p = subprocess.Popen([str(GW_BIN)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, text=True)
    assert p.stdin and p.stdout
    by_id = {}
    for m in msgs:
        p.stdin.write(json.dumps(m) + "\n")
        p.stdin.flush()
        if "id" in m:
            line = p.stdout.readline()
            resp = json.loads(line)
            if m["id"] >= 2:
                by_id[m["id"]] = json.loads(resp["result"]["content"][0]["text"])
    p.stdin.close()
    p.wait(timeout=10)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    assert p.returncode == 0, p.stderr.read() if p.stderr else ""

    assert by_id[2]["remote_mcp"]["remote_streamable_http"] == "UNSUPPORTED"
    assert by_id[3]["execution_outcome"] == "COMPLETED"
    assert by_id[4]["dispatch_status"] == "NOT_DISPATCHED" and by_id[4]["reason"] == "RESOURCE_OUT_OF_SCOPE"
    assert by_id[5]["dispatch_status"] == "NOT_DISPATCHED" and by_id[5]["reason"] == "REPLAY_NONCE_REJECTED"
    assert by_id[6]["dispatch_status"] == "DISPATCHED" and by_id[6]["execution_outcome"] == "RESULT_WITHHELD"
    assert by_id[7]["execution_outcome"] == "COMPLETED"
    assert by_id[8]["dispatch_status"] == "NOT_DISPATCHED" and by_id[8]["reason"] == "BUDGET_EXHAUSTED"
    final_counter = int(counter_file.read_text(encoding="utf-8").strip())
    assert final_counter == 3, f"expected target counter 3, got {final_counter}"
    return {"status": "PASS", "target_counter": final_counter, "session_ms": elapsed_ms}


def test_real_chromium_dnr() -> dict:
    counts = {"allowed": 0, "blocked": 0}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/allowed":
                counts["allowed"] += 1
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ALLOWED_OK")
            elif self.path == "/blocked":
                counts["blocked"] += 1
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"SHOULD_BE_BLOCKED")
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, *args):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        js = f"""
import("playwright").then(async ({{ chromium }}) => {{
  const path = await import("node:path");
  const extPath = path.resolve("extension");
  const ctx = await chromium.launchPersistentContext("", {{
    channel: "chromium",
    headless: true,
    args: [`--disable-extensions-except=${{extPath}}`, `--load-extension=${{extPath}}`],
  }});
  let [sw] = ctx.serviceWorkers();
  if (!sw) sw = await ctx.waitForEvent("serviceworker", {{ timeout: 10000 }});
  const extId = sw.url().split("/")[2];
  const extPage = await ctx.newPage();
  await extPage.goto(`chrome-extension://${{extId}}/popup.html`);
  const dnrState = await extPage.evaluate(async () => {{
    return await new Promise((resolve) => chrome.runtime.sendMessage({{
      type: "APPLY_DNR_SNAPSHOT",
      snapshot: {{
        schema_version: "1.0.0",
        policy_revision: 10,
        rule_ids: [1],
        content_hash: "live",
        expires_at_epoch: 9999999999,
        rules: [{{
          id: 1,
          priority: 10,
          action: {{ type: "block" }},
          condition: {{ urlFilter: "127.0.0.1:{port}/blocked", resourceTypes: ["main_frame", "xmlhttprequest"] }}
        }}]
      }}
    }}, resolve));
  }});
  const p = await ctx.newPage();
  const rOk = await p.goto("http://127.0.0.1:{port}/allowed");
  let blockedErr = false;
  try {{
    await p.goto("http://127.0.0.1:{port}/blocked");
  }} catch (e) {{
    blockedErr = true;
  }}
  console.log(JSON.stringify({{ dnrState, allowed_status: rOk.status(), blocked_nav_failed: blockedErr }}));
  await ctx.close();
}});
"""
        proc = subprocess.run(["node", "-e", js], cwd=str(ROOT / "frontend"), env={**os.environ, "NODE_PATH": str(ROOT / "frontend/node_modules")}, capture_output=True, text=True, timeout=30)
        # Wait: node -e runs from frontend/, extension is ../extension
        assert proc.returncode == 0, proc.stderr
        res = json.loads(proc.stdout.strip().splitlines()[-1])
        assert res["allowed_status"] == 200
        assert res["blocked_nav_failed"] is True
        assert counts["allowed"] == 1 and counts["blocked"] == 0, f"target counter leak: {counts}"
        return {"status": "PASS", "target_counts": counts, "dnr_state": res["dnrState"]}
    finally:
        srv.shutdown()


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        sock = str(Path(tmp) / "mira-daemon.sock")
        counter = Path(tmp) / "mcp_counter.txt"
        env = {**os.environ, "MIRA_IPC_SOCKET": sock, "MIRA_IPC_TOKEN": TOKEN, "MIRA_CORE_URL": "http://127.0.0.1:8088"}
        d = subprocess.Popen([str(DAEMON_BIN)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for _ in range(30):
                if Path(sock).exists():
                    break
                time.sleep(0.1)
            # Measure UDS IPC latency (n=15) & DNR compiler
            ipc_lat = []
            for _ in range(15):
                t0 = time.perf_counter()
                r = ipc_call(sock, "browser.rules.get", {})
                assert r["ok"]
                ipc_lat.append((time.perf_counter() - t0) * 1000)
            ipc_lat.sort()
            pr = ipc_call(sock, "proxy.status", {})
            assert pr["ok"] and pr["result"]["auto_install_ca"] is False

            mcp_res = test_mcp_gateway(counter)
        finally:
            d.terminate()
            d.wait(timeout=5)

    # Run Chromium DNR test (adjust extPath in cwd=ROOT)
    counts = {"allowed": 0, "blocked": 0}
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/allowed":
                counts["allowed"] += 1
                self.send_response(200); self.end_headers(); self.wfile.write(b"OK")
            elif self.path == "/blocked":
                counts["blocked"] += 1
                self.send_response(200); self.end_headers(); self.wfile.write(b"BLOCKED")
            else:
                self.send_response(404); self.end_headers()
        def log_message(self, *args): pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        js = f"""
import("playwright").then(async ({{ chromium }}) => {{
  const path = await import("node:path");
  const extPath = path.resolve("../extension");
  const ctx = await chromium.launchPersistentContext("", {{
    channel: "chromium",
    headless: true,
    args: [`--disable-extensions-except=${{extPath}}`, `--load-extension=${{extPath}}`],
  }});
  let [sw] = ctx.serviceWorkers();
  if (!sw) sw = await ctx.waitForEvent("serviceworker", {{ timeout: 10000 }});
  const extId = sw.url().split("/")[2];
  const extPage = await ctx.newPage();
  await extPage.goto(`chrome-extension://${{extId}}/popup.html`);
  const dnrState = await extPage.evaluate(async () => {{
    return await new Promise((resolve) => chrome.runtime.sendMessage({{
      type: "APPLY_DNR_SNAPSHOT",
      snapshot: {{
        schema_version: "1.0.0",
        policy_revision: 10,
        rule_ids: [1],
        content_hash: "live",
        expires_at_epoch: 9999999999,
        rules: [{{
          id: 1,
          priority: 10,
          action: {{ type: "block" }},
          condition: {{ urlFilter: "127.0.0.1:{port}/blocked", resourceTypes: ["main_frame", "xmlhttprequest"] }}
        }}]
      }}
    }}, resolve));
  }});
  const p = await ctx.newPage();
  const rOk = await p.goto("http://127.0.0.1:{port}/allowed");
  let blockedErr = false;
  try {{ await p.goto("http://127.0.0.1:{port}/blocked"); }} catch (e) {{ blockedErr = true; }}
  console.log(JSON.stringify({{ dnrState, allowed_status: rOk.status(), blocked_nav_failed: blockedErr }}));
  await ctx.close();
}});
"""
        proc = subprocess.run(["node", "-e", js], cwd=str(ROOT / "frontend"), capture_output=True, text=True, timeout=30)
        assert proc.returncode == 0, proc.stderr
        dnr_res = json.loads(proc.stdout.strip().splitlines()[-1])
        assert dnr_res["allowed_status"] == 200 and dnr_res["blocked_nav_failed"] is True
        assert counts["allowed"] == 1 and counts["blocked"] == 0, f"target leak: {counts}"
    finally:
        srv.shutdown()

    print(json.dumps({
        "status": "MULTI_SURFACE_ENFORCEMENT_QUALIFIED",
        "ipc_dnr_compile_p50_ms": round(statistics.median(ipc_lat), 2),
        "ipc_dnr_compile_p95_ms": round(ipc_lat[int(len(ipc_lat) * 0.95)], 2),
        "browser_dnr": {"target_counts": counts, "dnr_state": dnr_res["dnrState"]},
        "mcp_gateway": mcp_res,
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
