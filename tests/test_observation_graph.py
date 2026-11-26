"""Unit tests for Temporal Observation Graph (Phase 6B — Milestone T03)."""
from __future__ import annotations

from pathlib import Path

import pytest

from mira.contracts import Decision, Direction, ObservationEvent
from mira.storage.observation_graph import ObservationGraph
from mira.storage.telemetry import PrivacyViolationError


def _ev(eid: str, sid: str, ts: int, ttl: int = 300, host: str = "target.local", reasons=None) -> ObservationEvent:
    return ObservationEvent(
        event_id=eid,
        flow_id=f"flow-{eid}",
        session_id=sid,
        node_type="REQUEST",
        canonical_host=host,
        direction=Direction.REQUEST,
        decision=Decision.ALLOW,
        reason_codes=reasons or [],
        indicator_keys=[f"domain:{host}"],
        observed_at=ts,
        expires_at=ts + ttl,
    )


def test_observation_graph_wal_64_cap_and_max_sessions(tmp_path: Path) -> None:
    db = tmp_path / "obs_graph.db"
    with ObservationGraph(db, window_seconds=300, max_observations_per_session=64, max_sessions=2) as graph:
        assert graph.stats(now=1000)["journal_mode"] == "wal"

        # Insert 70 events in one session -> capped at 64 (oldest 6 evicted)
        for i in range(70):
            graph.record_event(_ev(f"e-{i:03d}", "sess-1", ts=1000 + i), verified_session=True, now=1000 + i)

        evs = graph.session_events("sess-1", now=1100)
        assert len(evs) == 64
        assert evs[0].event_id == "e-006"
        assert evs[-1].event_id == "e-069"

        # Max sessions = 2: adding sess-2 and sess-3 evicts oldest sess-1
        graph.record_event(_ev("s2-1", "sess-2", ts=1200), now=1200)
        graph.record_event(_ev("s3-1", "sess-3", ts=1201), now=1201)
        assert graph.stats(now=1202)["sessions_count"] == 2
        assert graph.session_events("sess-1", now=1202) == []


def test_observation_graph_ttl_eviction_and_bounded_traversal(tmp_path: Path) -> None:
    with ObservationGraph(tmp_path / "obs_ttl.db", window_seconds=300) as graph:
        graph.record_event(_ev("e1", "sess-a", ts=1000, ttl=100), verified_session=True, now=1000)
        graph.record_event(_ev("e2", "sess-a", ts=1010, ttl=100), verified_session=True, now=1010)
        graph.record_event(_ev("e3", "sess-a", ts=1020, ttl=100), verified_session=True, now=1020)

        # 2-hop traversal from e1 reaches e2 (hop 1) and e3 (hop 2) via PRECEDES
        trav = graph.traverse("e1", hops=2, now=1050)
        assert "e2" in trav["nodes"]
        assert "e3" in trav["nodes"]

        # After TTL (ts=1200 > 1120), all events & edges are evicted
        evicted = graph.evict_expired(now=1200)
        assert evicted > 0
        assert graph.session_events("sess-a", now=1200) == []


def test_observation_graph_rejects_raw_secrets() -> None:
    with ObservationGraph(":memory:") as graph:
        bad = _ev("e-bad", "sess-x", ts=1000, reasons=["LEAK AKIAIOSFODNN7EXAMPLE"])
        with pytest.raises(PrivacyViolationError):
            graph.record_event(bad, now=1000)
        assert graph.stats(now=1000)["events_count"] == 0
