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


def test_p1_regressions_future_orphan_cross_session_prose_and_expired_hook() -> None:
    from mira.proxy.session import SessionManager
    from mira.proxy.temporal_hooks import TemporalProxyHooks

    # 1. Future-dated event rejected
    with ObservationGraph(":memory:") as g:
        with pytest.raises(ValueError):
            g.record_event(_ev("f1", "s", ts=10000, ttl=500), now=100)

    # 2. Orphan edge rejected & max_nodes=1 returns 0 edges
    with ObservationGraph(":memory:", max_sessions=1) as g:
        with pytest.raises(ValueError):
            g.add_edge("missing", "orphan", "PRECEDES", "unregistered", 999999, now=100)
        g.record_event(_ev("e1", "s1", ts=100), now=100)
        g.record_event(_ev("e2", "s1", ts=101), now=101)
        trav = g.traverse("e1", max_nodes=1, now=102)
        assert len(trav["edges"]) == 0
        assert trav["truncated"] is True

    # 3. Cross-session edge rejected & edge expires with source
    with ObservationGraph(":memory:") as g:
        g.record_event(_ev("a", "A", ts=100), now=100)
        g.record_event(_ev("b", "B", ts=100), now=100)
        with pytest.raises(ValueError):
            g.add_edge("a", "b", "PRECEDES", "A", 999999, now=100)
        assert g.traverse("a", now=500)["nodes"] == []

    # 4. Arbitrary raw prose in reason_codes rejected
    with ObservationGraph(":memory:") as g:
        with pytest.raises(ValueError):
            g.record_event(
                _ev("p1", "s", ts=100, reasons=["RAW_SYNTHETIC_BODY: personal report content"]),
                now=100,
            )

    # 5. Expired session response must NOT link into old request session
    with ObservationGraph(":memory:") as g:
        mgr = SessionManager(ttl_seconds=10)
        hooks = TemporalProxyHooks(mgr, g)
        a_ctx, req = hooks.on_request(flow_id="f-exp", canonical_host="demo.example", now=100)
        b_ctx, resp = hooks.on_response(flow_id="f-exp", canonical_host="demo.example", now=111)
        assert a_ctx.session_id != b_ctx.session_id
        trav = g.traverse(resp.event_id, now=111)
        assert req.event_id not in trav["nodes"]

