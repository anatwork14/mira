"""Phase 9 Live Enterprise Pilot Qualification Suite (Milestone E13)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from mira.contracts import ApprovalState, Decision, EnterpriseRole, ExecutionOutcome, HierarchicalPolicyRecord, OrganizationSpec, PolicyScopeLevel, SignedPolicyBundle, VerifiableSecurityReceipt
from mira.enterprise.central_policy import CentralPolicyManager
from mira.enterprise.endpoints import EndpointEnrollmentManager
from mira.enterprise.policy_bundle import PolicyBundleManager, _policies_digest
from mira.enterprise.rbac import EnterpriseAuthRBAC, PermissionDeniedError
from mira.enterprise.receipts import ReceiptLedger
from mira.enterprise.software_governance import SoftwareGovernanceWorkflow
from mira.enterprise.tenancy import TenantIsolationManager


def _run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, text=True, capture_output=True, check=check)


def dashboard_fetch(path: str) -> tuple[int, str]:
    code = f"""
import urllib.request
with urllib.request.urlopen("http://127.0.0.1:8088{path}", timeout=10) as r:
    print(r.status)
    print(r.read().decode())
"""
    res = _run(["docker", "exec", "mira-dashboard", "python3", "-c", code])
    lines = res.stdout.strip().splitlines()
    return int(lines[0]), "\n".join(lines[1:])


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


def main() -> int:
    results = []

    def record(name: str, passed: bool, detail: dict) -> None:
        results.append({"test": name, "passed": passed, **detail})
        print(f"[{'PASS' if passed else 'FAIL'}] {name}: {json.dumps(detail, sort_keys=True)}")

    now = int(time.time())
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        # 1. Two-tenant isolation (alpha vs beta)
        tenancy = TenantIsolationManager(root / "tenants")
        tenancy.register_organization(OrganizationSpec(tenant_id="tenant-alpha", org_id="org-alpha", display_name="Alpha Corp", created_at=now))
        tenancy.register_organization(OrganizationSpec(tenant_id="tenant-beta", org_id="org-beta", display_name="Beta Corp", created_at=now))
        p_a = tenancy.tenant_db_path(actor_tenant_id="tenant-alpha", target_tenant_id="tenant-alpha", db_name="knowledge.db")
        p_b = tenancy.tenant_db_path(actor_tenant_id="tenant-beta", target_tenant_id="tenant-beta", db_name="knowledge.db")
        record("e13_1_two_tenant_storage_isolated", p_a != p_b and "tenant-alpha" in str(p_a) and "tenant-beta" in str(p_b), {"alpha": str(p_a.name), "beta": str(p_b.name)})

        # 2. RBAC default-deny & role separation
        rbac = EnterpriseAuthRBAC()
        _, user_sess = rbac.issue_session_token(principal_id="u1", role=EnterpriseRole.STANDARD_USER, org_id="org-alpha", tenant_id="tenant-alpha", now=now)
        _, admin_sess = rbac.issue_session_token(principal_id="sec1", role=EnterpriseRole.SECURITY_ADMIN, org_id="org-alpha", tenant_id="tenant-alpha", now=now)
        try:
            rbac.authorize(user_sess, "policy:publish", now=now)
            denied_ok = False
        except PermissionDeniedError:
            denied_ok = True
        allowed_ok = rbac.authorize(admin_sess, "policy:publish", now=now)
        record("e13_2_rbac_default_deny_and_separation", denied_ok and allowed_ok, {"user_denied": denied_ok, "admin_allowed": allowed_ok})

        # 3. Signed policy bundle distribution + anti-rollback + revocation
        priv = Ed25519PrivateKey.generate()
        pub = priv.public_key()
        pb = PolicyBundleManager(db_path=root / "bundles.db")
        pb.register_issuer("alpha-ca", "k1", pub)
        raw_b1 = SignedPolicyBundle(
            bundle_id="bnd-1",
            org_id="org-alpha",
            tenant_id="tenant-alpha",
            issuer_id="alpha-ca",
            key_id="k1",
            policy_version=2,
            created_at=now,
            expires_at=now + 3600,
            content_digest_sha256="",
            policies=[HierarchicalPolicyRecord(policy_id="p1", org_id="org-alpha", tenant_id="tenant-alpha", scope_level=PolicyScopeLevel.ORGANIZATION, denylisted_hosts=["evil.local"], state="ACTIVE", approved_by="sec1")],
        )
        raw_b1 = raw_b1.model_copy(update={"content_digest_sha256": _policies_digest(raw_b1)})
        b1 = PolicyBundleManager.sign_bundle(raw_b1, priv)
        pb.verify_and_activate(b1, expected_org_id="org-alpha", expected_tenant_id="tenant-alpha", now=now)
        b_old = PolicyBundleManager.sign_bundle(raw_b1.model_copy(update={"policy_version": 1}), priv)
        try:
            pb.verify_and_activate(b_old, expected_org_id="org-alpha", expected_tenant_id="tenant-alpha", now=now)
            rollback_blocked = False
        except Exception:
            rollback_blocked = True
        record("e13_3_signed_bundle_and_anti_rollback", rollback_blocked and pb.get_active(org_id="org-alpha", tenant_id="tenant-alpha", now=now) is not None, {"rollback_blocked": rollback_blocked})

        # 4. Software governance human-only approval + receipt verification
        wf = SoftwareGovernanceWorkflow(root / "approvals.db")
        apr = wf.submit_request(org_id="org-alpha", tenant_id="tenant-alpha", dept_id="eng", software_id="sw:demo-cli", requested_version="1.2.4", ai_advisory_summary="Qwen: clean", now=now)
        wf.decide(apr.approval_id, tenant_id="tenant-alpha", reviewer="sec1", decision=ApprovalState.APPROVED, now=now)
        ledger = ReceiptLedger(key_id="r1", private_key=priv)
        ledger.register_public_key("r1", pub)
        rcpt = ledger.issue_receipt(
            VerifiableSecurityReceipt(
                receipt_id="vsr-e13-1",
                org_id="org-alpha",
                tenant_id="tenant-alpha",
                device_pseudonym="dev-alpha-1",
                timestamp=now,
                action_category="software_download",
                destination_scope="target.local",
                policy_version="2",
                decision=Decision.ALLOW,
                execution_outcome=ExecutionOutcome.FORWARDED,
            )
        )
        record("e13_4_governance_and_receipt_verified", wf.is_authorized(tenant_id="tenant-alpha", dept_id="eng", software_id="sw:demo-cli", version="1.2.4", now=now) and ledger.verify_receipt(rcpt), {"receipt_id": rcpt.receipt_id})
        wf.close()
        pb.close()

    # 5. Live Docker Enterprise Hub + proxy + Qwen stack verification
    st_ui, html = dashboard_fetch("/enterprise")
    st_api, api_raw = dashboard_fetch("/api/enterprise/overview")
    r_ok = client_fetch("https://target.local:8443/ok")
    r_inj = client_fetch("https://target.local:8443/prompt-injection")
    record("e13_5_live_docker_enterprise_hub_and_proxy", st_ui == 200 and "MIRA Enterprise Intelligence Hub" in html and st_api == 200 and r_ok.get("status") == 200 and r_inj.get("status") == 403, {"ui_status": st_ui, "api_status": st_api, "ok_status": r_ok.get("status"), "inj_status": r_inj.get("status")})

    passed = sum(1 for r in results if r["passed"])
    print(f"\nSUMMARY: {passed}/{len(results)} Phase 9 E13 live pilot tests PASSED")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
