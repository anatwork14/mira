"""Temporal Observation Graph — SQLite WAL store separate from KnowledgeStore (Phase 6B — T03).

Invariants:
- Completely separate SQLite WAL database from KnowledgeStore.
- Never auto-promotes observations to KnowledgeStore.
- Never persists raw payloads, secrets, credentials, cookies, or Authorization headers.
- Enforces 300s default window, max 64 observations per session, configurable
  max_sessions, TTL eviction, and bounded 1-2 hop traversal.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Optional

from mira.contracts import Decision, Direction, ObservationEvent
from mira.storage.telemetry import _validate_privacy_safe

ALLOWED_RELATIONS = frozenset(
    {
        "RESPONSE_TO",
        "PRECEDES",
        "SAME_VERIFIED_SESSION",
        "TARGETS",
        "OBSERVED_INDICATOR",
        "ASSOCIATED_FINDING",
        "BLOCKED_BY",
        "WITHHELD_BY",
    }
)


class ObservationGraph:
    """Thread-safe bounded SQLite WAL Temporal Observation Graph."""

    def __init__(
        self,
        db_path: str | Path = ":memory:",
        *,
        window_seconds: int = 300,
        max_observations_per_session: int = 64,
        max_sessions: int = 1024,
    ) -> None:
        if window_seconds <= 0 or max_observations_per_session <= 0 or max_sessions <= 0:
            raise ValueError("Graph bounds must be positive integers")
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.window_seconds = window_seconds
        self.max_observations_per_session = max_observations_per_session
        self.max_sessions = max_sessions
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=5.0)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("PRAGMA synchronous=NORMAL;")
            cur.execute("PRAGMA foreign_keys=ON;")
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS obs_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT UNIQUE NOT NULL,
                    flow_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    node_type TEXT NOT NULL,
                    canonical_host TEXT NOT NULL,
                    direction TEXT,
                    decision TEXT,
                    reason_codes_json TEXT NOT NULL,
                    indicator_keys_json TEXT NOT NULL,
                    observed_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_obs_session ON obs_events(session_id, observed_at);
                CREATE INDEX IF NOT EXISTS idx_obs_expires ON obs_events(expires_at);
                CREATE INDEX IF NOT EXISTS idx_obs_flow ON obs_events(flow_id);

                CREATE TABLE IF NOT EXISTS obs_edges (
                    src TEXT NOT NULL,
                    dst TEXT NOT NULL,
                    relation TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    expires_at INTEGER NOT NULL,
                    PRIMARY KEY (src, dst, relation, session_id)
                );
                CREATE INDEX IF NOT EXISTS idx_obs_edges_src ON obs_edges(src);
                CREATE INDEX IF NOT EXISTS idx_obs_edges_exp ON obs_edges(expires_at);
                """
            )
            self._conn.commit()

    def evict_expired(self, *, now: Optional[int] = None) -> int:
        """Delete expired observations and edges."""
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            c1 = self._conn.execute("DELETE FROM obs_events WHERE expires_at <= ?", (ts,)).rowcount
            c2 = self._conn.execute("DELETE FROM obs_edges WHERE expires_at <= ?", (ts,)).rowcount
            self._conn.commit()
            return int(c1 + c2)

    def _enforce_caps(self, session_id: str) -> None:
        # 1. Max observations per session (default 64)
        count = self._conn.execute(
            "SELECT COUNT(*) FROM obs_events WHERE session_id = ?", (session_id,)
        ).fetchone()[0]
        if count > self.max_observations_per_session:
            overflow = count - self.max_observations_per_session
            old_rows = self._conn.execute(
                "SELECT event_id FROM obs_events WHERE session_id = ? ORDER BY observed_at ASC, seq ASC LIMIT ?",
                (session_id, overflow),
            ).fetchall()
            old_ids = [r["event_id"] for r in old_rows]
            for eid in old_ids:
                self._conn.execute("DELETE FROM obs_events WHERE event_id = ?", (eid,))
                self._conn.execute("DELETE FROM obs_edges WHERE src = ? OR dst = ?", (eid, eid))

        # 2. Max active sessions
        sess_rows = self._conn.execute(
            "SELECT session_id, MAX(observed_at) AS last_ts FROM obs_events GROUP BY session_id ORDER BY last_ts ASC"
        ).fetchall()
        if len(sess_rows) > self.max_sessions:
            to_drop = [r["session_id"] for r in sess_rows[: len(sess_rows) - self.max_sessions]]
            for sid in to_drop:
                self._conn.execute("DELETE FROM obs_events WHERE session_id = ?", (sid,))
                self._conn.execute("DELETE FROM obs_edges WHERE session_id = ?", (sid,))

    def add_edge(
        self,
        src: str,
        dst: str,
        relation: str,
        session_id: str,
        expires_at: int,
    ) -> None:
        if relation not in ALLOWED_RELATIONS:
            raise ValueError(f"Unsupported observation graph relation: {relation!r}")
        _validate_privacy_safe({"src": src, "dst": dst, "session_id": session_id})
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO obs_edges (src, dst, relation, session_id, expires_at) VALUES (?, ?, ?, ?, ?)",
                (src, dst, relation, session_id, int(expires_at)),
            )
            self._conn.commit()

    def record_event(
        self,
        event: ObservationEvent,
        *,
        verified_session: bool = False,
        now: Optional[int] = None,
    ) -> None:
        """Persist a sanitized ObservationEvent with automatic PRECEDES/TARGETS/indicator edges."""
        _validate_privacy_safe(event.model_dump(mode="json"))
        ts = event.observed_at if now is None else int(now)

        # Enforce window_seconds cap on expires_at
        capped_expires = min(event.expires_at, event.observed_at + self.window_seconds)

        with self._lock:
            self.evict_expired(now=ts)
            prev = self._conn.execute(
                "SELECT event_id FROM obs_events WHERE session_id = ? ORDER BY observed_at DESC, seq DESC LIMIT 1",
                (event.session_id,),
            ).fetchone()

            self._conn.execute(
                """
                INSERT OR REPLACE INTO obs_events (
                    event_id, flow_id, session_id, node_type, canonical_host,
                    direction, decision, reason_codes_json, indicator_keys_json,
                    observed_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.flow_id,
                    event.session_id,
                    event.node_type,
                    event.canonical_host,
                    event.direction.value if event.direction else None,
                    event.decision.value if event.decision else None,
                    json.dumps(event.reason_codes),
                    json.dumps(event.indicator_keys),
                    event.observed_at,
                    capped_expires,
                ),
            )

            # Automatic temporal & structural edges
            self._conn.execute(
                "INSERT OR REPLACE INTO obs_edges VALUES (?, ?, ?, ?, ?)",
                (event.event_id, f"dest:{event.canonical_host}", "TARGETS", event.session_id, capped_expires),
            )
            if prev is not None and prev["event_id"] != event.event_id:
                self._conn.execute(
                    "INSERT OR REPLACE INTO obs_edges VALUES (?, ?, ?, ?, ?)",
                    (prev["event_id"], event.event_id, "PRECEDES", event.session_id, capped_expires),
                )
            if verified_session:
                self._conn.execute(
                    "INSERT OR REPLACE INTO obs_edges VALUES (?, ?, ?, ?, ?)",
                    (event.event_id, f"session:{event.session_id}", "SAME_VERIFIED_SESSION", event.session_id, capped_expires),
                )
            for ind in event.indicator_keys:
                self._conn.execute(
                    "INSERT OR REPLACE INTO obs_edges VALUES (?, ?, ?, ?, ?)",
                    (event.event_id, ind, "OBSERVED_INDICATOR", event.session_id, capped_expires),
                )

            self._enforce_caps(event.session_id)
            self._conn.commit()

    def session_events(self, session_id: str, *, now: Optional[int] = None) -> list[ObservationEvent]:
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            self.evict_expired(now=ts)
            rows = self._conn.execute(
                "SELECT * FROM obs_events WHERE session_id = ? AND expires_at > ? ORDER BY observed_at ASC, seq ASC",
                (session_id, ts),
            ).fetchall()
        return [
            ObservationEvent(
                event_id=r["event_id"],
                flow_id=r["flow_id"],
                session_id=r["session_id"],
                node_type=r["node_type"],
                canonical_host=r["canonical_host"],
                direction=Direction(r["direction"]) if r["direction"] else None,
                decision=Decision(r["decision"]) if r["decision"] else None,
                reason_codes=json.loads(r["reason_codes_json"]),
                indicator_keys=json.loads(r["indicator_keys_json"]),
                observed_at=r["observed_at"],
                expires_at=r["expires_at"],
            )
            for r in rows
        ]

    def traverse(
        self,
        start_id: str,
        *,
        hops: int = 2,
        max_nodes: int = 32,
        now: Optional[int] = None,
    ) -> dict[str, Any]:
        """Bounded 1-2 hop traversal across active observation edges."""
        if not (1 <= hops <= 2):
            raise ValueError("hops must be 1 or 2")
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            self.evict_expired(now=ts)
            visited: set[str] = {start_id}
            edges: list[dict[str, str]] = []
            queue: deque[tuple[str, int]] = deque([(start_id, 0)])
            truncated = False

            while queue:
                curr, depth = queue.popleft()
                if depth >= hops:
                    continue
                rows = self._conn.execute(
                    "SELECT src, dst, relation, session_id FROM obs_edges WHERE src = ? AND expires_at > ?",
                    (curr, ts),
                ).fetchall()
                for r in rows:
                    edges.append(
                        {
                            "src": r["src"],
                            "dst": r["dst"],
                            "relation": r["relation"],
                            "session_id": r["session_id"],
                        }
                    )
                    nxt = r["dst"]
                    if nxt not in visited:
                        if len(visited) >= max_nodes:
                            truncated = True
                            continue
                        visited.add(nxt)
                        queue.append((nxt, depth + 1))

        return {"nodes": sorted(visited), "edges": edges, "truncated": truncated}

    def stats(self, *, now: Optional[int] = None) -> dict[str, Any]:
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            self.evict_expired(now=ts)
            mode = self._conn.execute("PRAGMA journal_mode;").fetchone()[0]
            ev_count = self._conn.execute("SELECT COUNT(*) FROM obs_events").fetchone()[0]
            edge_count = self._conn.execute("SELECT COUNT(*) FROM obs_edges").fetchone()[0]
            sess_count = self._conn.execute("SELECT COUNT(DISTINCT session_id) FROM obs_events").fetchone()[0]
        return {
            "journal_mode": str(mode).lower(),
            "events_count": int(ev_count),
            "edges_count": int(edge_count),
            "sessions_count": int(sess_count),
        }

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> "ObservationGraph":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
