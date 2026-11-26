"""Unit tests for MIRA SQLite WAL telemetry store (Milestone M11)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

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
from mira.storage.telemetry import PrivacyViolationError, TelemetryStore


def test_telemetry_wal_mode_and_roundtrip(tmp_path: Path) -> None:
    db_file = tmp_path / "telemetry.db"
    with TelemetryStore(db_file) as store:
        stats = store.db_stats()
        assert stats["journal_mode"] == "wal"

        receipt = ExecutionReceipt(
            receipt_id="rcpt-001",
            flow_id="flow-001",
            direction=Direction.REQUEST,
            canonical_host="target.local",
            http_method="POST",
            decision=Decision.DENY,
            execution_outcome=ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM,
            inspection_coverage=InspectionStatus.INSPECTED,
            reason_codes=["DENY_SECRET_EXPOSURE_OUTBOUND"],
            policy_version="0.1.0",
            knowledge_version=0,
            model_version="none",
        )
        event = SecurityEvent(
            event_id="evt-001",
            flow_id="flow-001",
            canonical_host="target.local",
            http_method="POST",
            request_decision=Decision.DENY,
            execution_outcome=ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM,
            inspection_coverage=InspectionStatus.INSPECTED,
            categories=[SecurityCategory.SECRET_EXPOSURE],
            reason_codes=["DENY_SECRET_EXPOSURE_OUTBOUND"],
            safe_resolution="Blocked before upstream.",
        )
        metrics = ResourceMetrics(observed_flows=1, blocked_requests=1)

        store.record_receipt(receipt)
        store.record_event(event)
        store.record_metrics(metrics)

        receipts = store.list_receipts(flow_id="flow-001")
        assert len(receipts) == 1
        assert receipts[0].receipt_id == "rcpt-001"

        events = store.list_events(host="target.local")
        assert len(events) == 1
        assert events[0].event_id == "evt-001"

        latest = store.latest_metrics()
        assert latest is not None
        assert latest.blocked_requests == 1


def test_telemetry_privacy_guard_rejects_secrets_and_headers(tmp_path: Path) -> None:
    db_file = tmp_path / "telemetry.db"
    with TelemetryStore(db_file) as store:
        bad_secret_event = SecurityEvent(
            event_id="evt-bad-1",
            flow_id="flow-bad",
            canonical_host="target.local",
            http_method="POST",
            execution_outcome=ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM,
            inspection_coverage=InspectionStatus.INSPECTED,
            safe_resolution="Leaked AKIAIOSFODNN7EXAMPLE here",
        )
        with pytest.raises(PrivacyViolationError):
            store.record_event(bad_secret_event)

        bad_auth_event = SecurityEvent(
            event_id="evt-bad-2",
            flow_id="flow-bad",
            canonical_host="target.local",
            http_method="GET",
            execution_outcome=ExecutionOutcome.FORWARDED,
            inspection_coverage=InspectionStatus.METADATA_ONLY,
            safe_resolution="Authorization: Bearer supersecretvalue",
        )
        with pytest.raises(PrivacyViolationError):
            store.record_event(bad_auth_event)

        bad_cookie_event = SecurityEvent(
            event_id="evt-bad-3",
            flow_id="flow-bad",
            canonical_host="target.local",
            http_method="GET",
            execution_outcome=ExecutionOutcome.FORWARDED,
            inspection_coverage=InspectionStatus.METADATA_ONLY,
            safe_resolution="Cookie: session_id=xyz123456",
        )
        with pytest.raises(PrivacyViolationError):
            store.record_event(bad_cookie_event)

        assert store.db_stats()["events_count"] == 0

        # P1 #4: Every field on ExecutionReceipt (including http_method, model_version) is checked
        bad_method_receipt = ExecutionReceipt(
            receipt_id="rcpt-bad-method",
            flow_id="flow-bad",
            direction=Direction.REQUEST,
            canonical_host="target.local",
            http_method="AKIAIOSFODNN7EXAMPLE",
            decision=Decision.ALLOW,
            execution_outcome=ExecutionOutcome.FORWARDED,
            inspection_coverage=InspectionStatus.INSPECTED,
            policy_version="0.1.0",
            knowledge_version=0,
            model_version="none",
        )
        with pytest.raises(PrivacyViolationError):
            store.record_receipt(bad_method_receipt)

        bad_model_receipt = ExecutionReceipt(
            receipt_id="rcpt-bad-model",
            flow_id="flow-bad",
            direction=Direction.REQUEST,
            canonical_host="target.local",
            http_method="POST",
            decision=Decision.ALLOW,
            execution_outcome=ExecutionOutcome.FORWARDED,
            inspection_coverage=InspectionStatus.INSPECTED,
            policy_version="0.1.0",
            knowledge_version=0,
            model_version="Authorization: Bearer SYNTHETIC_PRIVATE",
        )
        with pytest.raises(PrivacyViolationError):
            store.record_receipt(bad_model_receipt)

        assert store.db_stats()["receipts_count"] == 0


def test_telemetry_retention_pruning(tmp_path: Path) -> None:
    db_file = tmp_path / "telemetry.db"
    old_ts = datetime.now(timezone.utc) - timedelta(hours=2)
    with TelemetryStore(db_file) as store:
        old_evt = SecurityEvent(
            event_id="evt-old",
            flow_id="flow-old",
            timestamp=old_ts,
            canonical_host="target.local",
            http_method="GET",
            execution_outcome=ExecutionOutcome.FORWARDED,
            inspection_coverage=InspectionStatus.METADATA_ONLY,
        )
        fresh_evt = SecurityEvent(
            event_id="evt-fresh",
            flow_id="flow-fresh",
            canonical_host="target.local",
            http_method="GET",
            execution_outcome=ExecutionOutcome.FORWARDED,
            inspection_coverage=InspectionStatus.METADATA_ONLY,
        )
        store.record_event(old_evt)
        store.record_event(fresh_evt)

        removed = store.prune_older_than(max_age_seconds=3600)
        assert removed == 1
        remaining = store.list_events()
        assert len(remaining) == 1
        assert remaining[0].event_id == "evt-fresh"
