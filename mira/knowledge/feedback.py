"""Security Feedback & Human Review workflow for MIRA Phase 8 (K09).

Feedback records never directly modify hard policy, verified evidence,
authorization, trust profiles, or agent capabilities. An authorized reviewer
records scoped review decisions with full audit history.
"""
from __future__ import annotations

import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from mira.contracts import FeedbackState, FeedbackType, SecurityFeedback
from mira.policy.engine import redact_secrets


class SecurityFeedbackStore:
    """SQLite WAL store for reviewable security feedback (K09)."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = str(db_path)
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS security_feedback (
                feedback_id TEXT PRIMARY KEY,
                state TEXT NOT NULL,
                updated_at INTEGER NOT NULL,
                feedback_json TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def submit(
        self,
        *,
        feedback_type: FeedbackType,
        target_scope: str,
        reason: str,
        entity_id: str = "",
        submitted_by: str = "operator",
        knowledge_revision: int = 0,
        now: Optional[int] = None,
    ) -> SecurityFeedback:
        """Submit sanitized security feedback into PENDING_REVIEW without mutating policy/trust."""
        ts = int(time.time()) if now is None else int(now)
        clean_reason = redact_secrets(reason)[:500]
        fb = SecurityFeedback(
            feedback_id=f"fb-{uuid.uuid4().hex[:12]}",
            feedback_type=feedback_type,
            target_scope=target_scope[:200],
            entity_id=entity_id[:200],
            reason=clean_reason,
            submitted_by=submitted_by[:100],
            state=FeedbackState.PENDING_REVIEW,
            knowledge_revision=knowledge_revision,
            created_at=ts,
            updated_at=ts,
        )
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO security_feedback (feedback_id, state, updated_at, feedback_json) VALUES (?, ?, ?, ?)",
                (fb.feedback_id, fb.state.value, fb.updated_at, fb.model_dump_json()),
            )
        return fb

    def get(self, feedback_id: str) -> Optional[SecurityFeedback]:
        with self._lock:
            row = self._conn.execute(
                "SELECT feedback_json FROM security_feedback WHERE feedback_id = ?",
                (feedback_id,),
            ).fetchone()
        return SecurityFeedback.model_validate_json(row[0]) if row else None

    def list_feedback(self, limit: int = 100) -> list[SecurityFeedback]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT feedback_json FROM security_feedback ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [SecurityFeedback.model_validate_json(r[0]) for r in rows]

    def review(
        self,
        feedback_id: str,
        *,
        reviewer: str,
        decision: FeedbackState,
        review_reason: str = "",
        knowledge_revision: Optional[int] = None,
        now: Optional[int] = None,
    ) -> Optional[SecurityFeedback]:
        """Record an authorized reviewer's decision with audit trail."""
        if decision not in {FeedbackState.ACCEPTED, FeedbackState.REJECTED, FeedbackState.SUPERSEDED}:
            raise ValueError(f"Invalid review decision: {decision}")
        if not reviewer.strip():
            raise ValueError("Reviewer identity is required")

        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            row = self._conn.execute(
                "SELECT feedback_json FROM security_feedback WHERE feedback_id = ?",
                (feedback_id,),
            ).fetchone()
            if not row:
                return None
            current = SecurityFeedback.model_validate_json(row[0])
            updated = current.model_copy(
                update={
                    "state": decision,
                    "reviewer": reviewer.strip(),
                    "review_reason": redact_secrets(review_reason)[:500],
                    "previous_state": current.state.value,
                    "new_state": decision.value,
                    "knowledge_revision": (
                        current.knowledge_revision
                        if knowledge_revision is None
                        else knowledge_revision
                    ),
                    "updated_at": ts,
                }
            )
            with self._conn:
                self._conn.execute(
                    "UPDATE security_feedback SET state = ?, updated_at = ?, feedback_json = ? WHERE feedback_id = ?",
                    (updated.state.value, updated.updated_at, updated.model_dump_json(), feedback_id),
                )
            return updated

    def close(self) -> None:
        self._conn.close()
