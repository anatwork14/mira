"""Phase 8 Live Docker Qualification Suite (Milestone K14)."""
from __future__ import annotations

import io
import json
import subprocess
import sys
import time
import zipfile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from mira.contracts import KnowledgePackManifest, PackVisibility
from mira.knowledge.pack_loader import SecurePackManager, build_signed_pack_zip


def _run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, text=True, capture_output=True, check=check)


def dashboard_api(path: str, method: str = "GET", payload: dict | None = None, headers: dict | None = None) -> tuple[int, dict]:
    body = json.dumps(payload) if payload is not None else ""
    hdrs = dict(headers or {})
    if payload is not None:
        hdrs["Content-Type"] = "application/json"
    code = f"""
import json, urllib.request, urllib.error
data = {body!r}.encode() if {payload is not None!r} else None
req = urllib.request.Request("http://127.0.0.1:8088{path}", data=data, headers={hdrs!r}, method={method!r})
try:
    with urllib.request.urlopen(req, timeout=10) as r:
        print(json.dumps({{"status": r.status, "body": json.loads(r.read().decode())}}))
except urllib.error.HTTPError as e:
    print(json.dumps({{"status": e.code, "body": json.loads(e.read().decode())}}))
"""
    res = _run(["docker", "exec", "mira-dashboard", "python3", "-c", code])
    parsed = json.loads(res.stdout.strip())
    return parsed["status"], parsed["body"]


def client_fetch(url: str) -> dict:
    code = f"""
import json, ssl, urllib.request, urllib.error
ctx = ssl.create_default_context(cafile='/certs/mira-demo-ca.crt') if {url.startswith('https://')!r} else None
req = urllib.request.Request({url!r})
try:
    with urllib.request.urlopen(req, context=ctx, timeout=15) as r:
        print(json.dumps({{"status": r.status, "bytes": len(r.read())}}))
except urllib.error.HTTPError as e:
    print(json.dumps({{"status": e.code}}))
"""
    res = _run(["docker", "exec", "mira-lab-client", "python3", "-c", code], check=False)
    return json.loads(res.stdout.strip()) if res.returncode == 0 else {"status": None, "error": res.stderr.strip()}


