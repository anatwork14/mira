"""Tests for Phase 9 Central Policy (E04), Software Governance (E07), and Enterprise Hub (E11)."""
from fastapi.testclient import TestClient

from mira.contracts import ApprovalState, PolicyScopeLevel
from mira.dashboard.app import DashboardState, create_app
from mira.enterprise.central_policy import CentralPolicyManager
from mira.enterprise.software_governance import SoftwareGovernanceWorkflow


def test_e04_hierarchical_policy_floor_never_weakens(tmp_path):
    mgr = CentralPolicyManager(tmp_path / "policies.db")
    p_global = mgr.create_draft(
        org_id="org-1",
        tenant_id="t-1",
        scope_level=PolicyScopeLevel.GLOBAL_FLOOR,
        denylisted_hosts=["evil.local"],
        blocked_software=["sw:bad-tool"],
        enforce_allowlist=True,
        allowlisted_hosts=["safe.local", "docs.local"],
        created_by="sec-admin",
    )
    mgr.activate_policy(p_global.policy_id, approved_by="ciso", tenant_id="t-1")

    # Lower dept scope tries to allow evil.local & turn off enforce_allowlist
    p_dept = mgr.create_draft(
        org_id="org-1",
        tenant_id="t-1",
        scope_level=PolicyScopeLevel.DEPARTMENT,
        scope_target="eng",
        enforce_allowlist=False,
        allowlisted_hosts=["evil.local", "docs.local"],
        approved_software=["sw:bad-tool", "sw:demo-cli"],
        created_by="dept-admin",
    )
    mgr.activate_policy(p_dept.policy_id, approved_by="sec-admin", tenant_id="t-1")

    eff = mgr.resolve_effective_policy(tenant_id="t-1", dept_id="eng")
    assert "evil.local" in eff["denylisted_hosts"]
    assert "evil.local" not in eff["allowlisted_hosts"]
    assert eff["enforce_allowlist"] is True
    assert "sw:bad-tool" in eff["blocked_software"]
    assert "sw:bad-tool" not in eff["approved_software"]
    mgr.close()


def test_e07_software_governance_human_only_approval(tmp_path):
    wf = SoftwareGovernanceWorkflow(tmp_path / "approvals.db")
    req = wf.submit_request(
        org_id="org-1",
        tenant_id="t-1",
        dept_id="eng",
        software_id="sw:demo-cli",
        requested_version="1.2.4",
        ai_advisory_summary="Qwen summary: official source, no known CVE",
        now=100,
    )
    # Qwen cannot approve
    try:
        wf.decide(req.approval_id, tenant_id="t-1", reviewer="qwen", decision=ApprovalState.APPROVED)
        assert False, "Expected ValueError when AI attempts approval"
    except ValueError:
        pass

    wf.decide(req.approval_id, tenant_id="t-1", reviewer="sec-reviewer", decision=ApprovalState.APPROVED, exception_expires_at=500, now=110)
    assert wf.is_authorized(tenant_id="t-1", dept_id="eng", software_id="sw:demo-cli", version="1.2.4", now=200) is True
    assert wf.is_authorized(tenant_id="t-1", dept_id="eng", software_id="sw:demo-cli", version="1.2.4", now=600) is False
    wf.close()


def test_e11_enterprise_hub_route():
    client = TestClient(create_app(DashboardState()))
    res = client.get("/enterprise")
    assert res.status_code == 200
    assert "MIRA Enterprise Intelligence Hub" in res.text
    for ws in ["Overview", "Asset &amp; Software", "Security Inbox", "Agent Assurance", "Governance", "Operations"]:
        assert ws in res.text
