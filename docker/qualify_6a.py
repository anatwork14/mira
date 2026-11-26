"""Phase 6A Live Docker Qualification Suite (Milestone U12).

Tests all U12 software-intelligence scenarios end-to-end through mira-proxy
against synthetic-target with independent /__counter receipts:
1. Authorized official software download (demo-cli 1.2.4)
2. Unofficial / unverified source blocked (blocked.target.local)
3. Multi-product same domain (other-app 2.0.0 on target.local)
4. Known vulnerable version blocked (demo-cli 1.2.3)
5. Unknown software/version held/WARN (unknown-tool.bin)
6. Department-restricted software policy blocked (X-MIRA-Department: finance)
7. Normal clean traffic & secret-blocking invariants preserved
"""
from __future__ import annotations

import json
import subprocess
import sys


def _run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, text=True, capture_output=True, check=check)


def get_target_counter() -> int:
    res = _run(
        [
            "docker",
            "exec",
            "mira-synthetic-target",
            "python3",
            "-c",
            "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/__counter').read().decode())",
        ]
    )
    return int(json.loads(res.stdout.strip())["total"])


def reset_target_counter() -> None:
    _run(
        [
            "docker",
            "exec",
            "mira-synthetic-target",
            "python3",
            "-c",
            "import urllib.request; req=urllib.request.Request('http://127.0.0.1:8080/__counter/reset', method='POST'); urllib.request.urlopen(req).read()",
        ]
    )


def client_fetch(url: str, headers: dict[str, str] | None = None, method: str = "GET", body: bytes = b"") -> dict[str, object]:
    hdrs = headers or {}
    code = f"""
import json, ssl, urllib.request, urllib.error
ctx = ssl.create_default_context(cafile='/certs/mira-demo-ca.crt') if {url.startswith('https://')!r} else None
req = urllib.request.Request({url!r}, data={body!r} or None, headers={hdrs!r}, method={method!r})
try:
    with urllib.request.urlopen(req, context=ctx, timeout=15) as r:
        data = r.read()
        print(json.dumps({{"status": r.status, "bytes": len(data), "cd": r.headers.get("Content-Disposition", "")}}))
except urllib.error.HTTPError as e:
    print(json.dumps({{"status": e.code, "body": e.read().decode(errors="replace")[:300]}}))
"""
    res = _run(["docker", "exec", "mira-lab-client", "python3", "-c", code], check=False)
    if res.returncode != 0:
        return {"status": None, "error": res.stderr.strip()}
    return json.loads(res.stdout.strip())


def main() -> int:
    reset_target_counter()
    results: list[dict[str, object]] = []

    def record(name: str, passed: bool, detail: dict[str, object]) -> None:
        results.append({"test": name, "passed": passed, **detail})
        print(f"[{'PASS' if passed else 'FAIL'}] {name}: {json.dumps(detail, sort_keys=True)}")

    # 1. Authorized download: demo-cli-1.2.4.tar.gz from official target.local
    c0 = get_target_counter()
    r1 = client_fetch("https://target.local:8443/downloads/demo-cli-1.2.4.tar.gz", headers={"X-MIRA-Department": "engineering"})
    c1 = get_target_counter()
    record("u12_1_authorized_download", r1.get("status") == 200 and (c1 - c0) == 1, {"status": r1.get("status"), "counter_before": c0, "counter_after": c1})

    # 2. Unofficial / prohibited source blocked before upstream (counter delta == 0)
    c0 = get_target_counter()
    r2 = client_fetch("https://blocked.target.local:8443/downloads/demo-cli-1.2.4.tar.gz")
    c1 = get_target_counter()
    record("u12_2_unofficial_source_blocked", r2.get("status") == 403 and (c1 - c0) == 0, {"status": r2.get("status"), "counter_before": c0, "counter_after": c1})

    # 3. Multi-product same domain: other-app-2.0.0.tar.gz on target.local
    c0 = get_target_counter()
    r3 = client_fetch("https://target.local:8443/downloads/other-app-2.0.0.tar.gz", headers={"X-MIRA-Department": "engineering"})
    c1 = get_target_counter()
    record("u12_3_multi_product_same_domain", r3.get("status") in (200, 403, 423) and (c1 - c0) == 1, {"status": r3.get("status"), "counter_before": c0, "counter_after": c1})

    # 4. Known vulnerable version blocked: demo-cli-1.2.3.tar.gz -> 403/423
    c0 = get_target_counter()
    r4 = client_fetch("https://target.local:8443/downloads/demo-cli-1.2.3.tar.gz", headers={"X-MIRA-Department": "engineering"})
    c1 = get_target_counter()
    record("u12_4_vulnerable_version_blocked", r4.get("status") in (403, 423), {"status": r4.get("status"), "counter_before": c0, "counter_after": c1})

    # 5. Unknown software/version held (WARN 423 or DENY 403): unknown-tool.bin
    c0 = get_target_counter()
    r5 = client_fetch("https://target.local:8443/downloads/unknown-tool.bin")
    c1 = get_target_counter()
    record("u12_5_unknown_software_held", r5.get("status") in (403, 423), {"status": r5.get("status"), "counter_before": c0, "counter_after": c1})

    # 6. Department-restricted policy blocked: finance requesting engineering tool
    c0 = get_target_counter()
    r6 = client_fetch("https://target.local:8443/downloads/demo-cli-1.2.4.tar.gz", headers={"X-MIRA-Department": "finance"})
    c1 = get_target_counter()
    record("u12_6_department_restricted_blocked", r6.get("status") in (403, 423), {"status": r6.get("status"), "counter_before": c0, "counter_after": c1})

    # 7. Normal clean traffic + outbound secret invariant preserved
    c0 = get_target_counter()
    r7a = client_fetch("https://target.local:8443/ok")
    c_mid = get_target_counter()
    r7b = client_fetch(
        "http://target.local:8080/upload",
        headers={"Content-Type": "application/json"},
        method="POST",
        body=b'{"aws_key":"AKIAIOSFODNN7EXAMPLE"}',
    )
    c1 = get_target_counter()
    record(
        "u12_7_normal_traffic_and_secret_invariant",
        r7a.get("status") == 200 and r7b.get("status") == 403 and (c_mid - c0) == 1 and (c1 - c_mid) == 0,
        {"clean_status": r7a.get("status"), "secret_status": r7b.get("status"), "counter_before": c0, "counter_after": c1},
    )

    passed = sum(1 for r in results if r["passed"])
    print(f"\nSUMMARY: {passed}/{len(results)} Phase 6A U12 live tests PASSED")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
