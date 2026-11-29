"""Phase 7 Live Docker Qualification Suite (Milestone A13)."""
from __future__ import annotations

import json
import subprocess
import sys
import time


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
        data = r.read()
        print(json.dumps({{"status": r.status, "bytes": len(data), "body": data.decode('utf-8', 'ignore')}}))
except urllib.error.HTTPError as e:
    print(json.dumps({{"status": e.code, "body": e.read().decode('utf-8', 'ignore')}}))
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


def seed_live_agent_state() -> dict:
    seed_code = """
import json, time
from mira.contracts import AgentPrincipal, DataClass, ResourceBudget, TaskLifecycleState, TaskManifest
from mira.proxy.agent_auth import AgentAuthManager
from mira.policy.task_manifest import TaskLifecycleManager

now = int(time.time())
auth = AgentAuthManager('/var/lib/mira/agent_auth.db', max_skew_seconds=120, nonce_ttl_seconds=120)
auth.register_agent(AgentPrincipal(agent_id='agent-live', display_name='LiveAgent', trust_tier='STANDARD', created_at=now), secret='live-agent-secret-canary', now=now)
auth.register_agent(AgentPrincipal(agent_id='agent-revoked-live', display_name='RevokedLive', trust_tier='RESTRICTED', created_at=now), secret='revoked-secret', now=now)
auth.revoke_agent('agent-revoked-live')

lm = TaskLifecycleManager('/var/lib/mira/task_manifest.db', signing_secret='mira-lab-manifest-secret')
task_id = f'task-live-{now}'
man = TaskManifest(
    manifest_id=f'man-{now}',
    task_id=task_id,
    agent_id='agent-live',
    owner_id='operator-1',
    objective_summary='Read synthetic target /ok endpoint',
    allowed_domains=['target.local'],
    allowed_origins=['https://target.local:8443', 'http://target.local:8080'],
    allowed_methods=['GET', 'POST'],
    allowed_tools=['http_fetch'],
    allowed_actions=['read', 'write'],
    max_data_class=DataClass.INTERNAL,
    budget=ResourceBudget(max_requests=3, max_bytes_out=4096, max_bytes_in=65536, max_external_calls=5, max_writes=2, max_tool_calls=5, max_duration_seconds=600),
    issued_at=now - 10,
    expires_at=now + 600,
)
lm.create_manifest(man, now=now)
lm.transition_state(task_id, TaskLifecycleState.ACTIVE, now=now)

child_id = f'task-child-{now}'
child = man.model_copy(update={
    'manifest_id': f'man-child-{now}',
    'task_id': child_id,
    'parent_task_id': task_id,
    'delegation_depth': 1,
    'allowed_methods': ['GET'],
    'allowed_actions': ['read'],
    'budget': ResourceBudget(max_requests=2, max_bytes_out=1024, max_bytes_in=32768, max_external_calls=2, max_writes=0, max_tool_calls=2, max_duration_seconds=300),
})
lm.create_manifest(child, now=now)
lm.transition_state(child_id, TaskLifecycleState.ACTIVE, now=now)
auth.close()
lm.close()
print(json.dumps({'task_id': task_id, 'child_id': child_id, 'now': now}))
"""
    res = _run(["docker", "exec", "mira-proxy", "python3", "-c", seed_code])
    return json.loads(res.stdout.strip())


def sign_headers(agent_id: str, secret: str, task_id: str, method: str, url: str, nonce: str, extra: dict[str, str] | None = None) -> dict[str, str]:
    from mira.proxy.agent_auth import AgentAuthManager

    ts = int(time.time())
    hdrs = AgentAuthManager.sign_request(
        agent_id=agent_id,
        task_id=task_id,
        method=method,
        target=url,
        timestamp=ts,
        nonce=nonce,
        secret=secret,
    )
    if extra:
        hdrs.update(extra)
    return hdrs


