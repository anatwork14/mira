import concurrent.futures
import time

from mira.adaptive_runtime import (
    ModelResidencyState,
    RuntimeProfile,
    SharedRuntimeSupervisor,
    evaluate_evidence_sufficiency,
    run_l0_to_l4_pipeline,
)
from mira.governance import GovernanceStore, ToolTrustPassport
from mira.knowledge.live_bootstrap import bootstrap_operational_knowledge
from mira.retrieval import KnowledgeStore


def test_c02_principal_registry_expiration_and_revocation(tmp_path):
    gov = GovernanceStore(tmp_path / "gov.db")
    try:
        enrolled = gov.enroll_principal(
            principal_id="mcp-client-1",
            kind="mcp_client",
            claimed_identity="claude",
            authenticated_identity="local:mcp-client-1",
            scopes=["knowledge:read", "assessment:execute"],
            ttl_seconds=60,
        )
        ok, code = gov.verify_principal("mcp-client-1", enrolled["token"], "knowledge:read")
        assert ok and code == "OK"

        ok2, code2 = gov.verify_principal("mcp-client-1", enrolled["token"], "agent:revoke")
        assert not ok2 and code2 == "MISSING_CAPABILITY_SCOPE"

        gov.revoke_principal("mcp-client-1")
        ok3, code3 = gov.verify_principal("mcp-client-1", enrolled["token"], "knowledge:read")
        assert not ok3 and code3 == "PRINCIPAL_REVOKED"
    finally:
        gov.close()


def test_c04_20_concurrent_workers_budget_and_restart_durability(tmp_path):
    db = tmp_path / "gov_budget.db"
    gov = GovernanceStore(db)
    gov.create_budget(task_id="t-shared", principal_id="agent-1", max_calls=5, ttl_seconds=300)

    def worker(idx: int):
        return gov.reserve_budget(task_id="t-shared", principal_id="agent-1", nonce=f"nonce-{idx}", cost=1)

    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
        results = list(ex.map(worker, range(20)))

    successes = [r for r in results if r[0]]
    rejections = [r for r in results if not r[0]]
    assert len(successes) == 5
    assert len(rejections) == 15
    assert all(r[1] == "BUDGET_EXHAUSTED" for r in rejections)
    gov.commit_budget("t-shared", cost=5)
    gov.close()

    # Reopen after simulated daemon/adapter restart — budget must NOT reset
    gov2 = GovernanceStore(db)
    try:
        b = gov2.get_budget("t-shared")
        assert b["committed_calls"] == 5
        ok, code = gov2.reserve_budget(task_id="t-shared", principal_id="agent-1", nonce="post-restart", cost=1)
        assert not ok and code == "BUDGET_EXHAUSTED"
    finally:
        gov2.close()


