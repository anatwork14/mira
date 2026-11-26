"""Unit tests for SessionManager (T04) and TemporalProxyHooks (T06)."""
from __future__ import annotations

from pathlib import Path

from mira.contracts import Decision
from mira.proxy.session import SessionManager
from mira.proxy.temporal_hooks import TemporalProxyHooks
from mira.storage.observation_graph import ObservationGraph


def test_verified_token_and_expiry() -> None:
    mgr = SessionManager(ttl_seconds=60, signing_secret="test-secret-key")
    token, issued = mgr.issue_verified_token(client_id="cli-1", agent_id="agent-a", now=1000)
    assert issued.identity_assurance == "VERIFIED"
    assert issued.is_verified is True

    # Valid before expiry
    ctx = mgr.resolve(auth_token=token, flow_id="f-1", now=1030)
    assert ctx.session_id == issued.session_id
    assert ctx.is_verified is True
    assert mgr.get_flow_session("f-1", now=1030).session_id == issued.session_id

    # Expired after TTL -> isolated ephemeral session, never reuses expired session
    expired_ctx = mgr.resolve(auth_token=token, flow_id="f-2", now=1065)
    assert expired_ctx.session_id != issued.session_id
    assert expired_ctx.is_verified is False
    assert expired_ctx.identity_assurance == "MISSING"


def test_nat_shared_ip_never_merges_sessions_and_spoofed_header_isolated() -> None:
    mgr = SessionManager(ttl_seconds=300, controlled_clients={"lab-client-1"})

    # Two unauthenticated clients behind the exact same NAT IP must get distinct sessions
    s1 = mgr.resolve(source_ip="198.51.100.10", flow_id="f-nat-1", now=1000)
    s2 = mgr.resolve(source_ip="198.51.100.10", flow_id="f-nat-2", now=1001)
    assert s1.session_id != s2.session_id
    assert s1.identity_assurance == "MISSING"
    assert s2.identity_assurance == "MISSING"

    # Spoofed X-Session-Id header from untrusted traffic is ignored & isolated
    spoof1 = mgr.resolve(untrusted_session_header="sess-victim-123", source_ip="198.51.100.10", now=1002)
    spoof2 = mgr.resolve(untrusted_session_header="sess-victim-123", source_ip="198.51.100.10", now=1003)
    assert spoof1.session_id != "sess-victim-123"
    assert spoof1.session_id != spoof2.session_id
    assert spoof1.identity_assurance == "UNVERIFIED"
    assert spoof1.is_verified is False

    # Registered controlled client gets CONTROLLED session
    ctrl = mgr.resolve(controlled_client_id="lab-client-1", agent_id="runner", now=1004)
    assert ctrl.identity_assurance == "CONTROLLED"
    assert ctrl.is_verified is True


def test_concurrent_interleaved_sessions_with_temporal_hooks(tmp_path: Path) -> None:
    mgr = SessionManager(ttl_seconds=300, signing_secret="hook-secret")
    tok_a, _ = mgr.issue_verified_token(client_id="cA", agent_id="aA", now=2000)
    tok_b, _ = mgr.issue_verified_token(client_id="cB", agent_id="aB", now=2000)

    with ObservationGraph(tmp_path / "obs.db") as graph:
        hooks = TemporalProxyHooks(mgr, graph)
        ctx_a, req_a = hooks.on_request(
            flow_id="flow-a1",
            canonical_host="docs.example",
            auth_token=tok_a,
            decision=Decision.ALLOW,
            now=2001,
        )
        ctx_b, req_b = hooks.on_request(
            flow_id="flow-b1",
            canonical_host="upload.example",
            auth_token=tok_b,
            decision=Decision.DENY,
            reason_codes=["DENY_SECRET_EXPOSURE_OUTBOUND"],
            is_upload=True,
            now=2002,
        )
        _, resp_a = hooks.on_response(
            flow_id="flow-a1",
            canonical_host="docs.example",
            decision=Decision.ALLOW,
            now=2003,
        )

        assert ctx_a.session_id != ctx_b.session_id
        ev_a = graph.session_events(ctx_a.session_id, now=2004)
        ev_b = graph.session_events(ctx_b.session_id, now=2004)
        assert [e.flow_id for e in ev_a] == ["flow-a1", "flow-a1"]
        assert [e.flow_id for e in ev_b] == ["flow-b1"]

        # Verify RESPONSE_TO edge from resp_a -> req_a
        trav = graph.traverse(resp_a.event_id, hops=1, now=2004)
        assert any(e["relation"] == "RESPONSE_TO" and e["dst"] == req_a.event_id for e in trav["edges"])
        # Verify BLOCKED_BY edge on req_b
        trav_b = graph.traverse(req_b.event_id, hops=1, now=2004)
        assert any(e["relation"] == "BLOCKED_BY" for e in trav_b["edges"])
