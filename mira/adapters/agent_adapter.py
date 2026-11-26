"""Controlled Agent Adapter for signed requests & fail-closed tool gating (A08)."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
import uuid
from typing import Callable, Optional

from mira.contracts import (
    DataClass,
    Decision,
    ToolActionReceipt,
    ToolActionRequest,
)


def compute_agent_signature(
    secret: str,
    agent_id: str,
    task_id: str,
    timestamp: str,
    nonce: str,
    method: str,
    target_host: str,
    target_path: str,
) -> str:
    """Compute canonical HMAC-SHA256 signature over agent request metadata."""
    canonical = "\n".join(
        [
            agent_id,
            task_id,
            timestamp,
            nonce,
            method.upper(),
            target_host.lower(),
            target_path or "/",
        ]
    )
    return hmac.new(
        secret.encode("utf-8"),
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


class ControlledAgentAdapter:
    """Wraps agent outbound HTTP/tool calls with MIRA auth headers and fail-closed gating."""

    def __init__(
        self,
        agent_id: str,
        secret: str,
        task_id: str,
        session_id: str = "",
        policy_evaluator: Optional[Callable[[ToolActionRequest], ToolActionReceipt]] = None,
    ) -> None:
        self.agent_id = agent_id
        self._secret = secret
        self.task_id = task_id
        self.session_id = session_id
        self._policy_evaluator = policy_evaluator

    def build_auth_headers(
        self,
        method: str,
        target_host: str,
        target_path: str = "/",
        timestamp: Optional[int] = None,
        nonce: Optional[str] = None,
    ) -> dict[str, str]:
        """Build signed MIRA agent authentication headers without exposing raw secret."""
        ts = str(timestamp if timestamp is not None else int(time.time()))
        nc = nonce or secrets.token_hex(12)
        sig = compute_agent_signature(
            secret=self._secret,
            agent_id=self.agent_id,
            task_id=self.task_id,
            timestamp=ts,
            nonce=nc,
            method=method,
            target_host=target_host,
            target_path=target_path,
        )
        return {
            "X-MIRA-Agent-Id": self.agent_id,
            "X-MIRA-Task-Id": self.task_id,
            "X-MIRA-Timestamp": ts,
            "X-MIRA-Nonce": nc,
            "X-MIRA-Agent-Signature": sig,
        }

    def execute_tool_action(
        self,
        tool_name: str,
        executor: Callable[[ToolActionRequest], object],
        action: str = "invoke",
        target_host: str = "",
        target_path: str = "/",
        http_method: str = "POST",
        data_class: DataClass = DataClass.UNKNOWN,
        estimated_bytes_out: int = 0,
        is_write: bool = False,
        is_external: bool = False,
        parameters_summary: Optional[dict[str, str]] = None,
    ) -> tuple[ToolActionReceipt, Optional[object]]:
        """Evaluate a tool action via MIRA policy and execute only if Decision == ALLOW."""
        req = ToolActionRequest(
            request_id=f"treq-{uuid.uuid4().hex[:12]}",
            agent_id=self.agent_id,
            task_id=self.task_id,
            session_id=self.session_id,
            tool_name=tool_name,
            action=action,
            target_host=target_host,
            target_path=target_path,
            http_method=http_method,
            data_class=data_class,
            estimated_bytes_out=estimated_bytes_out,
            is_write=is_write,
            is_external=is_external,
            parameters_summary=parameters_summary or {},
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
            return receipt, None

        receipt = self._policy_evaluator(req)
        if receipt.decision != Decision.ALLOW:
            blocked_receipt = receipt.model_copy(
                update={"executed": False, "blocked": True}
            )
            return blocked_receipt, None

        result = executor(req)
        executed_receipt = receipt.model_copy(
            update={"executed": True, "blocked": False}
        )
        return executed_receipt, result