def _to_zip(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for k, v in files.items():
            zf.writestr(k, v)
    return buf.getvalue()


def main() -> int:
    results = []

    def record(name: str, passed: bool, detail: dict) -> None:
        results.append({"test": name, "passed": passed, **detail})
        print(f"[{'PASS' if passed else 'FAIL'}] {name}: {json.dumps(detail, sort_keys=True)}")

    now = int(time.time())
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key()
    mgr = SecurePackManager()
    mgr.register_publisher("mira-trusted", pub)

    # 1. Valid signed K02 pack import
    valid_zip = build_signed_pack_zip(
        manifest=KnowledgePackManifest(
            pack_id="mira.live.k14",
            version="1.0.0",
            schema_version=1,
            publisher="mira-trusted",
            visibility=PackVisibility.PUBLIC,
            license="Apache-2.0",
            created_at="2026-11-26T00:00:00Z",
            expires_at="2027-11-27T00:00:00Z",
            dependencies=[],
            supported_entity_types=["domain", "threat"],
        ),
        records=[{"evidence_id": "ev-k14-1", "entity_id": "domain:k14-bad.local", "kind": "threat", "claim": "malicious", "observed_at": now - 10, "expires_at": now + 3600}],
        private_key=priv,
    )
    rec = mgr.load_pack(valid_zip, now=now)
    record("k14_1_valid_signed_pack_import", rec.status.value == "ACTIVE" and rec.signature_verified is True and rec.policy_activated is False, {"status": rec.status.value})

    # 2. Invalid signature rejection
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(valid_zip), "r") as zin, zipfile.ZipFile(buf, "w") as zout:
        for item in zin.infolist():
            data = b"0" * 64 if item.filename == "signature" else zin.read(item.filename)
            zout.writestr(item.filename, data)
    try:
        mgr.load_pack(buf.getvalue(), now=now)
        bad_sig_ok = False
    except Exception:
        bad_sig_ok = True
    record("k14_2_invalid_signature_rejected", bad_sig_ok, {"rejected": bad_sig_ok})

    # 3. Unknown publisher rejection
    rogue_priv = Ed25519PrivateKey.generate()
    rogue_zip = build_signed_pack_zip(
        manifest=KnowledgePackManifest(
            pack_id="mira.rogue",
            version="1.0.0",
            schema_version=1,
            publisher="unknown-pub",
            visibility=PackVisibility.PUBLIC,
            license="Apache-2.0",
            created_at="2026-11-26T00:00:00Z",
            expires_at="2027-11-27T00:00:00Z",
            dependencies=[],
            supported_entity_types=["domain", "threat"],
        ),
        records=[{"evidence_id": "ev-r", "entity_id": "domain:rogue.local", "kind": "threat", "claim": "benign", "observed_at": now - 10, "expires_at": now + 3600}],
        private_key=rogue_priv,
    )
    try:
        mgr.load_pack(rogue_zip, now=now)
        unknown_ok = False
    except Exception:
        unknown_ok = True
    record("k14_3_unknown_publisher_rejected", unknown_ok, {"rejected": unknown_ok})

    # 4. Revoked pack rejection & private pack isolation
    priv_zip = build_signed_pack_zip(
        manifest=KnowledgePackManifest(
            pack_id="mira.private.org",
            version="1.0.0",
            schema_version=1,
            publisher="mira-trusted",
            visibility=PackVisibility.PRIVATE,
            license="Internal",
            created_at="2026-11-26T00:00:00Z",
            expires_at="2027-11-27T00:00:00Z",
            dependencies=[],
            supported_entity_types=["domain", "threat"],
        ),
        records=[{"evidence_id": "ev-priv", "entity_id": "domain:internal-secret.corp", "kind": "threat", "claim": "internal", "observed_at": now - 10, "expires_at": now + 3600}],
        private_key=priv,
    )
    mgr.load_pack(priv_zip, now=now)
    pub_q = mgr.query_records(entity_id="domain:internal-secret.corp", visibility_scope=PackVisibility.PUBLIC, now=now)
    priv_q = mgr.query_records(entity_id="domain:internal-secret.corp", visibility_scope=PackVisibility.PRIVATE, now=now)
    mgr.revoke_pack("mira.live.k14", "1.0.0", reason="k14_revoked")
    rev_q = mgr.query_records(entity_id="domain:k14-bad.local", visibility_scope=PackVisibility.PUBLIC, now=now)
    record("k14_4_private_isolation_and_revocation", len(pub_q) == 0 and len(priv_q) == 1 and len(rev_q) == 0, {"pub": len(pub_q), "priv": len(priv_q), "revoked": len(rev_q)})

    # 5. Live Dashboard K10 endpoints & K09 Feedback workflow
    st_src, src_body = dashboard_api("/api/knowledge/sources")
    st_hlth, hlth_body = dashboard_api("/api/knowledge/health")
    st_fb, fb_body = dashboard_api("/api/feedback", method="POST", payload={"feedback_type": "FALSE_POSITIVE", "target_scope": "domain:target.local", "reason": "Live K14 verified clean"})
    fid = fb_body.get("feedback_id", "")
    st_rev, rev_body = dashboard_api(f"/api/feedback/{fid}/review", method="POST", payload={"reviewer": "hydrogen", "decision": "ACCEPTED", "review_reason": "K14 operator signoff"})
    record("k14_5_dashboard_k10_and_k09_feedback", st_src == 200 and st_hlth == 200 and st_fb == 200 and st_rev == 200 and rev_body.get("state") == "ACCEPTED", {"sources": len(src_body.get("sources", [])), "kb_rev": hlth_body.get("knowledge_revision"), "fb_state": rev_body.get("state")})

    # 6. Proxy stability during knowledge queries
    r_ok = client_fetch("https://target.local:8443/ok")
    record("k14_6_proxy_stable_during_updates", r_ok.get("status") == 200, {"status": r_ok.get("status")})

    passed = sum(1 for r in results if r["passed"])
    print(f"\nSUMMARY: {passed}/{len(results)} Phase 8 K14 live tests PASSED")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
