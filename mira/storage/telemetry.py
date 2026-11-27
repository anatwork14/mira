"""Privacy-preserving SQLite WAL operational telemetry store (Milestone M11).

Invariants:
- SQLite WAL mode enabled (`PRAGMA journal_mode=WAL`).
- Persists ONLY typed, sanitized contract records (`ExecutionReceipt`,
  `SecurityEvent`, `ResourceMetrics`).
- Zero raw bodies, credentials, cookies, Authorization headers, or full
  sensitive URLs are ever written to disk.
- Defensive privacy guard rejects any record containing forbidden sensitive
  patterns before insertion.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from mira.contracts import (
    Decision,
    Direction,
    ExecutionOutcome,
    ExecutionReceipt,
    InspectionStatus,
    ResourceMetrics,
    SecurityCategory,
    SecurityEvent,
)
from mira.policy.engine import detect_secrets


class PrivacyViolationError(ValueError):
    """Raised if a telemetry record attempts to persist forbidden sensitive data."""


_FORBIDDEN_TELEMETRY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("authorization_header", re.compile(r"(?i)\bauthorization\s*:\s*(?:bearer|basic|token)\b")),
    ("cookie_header", re.compile(r"(?i)\b(?:set-cookie|cookie)\s*:\s*[^;\s]+=")),
    ("embedded_url_creds", re.compile(r"https?://[^/\s:@]+:[^/\s@]+@")),
    ("sensitive_query_value", re.compile(r"(?i)[?&](?:api_key|token|access_token|password|secret)=[^&\s]{4,}")),
)


def _validate_privacy_safe(fields: dict[str, Any]) -> None:
    """Ensure no forbidden secret, header, cookie, or sensitive URL leaks into SQLite."""
    for key, val in fields.items():
        if val is None:
            continue
        text = val if isinstance(val, str) else json.dumps(val, sort_keys=True)
        if detect_secrets(text):
            raise PrivacyViolationError(
                f"Refusing to persist secret pattern in telemetry field {key!r}"
            )
        for label, pat in _FORBIDDEN_TELEMETRY_PATTERNS:
            if pat.search(text):
                raise PrivacyViolationError(
                    f"Refusing to persist forbidden {label} in telemetry field {key!r}"
                )


class TelemetryStore:
    """Thread-safe SQLite WAL store for sanitized MIRA operational telemetry."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(
            str(self.db_path),
            check_same_thread=False,
            timeout=10.0,
        )
        self._conn.row_factory = sqlite3.Row
        self._configure_and_init()

    def _configure_and_init(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("PRAGMA synchronous=NORMAL;")
            cur.execute("PRAGMA foreign_keys=ON;")
            cur.execute("PRAGMA temp_store=MEMORY;")

            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS execution_receipts (
                    receipt_id TEXT PRIMARY KEY,
                    flow_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    canonical_host TEXT NOT NULL,
                    http_method TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    execution_outcome TEXT NOT NULL,
                    inspection_coverage TEXT NOT NULL,
                    reason_codes_json TEXT NOT NULL,
                    evidence_ids_json TEXT NOT NULL,
                    policy_version TEXT NOT NULL,
                    knowledge_version INTEGER NOT NULL,
                    model_version TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_receipts_flow ON execution_receipts(flow_id);
                CREATE INDEX IF NOT EXISTS idx_receipts_ts ON execution_receipts(timestamp);

                CREATE TABLE IF NOT EXISTS security_events (
                    event_id TEXT PRIMARY KEY,
                    flow_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    canonical_host TEXT NOT NULL,
                    http_method TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    status_code INTEGER,
                    request_decision TEXT,
                    response_decision TEXT,
                    execution_outcome TEXT NOT NULL,
                    inspection_coverage TEXT NOT NULL,
                    categories_json TEXT NOT NULL,
                    reason_codes_json TEXT NOT NULL,
                    matched_rule_ids_json TEXT NOT NULL,
                    evidence_ids_json TEXT NOT NULL,
                    model_invoked INTEGER NOT NULL,
                    model_version TEXT NOT NULL,
                    cache_hit INTEGER NOT NULL,
                    latency_ms REAL NOT NULL,
                    safe_resolution TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_events_host ON security_events(canonical_host);
                CREATE INDEX IF NOT EXISTS idx_events_ts ON security_events(timestamp);

                CREATE TABLE IF NOT EXISTS resource_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_metrics_ts ON resource_metrics(timestamp);

                CREATE TABLE IF NOT EXISTS request_traces (
                    trace_id TEXT PRIMARY KEY,
                    flow_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    canonical_host TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    path_taken TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    total_ms REAL NOT NULL,
                    spans_json TEXT NOT NULL,
                    reason_codes_json TEXT NOT NULL,
                    evidence_ids_json TEXT NOT NULL,
                    model_version TEXT NOT NULL,
                    policy_version TEXT NOT NULL,
                    knowledge_version INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_traces_flow ON request_traces(flow_id);
                CREATE INDEX IF NOT EXISTS idx_traces_ts ON request_traces(timestamp);

                CREATE TABLE IF NOT EXISTS structured_logs (
                    log_id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    level TEXT NOT NULL,
                    service TEXT NOT NULL,
                    correlation_id TEXT NOT NULL,
                    event_id TEXT,
                    message TEXT NOT NULL,
                    fields_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_logs_ts ON structured_logs(timestamp);
                CREATE INDEX IF NOT EXISTS idx_logs_corr ON structured_logs(correlation_id);
                CREATE INDEX IF NOT EXISTS idx_logs_svc ON structured_logs(service, level);
                """
            )
            self._conn.commit()

    def record_receipt(self, receipt: ExecutionReceipt) -> None:
        """Persist a sanitized ExecutionReceipt."""
        _validate_privacy_safe(receipt.model_dump(mode="json"))
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO execution_receipts (
                    receipt_id, flow_id, timestamp, direction, canonical_host,
                    http_method, decision, execution_outcome, inspection_coverage,
                    reason_codes_json, evidence_ids_json, policy_version,
                    knowledge_version, model_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    receipt.receipt_id,
                    receipt.flow_id,
                    receipt.timestamp.isoformat(),
                    receipt.direction.value,
                    receipt.canonical_host,
                    receipt.http_method,
                    receipt.decision.value,
                    receipt.execution_outcome.value,
                    receipt.inspection_coverage.value,
                    json.dumps(receipt.reason_codes),
                    json.dumps(receipt.evidence_ids),
                    receipt.policy_version,
                    receipt.knowledge_version,
                    receipt.model_version,
                ),
            )
            self._conn.commit()

    def record_event(self, event: SecurityEvent) -> None:
        """Persist a sanitized SecurityEvent."""
        _validate_privacy_safe(event.model_dump(mode="json"))
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO security_events (
                    event_id, flow_id, timestamp, canonical_host, http_method,
                    content_type, status_code, request_decision, response_decision,
                    execution_outcome, inspection_coverage, categories_json,
                    reason_codes_json, matched_rule_ids_json, evidence_ids_json,
                    model_invoked, model_version, cache_hit, latency_ms, safe_resolution
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.flow_id,
                    event.timestamp.isoformat(),
                    event.canonical_host,
                    event.http_method,
                    event.content_type,
                    event.status_code,
                    event.request_decision.value if event.request_decision else None,
                    event.response_decision.value if event.response_decision else None,
                    event.execution_outcome.value,
                    event.inspection_coverage.value,
                    json.dumps([c.value for c in event.categories]),
                    json.dumps(event.reason_codes),
                    json.dumps(event.matched_rule_ids),
                    json.dumps(event.evidence_ids),
                    1 if event.model_invoked else 0,
                    event.model_version,
                    1 if event.cache_hit else 0,
                    event.latency_ms,
                    event.safe_resolution,
                ),
            )
            self._conn.commit()

    def record_metrics(self, metrics: ResourceMetrics) -> None:
        """Persist a ResourceMetrics snapshot."""
        _validate_privacy_safe(metrics.model_dump(mode="json"))
        with self._lock:
            self._conn.execute(
                "INSERT INTO resource_metrics (timestamp, payload_json) VALUES (?, ?)",
                (metrics.timestamp.isoformat(), metrics.model_dump_json()),
            )
            self._conn.commit()

    def list_receipts(
        self, limit: int = 100, flow_id: Optional[str] = None
    ) -> list[ExecutionReceipt]:
        with self._lock:
            if flow_id is not None:
                rows = self._conn.execute(
                    "SELECT * FROM execution_receipts WHERE flow_id = ? ORDER BY timestamp DESC LIMIT ?",
                    (flow_id, limit),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM execution_receipts ORDER BY timestamp DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [
            ExecutionReceipt(
                receipt_id=r["receipt_id"],
                flow_id=r["flow_id"],
                timestamp=datetime.fromisoformat(r["timestamp"]),
                direction=Direction(r["direction"]),
                canonical_host=r["canonical_host"],
                http_method=r["http_method"],
                decision=Decision(r["decision"]),
                execution_outcome=ExecutionOutcome(r["execution_outcome"]),
                inspection_coverage=InspectionStatus(r["inspection_coverage"]),
                reason_codes=json.loads(r["reason_codes_json"]),
                evidence_ids=json.loads(r["evidence_ids_json"]),
                policy_version=r["policy_version"],
                knowledge_version=r["knowledge_version"],
                model_version=r["model_version"],
            )
            for r in rows
        ]

    def list_events(
        self, limit: int = 100, host: Optional[str] = None
    ) -> list[SecurityEvent]:
        with self._lock:
            if host is not None:
                rows = self._conn.execute(
                    "SELECT * FROM security_events WHERE canonical_host = ? ORDER BY timestamp DESC LIMIT ?",
                    (host, limit),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM security_events ORDER BY timestamp DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [
            SecurityEvent(
                event_id=r["event_id"],
                flow_id=r["flow_id"],
                timestamp=datetime.fromisoformat(r["timestamp"]),
                canonical_host=r["canonical_host"],
                http_method=r["http_method"],
                content_type=r["content_type"],
                status_code=r["status_code"],
                request_decision=Decision(r["request_decision"]) if r["request_decision"] else None,
                response_decision=Decision(r["response_decision"]) if r["response_decision"] else None,
                execution_outcome=ExecutionOutcome(r["execution_outcome"]),
                inspection_coverage=InspectionStatus(r["inspection_coverage"]),
                categories=[SecurityCategory(c) for c in json.loads(r["categories_json"])],
                reason_codes=json.loads(r["reason_codes_json"]),
                matched_rule_ids=json.loads(r["matched_rule_ids_json"]),
                evidence_ids=json.loads(r["evidence_ids_json"]),
                model_invoked=bool(r["model_invoked"]),
                model_version=r["model_version"],
                cache_hit=bool(r["cache_hit"]),
                latency_ms=r["latency_ms"],
                safe_resolution=r["safe_resolution"],
            )
            for r in rows
        ]

    def latest_metrics(self) -> Optional[ResourceMetrics]:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM resource_metrics ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if row is None:
            return None
        return ResourceMetrics.model_validate_json(row["payload_json"])

    def get_metrics(self) -> ResourceMetrics:
        """Compute live ResourceMetrics from persisted SQLite telemetry tables."""
        stats = self.db_stats()
        with self._lock:
            rows = self._conn.execute(
                "SELECT execution_outcome, model_invoked, cache_hit, latency_ms FROM security_events"
            ).fetchall()
        forwarded = sum(1 for r in rows if r["execution_outcome"] == ExecutionOutcome.FORWARDED.value)
        blocked = sum(
            1
            for r in rows
            if r["execution_outcome"]
            in (ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM.value, ExecutionOutcome.ERROR_FAIL_CLOSED.value)
        )
        delivered = sum(1 for r in rows if r["execution_outcome"] == ExecutionOutcome.DELIVERED_TO_CLIENT.value)
        withheld = sum(1 for r in rows if r["execution_outcome"] == ExecutionOutcome.WITHHELD_FROM_CLIENT.value)
        warns = sum(1 for r in rows if r["execution_outcome"] == ExecutionOutcome.HELD_WARN.value)
        model_inv = sum(1 for r in rows if r["model_invoked"])
        cache_hits = sum(1 for r in rows if r["cache_hit"])
        latencies = sorted(float(r["latency_ms"]) for r in rows)
        p50 = latencies[len(latencies) // 2] if latencies else 0.0
        p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))] if latencies else 0.0
        return ResourceMetrics(
            db_size_bytes=stats["db_size_bytes"],
            wal_size_bytes=stats["wal_size_bytes"],
            observed_flows=len(rows),
            forwarded_requests=forwarded,
            blocked_requests=blocked,
            delivered_responses=delivered,
            withheld_responses=withheld,
            warn_count=warns,
            model_invocations=model_inv,
            cache_hits=cache_hits,
            p50_latency_ms=p50,
            p95_latency_ms=p95,
        )

    def get_event(self, event_id: str) -> Optional[SecurityEvent]:
        """Return a single sanitized SecurityEvent by event_id."""
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM security_events WHERE event_id = ?", (event_id,)
            ).fetchone()
        if row is None:
            return None
        from mira.contracts import SecurityEvent

        return SecurityEvent(
            event_id=row["event_id"],
            flow_id=row["flow_id"],
            timestamp=datetime.fromisoformat(row["timestamp"]),
            canonical_host=row["canonical_host"],
            http_method=row["http_method"],
            content_type=row["content_type"],
            status_code=row["status_code"],
            request_decision=Decision(row["request_decision"]) if row["request_decision"] else None,
            response_decision=Decision(row["response_decision"]) if row["response_decision"] else None,
            execution_outcome=ExecutionOutcome(row["execution_outcome"]),
            inspection_coverage=InspectionStatus(row["inspection_coverage"]),
            categories=[SecurityCategory(c) for c in json.loads(row["categories_json"])],
            reason_codes=json.loads(row["reason_codes_json"]),
            matched_rule_ids=json.loads(row["matched_rule_ids_json"]),
            evidence_ids=json.loads(row["evidence_ids_json"]),
            model_invoked=bool(row["model_invoked"]),
            model_version=row["model_version"],
            cache_hit=bool(row["cache_hit"]),
            latency_ms=float(row["latency_ms"]),
            safe_resolution=row["safe_resolution"],
        )

    def record_trace(
        self,
        *,
        trace_id: str,
        flow_id: str,
        canonical_host: str,
        direction: str,
        path_taken: str,
        decision: str,
        total_ms: float,
        spans: list[dict[str, Any]],
        reason_codes: list[str],
        evidence_ids: list[str],
        model_version: str,
        policy_version: str,
        knowledge_version: int,
    ) -> None:
        """Persist bounded monotonic stage trace (privacy-validated)."""
        payload = {
            "trace_id": trace_id,
            "flow_id": flow_id,
            "canonical_host": canonical_host,
            "spans": spans,
            "reason_codes": reason_codes,
            "evidence_ids": evidence_ids,
        }
        _validate_privacy_safe(payload)
        ts = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO request_traces (
                    trace_id, flow_id, timestamp, canonical_host, direction,
                    path_taken, decision, total_ms, spans_json,
                    reason_codes_json, evidence_ids_json, model_version,
                    policy_version, knowledge_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trace_id,
                    flow_id,
                    ts,
                    canonical_host,
                    direction,
                    path_taken,
                    decision,
                    float(total_ms),
                    json.dumps(spans),
                    json.dumps(reason_codes),
                    json.dumps(evidence_ids),
                    model_version,
                    policy_version,
                    int(knowledge_version),
                ),
            )
            self._conn.execute(
                "DELETE FROM request_traces WHERE trace_id NOT IN (SELECT trace_id FROM request_traces ORDER BY timestamp DESC LIMIT 500)"
            )
            self._conn.commit()

    def get_trace(self, trace_or_flow_id: str) -> Optional[dict[str, Any]]:
        """Lookup a request trace by trace_id or flow_id."""
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM request_traces WHERE trace_id = ? OR flow_id = ? ORDER BY timestamp DESC LIMIT 1",
                (trace_or_flow_id, trace_or_flow_id),
            ).fetchone()
        if row is None:
            return None
        return {
            "trace_id": row["trace_id"],
            "flow_id": row["flow_id"],
            "timestamp": row["timestamp"],
            "canonical_host": row["canonical_host"],
            "direction": row["direction"],
            "path_taken": row["path_taken"],
            "decision": row["decision"],
            "total_ms": float(row["total_ms"]),
            "spans": json.loads(row["spans_json"]),
            "reason_codes": json.loads(row["reason_codes_json"]),
            "evidence_ids": json.loads(row["evidence_ids_json"]),
            "model_version": row["model_version"],
            "policy_version": row["policy_version"],
            "knowledge_version": int(row["knowledge_version"]),
        }

    def list_traces(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM request_traces ORDER BY timestamp DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            {
                "trace_id": r["trace_id"],
                "flow_id": r["flow_id"],
                "timestamp": r["timestamp"],
                "canonical_host": r["canonical_host"],
                "direction": r["direction"],
                "path_taken": r["path_taken"],
                "decision": r["decision"],
                "total_ms": float(r["total_ms"]),
                "spans": json.loads(r["spans_json"]),
                "reason_codes": json.loads(r["reason_codes_json"]),
                "evidence_ids": json.loads(r["evidence_ids_json"]),
                "model_version": r["model_version"],
                "policy_version": r["policy_version"],
                "knowledge_version": int(r["knowledge_version"]),
            }
            for r in rows
        ]

    def record_log(
        self,
        *,
        log_id: str,
        level: str,
        service: str,
        correlation_id: str,
        message: str,
        event_id: Optional[str] = None,
        fields: Optional[dict[str, Any]] = None,
    ) -> None:
        """Persist allowlisted structured log entry (privacy-validated)."""
        safe_fields = fields or {}
        _validate_privacy_safe({"message": message, "fields": safe_fields, "correlation_id": correlation_id})
        ts = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO structured_logs (
                    log_id, timestamp, level, service, correlation_id, event_id, message, fields_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    log_id,
                    ts,
                    level.upper(),
                    service,
                    correlation_id,
                    event_id,
                    message[:512],
                    json.dumps(safe_fields),
                ),
            )
            self._conn.execute(
                "DELETE FROM structured_logs WHERE log_id NOT IN (SELECT log_id FROM structured_logs ORDER BY timestamp DESC LIMIT 2000)"
            )
            self._conn.commit()

    def list_logs(
        self,
        *,
        service: Optional[str] = None,
        level: Optional[str] = None,
        correlation_id: Optional[str] = None,
        q: Optional[str] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        args: list[Any] = []
        if service:
            clauses.append("service = ?")
            args.append(service)
        if level:
            clauses.append("level = ?")
            args.append(level.upper())
        if correlation_id:
            clauses.append("correlation_id = ?")
            args.append(correlation_id)
        if q:
            clauses.append("(message LIKE ? OR fields_json LIKE ? OR correlation_id LIKE ?)")
            like = f"%{q}%"
            args.extend([like, like, like])
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM structured_logs {where} ORDER BY timestamp DESC LIMIT ?",
                (*args, limit),
            ).fetchall()
        return [
            {
                "log_id": r["log_id"],
                "timestamp": r["timestamp"],
                "level": r["level"],
                "service": r["service"],
                "correlation_id": r["correlation_id"],
                "event_id": r["event_id"],
                "message": r["message"],
                "fields": json.loads(r["fields_json"]),
            }
            for r in rows
        ]

    def prune_older_than(self, max_age_seconds: int) -> int:
        """Delete telemetry rows older than max_age_seconds. Returns total rows removed."""
        cutoff = (datetime.now(timezone.utc) - timedelta(seconds=max_age_seconds)).isoformat()
        with self._lock:
            c1 = self._conn.execute("DELETE FROM execution_receipts WHERE timestamp < ?", (cutoff,)).rowcount
            c2 = self._conn.execute("DELETE FROM security_events WHERE timestamp < ?", (cutoff,)).rowcount
            c3 = self._conn.execute("DELETE FROM resource_metrics WHERE timestamp < ?", (cutoff,)).rowcount
            self._conn.commit()
        return int(c1 + c2 + c3)

    def db_stats(self) -> dict[str, Any]:
        """Return WAL mode, file sizes, and row counts."""
        with self._lock:
            mode = self._conn.execute("PRAGMA journal_mode;").fetchone()[0]
            events_count = self._conn.execute("SELECT COUNT(*) FROM security_events").fetchone()[0]
            receipts_count = self._conn.execute("SELECT COUNT(*) FROM execution_receipts").fetchone()[0]
            metrics_count = self._conn.execute("SELECT COUNT(*) FROM resource_metrics").fetchone()[0]

        wal_path = Path(str(self.db_path) + "-wal")
        return {
            "journal_mode": str(mode).lower(),
            "db_size_bytes": os.path.getsize(self.db_path) if self.db_path.exists() else 0,
            "wal_size_bytes": os.path.getsize(wal_path) if wal_path.exists() else 0,
            "events_count": int(events_count),
            "receipts_count": int(receipts_count),
            "metrics_count": int(metrics_count),
        }

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> "TelemetryStore":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
