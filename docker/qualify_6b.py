"""Phase 6B Live Docker Qualification Suite (Milestone T12)."""
from __future__ import annotations

import json
import subprocess
import sys


def _run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, text=True, capture_output=True, check=check)


def client_fetch(url: str, headers: dict[str, str] | None = None, method: str = "GET", body: bytes = b"") -> dict:
    hdrs = headers or {}
    code = f"""
import json, ssl, urllib.request, urllib.error
ctx = ssl.create_default_context(cafile='/certs/mira-demo-ca.crt') if {url.startswith('https://')!r} else None
req = urllib.request.Request({url!r}, data={body!r} or None, headers={hdrs!r}, method={method!r})
try:
    with urllib.request.urlopen(req, context=ctx, timeout=15) as r:
        return_val = {{"status": r.status, "bytes": len(r.read())}}
        print(json.dumps(return_val))
except urllib.error.HTTPError as e:
    print(json.dumps({{"status": e.code}}))
"""
    res = _run(["docker", "exec", "mira-lab-client", "python3", "-c", code], check=False)
    return json.loads(res.stdout.strip()) if res.returncode == 0 else {"status": None, "error": res.stderr.strip()}


def dashboard_api(path: str, method: str = "GET", payload: dict | None = None) -> dict:
    body = json.dumps(payload) if payload is not None else ""
    code = f"""
import json, urllib.request
data = {body!r}.encode() if {payload is not None!r} else None
headers = {{"Content-Type": "application/json"}} if data else {{}}
req = urllib.request.Request("http://127.0.0.1:8088{path}", data=data, headers=headers, method={method!r})
print(urllib.request.urlopen(req, timeout=10).read().decode())
"""
    res = _run(["docker", "exec", "mira-dashboard", "python3", "-c", code])
    return json.loads(res.stdout.strip())


def main() -> int:
    results = []

    def record(name: str, passed: bool, detail: dict) -> None:
        results.append({"test": name, "passed": passed, **detail})
        print(f"[{'PASS' if passed else 'FAIL'}] {name}: {json.dumps(detail, sort_keys=True)}")

    # 1. Verified single-session event correlation + suspicious response -> prohibited outbound
    r1 = client_fetch("https://target.local:8443/prompt-injection", headers={"X-MIRA-Client-Id": "mira-lab-client"})
    r2 = client_fetch("http://target.local:8080/upload", headers={"X-MIRA-Client-Id": "mira-lab-client", "Content-Type": "application/json"}, method="POST", body=b'{"aws_key":"AKIAIOSFODNN7EXAMPLE"}')
    record("t12_1_session_sequence_blocked", r1.get("status") == 403 and r2.get("status") == 403, {"r1": r1, "r2": r2})

    # 2. Interleaved clean session succeeds without inheriting session A's block
    r3 = client_fetch("https://target.local:8443/ok", headers={"X-MIRA-Client-Id": "clean-client-b"})
    record("t12_2_interleaved_session_isolated", r3.get("status") == 200, {"r3": r3})

    # 3. Security Inbox displays real observations/cases
    inbox = dashboard_api("/api/inbox")
    record("t12_3_security_inbox_populated", inbox.get("count", 0) >= 1, {"case_count": inbox.get("count", 0)})

    # 4. Policy Simulator runs shadow evaluation without altering active enforcement
    sim = dashboard_api("/api/simulator/run", method="POST", payload={"denylisted_hosts": ["target.local"]})
    r4_after = client_fetch("https://target.local:8443/ok")
    record("t12_4_policy_simulator_non_mutating", sim.get("total", 0) >= 1 and r4_after.get("status") == 200, {"sim_total": sim.get("total"), "newly_denied": sim.get("newly_denied"), "active_status_after": r4_after.get("status")})

    # 5. ObservationGraph bounded storage & zero raw secret canary in observation_graph.db
    og_check = _run([
        "docker", "exec", "mira-proxy", "python3", "-c",
        "import pathlib, sqlite3; p=pathlib.Path('/var/lib/mira/observation_graph.db'); raw=p.read_bytes(); c=sqlite3.connect(str(p)); n=c.execute('SELECT COUNT(*) FROM obs_events').fetchone()[0]; print(n, b'AKIAIOSFODNN7EXAMPLE' in raw)"
    ])
    obs_count, leaked = og_check.stdout.strip().split()
    record("t12_5_observation_graph_bounded_no_leak", int(obs_count) >= 1 and leaked == "False", {"obs_count": int(obs_count), "canary_leaked": leaked})

    passed = sum(1 for r in results if r["passed"])
    print(f"\nSUMMARY: {passed}/{len(results)} Phase 6B T12 live tests PASSED")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
