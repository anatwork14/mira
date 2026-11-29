"""Unified Governance Authority for MIRA Milestone C (C02-C07).

Provides a single canonical SQLite WAL authority for:
- C02: Canonical Principal & Capability Registry (enrollment, rotation, revocation, expiration)
- C03/C04: Durable Resource Budget Ledger (BEGIN IMMEDIATE atomic reservation, commit, release, parent-child)
- C05/C06: Human Approval Protocol (immutable action_digest, approve-once, deny, no Allow Always)
- C07: 10-Dimension Tool Trust Passport
"""
from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


def compute_action_digest(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class ToolTrustPassport(BaseModel):
    """C07: 10 distinct dimensions; never collapsed into a single safety score."""

    model_config = ConfigDict(extra="forbid")

    publisher_provenance: str
    server_identity: str
    package_integrity: str
    tool_schema_integrity: str
    reviewed_capabilities: list[str]
    known_side_effects: list[str]
    vulnerability_evidence: list[str]
    evidence_coverage: str
    task_authorization: str
    current_tool_revision: str
    schema_drift_detected: bool = False


class GovernanceStore:
    """Thread-safe SQLite WAL authoritative store for principals, budgets, and approvals."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._db_path = str(db_path)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute("PRAGMA busy_timeout=5000;")
        self._init_schema()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS principals (
                principal_id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                claimed_identity TEXT NOT NULL,
                authenticated_identity TEXT NOT NULL,
                verified_publisher TEXT,
                scopes_json TEXT NOT NULL,
                token_hash TEXT NOT NULL,
                expires_at REAL NOT NULL,
                revoked INTEGER NOT NULL DEFAULT 0,
                updated_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS budgets (
                task_id TEXT PRIMARY KEY,
                principal_id TEXT NOT NULL,
                parent_task_id TEXT,
                max_calls INTEGER NOT NULL,
                reserved_calls INTEGER NOT NULL DEFAULT 0,
                committed_calls INTEGER NOT NULL DEFAULT 0,
                max_bytes INTEGER NOT NULL DEFAULT 1048576,
                committed_bytes INTEGER NOT NULL DEFAULT 0,
                policy_revision INTEGER NOT NULL DEFAULT 1,
                expires_at REAL NOT NULL,
                revoked INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS budget_nonces (
                nonce TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS approvals (
                approval_id TEXT PRIMARY KEY,
                action_digest TEXT NOT NULL,
                principal_id TEXT NOT NULL,
                task_id TEXT NOT NULL,
                tool_id TEXT NOT NULL,
                tool_revision TEXT NOT NULL,
                resource_scope TEXT NOT NULL,
                destination TEXT NOT NULL,
                data_classification TEXT NOT NULL,
                expected_side_effect TEXT NOT NULL,
                applicable_policy TEXT NOT NULL,
                evidence_ids_json TEXT NOT NULL,
                mandatory_prohibition INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'PENDING',
                expires_at REAL NOT NULL,
                consumed INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL
            );
            """
        )

    # --- C02: Principal & Capability Registry ---
    def enroll_principal(
        self,
        *,
        principal_id: str,
        kind: str,
        claimed_identity: str,
        authenticated_identity: str,
        scopes: list[str],
        ttl_seconds: int = 3600,
        verified_publisher: Optional[str] = None,
    ) -> dict[str, Any]:
        raw_token = f"mira-tok-{secrets.token_hex(16)}"
        tok_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        now = time.time()
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO principals
                (principal_id, kind, claimed_identity, authenticated_identity, verified_publisher, scopes_json, token_hash, expires_at, revoked, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (principal_id, kind, claimed_identity, authenticated_identity, verified_publisher, json.dumps(scopes), tok_hash, now + ttl_seconds, now),
            )
        return {"principal_id": principal_id, "token": raw_token, "expires_at": now + ttl_seconds, "scopes": scopes}

    def verify_principal(self, principal_id: str, raw_token: str, required_scope: str) -> tuple[bool, str]:
        tok_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        now = time.time()
        with self._lock:
            row = self._conn.execute("SELECT * FROM principals WHERE principal_id = ?", (principal_id,)).fetchone()
        if not row:
            return False, "UNKNOWN_PRINCIPAL"
        if row["revoked"]:
            return False, "PRINCIPAL_REVOKED"
        if row["expires_at"] <= now:
            return False, "CREDENTIAL_EXPIRED"
        if not secrets.compare_digest(row["token_hash"], tok_hash):
            return False, "INVALID_CREDENTIAL"
        scopes = json.loads(row["scopes_json"])
        if required_scope not in scopes:
            return False, "MISSING_CAPABILITY_SCOPE"
        return True, "OK"

    def revoke_principal(self, principal_id: str) -> None:
        with self._lock:
            self._conn.execute("UPDATE principals SET revoked = 1, updated_at = ? WHERE principal_id = ?", (time.time(), principal_id))

    # --- C03/C04: Durable Atomic Resource Budget Ledger ---
    def create_budget(
        self,
        *,
        task_id: str,
        principal_id: str,
        max_calls: int,
        ttl_seconds: int = 3600,
        parent_task_id: Optional[str] = None,
        policy_revision: int = 1,
    ) -> dict[str, Any]:
        now = time.time()
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                if parent_task_id:
                    prow = self._conn.execute("SELECT * FROM budgets WHERE task_id = ?", (parent_task_id,)).fetchone()
                    if not prow or prow["revoked"] or prow["expires_at"] <= now:
                        raise ValueError("PARENT_TASK_INVALID_OR_REVOKED")
                    parent_rem = prow["max_calls"] - prow["reserved_calls"] - prow["committed_calls"]
                    if max_calls > parent_rem:
                        raise ValueError("CHILD_BUDGET_EXCEEDS_PARENT_REMAINING")
                self._conn.execute(
                    """
                    INSERT OR REPLACE INTO budgets
                    (task_id, principal_id, parent_task_id, max_calls, reserved_calls, committed_calls, policy_revision, expires_at, revoked)
                    VALUES (?, ?, ?, ?, 0, 0, ?, ?, 0)
                    """,
                    (task_id, principal_id, parent_task_id, max_calls, policy_revision, now + ttl_seconds),
                )
                self._conn.execute("COMMIT")
            except Exception:
                self._conn.execute("ROLLBACK")
                raise
        return {"task_id": task_id, "max_calls": max_calls}

    def reserve_budget(self, *, task_id: str, principal_id: str, nonce: str, cost: int = 1) -> tuple[bool, str]:
        now = time.time()
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                if self._conn.execute("SELECT 1 FROM budget_nonces WHERE nonce = ?", (nonce,)).fetchone():
                    self._conn.execute("ROLLBACK")
                    return False, "REPLAY_NONCE_REJECTED"
                row = self._conn.execute("SELECT * FROM budgets WHERE task_id = ?", (task_id,)).fetchone()
                if not row:
                    self._conn.execute("ROLLBACK")
                    return False, "UNKNOWN_TASK_BUDGET"
                if row["revoked"]:
                    self._conn.execute("ROLLBACK")
                    return False, "TASK_REVOKED"
                if row["expires_at"] <= now:
                    self._conn.execute("ROLLBACK")
                    return False, "TASK_EXPIRED"
                if row["principal_id"] != principal_id:
                    self._conn.execute("ROLLBACK")
                    return False, "CROSS_PRINCIPAL_DENIED"
                rem = row["max_calls"] - row["reserved_calls"] - row["committed_calls"]
                if rem < cost:
                    self._conn.execute("ROLLBACK")
                    return False, "BUDGET_EXHAUSTED"
                self._conn.execute("INSERT INTO budget_nonces (nonce, task_id, created_at) VALUES (?, ?, ?)", (nonce, task_id, now))
                self._conn.execute("UPDATE budgets SET reserved_calls = reserved_calls + ? WHERE task_id = ?", (cost, task_id))
                self._conn.execute("COMMIT")
                return True, "RESERVED"
            except Exception as exc:
                self._conn.execute("ROLLBACK")
                return False, f"LEDGER_ERROR:{exc}"

    def commit_budget(self, task_id: str, cost: int = 1) -> None:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            self._conn.execute(
                "UPDATE budgets SET reserved_calls = MAX(0, reserved_calls - ?), committed_calls = committed_calls + ? WHERE task_id = ?",
                (cost, cost, task_id),
            )
            self._conn.execute("COMMIT")

    def release_budget(self, task_id: str, cost: int = 1) -> None:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            self._conn.execute(
                "UPDATE budgets SET reserved_calls = MAX(0, reserved_calls - ?) WHERE task_id = ?",
                (cost, task_id),
            )
            self._conn.execute("COMMIT")

    def get_budget(self, task_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM budgets WHERE task_id = ?", (task_id,)).fetchone()
        return dict(row) if row else None

    # --- C05/C06: Human Approval Protocol ---
    def request_approval(
        self,
        *,
        principal_id: str,
        task_id: str,
        tool_id: str,
        tool_revision: str,
        arguments: dict[str, Any],
        resource_scope: str,
        destination: str,
        data_classification: str,
        expected_side_effect: str,
        applicable_policy: str,
        evidence_ids: list[str],
        mandatory_prohibition: bool = False,
        ttl_seconds: int = 300,
    ) -> dict[str, Any]:
        digest = compute_action_digest(
            {
                "principal_id": principal_id,
                "task_id": task_id,
                "tool_id": tool_id,
                "tool_revision": tool_revision,
                "arguments": arguments,
                "resource_scope": resource_scope,
                "destination": destination,
                "data_classification": data_classification,
                "applicable_policy": applicable_policy,
            }
        )
        aid = f"appr-{secrets.token_hex(8)}"
        now = time.time()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO approvals
                (approval_id, action_digest, principal_id, task_id, tool_id, tool_revision, resource_scope, destination,
                 data_classification, expected_side_effect, applicable_policy, evidence_ids_json, mandatory_prohibition,
                 status, expires_at, consumed, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, 0, ?)
                """,
                (
                    aid, digest, principal_id, task_id, tool_id, tool_revision, resource_scope, destination,
                    data_classification, expected_side_effect, applicable_policy, json.dumps(evidence_ids),
                    1 if mandatory_prohibition else 0, now + ttl_seconds, now,
                ),
            )
        return {"approval_id": aid, "action_digest": digest, "status": "PENDING", "expires_at": now + ttl_seconds}

    def decide_approval(self, approval_id: str, decision: str) -> tuple[bool, str]:
        if decision not in ("APPROVE_ONCE", "DENY", "REVOKE"):
            return False, "UNSUPPORTED_APPROVAL_DECISION"
        with self._lock:
            row = self._conn.execute("SELECT * FROM approvals WHERE approval_id = ?", (approval_id,)).fetchone()
            if not row:
                return False, "APPROVAL_NOT_FOUND"
            if decision == "APPROVE_ONCE" and row["mandatory_prohibition"]:
                return False, "MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN"
            new_status = "APPROVED_ONCE" if decision == "APPROVE_ONCE" else ("REVOKED" if decision == "REVOKE" else "DENIED")
            self._conn.execute("UPDATE approvals SET status = ? WHERE approval_id = ?", (new_status, approval_id))
        return True, new_status

    def revalidate_and_consume_approval(
        self,
        *,
        approval_id: str,
        principal_id: str,
        task_id: str,
        tool_id: str,
        tool_revision: str,
        arguments: dict[str, Any],
        resource_scope: str,
        destination: str,
        data_classification: str,
        applicable_policy: str,
    ) -> tuple[bool, str]:
        digest = compute_action_digest(
            {
                "principal_id": principal_id,
                "task_id": task_id,
                "tool_id": tool_id,
                "tool_revision": tool_revision,
                "arguments": arguments,
                "resource_scope": resource_scope,
                "destination": destination,
                "data_classification": data_classification,
                "applicable_policy": applicable_policy,
            }
        )
        now = time.time()
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            row = self._conn.execute("SELECT * FROM approvals WHERE approval_id = ?", (approval_id,)).fetchone()
            if not row:
                self._conn.execute("ROLLBACK")
                return False, "APPROVAL_NOT_FOUND"
            if row["mandatory_prohibition"]:
                self._conn.execute("ROLLBACK")
                return False, "MANDATORY_PROHIBITION"
            if row["status"] != "APPROVED_ONCE":
                self._conn.execute("ROLLBACK")
                return False, f"APPROVAL_STATUS_{row['status']}"
            if row["consumed"]:
                self._conn.execute("ROLLBACK")
                return False, "APPROVAL_REPLAY_REJECTED"
            if row["expires_at"] <= now:
                self._conn.execute("ROLLBACK")
                return False, "APPROVAL_EXPIRED"
            if row["action_digest"] != digest:
                self._conn.execute("ROLLBACK")
                return False, "ACTION_DIGEST_MISMATCH_AFTER_APPROVAL"
            self._conn.execute("UPDATE approvals SET consumed = 1 WHERE approval_id = ?", (approval_id,))
            self._conn.execute("COMMIT")
        return True, "APPROVED_AND_CONSUMED"

    def list_approvals(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM approvals ORDER BY created_at DESC LIMIT 50").fetchall()
        return [dict(r) for r in rows]
