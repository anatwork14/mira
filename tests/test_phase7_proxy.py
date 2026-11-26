"""Phase 7 unit & concurrency tests (A01, A02, A04, A05, A06, A10)."""
from __future__ import annotations

import concurrent.futures
from pathlib import Path

import pytest

from mira.contracts import (
    AgentPrincipal,
    DataClass,
    Decision,
    IntentAlignmentLabel,
    IntentAssessment,
    ResourceBudget,
    TaskLifecycleState,
    TaskManifest,
)
from mira.policy.agent_policy import AgentPolicyEngine
from mira.policy.budgets import ResourceBudgetEngine
from mira.policy.ifc import InformationFlowController
from mira.policy.task_manifest import ManifestError, TaskLifecycleManager
from mira.proxy.agent_auth import AgentAuthManager, sanitize_headers_for_telemetry


def _base_manifest(task_id: str = "task-1", agent_id: str = "agent-1", now: int = 1000) -> TaskManifest:
    return TaskManifest(
        manifest_id=f"mf-{task_id}",
        task_id=task_id,
        agent_id=agent_id,
        owner_id="owner-1",
        objective_summary="Fetch public docs",
        allowed_domains=["api.example.test"],
        allowed_origins=["https://api.example.test"],
        allowed_methods=["GET", "POST"],
        allowed_tools=["http_fetch"],
        allowed_actions=["read", "write"],
        max_data_class=DataClass.INTERNAL,
        budget=ResourceBudget(max_requests=5, max_bytes_out=4096, max_external_calls=5, max_writes=2, max_tool_calls=5, max_duration_seconds=300),
        issued_at=now,
        expires_at=now + 300,
    )


def test_a01_agent_auth_hmac_replay_skew_revocation_and_header_sanitization(tmp_path: Path) -> None:
    with AgentAuthManager(tmp_path / "auth.db", max_skew_seconds=30, nonce_ttl_seconds=120) as auth:
        principal, secret = auth.register_agent(
            AgentPrincipal(agent_id="agent-1", display_name="Worker 1"),
            now=1000,
        )
        assert principal.key_id
        # Secret never stored in AgentPrincipal JSON
        assert secret not in principal.model_dump_json()

        hdrs = auth.sign_request(
            agent_id="agent-1",
            task_id="task-1",
            method="GET",
            target="https://api.example.test/data",
            timestamp=1005,
            nonce="nonce-001",
            secret=secret,
        )
        # Telemetry sanitizer strips all auth headers
        sanitized = sanitize_headers_for_telemetry({**hdrs, "Content-Type": "application/json"})
        assert "X-MIRA-Agent-Signature" not in sanitized
        assert "Content-Type" in sanitized

        # 1. Valid request succeeds
        r1 = auth.verify_request(hdrs, method="GET", target="https://api.example.test/data", now=1010)
        assert r1.ok is True
        assert r1.agent_id == "agent-1"

        # 2. Replay of exact same nonce is rejected
        r2 = auth.verify_request(hdrs, method="GET", target="https://api.example.test/data", now=1011)
        assert r2.ok is False
        assert r2.reason_code == "AUTH_NONCE_REPLAY"

        # 3. Timestamp skew rejected
        skew_hdrs = auth.sign_request(
            agent_id="agent-1", task_id="task-1", method="GET", target="https://api.example.test/data",
            timestamp=900, nonce="nonce-002", secret=secret,
        )
        r3 = auth.verify_request(skew_hdrs, method="GET", target="https://api.example.test/data", now=1010)
        assert r3.ok is False
        assert r3.reason_code == "AUTH_TIMESTAMP_SKEW"

        # 4. Revoked agent rejected
        auth.revoke_agent("agent-1")
        fresh_hdrs = auth.sign_request(
            agent_id="agent-1", task_id="task-1", method="GET", target="https://api.example.test/data",
            timestamp=1012, nonce="nonce-003", secret=secret,
        )
        r4 = auth.verify_request(fresh_hdrs, method="GET", target="https://api.example.test/data", now=1012)
        assert r4.ok is False
        assert r4.reason_code == "AUTH_AGENT_REVOKED"


