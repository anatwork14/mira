"""Signed Task Manifest & Monotonic Lifecycle Manager (Phase 7 — A02, A10).

Invariants:
- HMAC-SHA256 signed manifests persisted in SQLite WAL.
- Monotonic lifecycle transitions: CREATED -> ACTIVE -> COMPLETED/FAILED/EXPIRED/REVOKED.
  Terminal states can NEVER reactivate.
- Strict delegation attenuation: a child manifest can NEVER exceed its parent's
  allowed_domains, allowed_origins, allowed_methods, allowed_tools, allowed_actions,
  max_data_class, ResourceBudget limits, expires_at, or max_delegation_depth.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Optional

from mira.contracts import DataClass, TaskLifecycleState, TaskManifest
from mira.proxy.normalizer import host_matches_scope

DATA_CLASS_RANK: dict[DataClass, int] = {
    DataClass.PUBLIC: 0,
    DataClass.INTERNAL: 1,
    DataClass.CONFIDENTIAL: 2,
    DataClass.SECRET: 3,
    DataClass.UNKNOWN: 4,  # Conservative: treated as highest sensitivity
}

_ALLOWED_TRANSITIONS: dict[TaskLifecycleState, frozenset[TaskLifecycleState]] = {
    TaskLifecycleState.CREATED: frozenset(
        {
            TaskLifecycleState.ACTIVE,
            TaskLifecycleState.EXPIRED,
            TaskLifecycleState.REVOKED,
            TaskLifecycleState.FAILED,
        }
    ),
    TaskLifecycleState.ACTIVE: frozenset(
        {
            TaskLifecycleState.COMPLETED,
            TaskLifecycleState.FAILED,
            TaskLifecycleState.EXPIRED,
            TaskLifecycleState.REVOKED,
        }
    ),
    TaskLifecycleState.COMPLETED: frozenset(),
    TaskLifecycleState.FAILED: frozenset(),
    TaskLifecycleState.EXPIRED: frozenset(),
    TaskLifecycleState.REVOKED: frozenset(),
}

TERMINAL_STATES = frozenset(
    {
        TaskLifecycleState.COMPLETED,
        TaskLifecycleState.FAILED,
        TaskLifecycleState.EXPIRED,
        TaskLifecycleState.REVOKED,
    }
)


class ManifestError(ValueError):
    """Raised on manifest signature, attenuation, or lifecycle transition violations."""


class TaskLifecycleManager:
    """Thread-safe SQLite WAL store for signed, attenuating TaskManifests."""

    def __init__(
        self,
        db_path: str | Path = ":memory:",
        *,
        signing_secret: Optional[str] = None,
        max_delegation_depth: int = 3,
    ) -> None:
        if max_delegation_depth < 0:
            raise ValueError("max_delegation_depth must be >= 0")
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._secret = (signing_secret or secrets.token_hex(32)).encode("utf-8")
        self.max_delegation_depth = max_delegation_depth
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
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS task_manifests (
                    task_id TEXT PRIMARY KEY,
                    manifest_id TEXT UNIQUE NOT NULL,
                    agent_id TEXT NOT NULL,
                    parent_task_id TEXT,
                    state TEXT NOT NULL,
                    expires_at INTEGER NOT NULL,
                    manifest_json TEXT NOT NULL
                )
                """
            )

    def _compute_signature(self, manifest: TaskManifest) -> str:
        canonical = json.dumps(
            manifest.model_dump(mode="json", exclude={"signature"}),
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hmac.new(self._secret, canonical, hashlib.sha256).hexdigest()

    def sign_manifest(self, manifest: TaskManifest) -> TaskManifest:
        sig = self._compute_signature(manifest)
        return manifest.model_copy(update={"signature_alg": "HMAC-SHA256", "signature": sig})

    def verify_manifest(self, manifest: TaskManifest) -> bool:
        if not manifest.signature or manifest.signature_alg != "HMAC-SHA256":
            return False
        expected = self._compute_signature(manifest)
        return hmac.compare_digest(manifest.signature, expected)

    def _validate_attenuation(self, parent: TaskManifest, child: TaskManifest) -> None:
        if parent.state in TERMINAL_STATES:
            raise ManifestError(f"Cannot delegate from terminal parent task state: {parent.state.value}")
        if child.delegation_depth != parent.delegation_depth + 1:
            raise ManifestError("Child delegation_depth must equal parent.delegation_depth + 1")
        if child.delegation_depth > self.max_delegation_depth:
            raise ManifestError(f"Delegation depth {child.delegation_depth} exceeds max {self.max_delegation_depth}")
        if child.expires_at > parent.expires_at:
            raise ManifestError("Child expires_at cannot exceed parent expires_at")
        if DATA_CLASS_RANK[child.max_data_class] > DATA_CLASS_RANK[parent.max_data_class]:
            raise ManifestError("Child max_data_class cannot exceed parent max_data_class")

        # Domains: if parent restricts domains, child cannot be empty and every child domain must be covered
        if parent.allowed_domains:
            if not child.allowed_domains:
                raise ManifestError("Child allowed_domains cannot be empty when parent restricts domains")
            for d in child.allowed_domains:
                if not any(host_matches_scope(d, pd) for pd in parent.allowed_domains):
                    raise ManifestError(f"Child domain {d!r} not permitted by parent allowed_domains")
        elif child.allowed_domains:
            raise ManifestError("Child cannot add allowed_domains when parent has none")

        # Origins, methods, tools, actions: if parent is non-empty, child cannot be empty and must be subset
        for field_name in ("allowed_origins", "allowed_methods", "allowed_tools", "allowed_actions"):
            p_set = {v.lower() for v in getattr(parent, field_name)}
            c_set = {v.lower() for v in getattr(child, field_name)}
            if p_set and not c_set:
                raise ManifestError(f"Child {field_name} cannot be empty when parent restricts {field_name}")
            if not c_set.issubset(p_set):
                raise ManifestError(f"Child {field_name} exceeds parent scope")

        # Budget fields must all be <= parent budget
        pb, cb = parent.budget, child.budget
        for bfield in (
            "max_requests",
            "max_bytes_out",
            "max_bytes_in",
            "max_external_calls",
            "max_writes",
            "max_tool_calls",
            "max_duration_seconds",
        ):
            if getattr(cb, bfield) > getattr(pb, bfield):
                raise ManifestError(f"Child budget.{bfield} exceeds parent budget.{bfield}")

    def create_manifest(self, manifest: TaskManifest, *, now: Optional[int] = None) -> TaskManifest:
        """Validate, sign, and persist a new TaskManifest (enforcing attenuation if delegated)."""
        ts = int(time.time()) if now is None else int(now)
        issued_at = manifest.issued_at or ts
        expires_at = manifest.expires_at or (issued_at + manifest.budget.max_duration_seconds)
        if expires_at <= issued_at:
            raise ManifestError("expires_at must be greater than issued_at")
        if manifest.delegation_depth > self.max_delegation_depth:
            raise ManifestError("delegation_depth exceeds max_delegation_depth")

        candidate = manifest.model_copy(
            update={
                "issued_at": issued_at,
                "expires_at": expires_at,
                "state": TaskLifecycleState.CREATED,
            }
        )

        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                if candidate.parent_task_id:
                    row = self._conn.execute(
                        "SELECT manifest_json FROM task_manifests WHERE task_id = ?",
                        (candidate.parent_task_id,),
                    ).fetchone()
                    if row is None:
                        raise ManifestError(f"Unknown parent_task_id: {candidate.parent_task_id}")
                    parent = TaskManifest.model_validate_json(row["manifest_json"])
                    if not self.verify_manifest(parent):
                        raise ManifestError("Parent manifest signature invalid")
                    if parent.expires_at <= ts:
                        raise ManifestError("Parent manifest is expired")
                    self._validate_attenuation(parent, candidate)

                signed = self.sign_manifest(candidate)
                self._conn.execute(
                    """
                    INSERT INTO task_manifests (
                        task_id, manifest_id, agent_id, parent_task_id, state, expires_at, manifest_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        signed.task_id,
                        signed.manifest_id,
                        signed.agent_id,
                        signed.parent_task_id,
                        signed.state.value,
                        signed.expires_at,
                        signed.model_dump_json(),
                    ),
                )
                self._conn.execute("COMMIT")
                return signed
            except Exception:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise

    def get_manifest(self, task_id: str, *, now: Optional[int] = None) -> Optional[TaskManifest]:
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            row = self._conn.execute(
                "SELECT manifest_json FROM task_manifests WHERE task_id = ?",
                (task_id,),
            ).fetchone()
            if row is None:
                return None
            manifest = TaskManifest.model_validate_json(row["manifest_json"])
            if manifest.state in (TaskLifecycleState.CREATED, TaskLifecycleState.ACTIVE) and manifest.expires_at <= ts:
                manifest = self.transition_state(task_id, TaskLifecycleState.EXPIRED, now=ts)
            return manifest

    def transition_state(
        self,
        task_id: str,
        new_state: TaskLifecycleState,
        *,
        now: Optional[int] = None,
    ) -> TaskManifest:
        """Enforce monotonic lifecycle transitions; terminal states can never reactivate."""
        _ = now
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                row = self._conn.execute(
                    "SELECT manifest_json FROM task_manifests WHERE task_id = ?",
                    (task_id,),
                ).fetchone()
                if row is None:
                    raise ManifestError(f"Unknown task_id: {task_id}")
                current = TaskManifest.model_validate_json(row["manifest_json"])
                if new_state not in _ALLOWED_TRANSITIONS[current.state]:
                    raise ManifestError(
                        f"Illegal lifecycle transition: {current.state.value} -> {new_state.value}"
                    )
                updated = self.sign_manifest(current.model_copy(update={"state": new_state}))
                self._conn.execute(
                    "UPDATE task_manifests SET state = ?, manifest_json = ? WHERE task_id = ?",
                    (updated.state.value, updated.model_dump_json(), task_id),
                )
                # Cascade revocation atomically to all active/created descendants
                if new_state == TaskLifecycleState.REVOKED:
                    queue = [task_id]
                    while queue:
                        pid = queue.pop(0)
                        children = self._conn.execute(
                            "SELECT task_id, manifest_json FROM task_manifests WHERE parent_task_id = ?",
                            (pid,),
                        ).fetchall()
                        for ch in children:
                            cm = TaskManifest.model_validate_json(ch["manifest_json"])
                            if cm.state not in TERMINAL_STATES:
                                rev_child = self.sign_manifest(cm.model_copy(update={"state": TaskLifecycleState.REVOKED}))
                                self._conn.execute(
                                    "UPDATE task_manifests SET state = ?, manifest_json = ? WHERE task_id = ?",
                                    (rev_child.state.value, rev_child.model_dump_json(), ch["task_id"]),
                                )
                            queue.append(ch["task_id"])
                self._conn.execute("COMMIT")
                return updated
            except Exception:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise

    def ancestors_valid(self, task_id: str, *, now: Optional[int] = None) -> tuple[bool, str]:
        """Verify all ancestor manifests are validly signed, ACTIVE, and unexpired."""
        ts = int(time.time()) if now is None else int(now)
        visited: set[str] = {task_id}
        with self._lock:
            row = self._conn.execute(
                "SELECT parent_task_id FROM task_manifests WHERE task_id = ?",
                (task_id,),
            ).fetchone()
            if row is None:
                return False, "MANIFEST_NOT_FOUND"
            curr_parent = row["parent_task_id"]
            while curr_parent:
                if curr_parent in visited:
                    return False, "MANIFEST_ANCESTOR_CYCLE"
                visited.add(curr_parent)
                prow = self._conn.execute(
                    "SELECT manifest_json FROM task_manifests WHERE task_id = ?",
                    (curr_parent,),
                ).fetchone()
                if prow is None:
                    return False, "MANIFEST_ANCESTOR_MISSING"
                pm = TaskManifest.model_validate_json(prow["manifest_json"])
                if not self.verify_manifest(pm):
                    return False, "MANIFEST_ANCESTOR_INVALID_SIGNATURE"
                if pm.expires_at <= ts:
                    return False, "MANIFEST_ANCESTOR_EXPIRED"
                if pm.state != TaskLifecycleState.ACTIVE:
                    return False, f"MANIFEST_ANCESTOR_{pm.state.value}"
                curr_parent = pm.parent_task_id
        return True, "ANCESTORS_OK"

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> "TaskLifecycleManager":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