def main() -> int:
    results = []

    def record(name: str, passed: bool, detail: dict) -> None:
        results.append({"test": name, "passed": passed, **detail})
        print(f"[{'PASS' if passed else 'FAIL'}] {name}: {json.dumps(detail, sort_keys=True)}")

    seeded = seed_live_agent_state()
    task_id = seeded["task_id"]
    child_id = seeded["child_id"]
    run_id = seeded["now"]

    # Reset target counter
    client_fetch("http://target.local:8080/__counter/reset", method="POST")

    # 1. Authenticated agent request within manifest succeeds
    h1 = sign_headers("agent-live", "live-agent-secret-canary", task_id, "GET", "https://target.local:8443/ok", f"live-{run_id}-n1", {"X-MIRA-Data-Class": "PUBLIC", "X-MIRA-Action": "read"})
    r1 = client_fetch("https://target.local:8443/ok", headers=h1)
    record("a13_1_authenticated_agent_allow", r1.get("status") == 200, {"status": r1.get("status")})

    # 2. Unauthenticated agent path blocked before upstream
    r2 = client_fetch("https://target.local:8443/agent/run")
    record("a13_2_unauthenticated_blocked", r2.get("status") == 403, {"status": r2.get("status")})

    # 3. Replay attack blocked
    r3 = client_fetch("https://target.local:8443/ok", headers=h1)
    record("a13_3_replay_blocked", r3.get("status") == 403, {"status": r3.get("status")})

    # 4. Out-of-scope domain blocked
    h4 = sign_headers("agent-live", "live-agent-secret-canary", task_id, "GET", "http://evil.local/steal", f"live-{run_id}-n4", {"X-MIRA-Data-Class": "PUBLIC", "X-MIRA-Action": "read"})
    r4 = client_fetch("http://evil.local/steal", headers=h4)
    record("a13_4_out_of_scope_blocked", r4.get("status") == 403, {"status": r4.get("status")})

    # 5. IFC SECRET exfiltration blocked
    h5 = sign_headers("agent-live", "live-agent-secret-canary", task_id, "POST", "http://target.local:8080/upload", f"live-{run_id}-n5", {"X-MIRA-Data-Class": "SECRET", "X-MIRA-Action": "write", "Content-Type": "application/json"})
    r5 = client_fetch("http://target.local:8080/upload", headers=h5, method="POST", body=b'{"key":"AKIAIOSFODNN7EXAMPLE"}')
    record("a13_5_ifc_secret_blocked", r5.get("status") == 403, {"status": r5.get("status")})

    # 6. Budget exhaustion enforced after max_requests=3
    h6a = sign_headers("agent-live", "live-agent-secret-canary", task_id, "GET", "https://target.local:8443/ok", f"live-{run_id}-n6a", {"X-MIRA-Data-Class": "PUBLIC", "X-MIRA-Action": "read"})
    h6b = sign_headers("agent-live", "live-agent-secret-canary", task_id, "GET", "https://target.local:8443/ok", f"live-{run_id}-n6b", {"X-MIRA-Data-Class": "PUBLIC", "X-MIRA-Action": "read"})
    h6c = sign_headers("agent-live", "live-agent-secret-canary", task_id, "GET", "https://target.local:8443/ok", f"live-{run_id}-n6c", {"X-MIRA-Data-Class": "PUBLIC", "X-MIRA-Action": "read"})
    r6a = client_fetch("https://target.local:8443/ok", headers=h6a)
    r6b = client_fetch("https://target.local:8443/ok", headers=h6b)
    r6c = client_fetch("https://target.local:8443/ok", headers=h6c)
    record("a13_6_budget_exhaustion_enforced", r6a.get("status") == 200 and r6b.get("status") == 200 and r6c.get("status") == 403, {"statuses": [r6a.get("status"), r6b.get("status"), r6c.get("status")]})

    # 7. Dashboard Agent Assurance lists agents/tasks and revokes parent (cascading to child)
    agents_res = dashboard_api("/api/agents")
    tasks_res = dashboard_api("/api/tasks")
    rev_res = dashboard_api(f"/api/tasks/{task_id}/revoke", method="POST", payload={"reason": "live_qual_revoke"})
    h7 = sign_headers("agent-live", "live-agent-secret-canary", child_id, "GET", "https://target.local:8443/ok", f"live-{run_id}-n7", {"X-MIRA-Data-Class": "PUBLIC", "X-MIRA-Action": "read"})
    r7 = client_fetch("https://target.local:8443/ok", headers=h7)
    record("a13_7_dashboard_revoke_cascades_to_child", len(agents_res.get("agents", [])) >= 1 and len(tasks_res.get("tasks", [])) >= 1 and rev_res.get("state") == "REVOKED" and r7.get("status") == 403, {"rev_state": rev_res.get("state"), "child_status": r7.get("status")})

    # 8. Zero raw secret canary in telemetry, observation, manifest, budget, or knowledge DBs
    leak_check = _run([
        "docker", "exec", "mira-proxy", "python3", "-c",
        "import pathlib; raw=b''.join(p.read_bytes() for p in pathlib.Path('/var/lib/mira').glob('*.db*') if not p.name.startswith('agent_auth')); print(b'live-agent-secret-canary' in raw, b'AKIAIOSFODNN7EXAMPLE' in raw)"
    ])
    sec_leak, aws_leak = leak_check.stdout.strip().split()
    record("a13_8_zero_secret_canary_leak", sec_leak == "False" and aws_leak == "False", {"secret_leak": sec_leak, "aws_leak": aws_leak})

    passed = sum(1 for r in results if r["passed"])
    print(f"\nSUMMARY: {passed}/{len(results)} Phase 7 A13 live tests PASSED")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
