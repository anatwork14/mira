"""Controlled MCP JSON-RPC 2.0 Adapter for MIRA Phase 7 (A08)."""
from __future__ import annotations

import time
import uuid
from typing import Any, Callable, Optional

from mira.contracts import (
    DataClass,
    Decision,
    TaskManifest,
    ToolActionReceipt,
    ToolActionRequest,
)


class ControlledMCPAdapter:
    """Mediates MCP `tools/list` and `tools/call` against TaskManifest and MIRA policy."""

    def __init__(
        self,
        manifest: TaskManifest,
        tool_handlers: dict[str, Callable[[dict[str, Any]], Any]],
        policy_evaluator: Optional[Callable[[ToolActionRequest], ToolActionReceipt]] = None,
    ) -> None:
        self.manifest = manifest
        self._tool_handlers = dict(tool_handlers)
        self._policy_evaluator = policy_evaluator

    def list_tools(self) -> list[str]:
        """Return only registered tools permitted by the active TaskManifest."""
        allowed = set(self.manifest.allowed_tools)
        return sorted(name for name in self._tool_handlers if name in allowed)

    def handle_jsonrpc(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Handle a JSON-RPC 2.0 MCP request (`tools/list` or `tools/call`) fail-closed."""
        rpc_id = payload.get("id")
        method = str(payload.get("method", ""))
        params = payload.get("params") or {}

        if method == "tools/list":
            tools = [{"name": name} for name in self.list_tools()]
            return {"jsonrpc": "2.0", "id": rpc_id, "result": {"tools": tools}}

        if method != "tools/call":
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "error": {"code": -32601, "message": f"Unsupported MCP method: {method}"},
            }

        tool_name = str(params.get("name", ""))
        arguments = params.get("arguments") or {}
        if tool_name not in self._tool_handlers:
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "error": {"code": -32602, "message": f"Unknown tool: {tool_name}"},
            }

        req = ToolActionRequest(
            request_id=f"mcp-{uuid.uuid4().hex[:12]}",
            agent_id=self.manifest.agent_id,
            task_id=self.manifest.task_id,
            tool_name=tool_name,
            action=str(params.get("action", "invoke")),
            target_host=str(params.get("target_host", "")),
            target_path=str(params.get("target_path", "/")),
            http_method=str(params.get("http_method", "POST")),
            data_class=DataClass(params.get("data_class", DataClass.UNKNOWN.value)),
            estimated_bytes_out=int(params.get("estimated_bytes_out", 0)),
            is_write=bool(params.get("is_write", False)),
            is_external=bool(params.get("is_external", False)),
            parameters_summary={
                str(k): str(v)[:64]
                for k, v in arguments.items()
                if "secret" not in str(k).lower() and "token" not in str(k).lower()
            },
        )

        if self._policy_evaluator is None:
            receipt = ToolActionReceipt(
                receipt_id=f"trcpt-{uuid.uuid4().hex[:12]}",
                request_id=req.request_id,
                task_id=req.task_id,
                agent_id=req.agent_id,
                tool_name=req.tool_name,
                decision=Decision.DENY,
                executed=False,
                blocked=True,
                reason_codes=["NO_POLICY_EVALUATOR_FAIL_CLOSED"],
                data_class=req.data_class,
                timestamp=int(time.time()),
            )
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "error": {
                    "code": -32003,
                    "message": "Tool call denied by MIRA policy",
                    "data": receipt.model_dump(mode="json"),
                },
            }

        receipt = self._policy_evaluator(req)
        if receipt.decision != Decision.ALLOW:
            blocked_receipt = receipt.model_copy(
                update={"executed": False, "blocked": True}
            )
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "error": {
                    "code": -32003,
                    "message": f"Tool call blocked ({blocked_receipt.decision.value})",
                    "data": blocked_receipt.model_dump(mode="json"),
                },
            }

        output = self._tool_handlers[tool_name](arguments)
        executed_receipt = receipt.model_copy(
            update={"executed": True, "blocked": False}
        )
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "result": {
                "content": output,
                "mira_receipt": executed_receipt.model_dump(mode="json"),
            },
        }
