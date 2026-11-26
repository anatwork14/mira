"""Synchronous proxy-side temporal hooks (Phase 6B — Milestone T06).

Connects SessionManager (T04) and ObservationGraph (T03) to the proxy
request/response lifecycle synchronously, ensuring mandatory checks and
sanitized observation recording happen BEFORE upstream forwarding or
client delivery.
"""
from __future__ import annotations

import time
import uuid
from typing import Optional

from mira.contracts import Decision, Direction, ObservationEvent, SessionContext
from mira.proxy.session import SessionManager
from mira.storage.observation_graph import ObservationGraph


class TemporalProxyHooks:
    """Synchronous request/response temporal observation hooks for MIRA proxy."""

    def __init__(
        self,
        session_manager: SessionManager,
        observation_graph: ObservationGraph,
    ) -> None:
        self.session_manager = session_manager
        self.observation_graph = observation_graph
        self._flow_request_event: dict[str, str] = {}

    def on_request(
        self,
        *,
        flow_id: str,
        canonical_host: str,
        auth_token: Optional[str] = None,
        controlled_client_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        untrusted_session_header: Optional[str] = None,
        source_ip: Optional[str] = None,
        decision: Optional[Decision] = None,
        reason_codes: Optional[list[str]] = None,
        indicator_keys: Optional[list[str]] = None,
        is_upload: bool = False,
        now: Optional[int] = None,
    ) -> tuple[SessionContext, ObservationEvent]:
        """Synchronously resolve session and record sanitized request observation."""
        ts = int(time.time()) if now is None else int(now)
        ctx = self.session_manager.resolve(
            auth_token=auth_token,
            controlled_client_id=controlled_client_id,
            agent_id=agent_id,
            untrusted_session_header=untrusted_session_header,
            source_ip=source_ip,
            flow_id=flow_id,
            now=ts,
        )
        ev = ObservationEvent(
            event_id=f"obs-req-{uuid.uuid4().hex[:12]}",
            flow_id=flow_id,
            session_id=ctx.session_id,
            node_type="UPLOAD" if is_upload else "REQUEST",
            canonical_host=canonical_host,
            direction=Direction.REQUEST,
            decision=decision,
            reason_codes=list(reason_codes or []),
            indicator_keys=list(indicator_keys or []),
            observed_at=ts,
            expires_at=ts + self.observation_graph.window_seconds,
        )
        self.observation_graph.record_event(ev, verified_session=ctx.is_verified, now=ts)
        self._flow_request_event[flow_id] = (ev.event_id, ctx.session_id)

        if decision in (Decision.DENY, Decision.WARN):
            self.observation_graph.add_edge(
                ev.event_id,
                f"policy:{decision.value}",
                "BLOCKED_BY",
                ctx.session_id,
                ev.expires_at,
                now=ts,
            )
        return ctx, ev

    def on_response(
        self,
        *,
        flow_id: str,
        canonical_host: str,
        decision: Optional[Decision] = None,
        reason_codes: Optional[list[str]] = None,
        indicator_keys: Optional[list[str]] = None,
        is_download: bool = False,
        now: Optional[int] = None,
    ) -> tuple[SessionContext, ObservationEvent]:
        """Synchronously record sanitized response observation linked via RESPONSE_TO."""
        ts = int(time.time()) if now is None else int(now)
        ctx = self.session_manager.get_flow_session(flow_id, now=ts)
        if ctx is None:
            ctx = self.session_manager.resolve(flow_id=flow_id, now=ts)

        ev = ObservationEvent(
            event_id=f"obs-resp-{uuid.uuid4().hex[:12]}",
            flow_id=flow_id,
            session_id=ctx.session_id,
            node_type="DOWNLOAD" if is_download else "RESPONSE",
            canonical_host=canonical_host,
            direction=Direction.RESPONSE,
            decision=decision,
            reason_codes=list(reason_codes or []),
            indicator_keys=list(indicator_keys or []),
            observed_at=ts,
            expires_at=ts + self.observation_graph.window_seconds,
        )
        self.observation_graph.record_event(ev, verified_session=ctx.is_verified, now=ts)

        req_info = self._flow_request_event.get(flow_id)
        if req_info is not None:
            req_eid, req_sid = req_info
            # Never link a new response session into an expired prior request session
            if req_sid == ctx.session_id:
                self.observation_graph.add_edge(
                    ev.event_id,
                    req_eid,
                    "RESPONSE_TO",
                    ctx.session_id,
                    ev.expires_at,
                    now=ts,
                )
        if decision in (Decision.DENY, Decision.WARN):
            self.observation_graph.add_edge(
                ev.event_id,
                f"policy:{decision.value}",
                "WITHHELD_BY",
                ctx.session_id,
                ev.expires_at,
                now=ts,
            )
        return ctx, ev
