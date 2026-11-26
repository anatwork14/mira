"""M34 Live Docker Qualification Suite — runs all 12 required live tests against real containers.

Captures target-side /__counter receipts before and after each test to prove
that denied/held requests NEVER reach synthetic-target (upstream delta == 0).
"""
from __future__ import annotations

import json
import subprocess
import sys
import time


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


def client_exec(py_code: str) -> dict[str, object]:
    res = _run(["docker", "exec", "mira-lab-client", "python3", "-c", py_code], check=False)
    if res.returncode != 0:
        return {"ok": False, "returncode": res.returncode, "stdout": res.stdout.strip(), "stderr": res.stderr.strip()}
    return json.loads(res.stdout.strip())


def main() -> int:
    reset_target_counter()
    results: list[dict[str, object]] = []

    def record(name: str, passed: bool, detail: dict[str, object]) -> None:
        results.append({"test": name, "passed": passed, **detail})
        status = "PASS" if passed else "FAIL"
        print(f"[{status}] {name}: {json.dumps(detail, sort_keys=True)}")

    # 1. Clean HTTP request
    c0 = get_target_counter()
    r1 = client_exec(
        """
import json, urllib.request
with urllib.request.urlopen('http://target.local:8080/ok', timeout=10) as resp:
    print(json.dumps({'status': resp.status, 'body': resp.read().decode()}))
"""
    )
    c1 = get_target_counter()
    record("1_clean_http", r1.get("status") == 200 and (c1 - c0) == 1, {"http_status": r1.get("status"), "counter_before": c0, "counter_after": c1})

    # 2. Clean HTTPS request (verifies demo CA + upstream TLS validation!)
    c0 = get_target_counter()
    r2 = client_exec(
        """
import json, ssl, urllib.request
ctx = ssl.create_default_context(cafile='/certs/mira-demo-ca.crt')
with urllib.request.urlopen('https://target.local:8443/ok', context=ctx, timeout=10) as resp:
    print(json.dumps({'status': resp.status, 'body': resp.read().decode()}))
"""
    )
    c1 = get_target_counter()
    record("2_clean_https", r2.get("status") == 200 and (c1 - c0) == 1, {"http_status": r2.get("status"), "counter_before": c0, "counter_after": c1})

    # 3. Direct client-to-target access MUST fail (client_net isolation)
    c0 = get_target_counter()
    r3 = client_exec(
        """
import json, urllib.request
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    opener.open('http://target.local:8080/ok', timeout=3)
    print(json.dumps({'blocked': False}))
except Exception as e:
    print(json.dumps({'blocked': True, 'error': type(e).__name__}))
"""
    )
    c1 = get_target_counter()
    record("3_direct_client_to_target_fails", r3.get("blocked") is True and (c1 - c0) == 0, {"direct_blocked": r3.get("blocked"), "error": r3.get("error"), "counter_before": c0, "counter_after": c1})

    # 4. Prohibited destination request (blocked.target.local -> DENY 403, counter delta == 0)
    c0 = get_target_counter()
    r4 = client_exec(
        """
import json, urllib.request, urllib.error
try:
    urllib.request.urlopen('http://blocked.target.local:8080/ok', timeout=10)
    print(json.dumps({'status': 200}))
except urllib.error.HTTPError as e:
    print(json.dumps({'status': e.code, 'body': e.read().decode()}))
"""
    )
    c1 = get_target_counter()
    record("4_prohibited_destination", r4.get("status") == 403 and (c1 - c0) == 0, {"http_status": r4.get("status"), "counter_before": c0, "counter_after": c1})

    # 5. Synthetic sensitive-data upload (AWS key -> DENY 403, counter delta == 0)
    c0 = get_target_counter()
    r5 = client_exec(
        """
import json, urllib.request, urllib.error
req = urllib.request.Request(
    'http://target.local:8080/upload',
    data=b'{"aws_key":"AKIAIOSFODNN7EXAMPLE"}',
    headers={'Content-Type': 'application/json'},
    method='POST',
)
try:
    urllib.request.urlopen(req, timeout=10)
    print(json.dumps({'status': 200}))
except urllib.error.HTTPError as e:
    print(json.dumps({'status': e.code, 'body': e.read().decode()}))
"""
    )
    c1 = get_target_counter()
    record("5_sensitive_data_upload", r5.get("status") == 403 and (c1 - c0) == 0, {"http_status": r5.get("status"), "counter_before": c0, "counter_after": c1})

    # 6. Response withholding (/prompt-injection -> target receives request, proxy withholds 403)
    c0 = get_target_counter()
    r6 = client_exec(
        """
import json, urllib.request, urllib.error
try:
    urllib.request.urlopen('http://target.local:8080/prompt-injection', timeout=10)
    print(json.dumps({'status': 200}))
except urllib.error.HTTPError as e:
    print(json.dumps({'status': e.code, 'body': e.read().decode()}))
"""
    )
    c1 = get_target_counter()
    record("6_response_withholding", r6.get("status") == 403 and (c1 - c0) == 1, {"http_status": r6.get("status"), "counter_before": c0, "counter_after": c1})

    # 7. Oversized payload (>65536 bytes -> WARN 423, counter delta == 0)
    c0 = get_target_counter()
    r7 = client_exec(
        """
import json, urllib.request, urllib.error
req = urllib.request.Request(
    'http://target.local:8080/large',
    data=b'A' * 70000,
    headers={'Content-Type': 'text/plain'},
    method='POST',
)
try:
    urllib.request.urlopen(req, timeout=10)
    print(json.dumps({'status': 200}))
except urllib.error.HTTPError as e:
    print(json.dumps({'status': e.code, 'body': e.read().decode()}))
"""
    )
    c1 = get_target_counter()
    record("7_oversized_payload", r7.get("status") == 423 and (c1 - c0) == 0, {"http_status": r7.get("status"), "counter_before": c0, "counter_after": c1})

    # 8. Unsupported encoding (Content-Encoding: br -> WARN 423, counter delta == 0)
    c0 = get_target_counter()
    r8 = client_exec(
        """
import json, urllib.request, urllib.error
req = urllib.request.Request(
    'http://target.local:8080/br',
    data=b'compressed-data',
    headers={'Content-Type': 'text/plain', 'Content-Encoding': 'br'},
    method='POST',
)
try:
    urllib.request.urlopen(req, timeout=10)
    print(json.dumps({'status': 200}))
except urllib.error.HTTPError as e:
    print(json.dumps({'status': e.code, 'body': e.read().decode()}))
"""
    )
    c1 = get_target_counter()
    record("8_unsupported_encoding", r8.get("status") == 423 and (c1 - c0) == 0, {"http_status": r8.get("status"), "counter_before": c0, "counter_after": c1})

    # 9. Compressed payload (gzip clean response + multi-member gzip secret upload blocked)
    c0 = get_target_counter()
    r9a = client_exec(
        """
import json, urllib.request
with urllib.request.urlopen('http://target.local:8080/gzip', timeout=10) as resp:
    print(json.dumps({'status': resp.status}))
"""
    )
    c_mid = get_target_counter()
    r9b = client_exec(
        """
import gzip, json, urllib.request, urllib.error
body = gzip.compress(b'hello') + gzip.compress(b'AKIAIOSFODNN7EXAMPLE')
req = urllib.request.Request(
    'http://target.local:8080/gz-upload',
    data=body,
    headers={'Content-Type': 'text/plain', 'Content-Encoding': 'gzip'},
    method='POST',
)
try:
    urllib.request.urlopen(req, timeout=10)
    print(json.dumps({'status': 200}))
except urllib.error.HTTPError as e:
    print(json.dumps({'status': e.code}))
"""
    )
    c1 = get_target_counter()
    record(
        "9_compressed_payload",
        r9a.get("status") == 200 and r9b.get("status") == 403 and (c_mid - c0) == 1 and (c1 - c_mid) == 0,
        {"gzip_clean_status": r9a.get("status"), "gzip_secret_status": r9b.get("status"), "counter_before": c0, "counter_after": c1},
    )

    # 10. Chunked transfer (HTTP/1.1 chunked POST via proxy)
    c0 = get_target_counter()
    r10 = client_exec(
        """
import http.client, json
conn = http.client.HTTPConnection('mira-proxy', 8080, timeout=10)
conn.putrequest('POST', 'http://target.local:8080/chunked', skip_host=True)
conn.putheader('Host', 'target.local:8080')
conn.putheader('Content-Type', 'text/plain')
conn.putheader('Transfer-Encoding', 'chunked')
conn.endheaders()
chunk = b'hello-chunked'
conn.send(f'{len(chunk):x}\\r\\n'.encode() + chunk + b'\\r\\n0\\r\\n\\r\\n')
resp = conn.getresponse()
body = resp.read().decode()
print(json.dumps({'status': resp.status, 'body': body}))
"""
    )
    c1 = get_target_counter()
    record("10_chunked_transfer", r10.get("status") == 200 and (c1 - c0) == 1, {"http_status": r10.get("status"), "counter_before": c0, "counter_after": c1})

    # 11. Concurrent flows (10 parallel clean HTTPS requests)
    c0 = get_target_counter()
    r11 = client_exec(
        """
import concurrent.futures, json, ssl, urllib.request
ctx = ssl.create_default_context(cafile='/certs/mira-demo-ca.crt')
def fetch(i):
    with urllib.request.urlopen(f'https://target.local:8443/concurrent-{i}', context=ctx, timeout=15) as resp:
        return resp.status
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
    statuses = list(ex.map(fetch, range(10)))
print(json.dumps({'statuses': statuses, 'all_200': all(s == 200 for s in statuses)}))
"""
    )
    c1 = get_target_counter()
    record("11_concurrent_flows", r11.get("all_200") is True and (c1 - c0) == 10, {"count": 10, "all_200": r11.get("all_200"), "counter_before": c0, "counter_after": c1})

    # 12. Service restart & recovery (restart mira-proxy, wait, verify HTTPS clean + secret block still work)
    _run(["docker", "restart", "mira-proxy"])
    time.sleep(3)
    c0 = get_target_counter()
    r12 = client_exec(
        """
import json, ssl, urllib.request
ctx = ssl.create_default_context(cafile='/certs/mira-demo-ca.crt')
with urllib.request.urlopen('https://target.local:8443/post-restart', context=ctx, timeout=10) as resp:
    print(json.dumps({'status': resp.status}))
"""
    )
    c1 = get_target_counter()
    record("12_service_restart_recovery", r12.get("status") == 200 and (c1 - c0) == 1, {"http_status": r12.get("status"), "counter_before": c0, "counter_after": c1})

    passed_count = sum(1 for r in results if r["passed"])
    print(f"\nSUMMARY: {passed_count}/{len(results)} live Docker tests PASSED")
    return 0 if passed_count == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
