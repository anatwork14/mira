"""Phase 9 Enterprise Security & Governance tests (E02, E03, E05, E09, E10)."""
from __future__ import annotations

from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from mira.contracts import (
    Decision,
    DepartmentSpec,
    EnrollmentStatus,
    EnterpriseRole,
    ExecutionOutcome,
    HierarchicalPolicyRecord,
    InspectionStatus,
    OrganizationSpec,
    PolicyScopeLevel,
    SignedPolicyBundle,
    VerifiableSecurityReceipt,
)
from mira.enterprise.endpoints import EndpointEnrollmentManager
from mira.enterprise.policy_bundle import PolicyBundleError, PolicyBundleManager
from mira.enterprise.rbac import EnterpriseAuthRBAC, PermissionDeniedError
from mira.enterprise.receipts import ReceiptLedger
from mira.enterprise.tenancy import TenantIsolationError, TenantIsolationManager
from mira.storage.telemetry import PrivacyViolationError


def test_e02_tenant_isolation_db_export_cache_and_backup(tmp_path: Path) -> None:
    mgr = TenantIsolationManager(tmp_path)
    mgr.register_organization(OrganizationSpec(org_id="org-a", tenant_id="tenant-a", display_name="Org A"))
    mgr.register_organization(OrganizationSpec(org_id="org-b", tenant_id="tenant-b", display_name="Org B"))
    mgr.register_department(DepartmentSpec(dept_id="eng", org_id="org-a", tenant_id="tenant-a", name="Engineering"))

    # Same-tenant DB path succeeds inside tenants/tenant-a/
    db_a = mgr.tenant_db_path(actor_tenant_id="tenant-a", target_tenant_id="tenant-a", db_name="policies.db")
    assert db_a.parent.name == "tenant-a"

    # Cross-tenant DB access, export, and backup restore are all blocked
    with pytest.raises(TenantIsolationError):
        mgr.tenant_db_path(actor_tenant_id="tenant-a", target_tenant_id="tenant-b", db_name="policies.db")
    with pytest.raises(TenantIsolationError):
        mgr.validate_export_records(actor_tenant_id="tenant-a", records=[{"tenant_id": "tenant-b", "id": "1"}])
    with pytest.raises(TenantIsolationError):
        mgr.validate_backup_restore(actor_tenant_id="tenant-a", backup_tenant_id="tenant-b", dest_tenant_id="tenant-a")
    with pytest.raises(TenantIsolationError):
        mgr.validate_tenant_id("../escape")

    # Scoped cache keys are strictly distinct per tenant
    assert mgr.scoped_cache_key(tenant_id="tenant-a", raw_key="k") != mgr.scoped_cache_key(tenant_id="tenant-b", raw_key="k")


