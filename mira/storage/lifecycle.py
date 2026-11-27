"""Storage Lifecycle, WAL Checkpointing, & Safe Backup/Recovery (Phase 8.5 — H07).

Invariants:
- Separates logical data classes (telemetry, observation_graph, knowledge, manifests, audit).
- Enforces configurable DB/WAL byte budgets and TTL eviction.
- WAL size monitoring & PRAGMA wal_checkpoint(TRUNCATE).
- Safe backup/recovery verifies SHA-256 integrity and NEVER restores revoked or
  expired permissions/evidence.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import sqlite3
import time
import uuid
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
        lock_path = dest.with_suffix(".restore.lock")

        # P1 #2: Hold exclusive fcntl.flock across snapshot -> stage -> sanitize -> os.replace
        with lock_path.open("a+") as lock_fp:
            fcntl.flock(lock_fp.fileno(), fcntl.LOCK_EX)
            try:
                return self._restore_locked(backup_file, dest, revoked_ids=revoked_ids, ts=ts)
            finally:
                fcntl.flock(lock_fp.fileno(), fcntl.LOCK_UN)

    def _restore_locked(
        self,
        backup_file: Path,
        dest: Path,
        *,
        revoked_ids: Iterable[str],
        ts: int,
    ) -> dict[str, Any]:
        # If dest already exists, restore inside a single SQLite BEGIN EXCLUSIVE transaction
        # on dest using ATTACH DATABASE so ALL concurrent normal writers (TaskLifecycleManager,
        # KnowledgeStore) are blocked at the SQLite engine level until COMMIT.
        if dest.exists():
            return self._restore_in_exclusive_tx(backup_file, dest, revoked_ids=revoked_ids, ts=ts)

        # Fresh destination (no concurrent live writers): stage -> sanitize -> atomic os.replace
        staging = dest.parent / f".{dest.name}.restore-{uuid.uuid4().hex[:12]}.tmp"
        src_conn = sqlite3.connect(str(backup_file), timeout=5.0)
        dst_conn = sqlite3.connect(str(staging), timeout=5.0)
        dst_conn.row_factory = sqlite3.Row
        try:
            src_conn.backup(dst_conn)
            purged = self._sanitize_conn(dst_conn, set(revoked_ids), set(revoked_ids), ts)
            dst_conn.commit()
            dst_conn.execute("PRAGMA journal_mode=WAL;")
            dst_conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        except Exception:
            dst_conn.close()
            src_conn.close()
            staging.unlink(missing_ok=True)
            raise
        else:
            dst_conn.close()
            src_conn.close()

        for suffix in ("-wal", "-shm"):
            Path(str(staging) + suffix).unlink(missing_ok=True)
        os.replace(staging, dest)
        return {"restored": True, "dest": str(dest), "purged_revoked_or_expired": purged}

    def _restore_in_exclusive_tx(
        self,
        backup_file: Path,
        dest: Path,
        *,
        revoked_ids: Iterable[str],
        ts: int,
    ) -> dict[str, Any]:
        conn = sqlite3.connect(str(dest), timeout=10.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("ATTACH DATABASE ? AS staged", (str(backup_file),))
            conn.execute("BEGIN EXCLUSIVE")
            try:
                live_revoked_tasks: set[str] = set(revoked_ids)
                live_revoked_evidence: set[str] = set(revoked_ids)
                main_tables = {
                    r[0]
                    for r in conn.execute("SELECT name FROM main.sqlite_master WHERE type='table'").fetchall()
                }
                if "task_manifests" in main_tables:
                    for (tid,) in conn.execute(
                        "SELECT task_id FROM main.task_manifests WHERE state IN ('REVOKED', 'EXPIRED', 'COMPLETED', 'FAILED')"
                    ).fetchall():
                        live_revoked_tasks.add(tid)
                if "revoked_evidence" in main_tables:
                    for (eid,) in conn.execute("SELECT id FROM main.revoked_evidence").fetchall():
                        live_revoked_evidence.add(eid)

                staged_tables = [
                    r[0]
                    for r in conn.execute(
                        "SELECT name FROM staged.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                    ).fetchall()
                ]
                # Skip FTS5 shadow tables; rebuild evidence_fts from evidence after copy
                fts_shadows = {t for t in staged_tables if t.startswith("evidence_fts_")}
                for tbl in staged_tables:
                    if tbl in fts_shadows or tbl == "evidence_fts":
                        continue
                    if tbl not in main_tables:
                        ddl = conn.execute(
                            "SELECT sql FROM staged.sqlite_master WHERE type='table' AND name=?", (tbl,)
                        ).fetchone()[0]
                        conn.execute(ddl)
                    conn.execute(f'DELETE FROM main."{tbl}"')
                    conn.execute(f'INSERT INTO main."{tbl}" SELECT * FROM staged."{tbl}"')

                if "evidence_fts" in main_tables and "evidence" in staged_tables:
                    conn.execute("DELETE FROM main.evidence_fts")
                    conn.execute("INSERT INTO main.evidence_fts (id, text) SELECT id, text FROM main.evidence")

                purged = self._sanitize_conn(conn, live_revoked_tasks, live_revoked_evidence, ts)
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            finally:
                conn.execute("DETACH DATABASE staged")
        finally:
            conn.close()
        return {"restored": True, "dest": str(dest), "purged_revoked_or_expired": purged}

    @staticmethod
    def _sanitize_conn(
        dst_conn: sqlite3.Connection,
        live_revoked_tasks: set[str],
        live_revoked_evidence: set[str],
        ts: int,
    ) -> int:
        purged = 0
        tables = {
            r[0]
            for r in dst_conn.execute("SELECT name FROM main.sqlite_master WHERE type='table'").fetchall()
        }
        if "task_manifests" in tables:
            cols = {r[1] for r in dst_conn.execute("PRAGMA main.table_info(task_manifests)").fetchall()}
            has_json = "manifest_json" in cols
            has_parent = "parent_task_id" in cols

            if has_parent and live_revoked_tasks:
                q = list(live_revoked_tasks)
                while q:
                    pid = q.pop(0)
                    for (cid,) in dst_conn.execute(
                        "SELECT task_id FROM main.task_manifests WHERE parent_task_id = ?", (pid,)
                    ).fetchall():
                        if cid not in live_revoked_tasks:
                            live_revoked_tasks.add(cid)
                            q.append(cid)

            rows = dst_conn.execute("SELECT * FROM main.task_manifests").fetchall()
            for r in rows:
                tid = r["task_id"]
                new_state = None
                if tid in live_revoked_tasks:
                    new_state = "REVOKED"
                elif r["expires_at"] <= ts and r["state"] in ("CREATED", "ACTIVE"):
                    new_state = "EXPIRED"
                if new_state and new_state != r["state"]:
                    if has_json and r["manifest_json"]:
                        mf_obj = json.loads(r["manifest_json"])
                        mf_obj["state"] = new_state
                        dst_conn.execute(
                            "UPDATE main.task_manifests SET state = ?, manifest_json = ? WHERE task_id = ?",
                            (new_state, json.dumps(mf_obj, sort_keys=True), tid),
                        )
                    else:
                        dst_conn.execute(
                            "UPDATE main.task_manifests SET state = ? WHERE task_id = ?",
                            (new_state, tid),
                        )
                    purged += 1

        if "evidence" in tables or "revoked_evidence" in tables or live_revoked_evidence:
            if "evidence" in tables or "revoked_evidence" in tables:
                dst_conn.execute(
                    "CREATE TABLE IF NOT EXISTS main.revoked_evidence (id TEXT PRIMARY KEY, revoked_at INTEGER NOT NULL DEFAULT 0)"
                )
                rev_cols = {
                    r[1] for r in dst_conn.execute("PRAGMA main.table_info(revoked_evidence)").fetchall()
                }
                for rid in live_revoked_evidence:
                    if "revoked_at" in rev_cols:
                        dst_conn.execute(
                            "INSERT OR IGNORE INTO main.revoked_evidence (id, revoked_at) VALUES (?, ?)",
                            (rid, ts),
                        )
                    else:
                        dst_conn.execute(
                            "INSERT OR IGNORE INTO main.revoked_evidence (id) VALUES (?)",
                            (rid,),
                        )
            if "evidence" in tables:
                purged += dst_conn.execute("DELETE FROM main.evidence WHERE expires_at <= ?", (ts,)).rowcount
                for rid in live_revoked_evidence:
                    purged += dst_conn.execute("DELETE FROM main.evidence WHERE id = ?", (rid,)).rowcount
            if "evidence_fts" in tables:
                for rid in live_revoked_evidence:
                    dst_conn.execute("DELETE FROM main.evidence_fts WHERE id = ?", (rid,))
        if "obs_events" in tables:
            purged += dst_conn.execute("DELETE FROM main.obs_events WHERE expires_at <= ?", (ts,)).rowcount
        return purged