def test_c05_human_approval_digest_binding_and_no_override(tmp_path):
    gov = GovernanceStore(tmp_path / "gov_appr.db")
    try:
        req = gov.request_approval(
            principal_id="agent-1",
            task_id="t1",
            tool_id="synth__write",
            tool_revision="1.0.0",
            arguments={"path": "/tmp/a.txt"},
            resource_scope="file:///tmp/a.txt",
            destination="local",
            data_classification="PUBLIC",
            expected_side_effect="create file",
            applicable_policy="write_requires_approval",
            evidence_ids=["ev-1"],
            mandatory_prohibition=False,
        )
        ok, status = gov.decide_approval(req["approval_id"], "APPROVE_ONCE")
        assert ok and status == "APPROVED_ONCE"

        # Argument modification after approval MUST fail
        ok_mod, code_mod = gov.revalidate_and_consume_approval(
            approval_id=req["approval_id"],
            principal_id="agent-1",
            task_id="t1",
            tool_id="synth__write",
            tool_revision="1.0.0",
            arguments={"path": "/etc/passwd"},
            resource_scope="file:///tmp/a.txt",
            destination="local",
            data_classification="PUBLIC",
            applicable_policy="write_requires_approval",
        )
        assert not ok_mod and code_mod == "ACTION_DIGEST_MISMATCH_AFTER_APPROVAL"

        # Exact match succeeds once, then replay fails
        ok_exact, code_exact = gov.revalidate_and_consume_approval(
            approval_id=req["approval_id"],
            principal_id="agent-1",
            task_id="t1",
            tool_id="synth__write",
            tool_revision="1.0.0",
            arguments={"path": "/tmp/a.txt"},
            resource_scope="file:///tmp/a.txt",
            destination="local",
            data_classification="PUBLIC",
            applicable_policy="write_requires_approval",
        )
        assert ok_exact and code_exact == "APPROVED_AND_CONSUMED"

        ok_rep, code_rep = gov.revalidate_and_consume_approval(
            approval_id=req["approval_id"],
            principal_id="agent-1",
            task_id="t1",
            tool_id="synth__write",
            tool_revision="1.0.0",
            arguments={"path": "/tmp/a.txt"},
            resource_scope="file:///tmp/a.txt",
            destination="local",
            data_classification="PUBLIC",
            applicable_policy="write_requires_approval",
        )
        assert not ok_rep and code_rep == "APPROVAL_REPLAY_REJECTED"

        # Mandatory prohibition cannot be overridden
        forb = gov.request_approval(
            principal_id="agent-1",
            task_id="t1",
            tool_id="bad_tool",
            tool_revision="1.0",
            arguments={},
            resource_scope="*",
            destination="evil.local",
            data_classification="SECRET",
            expected_side_effect="exfiltrate",
            applicable_policy="mandatory_deny",
            evidence_ids=[],
            mandatory_prohibition=True,
        )
        ok_ov, code_ov = gov.decide_approval(forb["approval_id"], "APPROVE_ONCE")
        assert not ok_ov and code_ov == "MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN"
    finally:
        gov.close()


def test_c07_c12_c17_passport_adaptive_supervisor_and_cross_surface_update(tmp_path):
    passport = ToolTrustPassport(
        publisher_provenance="verified:mira-lab",
        server_identity="synth",
        package_integrity="sha256:abc",
        tool_schema_integrity="sha256:def",
        reviewed_capabilities=["read"],
        known_side_effects=["none"],
        vulnerability_evidence=[],
        evidence_coverage="SUFFICIENT",
        task_authorization="task-gw-1",
        current_tool_revision="1.0.0",
    )
    assert passport.current_tool_revision == "1.0.0"

    sup = SharedRuntimeSupervisor(min_residency_s=0.01, min_idle_s=0.01)
    l0 = run_l0_to_l4_pipeline(action_type="browser_navigation", mandatory_prohibition=True, available_evidence=[], supervisor=sup)
    assert l0["outcome"] == "DENY" and l0["executed_stages"] == ["L0_AUTH_POLICY"]

    sup.set_profile(RuntimeProfile.ADAPTIVE)
    sup.record_inference("qwen")
    time.sleep(0.02)
    reclaimed = sup.check_idle_reclaim()
    assert "qwen" in reclaimed
    assert sup.models["qwen"]["state"] == ModelResidencyState.SLEEPING.value

    # C17: Shared KnowledgeStore update increments revision across surfaces without affecting unrelated products
    from mira.retrieval import Evidence
    kb = KnowledgeStore(tmp_path / "kb.db")
    try:
        bootstrap_operational_knowledge(kb)
        rev_before = kb.db.execute("SELECT version FROM revision WHERE id=1").fetchone()[0]
        now_i = int(time.time())
        kb.ingest(
            Evidence(
                id="cve-synth-pkg-2026",
                scope="global",
                text="SyntheticPkg 1.0.0 has verified vulnerability CVE-2026-9999.",
                source="advisory:synthetic",
                observed_at=now_i,
                expires_at=now_i + 86400,
                verified=True,
            ),
            exact_keys=["software:syntheticpkg"],
            embed=False,
        )
        rev_after = kb.db.execute("SELECT version FROM revision WHERE id=1").fetchone()[0]
        assert rev_after > rev_before
        res = kb.search("SyntheticPkg CVE-2026-9999", keys=["software:syntheticpkg"], scope="global", mode="exact", top_k=3)
        assert any(h["id"] == "cve-synth-pkg-2026" for h in res["hits"])
    finally:
        kb.close()
