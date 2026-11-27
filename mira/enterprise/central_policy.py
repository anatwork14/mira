"""Hierarchical Central Policy Management for MIRA Phase 9 (E04).

Enforces strict non-weakening floor semantics:
GLOBAL_FLOOR > ORGANIZATION > DEPARTMENT > DEVICE > USER > AGENT > TASK.
Lower scopes may add restrictions, never weaken higher-level restrictions.
"""
from __future__ import annotations

import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Optional

from mira.contracts import HierarchicalPolicyRecord, PolicyScopeLevel, SecurityEvent
from mira.policy.engine import PolicyConfig
from mira.policy.simulator import PolicySimulator

SCOPE_ORDER: dict[PolicyScopeLevel, int] = {
    PolicyScopeLevel.GLOBAL_FLOOR: 0,
    PolicyScopeLevel.ORGANIZATION: 1,
    PolicyScopeLevel.DEPARTMENT: 2,
    PolicyScopeLevel.DEVICE: 3,
    PolicyScopeLevel.USER: 4,
    PolicyScopeLevel.AGENT: 5,
    PolicyScopeLevel.TASK: 6,
}


class CentralPolicyManager:
    """SQLite WAL hierarchical policy store and floor resolver (E04)."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = str(db_path)
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS enterprise_policies (
                policy_id TEXT PRIMARY KEY,
                org_id TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                scope_level TEXT NOT NULL,
                scope_target TEXT NOT NULL,
                version INTEGER NOT NULL,
                state TEXT NOT NULL,
                policy_json TEXT NOT NULL
            )
            """
        )
        self._conn.commit()
        self._simulator = PolicySimulator()

    def create_draft(
        self,
        *,
        org_id: str,
        tenant_id: str,
        scope_level: PolicyScopeLevel,
        scope_target: str = "*",
        denylisted_hosts: Optional[list[str]] = None,
        allowlisted_hosts: Optional[list[str]] = None,
        enforce_allowlist: bool = False,
        blocked_software: Optional[list[str]] = None,
        approved_software: Optional[list[str]] = None,
        created_by: str = "sec-admin",
        expires_at: Optional[int] = None,
        now: Optional[int] = None,
    ) -> HierarchicalPolicyRecord:
        if created_by.strip().lower() in {"qwen", "llm", "ai", "knowledge_pack"}:
            raise ValueError("LLM or Knowledge Pack cannot author authoritative policies")
        ts = int(time.time()) if now is None else int(now)
        rec = HierarchicalPolicyRecord(
            policy_id=f"epol-{uuid.uuid4().hex[:12]}",
            org_id=org_id,
            tenant_id=tenant_id,
            scope_level=scope_level,
            scope_target=scope_target,
            version=1,
            denylisted_hosts=sorted({h.lower().strip() for h in (denylisted_hosts or []) if h.strip()}),
            allowlisted_hosts=sorted({h.lower().strip() for h in (allowlisted_hosts or []) if h.strip()}),
            enforce_allowlist=enforce_allowlist,
            blocked_software=sorted({s.strip() for s in (blocked_software or []) if s.strip()}),
            approved_software=sorted({s.strip() for s in (approved_software or []) if s.strip()}),
            state="DRAFT",
            created_by=created_by,
            created_at=ts,
            expires_at=expires_at,
        )
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO enterprise_policies VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (rec.policy_id, org_id, tenant_id, scope_level.value, scope_target, rec.version, rec.state, rec.model_dump_json()),
            )
        return rec

    def activate_policy(self, policy_id: str, *, approved_by: str, tenant_id: str) -> HierarchicalPolicyRecord:
        if not approved_by.strip() or approved_by.strip().lower() in {"qwen", "llm", "ai", "knowledge_pack"}:
            raise ValueError("Human authorization required to activate policy")
        with self._lock:
            row = self._conn.execute(
                "SELECT policy_json FROM enterprise_policies WHERE policy_id = ? AND tenant_id = ?",
                (policy_id, tenant_id),
            ).fetchone()
            if not row:
                raise KeyError(f"Policy not found for tenant: {policy_id}")
            rec = HierarchicalPolicyRecord.model_validate_json(row[0])
            if rec.state == "REVOKED":
                raise ValueError("Cannot reactivate revoked policy")
            active = rec.model_copy(update={"state": "ACTIVE", "approved_by": approved_by})
            with self._conn:
                self._conn.execute(
                    "UPDATE enterprise_policies SET state = ?, policy_json = ? WHERE policy_id = ?",
                    (active.state, active.model_dump_json(), policy_id),
                )
            return active

    def revoke_policy(self, policy_id: str, *, tenant_id: str) -> HierarchicalPolicyRecord:
        with self._lock:
            row = self._conn.execute(
                "SELECT policy_json FROM enterprise_policies WHERE policy_id = ? AND tenant_id = ?",
                (policy_id, tenant_id),
            ).fetchone()
            if not row:
                raise KeyError(f"Policy not found for tenant: {policy_id}")
            rec = HierarchicalPolicyRecord.model_validate_json(row[0])
            revoked = rec.model_copy(update={"state": "REVOKED"})
            with self._conn:
                self._conn.execute(
                    "UPDATE enterprise_policies SET state = ?, policy_json = ? WHERE policy_id = ?",
                    (revoked.state, revoked.model_dump_json(), policy_id),
                )
            return revoked

    def list_policies(self, *, tenant_id: str) -> list[HierarchicalPolicyRecord]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT policy_json FROM enterprise_policies WHERE tenant_id = ?",
                (tenant_id,),
            ).fetchall()
        return [HierarchicalPolicyRecord.model_validate_json(r[0]) for r in rows]

    def resolve_effective_policy(
        self,
        *,
        tenant_id: str,
        dept_id: Optional[str] = None,
        device_id: Optional[str] = None,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        task_id: Optional[str] = None,
        now: Optional[int] = None,
    ) -> dict:
        """Merge active policies from GLOBAL_FLOOR down to TASK without weakening higher floors."""
        ts = int(time.time()) if now is None else int(now)
        targets = {
            PolicyScopeLevel.GLOBAL_FLOOR: {"*"},
            PolicyScopeLevel.ORGANIZATION: {"*"},
            PolicyScopeLevel.DEPARTMENT: {"*", dept_id} if dept_id else {"*"},
            PolicyScopeLevel.DEVICE: {"*", device_id} if device_id else {"*"},
            PolicyScopeLevel.USER: {"*", user_id} if user_id else {"*"},
            PolicyScopeLevel.AGENT: {"*", agent_id} if agent_id else {"*"},
            PolicyScopeLevel.TASK: {"*", task_id} if task_id else {"*"},
        }
        policies = [
            p
            for p in self.list_policies(tenant_id=tenant_id)
            if p.state == "ACTIVE"
            and (p.expires_at is None or p.expires_at > ts)
            and p.scope_target in targets.get(p.scope_level, {"*"})
        ]
        policies.sort(key=lambda p: SCOPE_ORDER[p.scope_level])

        denylisted_hosts: set[str] = set()
        blocked_software: set[str] = set()
        enforce_allowlist = False
        allowlisted_hosts: Optional[set[str]] = None
        approved_software: Optional[set[str]] = None

        for p in policies:
            denylisted_hosts.update(p.denylisted_hosts)
            blocked_software.update(p.blocked_software)
            if p.enforce_allowlist:
                enforce_allowlist = True
                if allowlisted_hosts is None:
                    allowlisted_hosts = set(p.allowlisted_hosts)
                else:
                    allowlisted_hosts &= set(p.allowlisted_hosts)
            if p.approved_software:
                if approved_software is None:
                    approved_software = set(p.approved_software)
                else:
                    approved_software &= set(p.approved_software)

        # Higher-level denylists / blocks always override any lower-level allowlists
        final_allow_hosts = sorted((allowlisted_hosts or set()) - denylisted_hosts)
        final_approved_sw = sorted((approved_software or set()) - blocked_software)
        return {
            "tenant_id": tenant_id,
            "denylisted_hosts": sorted(denylisted_hosts),
            "blocked_software": sorted(blocked_software),
            "enforce_allowlist": enforce_allowlist,
            "allowlisted_hosts": final_allow_hosts,
            "approved_software": final_approved_sw,
            "applied_policy_ids": [p.policy_id for p in policies],
        }

    def simulate_policy(self, events: list[SecurityEvent], candidate: HierarchicalPolicyRecord) -> Any:
        cfg = PolicyConfig(
            denylisted_hosts=set(candidate.denylisted_hosts),
            enforce_allowlist=candidate.enforce_allowlist,
            allowlisted_hosts=set(candidate.allowlisted_hosts),
        )
        return self._simulator.simulate(events, cfg)

    def close(self) -> None:
        self._conn.close()
