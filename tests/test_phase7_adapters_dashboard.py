"""Tests for Phase 7 Controlled Agent/MCP Adapters (A08) and Dashboard Agent Assurance (A09)."""
from fastapi.testclient import TestClient

from mira.adapters import ControlledAgentAdapter, ControlledMCPAdapter
from mira.contracts import (
    DataClass,
    Decision,
    TaskLifecycleState,
    TaskManifest,
    ToolActionReceipt,
    ToolActionRequest,
)
from mira.dashboard.app import DashboardState, create_app


def _make_manifest() -> TaskManifest:
    return TaskManifest(
        manifest_id="man-1",
        task_id="task-1",
        agent_id="agent-researcher",
        owner_id="user-1",
        objective_summary="Fetch public docs",
        allowed_domains=["docs.local"],
        allowed_methods=["GET"],
        allowed_tools=["http_fetch"],
        allowed_actions=["read"],
        max_data_class=DataClass.INTERNAL,
        issued_at=100,
        expires_at=9999999999,
        state=TaskLifecycleState.ACTIVE,
        signature="sig",
    )


def test_agent_adapter_fail_closed_and_allow_receipt():
    called = []
    adapter_no_policy = ControlledAgentAdapter(
        agent_id="agent-researcher",
        secret="top-secret-key",
        task_id="task-1",
    )
    headers = adapter_no_policy.build_auth_headers("GET", "docs.local", "/guide", timestamp=12345, nonce="abc")
    assert headers["X-MIRA-Agent-Id"] == "agent-researcher"
    assert "top-secret-key" not in str(headers)

    receipt, result = adapter_no_policy.execute_tool_action(
        tool_name="http_fetch",
        executor=lambda req: called.append(req.tool_name) or "ok",
    )
    assert receipt.decision == Decision.DENY
    assert receipt.blocked is True
    assert receipt.executed is False
    assert result is None
    assert called == []

    def allow_eval(req: ToolActionRequest) -> ToolActionReceipt:
        return ToolActionReceipt(
            receipt_id="rcpt-1",
            request_id=req.request_id,
            task_id=req.task_id,
            agent_id=req.agent_id,
            tool_name=req.tool_name,
            decision=Decision.ALLOW,
            data_class=req.data_class,
            timestamp=12345,
        )

    adapter = ControlledAgentAdapter(
        agent_id="agent-researcher",
        secret="top-secret-key",
        task_id="task-1",
        policy_evaluator=allow_eval,
    )
    receipt2, result2 = adapter.execute_tool_action(
        tool_name="http_fetch",
        executor=lambda req: called.append(req.tool_name) or {"status": 200},
        target_host="docs.local",
        data_class=DataClass.PUBLIC,
    )
    assert receipt2.decision == Decision.ALLOW
    assert receipt2.executed is True
    assert receipt2.blocked is False
    assert result2 == {"status": 200}
    assert called == ["http_fetch"]


def test_mcp_adapter_lists_only_manifest_tools_and_blocks_warn():
    manifest = _make_manifest()
    invoked = []
    handlers = {
        "http_fetch": lambda args: invoked.append(("http_fetch", args)) or "fetched",
        "shell_exec": lambda args: invoked.append(("shell_exec", args)) or "pwned",
    }

    def policy_eval(req: ToolActionRequest) -> ToolActionReceipt:
        dec = Decision.ALLOW if req.tool_name == "http_fetch" else Decision.WARN
        return ToolActionReceipt(
            receipt_id="rcpt-mcp",
            request_id=req.request_id,
            task_id=req.task_id,
            agent_id=req.agent_id,
            tool_name=req.tool_name,
            decision=dec,
            reason_codes=[] if dec == Decision.ALLOW else ["TOOL_NOT_IN_MANIFEST"],
            timestamp=123,
        )

    mcp = ControlledMCPAdapter(manifest=manifest, tool_handlers=handlers, policy_evaluator=policy_eval)
    listed = mcp.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert listed["result"]["tools"] == [{"name": "http_fetch"}]

    blocked = mcp.handle_jsonrpc(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "shell_exec", "arguments": {"cmd": "id"}}}
    )
    assert "error" in blocked
    assert blocked["error"]["data"]["blocked"] is True
    assert invoked == []

    allowed = mcp.handle_jsonrpc(
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "http_fetch", "arguments": {"url": "https://docs.local"}}}
    )
    assert allowed["result"]["content"] == "fetched"
    assert allowed["result"]["mira_receipt"]["executed"] is True


def test_dashboard_agent_assurance_endpoints():
    revoked_calls = []
    state = DashboardState(
        get_agents=lambda: [{"agent_id": "agent-researcher", "trust_tier": "STANDARD", "status": "ACTIVE"}],
        get_tasks=lambda: [{"task_id": "task-1", "agent_id": "agent-researcher", "state": "ACTIVE"}],
        revoke_task=lambda task_id, reason: (
            revoked_calls.append((task_id, reason)) or {"found": True, "task_id": task_id, "state": "REVOKED"}
        ),
    )
    client = TestClient(create_app(state))
    assert client.get("/api/agents").json()["agents"][0]["agent_id"] == "agent-researcher"
    assert client.get("/api/tasks").json()["tasks"][0]["state"] == "ACTIVE"
    res = client.post("/api/tasks/task-1/revoke", json={"reason": "operator_stop"})
    assert res.status_code == 200
    assert res.json()["state"] == "REVOKED"
    assert revoked_calls == [("task-1", "operator_stop")]