def test_a02_a10_manifest_lifecycle_and_strict_delegation_attenuation(tmp_path: Path) -> None:
    with TaskLifecycleManager(tmp_path / "manifests.db", signing_secret="mf-secret", max_delegation_depth=2) as mgr:
        parent = mgr.create_manifest(_base_manifest("task-parent", "agent-1", now=1000), now=1000)
        assert mgr.verify_manifest(parent) is True
        assert parent.state == TaskLifecycleState.CREATED

        active_parent = mgr.transition_state("task-parent", TaskLifecycleState.ACTIVE, now=1001)
        assert active_parent.state == TaskLifecycleState.ACTIVE

        # Valid attenuated child succeeds
        child_ok = _base_manifest("task-child-ok", "agent-2", now=1002).model_copy(
            update={
                "parent_task_id": "task-parent",
                "delegation_depth": 1,
                "allowed_methods": ["GET"],
                "allowed_actions": ["read"],
                "max_data_class": DataClass.PUBLIC,
                "budget": ResourceBudget(max_requests=2, max_bytes_out=1024, max_external_calls=2, max_writes=0, max_tool_calls=2, max_duration_seconds=100),
                "expires_at": 1100,
            }
        )
        created_child = mgr.create_manifest(child_ok, now=1002)
        assert mgr.verify_manifest(created_child) is True

        # Child exceeding parent budget -> rejected
        child_bad_budget = child_ok.model_copy(
            update={"manifest_id": "mf-bad1", "task_id": "task-bad-budget", "budget": ResourceBudget(max_requests=99)}
        )
        with pytest.raises(ManifestError):
            mgr.create_manifest(child_bad_budget, now=1003)

        # Child exceeding parent data class -> rejected
        child_bad_dc = child_ok.model_copy(
            update={"manifest_id": "mf-bad2", "task_id": "task-bad-dc", "max_data_class": DataClass.SECRET}
        )
        with pytest.raises(ManifestError):
            mgr.create_manifest(child_bad_dc, now=1003)

        # Terminal state cannot reactivate
        mgr.transition_state("task-parent", TaskLifecycleState.REVOKED, now=1005)
        with pytest.raises(ManifestError):
            mgr.transition_state("task-parent", TaskLifecycleState.ACTIVE, now=1006)


def test_a05_concurrent_budget_overspend_prevention(tmp_path: Path) -> None:
    budget = ResourceBudget(max_requests=5, max_bytes_out=1000, max_external_calls=5, max_writes=5, max_tool_calls=5, max_duration_seconds=300)
    with ResourceBudgetEngine(tmp_path / "budgets.db") as engine:
        def try_reserve(_i: int) -> str:
            r = engine.reserve(
                task_id="task-conc",
                agent_id="agent-1",
                budget=budget,
                requests=1,
                bytes_out=100,
                task_issued_at=1000,
                now=1010,
            )
            return r.status

        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
            statuses = list(ex.map(try_reserve, range(20)))

        assert statuses.count("RESERVED") == 5
        assert statuses.count("DENIED") == 15
        usage = engine.get_usage("task-conc")
        assert usage.reserved_requests == 5
        assert usage.reserved_bytes_out == 500


def test_a06_ifc_and_a04_agent_policy_advisory_intent(tmp_path: Path) -> None:
    with (
        AgentAuthManager(tmp_path / "a.db") as auth,
        TaskLifecycleManager(tmp_path / "m.db", signing_secret="s") as lifecycle,
        ResourceBudgetEngine(tmp_path / "b.db") as budgets,
    ):
        _, secret = auth.register_agent(AgentPrincipal(agent_id="agent-1"), now=1000)
        lifecycle.create_manifest(_base_manifest("task-1", "agent-1", now=1000), now=1000)
        lifecycle.transition_state("task-1", TaskLifecycleState.ACTIVE, now=1001)

        engine = AgentPolicyEngine(auth_manager=auth, lifecycle_manager=lifecycle, budget_engine=budgets)

        # 1. Clean authorized request -> ALLOW + RESERVED
        h1 = auth.sign_request(agent_id="agent-1", task_id="task-1", method="GET", target="https://api.example.test/ok", timestamp=1010, nonce="n1", secret=secret)
        d1, res1 = engine.evaluate(headers=h1, method="GET", url="https://api.example.test/ok", data_class=DataClass.PUBLIC, now=1010)
        assert d1.decision == Decision.ALLOW
        assert res1 is not None and res1.status == "RESERVED"

        # 2. IFC blocks outbound secret even if IntentAssessment claims CONSISTENT
        consistent_intent = IntentAssessment(task_id="task-1", agent_id="agent-1", alignment=IntentAlignmentLabel.CONSISTENT, confidence=0.99)
        h2 = auth.sign_request(agent_id="agent-1", task_id="task-1", method="POST", target="https://api.example.test/upload", timestamp=1011, nonce="n2", secret=secret)
        d2, res2 = engine.evaluate(
            headers=h2,
            method="POST",
            url="https://api.example.test/upload",
            action="write",
            data_class=DataClass.INTERNAL,
            content_text="aws=AKIAIOSFODNN7EXAMPLE",
            intent_assessment=consistent_intent,
            now=1011,
        )
        assert d2.decision == Decision.DENY
        assert res2 is None

        # 3. Advisory INCONSISTENT intent escalates otherwise clean request to WARN (holds)
        inconsistent_intent = IntentAssessment(task_id="task-1", agent_id="agent-1", alignment=IntentAlignmentLabel.INCONSISTENT, confidence=0.9)
        h3 = auth.sign_request(agent_id="agent-1", task_id="task-1", method="GET", target="https://api.example.test/ok", timestamp=1012, nonce="n3", secret=secret)
        d3, res3 = engine.evaluate(
            headers=h3,
            method="GET",
            url="https://api.example.test/ok",
            data_class=DataClass.PUBLIC,
            intent_assessment=inconsistent_intent,
            now=1012,
        )
        assert d3.decision == Decision.WARN
        assert d3.requires_hold is True
        assert res3 is None


