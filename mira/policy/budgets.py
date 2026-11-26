"""Atomic SQLite Resource Budget Engine (Phase 7 — Milestone A05).

Uses SQLite WAL + BEGIN IMMEDIATE transactions so concurrent threads/workers
cannot overspend requests, bytes_out, external_calls, writes, tool_calls, or
task duration.
"""
from __future__ import annotations

import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from mira.contracts import BudgetReservation, BudgetUsage, ResourceBudget


class ResourceBudgetEngine:
    """Thread-safe atomic pre-execution budget reservation engine."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            self.db_path, check_same_thread=False, timeout=10.0, isolation_level=None
        )
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA synchronous=NORMAL;")
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS budget_usage (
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
                    max_bytes_in INTEGER NOT NULL DEFAULT 10485760,
                    updated_at INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS budget_reservations (
                    reservation_id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    requests INTEGER NOT NULL,
                    bytes_out INTEGER NOT NULL,
                    external_calls INTEGER NOT NULL,
                    writes INTEGER NOT NULL,
                    tool_calls INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    reason_code TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                );
                """
            )
            cols = {
                row["name"]
                for row in self._conn.execute("PRAGMA table_info(budget_usage)").fetchall()
            }
            if "max_bytes_in" not in cols:
                self._conn.execute(
                    "ALTER TABLE budget_usage ADD COLUMN max_bytes_in INTEGER NOT NULL DEFAULT 10485760"
                )

    def _ensure_row(self, task_id: str, now: int) -> sqlite3.Row:
        self._conn.execute(
            "INSERT OR IGNORE INTO budget_usage (task_id, updated_at) VALUES (?, ?)",
            (task_id, now),
        )
        return self._conn.execute(
            "SELECT * FROM budget_usage WHERE task_id = ?", (task_id,)
        ).fetchone()

    def reserve(
        self,
        *,
        task_id: str,
        agent_id: str,
        budget: ResourceBudget,
        requests: int = 1,
        bytes_out: int = 0,
        external_calls: int = 0,
        writes: int = 0,
        tool_calls: int = 0,
        task_issued_at: int = 0,
        now: Optional[int] = None,
    ) -> BudgetReservation:
        """Atomically reserve budget before execution via BEGIN IMMEDIATE."""
        if any(v < 0 for v in (requests, bytes_out, external_calls, writes, tool_calls)):
            raise ValueError("Budget reservation amounts must be non-negative")
        ts = int(time.time()) if now is None else int(now)
        rid = f"res-{uuid.uuid4().hex[:16]}"

        if task_issued_at > 0 and (ts - task_issued_at) > budget.max_duration_seconds:
            return BudgetReservation(
                reservation_id=rid,
                task_id=task_id,
                agent_id=agent_id,
                requests=requests,
                bytes_out=bytes_out,
                external_calls=external_calls,
                writes=writes,
                tool_calls=tool_calls,
                status="DENIED",
                reason_code="BUDGET_DURATION_EXCEEDED",
                created_at=ts,
            )

        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                u = self._ensure_row(task_id, ts)
                checks = [
                    (u["requests_used"] + u["reserved_requests"] + requests > budget.max_requests, "BUDGET_MAX_REQUESTS_EXCEEDED"),
                    (u["bytes_out_used"] + u["reserved_bytes_out"] + bytes_out > budget.max_bytes_out, "BUDGET_MAX_BYTES_OUT_EXCEEDED"),
                    (u["external_calls_used"] + u["reserved_external_calls"] + external_calls > budget.max_external_calls, "BUDGET_MAX_EXTERNAL_CALLS_EXCEEDED"),
                    (u["writes_used"] + u["reserved_writes"] + writes > budget.max_writes, "BUDGET_MAX_WRITES_EXCEEDED"),
                    (u["tool_calls_used"] + u["reserved_tool_calls"] + tool_calls > budget.max_tool_calls, "BUDGET_MAX_TOOL_CALLS_EXCEEDED"),
                ]
                for exceeded, code in checks:
                    if exceeded:
                        self._conn.execute("ROLLBACK")
                        return BudgetReservation(
                            reservation_id=rid,
                            task_id=task_id,
                            agent_id=agent_id,
                            requests=requests,
                            bytes_out=bytes_out,
                            external_calls=external_calls,
                            writes=writes,
                            tool_calls=tool_calls,
                            status="DENIED",
                            reason_code=code,
                            created_at=ts,
                        )

                self._conn.execute(
                    """
                    UPDATE budget_usage SET
                        reserved_requests = reserved_requests + ?,
                        reserved_bytes_out = reserved_bytes_out + ?,
                        reserved_external_calls = reserved_external_calls + ?,
                        reserved_writes = reserved_writes + ?,
                        reserved_tool_calls = reserved_tool_calls + ?,
                        max_bytes_in = ?,
                        updated_at = ?
                    WHERE task_id = ?
                    """,
                    (requests, bytes_out, external_calls, writes, tool_calls, budget.max_bytes_in, ts, task_id),
                )
                self._conn.execute(
                    """
                    INSERT INTO budget_reservations (
                        reservation_id, task_id, agent_id, requests, bytes_out,
                        external_calls, writes, tool_calls, status, reason_code, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'RESERVED', 'BUDGET_RESERVED', ?)
                    """,
                    (rid, task_id, agent_id, requests, bytes_out, external_calls, writes, tool_calls, ts),
                )
                self._conn.execute("COMMIT")
                return BudgetReservation(
                    reservation_id=rid,
                    task_id=task_id,
                    agent_id=agent_id,
                    requests=requests,
                    bytes_out=bytes_out,
                    external_calls=external_calls,
                    writes=writes,
                    tool_calls=tool_calls,
                    status="RESERVED",
                    reason_code="BUDGET_RESERVED",
                    created_at=ts,
                )
            except Exception:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise

    def commit(
        self,
        reservation_id: str,
        *,
        actual_bytes_out: Optional[int] = None,
        bytes_in: int = 0,
        now: Optional[int] = None,
    ) -> BudgetReservation:
        """Convert a RESERVED budget reservation into committed usage."""
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                r = self._conn.execute(
                    "SELECT * FROM budget_reservations WHERE reservation_id = ?",
                    (reservation_id,),
                ).fetchone()
                if r is None:
                    raise KeyError(f"Unknown reservation_id: {reservation_id}")
                if r["status"] != "RESERVED":
                    self._conn.execute("ROLLBACK")
                    return BudgetReservation(**dict(r))

                final_bytes_out = r["bytes_out"] if actual_bytes_out is None else int(actual_bytes_out)
                if final_bytes_out < 0 or int(bytes_in) < 0:
                    self._conn.execute("ROLLBACK")
                    raise ValueError("Committed usage amounts must be non-negative")
                if final_bytes_out > r["bytes_out"]:
                    self._conn.execute("ROLLBACK")
                    raise ValueError("Committed actual_bytes_out cannot exceed reserved bytes_out")
                u = self._conn.execute(
                    "SELECT bytes_in_used, max_bytes_in FROM budget_usage WHERE task_id = ?",
                    (r["task_id"],),
                ).fetchone()
                if u is not None and (u["bytes_in_used"] + int(bytes_in) > u["max_bytes_in"]):
                    self._conn.execute("ROLLBACK")
                    raise ValueError("Committed bytes_in exceeds budget.max_bytes_in")
                self._conn.execute(
                    """
                    UPDATE budget_usage SET
                        requests_used = requests_used + ?,
                        bytes_out_used = bytes_out_used + ?,
                        bytes_in_used = bytes_in_used + ?,
                        external_calls_used = external_calls_used + ?,
                        writes_used = writes_used + ?,
                        tool_calls_used = tool_calls_used + ?,
                        reserved_requests = MAX(0, reserved_requests - ?),
                        reserved_bytes_out = MAX(0, reserved_bytes_out - ?),
                        reserved_external_calls = MAX(0, reserved_external_calls - ?),
                        reserved_writes = MAX(0, reserved_writes - ?),
                        reserved_tool_calls = MAX(0, reserved_tool_calls - ?),
                        updated_at = ?
                    WHERE task_id = ?
                    """,
                    (
                        r["requests"],
                        final_bytes_out,
                        int(bytes_in),
                        r["external_calls"],
                        r["writes"],
                        r["tool_calls"],
                        r["requests"],
                        r["bytes_out"],
                        r["external_calls"],
                        r["writes"],
                        r["tool_calls"],
                        ts,
                        r["task_id"],
                    ),
                )
                self._conn.execute(
                    "UPDATE budget_reservations SET status = 'COMMITTED', reason_code = 'BUDGET_COMMITTED' WHERE reservation_id = ?",
                    (reservation_id,),
                )
                self._conn.execute("COMMIT")
                return BudgetReservation(
                    reservation_id=r["reservation_id"],
                    task_id=r["task_id"],
                    agent_id=r["agent_id"],
                    requests=r["requests"],
                    bytes_out=final_bytes_out,
                    external_calls=r["external_calls"],
                    writes=r["writes"],
                    tool_calls=r["tool_calls"],
                    status="COMMITTED",
                    reason_code="BUDGET_COMMITTED",
                    created_at=r["created_at"],
                )
            except Exception:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise

    def release(self, reservation_id: str, *, now: Optional[int] = None) -> BudgetReservation:
        """Release a RESERVED budget reservation without committing usage."""
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                r = self._conn.execute(
                    "SELECT * FROM budget_reservations WHERE reservation_id = ?",
                    (reservation_id,),
                ).fetchone()
                if r is None:
                    raise KeyError(f"Unknown reservation_id: {reservation_id}")
                if r["status"] != "RESERVED":
                    self._conn.execute("ROLLBACK")
                    return BudgetReservation(**dict(r))

                self._conn.execute(
                    """
                    UPDATE budget_usage SET
                        reserved_requests = MAX(0, reserved_requests - ?),
                        reserved_bytes_out = MAX(0, reserved_bytes_out - ?),
                        reserved_external_calls = MAX(0, reserved_external_calls - ?),
                        reserved_writes = MAX(0, reserved_writes - ?),
                        reserved_tool_calls = MAX(0, reserved_tool_calls - ?),
                        updated_at = ?
                    WHERE task_id = ?
                    """,
                    (
                        r["requests"],
                        r["bytes_out"],
                        r["external_calls"],
                        r["writes"],
                        r["tool_calls"],
                        ts,
                        r["task_id"],
                    ),
                )
                self._conn.execute(
                    "UPDATE budget_reservations SET status = 'RELEASED', reason_code = 'BUDGET_RELEASED' WHERE reservation_id = ?",
                    (reservation_id,),
                )
                self._conn.execute("COMMIT")
                return BudgetReservation(
                    reservation_id=r["reservation_id"],
                    task_id=r["task_id"],
                    agent_id=r["agent_id"],
                    requests=r["requests"],
                    bytes_out=r["bytes_out"],
                    external_calls=r["external_calls"],
                    writes=r["writes"],
                    tool_calls=r["tool_calls"],
                    status="RELEASED",
                    reason_code="BUDGET_RELEASED",
                    created_at=r["created_at"],
                )
            except Exception:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise

    def get_usage(self, task_id: str) -> BudgetUsage:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM budget_usage WHERE task_id = ?", (task_id,)
            ).fetchone()
        if row is None:
            return BudgetUsage(task_id=task_id)
        return BudgetUsage(
            task_id=row["task_id"],
            requests_used=row["requests_used"],
            bytes_out_used=row["bytes_out_used"],
            bytes_in_used=row["bytes_in_used"],
            external_calls_used=row["external_calls_used"],
            writes_used=row["writes_used"],
            tool_calls_used=row["tool_calls_used"],
            reserved_requests=row["reserved_requests"],
            reserved_bytes_out=row["reserved_bytes_out"],
            updated_at=row["updated_at"],
        )

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> "ResourceBudgetEngine":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
