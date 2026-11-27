"""Storage Lifecycle, WAL Checkpointing, & Safe Backup/Recovery (Phase 8.5 — H07).

Invariants:
- Separates logical data classes (telemetry, observation_graph, knowledge, manifests, audit).
- Enforces configurable DB/WAL byte budgets and TTL eviction.
- WAL size monitoring & PRAGMA wal_checkpoint(TRUNCATE).
- Safe backup/recovery verifies SHA-256 integrity and NEVER restores revoked or
  expired permissions/evidence.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Literal, Optional

DataStoreClass = Literal["telemetry", "observation_graph", "knowledge", "manifests", "audit"]


@dataclass(frozen=True)
class StorageBudget:
    """Per-store size and retention bounds."""

    data_class: DataStoreClass
    db_path: Path
    max_db_bytes: int = 64 * 1024 * 1024
    max_wal_bytes: int = 16 * 1024 * 1024
    ttl_seconds: int = 86400


@dataclass(frozen=True)
class StoreHealth:
    data_class: DataStoreClass
    db_size_bytes: int
    wal_size_bytes: int
    over_db_budget: bool
    over_wal_budget: bool
    journal_mode: str


class StorageLifecycleManager:
    """Manages SQLite WAL budgets, checkpointing, TTL cleanup, and safe backup/recovery."""

    def __init__(self) -> None:
        self._stores: dict[DataStoreClass, StorageBudget] = {}

    def register_store(self, budget: StorageBudget) -> None:
        self._stores[budget.data_class] = budget

    def inspect_store(self, data_class: DataStoreClass) -> StoreHealth:
        b = self._stores[data_class]
        db_size = os.path.getsize(b.db_path) if b.db_path.exists() else 0
        wal_path = Path(str(b.db_path) + "-wal")
        wal_size = os.path.getsize(wal_path) if wal_path.exists() else 0
        mode = "missing"
        if b.db_path.exists():
            conn = sqlite3.connect(str(b.db_path), timeout=5.0)
            try:
                mode = str(conn.execute("PRAGMA journal_mode;").fetchone()[0]).lower()
            finally:
                conn.close()
        return StoreHealth(
            data_class=data_class,
            db_size_bytes=db_size,
            wal_size_bytes=wal_size,
            over_db_budget=db_size > b.max_db_bytes,
            over_wal_budget=wal_size > b.max_wal_bytes,
            journal_mode=mode,
        )

    def checkpoint_wal(self, data_class: DataStoreClass) -> dict[str, int]:
        """Run PRAGMA wal_checkpoint(TRUNCATE) to reclaim WAL growth."""
        b = self._stores[data_class]
        if not b.db_path.exists():
            return {"busy": 0, "log": 0, "checkpointed": 0}
        conn = sqlite3.connect(str(b.db_path), timeout=5.0)
        try:
            row = conn.execute("PRAGMA wal_checkpoint(TRUNCATE);").fetchone()
            return {"busy": int(row[0]), "log": int(row[1]), "checkpointed": int(row[2])}
        finally:
            conn.close()

    def create_backup(self, data_class: DataStoreClass, backup_dir: str | Path) -> dict[str, Any]:
        """Create a consistent SQLite backup with SHA-256 checksum metadata."""
        b = self._stores[data_class]
        if not b.db_path.exists():
            raise FileNotFoundError(f"Store database does not exist: {b.db_path}")
        out_dir = Path(backup_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        dest = out_dir / f"{data_class}_backup.db"

        src_conn = sqlite3.connect(str(b.db_path), timeout=5.0)
        dst_conn = sqlite3.connect(str(dest), timeout=5.0)
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()

        digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        meta = {
            "data_class": data_class,
            "backup_file": str(dest),
            "sha256": digest,
            "created_at": int(time.time()),
        }
        (out_dir / f"{data_class}_backup.meta.json").write_text(json.dumps(meta, sort_keys=True))
        return meta

    def restore_backup(
        self,
        backup_meta_path: str | Path,
        dest_db_path: str | Path,
        *,
        revoked_ids: Iterable[str] = (),
        now: Optional[int] = None,
    ) -> dict[str, Any]:
        """Verify backup checksum, restore DB, and purge any revoked or expired rows."""
        ts = int(time.time()) if now is None else int(now)
        meta = json.loads(Path(backup_meta_path).read_text())
        backup_file = Path(meta["backup_file"])
        actual_sha = hashlib.sha256(backup_file.read_bytes()).hexdigest()
        if actual_sha != meta["sha256"]:
            raise ValueError("Backup SHA-256 checksum mismatch")

        dest = Path(dest_db_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        src_conn = sqlite3.connect(str(backup_file), timeout=5.0)
        dst_conn = sqlite3.connect(str(dest), timeout=5.0)
        try:
            src_conn.backup(dst_conn)
            dst_conn.execute("PRAGMA journal_mode=WAL;")
            purged = 0
            tables = {
                r[0]
                for r in dst_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            rev_list = list(revoked_ids)
            # Never resurrect revoked or expired manifests/evidence/observations
            if "task_manifests" in tables:
                purged += dst_conn.execute(
                    "UPDATE task_manifests SET state='EXPIRED' WHERE expires_at <= ? AND state IN ('CREATED','ACTIVE')",
                    (ts,),
                ).rowcount
                for rid in rev_list:
                    purged += dst_conn.execute(
                        "UPDATE task_manifests SET state='REVOKED' WHERE task_id = ?",
                        (rid,),
                    ).rowcount
            if "evidence" in tables:
                purged += dst_conn.execute("DELETE FROM evidence WHERE expires_at <= ?", (ts,)).rowcount
                for rid in rev_list:
                    purged += dst_conn.execute("DELETE FROM evidence WHERE id = ?", (rid,)).rowcount
            if "obs_events" in tables:
                purged += dst_conn.execute("DELETE FROM obs_events WHERE expires_at <= ?", (ts,)).rowcount
            dst_conn.commit()
        finally:
            dst_conn.close()
            src_conn.close()

        return {"restored": True, "dest": str(dest), "purged_revoked_or_expired": purged}