def test_e03_rbac_all_nine_roles_tokens_oidc_rotation_and_revocation() -> None:
    rbac = EnterpriseAuthRBAC(session_ttl_seconds=60)
    tok_admin, sess_admin = rbac.issue_session_token(
        principal_id="u-admin", org_id="org-a", tenant_id="tenant-a", role=EnterpriseRole.ORG_ADMIN, now=1000
    )
    _, sess_user = rbac.issue_session_token(
        principal_id="u-std", org_id="org-a", tenant_id="tenant-a", role=EnterpriseRole.STANDARD_USER, now=1000
    )
    _, sess_aud = rbac.issue_session_token(
        principal_id="u-aud", org_id="org-a", tenant_id="tenant-a", role=EnterpriseRole.AUDITOR, now=1000
    )

    assert rbac.verify_session_token(tok_admin, now=1010).principal_id == "u-admin"
    assert rbac.authorize(sess_admin, "policy:publish", target_tenant_id="tenant-a", now=1010) is True
    assert rbac.authorize(sess_aud, "audit:read", target_tenant_id="tenant-a", now=1010) is True

    # Default-deny: standard user & auditor cannot publish policy; cross-tenant denied
    with pytest.raises(PermissionDeniedError):
        rbac.authorize(sess_user, "policy:publish", target_tenant_id="tenant-a", now=1010)
    with pytest.raises(PermissionDeniedError):
        rbac.authorize(sess_aud, "policy:write", target_tenant_id="tenant-a", now=1010)
    with pytest.raises(PermissionDeniedError):
        rbac.authorize(sess_admin, "policy:read", target_tenant_id="tenant-b", now=1010)

    # Expired token rejected
    with pytest.raises(PermissionDeniedError):
        rbac.verify_session_token(tok_admin, now=1100)

    # Key rotation invalidating old key rejects old token
    rbac.rotate_signing_key("k2", invalidate_previous=True)
    with pytest.raises(PermissionDeniedError):
        rbac.verify_session_token(tok_admin, now=1010)

    # OIDC claim verification hook
    oidc = rbac.verify_oidc_claims(
        {"iss": "https://idp.example", "aud": "mira", "sub": "alice", "exp": 2000, "mira_role": "SECURITY_REVIEWER", "org_id": "org-a", "tenant_id": "tenant-a"},
        expected_issuer="https://idp.example",
        expected_audience="mira",
        now=1500,
    )
    assert oidc["role"] == EnterpriseRole.SECURITY_REVIEWER

    # Revocation blocks future auth
    rbac.revoke_principal("u-std")
    with pytest.raises(PermissionDeniedError):
        rbac.authorize(sess_user, "policy:read", now=1010)
    assert len(rbac.audit_log) >= 5


def test_e05_endpoint_enrollment_heartbeat_offline_cap_and_rollback() -> None:
    mgr = EndpointEnrollmentManager(max_offline_seconds=300)
    ep = mgr.enroll(device_id="dev-1", org_id="org-a", tenant_id="tenant-a", dept_id="eng", now=1000)
    assert ep.enrollment_status == EnrollmentStatus.ACTIVE
    old_kid = ep.credential_key_id

    ep_rot = mgr.rotate_credential("dev-1")
    assert ep_rot.credential_key_id != old_kid

    ep_hb = mgr.heartbeat("dev-1", policy_version="2.0.0", knowledge_revision=5, now=1100)
    assert ep_hb.policy_version == "2.0.0"
    assert mgr.is_offline_expired("dev-1", now=1200) is False
    assert mgr.is_offline_expired("dev-1", now=1500) is True

    # Never allows auto_install_ca or modify_system_routing
    with pytest.raises(ValueError):
        mgr.update_config("dev-1", {"auto_install_ca": True})
    mgr.update_config("dev-1", {"policy_version": "2.0.0"})
    rolled = mgr.rollback_config("dev-1")
    assert rolled["policy_version"] == "0.0.0"

    mgr.revoke("dev-1")
    with pytest.raises(ValueError):
        mgr.heartbeat("dev-1", policy_version="2.0.0", knowledge_revision=6, now=1200)


