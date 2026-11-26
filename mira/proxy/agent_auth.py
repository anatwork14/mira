"""Agent Principal Registry & HMAC-SHA256 Request Auth (Phase 7 — Milestone A01).

Invariants:
- SQLite WAL principal registry with replay-protected nonce store.
- Verifies X-MIRA-Agent-Id, X-MIRA-Task-Id, X-MIRA-Timestamp, X-MIRA-Nonce,
  and X-MIRA-Agent-Signature using constant-time HMAC-SHA256.
- Enforces timestamp skew bounds, nonce replay rejection, and revocation checks.
- Raw HMAC secrets and auth headers are NEVER exposed in AgentPrincipal or telemetry.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Optional

from mira.contracts import AgentPrincipal

AUTH_HEADERS = frozenset(
    {
        "x-mira-agent-id",
        "x-mira-task-id",
        "x-mira-timestamp",
        "x-mira-nonce",
        "x-mira-agent-signature",
        "authorization",
        "cookie",
        "set-cookie",
    }
)


@dataclass(frozen=True)
class AuthVerificationResult:
    """Sanitized result of agent request authentication (never contains raw secret/signature)."""

    ok: bool
    agent_id: str = ""
    task_id: str = ""
    principal: Optional[AgentPrincipal] = None
    reason_code: str = "AUTH_OK"


def _canonical_signing_input(
    *,
    agent_id: str,
    task_id: str,
    method: str,
    target: str,
    timestamp: int,
    nonce: str,
) -> bytes:
    payload = f"{agent_id}\n{task_id}\n{method.upper()}\n{target}\n{int(timestamp)}\n{nonce}"
    return payload.encode("utf-8")


def _get_ci(headers: Mapping[str, Any], name: str) -> str:
    target = name.lower()
    for k, v in headers.items():
        if str(k).lower() == target:
            return str(v).strip()
    return ""


def sanitize_headers_for_telemetry(headers: Mapping[str, Any]) -> dict[str, str]:
    """Strip all auth/signature/cookie headers before any telemetry or logging."""
    return {
        str(k): str(v)
        for k, v in headers.items()
        if str(k).lower() not in AUTH_HEADERS
    }


class AgentAuthManager:
    """Thread-safe SQLite WAL agent principal registry and HMAC request verifier."""

    def __init__(
        self,
        db_path: str | Path = ":memory:",
        *,
        max_skew_seconds: int = 60,
        nonce_ttl_seconds: int = 300,
    ) -> None:
        if max_skew_seconds <= 0 or nonce_ttl_seconds <= 0:
            raise ValueError("Skew and nonce TTL must be positive")
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.max_skew_seconds = max_skew_seconds
        self.nonce_ttl_seconds = nonce_ttl_seconds
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            self.db_path, check_same_thread=False, timeout=5.0, isolation_level=None
        )
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA synchronous=NORMAL;")
            self._conn.execute("PRAGMA foreign_keys=ON;")
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS agent_principals (
                    agent_id TEXT PRIMARY KEY,
                    principal_json TEXT NOT NULL,
                    status TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS agent_keys (
                    agent_id TEXT PRIMARY KEY REFERENCES agent_principals(agent_id) ON DELETE CASCADE,
                    key_id TEXT NOT NULL,
                    hmac_secret TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS used_nonces (
                    agent_id TEXT NOT NULL,
                    nonce TEXT NOT NULL,
                    expires_at INTEGER NOT NULL,
                    PRIMARY KEY (agent_id, nonce)
                );
                CREATE INDEX IF NOT EXISTS idx_nonces_exp ON used_nonces(expires_at);
                """
            )

    def register_agent(
        self,
        principal: AgentPrincipal,
        *,
        secret: Optional[str] = None,
        now: Optional[int] = None,
    ) -> tuple[AgentPrincipal, str]:
        """Register an agent principal and return (sanitized principal, raw HMAC secret)."""
        ts = int(time.time()) if now is None else int(now)
        raw_secret = secret or secrets.token_hex(32)
        key_id = principal.key_id or f"key-{hashlib.sha256(raw_secret.encode()).hexdigest()[:12]}"
        stored = principal.model_copy(
            update={
                "key_id": key_id,
                "created_at": principal.created_at or ts,
            }
        )
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                self._conn.execute(
                    "INSERT OR REPLACE INTO agent_principals (agent_id, principal_json, status) VALUES (?, ?, ?)",
                    (stored.agent_id, stored.model_dump_json(), stored.status),
                )
                self._conn.execute(
                    "INSERT OR REPLACE INTO agent_keys (agent_id, key_id, hmac_secret) VALUES (?, ?, ?)",
                    (stored.agent_id, key_id, raw_secret),
                )
                self._conn.execute("COMMIT")
            except Exception:
                self._conn.execute("ROLLBACK")
                raise
        return stored, raw_secret

    def get_principal(self, agent_id: str) -> Optional[AgentPrincipal]:
        with self._lock:
            row = self._conn.execute(
                "SELECT principal_json FROM agent_principals WHERE agent_id = ?",
                (agent_id,),
            ).fetchone()
        if row is None:
            return None
        return AgentPrincipal.model_validate_json(row["principal_json"])

    def _set_status(self, agent_id: str, status: str) -> None:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                row = self._conn.execute(
                    "SELECT principal_json FROM agent_principals WHERE agent_id = ?",
                    (agent_id,),
                ).fetchone()
                if row is None:
                    self._conn.execute("ROLLBACK")
                    raise KeyError(f"Unknown agent_id: {agent_id}")
                p = AgentPrincipal.model_validate_json(row["principal_json"]).model_copy(
                    update={"status": status}
                )
                self._conn.execute(
                    "UPDATE agent_principals SET principal_json = ?, status = ? WHERE agent_id = ?",
                    (p.model_dump_json(), status, agent_id),
                )
                self._conn.execute("COMMIT")
            except Exception:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise

    def revoke_agent(self, agent_id: str) -> None:
        self._set_status(agent_id, "REVOKED")

    def suspend_agent(self, agent_id: str) -> None:
        self._set_status(agent_id, "SUSPENDED")

    @staticmethod
    def sign_request(
        *,
        agent_id: str,
        task_id: str,
        method: str,
        target: str,
        timestamp: int,
        nonce: str,
        secret: str,
    ) -> dict[str, str]:
        """Compute the 5 MIRA HMAC-SHA256 authentication headers."""
        msg = _canonical_signing_input(
            agent_id=agent_id,
            task_id=task_id,
            method=method,
            target=target,
            timestamp=timestamp,
            nonce=nonce,
        )
        sig = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
        return {
            "X-MIRA-Agent-Id": agent_id,
            "X-MIRA-Task-Id": task_id,
            "X-MIRA-Timestamp": str(int(timestamp)),
            "X-MIRA-Nonce": nonce,
            "X-MIRA-Agent-Signature": sig,
        }

    def verify_request(
        self,
        headers: Mapping[str, Any],
        *,
        method: str,
        target: str,
        now: Optional[int] = None,
    ) -> AuthVerificationResult:
        """Verify HMAC signature, timestamp skew, revocation status, and nonce replay."""
        ts_now = int(time.time()) if now is None else int(now)

        agent_id = _get_ci(headers, "X-MIRA-Agent-Id")
        task_id = _get_ci(headers, "X-MIRA-Task-Id")
        ts_str = _get_ci(headers, "X-MIRA-Timestamp")
        nonce = _get_ci(headers, "X-MIRA-Nonce")
        sig = _get_ci(headers, "X-MIRA-Agent-Signature")

        if not (agent_id and task_id and ts_str and nonce and sig):
            return AuthVerificationResult(ok=False, agent_id=agent_id, task_id=task_id, reason_code="AUTH_MISSING_HEADERS")

        try:
            req_ts = int(ts_str)
        except ValueError:
            return AuthVerificationResult(ok=False, agent_id=agent_id, task_id=task_id, reason_code="AUTH_INVALID_TIMESTAMP")

        if abs(ts_now - req_ts) > self.max_skew_seconds:
            return AuthVerificationResult(ok=False, agent_id=agent_id, task_id=task_id, reason_code="AUTH_TIMESTAMP_SKEW")

        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                self._conn.execute("DELETE FROM used_nonces WHERE expires_at <= ?", (ts_now,))
                row = self._conn.execute(
                    """
                    SELECT p.principal_json, p.status, k.hmac_secret
                    FROM agent_principals p
                    JOIN agent_keys k ON k.agent_id = p.agent_id
                    WHERE p.agent_id = ?
                    """,
                    (agent_id,),
                ).fetchone()
                if row is None:
                    self._conn.execute("ROLLBACK")
                    return AuthVerificationResult(ok=False, agent_id=agent_id, task_id=task_id, reason_code="AUTH_UNKNOWN_AGENT")

                principal = AgentPrincipal.model_validate_json(row["principal_json"])
                if row["status"] != "ACTIVE":
                    self._conn.execute("ROLLBACK")
                    return AuthVerificationResult(
                        ok=False,
                        agent_id=agent_id,
                        task_id=task_id,
                        principal=principal,
                        reason_code=f"AUTH_AGENT_{row['status']}",
                    )

                msg = _canonical_signing_input(
                    agent_id=agent_id,
                    task_id=task_id,
                    method=method,
                    target=target,
                    timestamp=req_ts,
                    nonce=nonce,
                )
                expected = hmac.new(row["hmac_secret"].encode("utf-8"), msg, hashlib.sha256).hexdigest()
                if not hmac.compare_digest(sig, expected):
                    self._conn.execute("ROLLBACK")
                    return AuthVerificationResult(
                        ok=False,
                        agent_id=agent_id,
                        task_id=task_id,
                        principal=principal,
                        reason_code="AUTH_INVALID_SIGNATURE",
                    )

                # Atomic nonce replay check
                existing_nonce = self._conn.execute(
                    "SELECT 1 FROM used_nonces WHERE agent_id = ? AND nonce = ?",
                    (agent_id, nonce),
                ).fetchone()
                if existing_nonce is not None:
                    self._conn.execute("ROLLBACK")
                    return AuthVerificationResult(
                        ok=False,
                        agent_id=agent_id,
                        task_id=task_id,
                        principal=principal,
                        reason_code="AUTH_NONCE_REPLAY",
                    )

                nonce_exp = max(ts_now + self.nonce_ttl_seconds, req_ts + self.max_skew_seconds + 1)
                self._conn.execute(
                    "INSERT INTO used_nonces (agent_id, nonce, expires_at) VALUES (?, ?, ?)",
                    (agent_id, nonce, nonce_exp),
                )
                self._conn.execute("COMMIT")
                return AuthVerificationResult(
                    ok=True,
                    agent_id=agent_id,
                    task_id=task_id,
                    principal=principal,
                    reason_code="AUTH_OK",
                )
            except Exception:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> "AgentAuthManager":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