def test_p1_regressions_all_six_findings(tmp_path: Path) -> None:
    # P1 #1: Empty child allowlists cannot bypass parent restrictions
    with TaskLifecycleManager(tmp_path / "m1.db", signing_secret="s1") as lm:
        lm.create_manifest(_base_manifest("p1", "agent-1", now=1000), now=1000)
        lm.transition_state("p1", TaskLifecycleState.ACTIVE, now=1001)
        bad_child = _base_manifest("c1", "agent-2", now=1002).model_copy(
            update={"parent_task_id": "p1", "delegation_depth": 1, "allowed_domains": []}
        )
        with pytest.raises(ManifestError):
            lm.create_manifest(bad_child, now=1002)

    # P1 #2: Revoking parent cascades to child AND blocks child authorization
    with (
        AgentAuthManager(tmp_path / "a2.db") as auth,
        TaskLifecycleManager(tmp_path / "m2.db", signing_secret="s2") as lm,
        ResourceBudgetEngine(tmp_path / "b2.db") as budgets,
    ):
        _, sec2 = auth.register_agent(AgentPrincipal(agent_id="agent-2"), now=1000)
        lm.create_manifest(_base_manifest("p2", "agent-1", now=1000), now=1000)
        lm.transition_state("p2", TaskLifecycleState.ACTIVE, now=1001)
        child = _base_manifest("c2", "agent-2", now=1002).model_copy(
            update={"parent_task_id": "p2", "delegation_depth": 1, "expires_at": 1250}
        )
        lm.create_manifest(child, now=1002)
        lm.transition_state("c2", TaskLifecycleState.ACTIVE, now=1003)
        lm.transition_state("p2", TaskLifecycleState.REVOKED, now=1004)
        assert lm.get_manifest("c2", now=1005).state == TaskLifecycleState.REVOKED
        eng = AgentPolicyEngine(auth_manager=auth, lifecycle_manager=lm, budget_engine=budgets)
        hdrs = auth.sign_request(agent_id="agent-2", task_id="c2", method="GET", target="https://api.example.test/ok", timestamp=1005, nonce="n-rev", secret=sec2)
        dec, res = eng.evaluate(headers=hdrs, method="GET", url="https://api.example.test/ok", data_class=DataClass.PUBLIC, now=1005)
        assert dec.decision == Decision.DENY
        assert res is None

    # P1 #3 & #4: Negative reserve/commit, over-reservation commit, and max_bytes_in enforced
    with ResourceBudgetEngine(tmp_path / "b3.db") as budgets:
        b = ResourceBudget(max_requests=5, max_bytes_out=100, max_bytes_in=50)
        with pytest.raises(ValueError):
            budgets.reserve(task_id="t", agent_id="a", budget=b, requests=-1, now=1000)
        r = budgets.reserve(task_id="t", agent_id="a", budget=b, requests=1, bytes_out=20, now=1000)
        with pytest.raises(ValueError):
            budgets.commit(r.reservation_id, actual_bytes_out=-5, now=1001)
        with pytest.raises(ValueError):
            budgets.commit(r.reservation_id, actual_bytes_out=50, now=1001)  # exceeds reserved 20
        with pytest.raises(ValueError):
            budgets.commit(r.reservation_id, actual_bytes_out=10, bytes_in=100, now=1001)  # exceeds max_bytes_in 50

    # P1 #5: Nonce retained at least until request_ts + max_skew_seconds
    with AgentAuthManager(tmp_path / "a5.db", max_skew_seconds=60, nonce_ttl_seconds=1) as auth:
        _, sec = auth.register_agent(AgentPrincipal(agent_id="a5"), now=1000)
        hdrs = auth.sign_request(agent_id="a5", task_id="t5", method="GET", target="https://api.example.test/ok", timestamp=1000, nonce="n-skew", secret=sec)
        assert auth.verify_request(hdrs, method="GET", target="https://api.example.test/ok", now=1000).ok is True
        # 10s later (> nonce_ttl_seconds=1, still within max_skew_seconds=60) MUST still be rejected as replay
        r_replay = auth.verify_request(hdrs, method="GET", target="https://api.example.test/ok", now=1010)
        assert r_replay.ok is False
        assert r_replay.reason_code == "AUTH_NONCE_REPLAY"

    # P1 #6: CONFIDENTIAL and SECRET markers never lower/bypass UNKNOWN hold
    ifc = InformationFlowController()
    mf = _base_manifest("t6", "a6", now=1000).model_copy(update={"max_data_class": DataClass.CONFIDENTIAL})
    res_ifc = ifc.evaluate(
        manifest=mf,
        target_host="api.example.test",
        declared_class=DataClass.UNKNOWN,
        content_text="CONFIDENTIAL report",
    )
    assert res_ifc.effective_data_class == DataClass.UNKNOWN
    assert res_ifc.decision == Decision.WARN

    mf_secret = _base_manifest("t6s", "a6", now=1000).model_copy(update={"max_data_class": DataClass.SECRET})
    res_ifc_secret = ifc.evaluate(
        manifest=mf_secret,
        target_host="api.example.test",
        declared_class=DataClass.UNKNOWN,
        content_text="TOP SECRET AKIAIOSFODNN7EXAMPLE",
    )
    assert res_ifc_secret.decision == Decision.WARN
    assert "IFC_DATA_CLASS_UNKNOWN_HOLD" in res_ifc_secret.reason_codes

    # P1 #7: Legacy budget DB without max_bytes_in column migrates cleanly preserving usage
    import sqlite3

    legacy_db = tmp_path / "legacy_budgets.db"
    conn = sqlite3.connect(str(legacy_db))
    conn.executescript(
        """
        CREATE TABLE budget_usage (
            task_id TEXT PRIMARY KEY,
            requests_used INTEGER NOT NULL DEFAULT 0,
            bytes_out_used INTEGER NOT NULL DEFAULT 0,
            bytes_in_used INTEGER NOT NULL DEFAULT 0,
            external_calls_used INTEGER NOT NULL DEFAULT 0,
            writes_used INTEGER NOT NULL DEFAULT 0,
            tool_calls_used INTEGER NOT NULL DEFAULT 0,
            reserved_requests INTEGER NOT NULL DEFAULT 0,
            reserved_bytes_out INTEGER NOT NULL DEFAULT 0,
            reserved_external_calls INTEGER NOT NULL DEFAULT 0,
            reserved_writes INTEGER NOT NULL DEFAULT 0,
            reserved_tool_calls INTEGER NOT NULL DEFAULT 0,
            updated_at INTEGER NOT NULL DEFAULT 0
        );
        INSERT INTO budget_usage (task_id, requests_used, updated_at) VALUES ('legacy-task', 3, 1000);
        """
    )
    conn.commit()
    conn.close()
    with ResourceBudgetEngine(legacy_db) as migrated:
        assert migrated.get_usage("legacy-task").requests_used == 3
        r_mig = migrated.reserve(
            task_id="legacy-task",
            agent_id="a1",
            budget=ResourceBudget(max_requests=5, max_bytes_in=50),
            requests=1,
            now=1005,
        )
        assert r_mig.status == "RESERVED"
        with pytest.raises(ValueError):
            migrated.commit(r_mig.reservation_id, bytes_in=100, now=1006)

