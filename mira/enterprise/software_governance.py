"""Software Governance & Human Approval Workflow for MIRA Phase 9 (E07).

Maintains distinct facts (listed, dept_eligible, os_eligible, approved,
version_approved, source_verified, integrity_verified, vuln_known,
installed_confirmed, download_observed). Qwen may summarize evidence
advisories, but never grants installation approval.
"""
from __future__ import annotations

import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from mira.contracts import ApprovalState, SoftwareApprovalRequest


class SoftwareGovernanceWorkflow:
    """SQLite WAL software governance and temporary exception store (E07)."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = str(db_path)
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS software_approvals (
                approval_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                dept_id TEXT NOT NULL,
                software_id TEXT NOT NULL,
                state TEXT NOT NULL,
                approval_json TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def submit_request(
        self,
        *,
        org_id: str,
        tenant_id: str,
        dept_id: str,
        software_id: str,
        requested_version: str = "UNKNOWN",
        target_os: str = "macos",
        publisher: str = "UNKNOWN",
        official_source: bool = False,
        artifact_integrity: str = "UNKNOWN",
        vulnerability_status: str = "UNKNOWN",
        ai_advisory_summary: str = "",
        reason: str = "",
        now: Optional[int] = None,
    ) -> SoftwareApprovalRequest:
        ts = int(time.time()) if now is None else int(now)
        req = SoftwareApprovalRequest(
            approval_id=f"apr-{uuid.uuid4().hex[:12]}",
            org_id=org_id,
            tenant_id=tenant_id,
            dept_id=dept_id,
            target_os=target_os,
            software_id=software_id,
            requested_version=requested_version,
            publisher=publisher,
            official_source=official_source,
            artifact_integrity=artifact_integrity,
            vulnerability_status=vulnerability_status,
            ai_advisory_summary=ai_advisory_summary[:500],
            state=ApprovalState.UNDER_REVIEW,
            reason=reason[:300],
            created_at=ts,
            updated_at=ts,
        )
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO software_approvals VALUES (?, ?, ?, ?, ?, ?)",
                (req.approval_id, tenant_id, dept_id, software_id, req.state.value, req.model_dump_json()),
            )
        return req

    def decide(
        self,
        approval_id: str,
        *,
        tenant_id: str,
        reviewer: str,
        decision: ApprovalState,
        reason: str = "",
        exception_expires_at: Optional[int] = None,
        now: Optional[int] = None,
    ) -> SoftwareApprovalRequest:
        if decision not in {ApprovalState.APPROVED, ApprovalState.REJECTED, ApprovalState.REVOKED}:
            raise ValueError(f"Unsupported governance decision: {decision}")
        if not reviewer.strip() or reviewer.strip().lower() in {"qwen", "llm", "ai", "model"}:
            raise ValueError("Authorized human reviewer required; Qwen/AI cannot grant approval")
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            row = self._conn.execute(
                "SELECT approval_json FROM software_approvals WHERE approval_id = ? AND tenant_id = ?",
                (approval_id, tenant_id),
            ).fetchone()
            if not row:
                raise KeyError(f"Approval request not found for tenant: {approval_id}")
            current = SoftwareApprovalRequest.model_validate_json(row[0])
            updated = current.model_copy(
                update={
                    "state": decision,
                    "approved_by": reviewer.strip(),
                    "exception_expires_at": exception_expires_at,
                    "reason": reason[:300] or current.reason,
                    "updated_at": ts,
                }
            )
            with self._conn:
                self._conn.execute(
                    "UPDATE software_approvals SET state = ?, approval_json = ? WHERE approval_id = ?",
                    (updated.state.value, updated.model_dump_json(), approval_id),
                )
            return updated

    def is_authorized(
        self,
        *,
        tenant_id: str,
        dept_id: str,
        software_id: str,
        version: str,
        now: Optional[int] = None,
    ) -> bool:
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            rows = self._conn.execute(
                "SELECT approval_json FROM software_approvals WHERE tenant_id = ? AND dept_id = ? AND software_id = ? AND state = 'APPROVED'",
                (tenant_id, dept_id, software_id),
            ).fetchall()
        for (raw,) in rows:
            req = SoftwareApprovalRequest.model_validate_json(raw)
            if req.requested_version == version and (req.exception_expires_at is None or req.exception_expires_at > ts):
                return True
        return False

    def list_requests(self, *, tenant_id: str) -> list[SoftwareApprovalRequest]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT approval_json FROM software_approvals WHERE tenant_id = ?",
                (tenant_id,),
            ).fetchall()
        return [SoftwareApprovalRequest.model_validate_json(r[0]) for r in rows]

    def close(self) -> None:
        self._conn.close()