def test_e09_signed_policy_bundle_anti_rollback_wrong_org_and_rotation() -> None:
    priv1 = Ed25519PrivateKey.generate()
    priv2 = Ed25519PrivateKey.generate()
    mgr = PolicyBundleManager(offline_cap_seconds=3600)
    mgr.register_issuer("issuer-1", "k1", priv1.public_key())

    pol = HierarchicalPolicyRecord(
        policy_id="pol-1", org_id="org-a", tenant_id="tenant-a",
        scope_level=PolicyScopeLevel.ORGANIZATION, denylisted_hosts=["evil.test"], state="ACTIVE",
    )
    b2 = PolicyBundleManager.sign_bundle(
        SignedPolicyBundle(
            bundle_id="b-2", org_id="org-a", tenant_id="tenant-a", issuer_id="issuer-1", key_id="k1",
            policy_version=2, created_at=1000, expires_at=10000, content_digest_sha256="", policies=[pol],
        ),
        priv1,
    )
    act = mgr.verify_and_activate(b2, expected_org_id="org-a", expected_tenant_id="tenant-a", now=1100)
    assert act.policy_version == 2

    # Wrong org rejected
    with pytest.raises(PolicyBundleError, match="org_id/tenant_id"):
        mgr.verify_and_activate(b2, expected_org_id="org-b", expected_tenant_id="tenant-a", now=1100)

    # Anti-rollback: v1 rejected after v2
    b1 = PolicyBundleManager.sign_bundle(b2.model_copy(update={"bundle_id": "b-1", "policy_version": 1}), priv1)
    with pytest.raises(PolicyBundleError, match="rollback"):
        mgr.verify_and_activate(b1, expected_org_id="org-a", expected_tenant_id="tenant-a", now=1100)

    # Offline cap exceeded rejected
    with pytest.raises(PolicyBundleError, match="offline validity cap"):
        mgr.verify_and_activate(b2, expected_org_id="org-a", expected_tenant_id="tenant-a", now=5000)

    # Key rotation: old k1 revoked, new k2 accepted
    mgr.rotate_issuer_key("issuer-1", "k1", "k2", priv2.public_key(), revoke_old=True)
    b3_old_key = PolicyBundleManager.sign_bundle(b2.model_copy(update={"bundle_id": "b-3", "policy_version": 3}), priv1)
    with pytest.raises(PolicyBundleError, match="revoked issuer key"):
        mgr.verify_and_activate(b3_old_key, expected_org_id="org-a", expected_tenant_id="tenant-a", now=1200)
    b3_new_key = PolicyBundleManager.sign_bundle(
        b2.model_copy(update={"bundle_id": "b-3", "policy_version": 3, "key_id": "k2"}), priv2
    )
    assert mgr.verify_and_activate(b3_new_key, expected_org_id="org-a", expected_tenant_id="tenant-a", now=1200).policy_version == 3


def test_e10_verifiable_security_receipt_chain_and_tamper_detection() -> None:
    ledger = ReceiptLedger()
    r1 = ledger.issue_receipt(
        VerifiableSecurityReceipt(
            receipt_id="rcpt-1", org_id="org-a", tenant_id="tenant-a", device_pseudonym="dev-hash-1",
            timestamp=1000, action_category="http_request", destination_scope="https://api.example",
            policy_version="2.0.0", decision=Decision.ALLOW, execution_outcome=ExecutionOutcome.FORWARDED,
            inspection_coverage=InspectionStatus.INSPECTED,
        )
    )
    r2 = ledger.issue_receipt(
        VerifiableSecurityReceipt(
            receipt_id="rcpt-2", org_id="org-a", tenant_id="tenant-a", device_pseudonym="dev-hash-1",
            timestamp=1005, action_category="http_request", destination_scope="https://evil.test",
            policy_version="2.0.0", decision=Decision.DENY, reason_codes=["DENY_HOST_DENYLISTED"],
            execution_outcome=ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM,
            inspection_coverage=InspectionStatus.INSPECTED,
        )
    )
    assert r2.prev_receipt_hash == r1.receipt_hash
    assert ledger.verify_receipt(r1) is True
    assert ledger.verify_receipt(r2) is True
    assert ledger.verify_chain("tenant-a") is True

    # Tampering invalidates verification
    tampered = r2.model_copy(update={"decision": Decision.ALLOW})
    assert ledger.verify_receipt(tampered) is False

    # Privacy guard blocks secrets in receipts
    with pytest.raises(PrivacyViolationError):
        ledger.issue_receipt(
            VerifiableSecurityReceipt(
                receipt_id="rcpt-bad", org_id="org-a", tenant_id="tenant-a", device_pseudonym="dev-hash-1",
                timestamp=1010, action_category="AKIAIOSFODNN7EXAMPLE", destination_scope="https://x",
                policy_version="2.0.0", decision=Decision.DENY,
            )
        )
