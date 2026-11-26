"""Session-aware Security Context manager (Phase 6B — Milestone T04).

Invariants:
- Never merges sessions based on IP address alone (NAT/shared IP safe).
- Never trusts arbitrary spoofed X-Session-Id headers from untrusted traffic.
- Supports HMAC-verified agent tokens (VERIFIED), explicit controlled client
  identities (CONTROLLED), and isolated ephemeral sessions for missing/spoofed
  identities (MISSING / UNVERIFIED).
- Enforces strict session expiry and bounded active session count.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
import uuid
from collections import OrderedDict
from typing import Iterable, Optional

from mira.contracts import SessionContext


class SessionManager:
    """Thread-safe manager for verified, controlled, and isolated proxy sessions."""

    def __init__(
        self,
        *,
        ttl_seconds: int = 300,
        max_sessions: int = 1024,
        signing_secret: Optional[str] = None,
        controlled_clients: Optional[Iterable[str]] = None,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        if max_sessions <= 0:
            raise ValueError("max_sessions must be positive")
        self.ttl_seconds = ttl_seconds
        self.max_sessions = max_sessions
        self._secret = (signing_secret or secrets.token_hex(32)).encode("utf-8")
        self._controlled_clients = {c.strip() for c in (controlled_clients or ()) if c.strip()}
        self._lock = threading.RLock()
        self._sessions: OrderedDict[str, SessionContext] = OrderedDict()
        self._flow_to_session: dict[str, str] = {}

    def _sign(self, payload: str) -> str:
        return hmac.new(self._secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()

    def issue_verified_token(
        self,
        *,
        client_id: str,
        agent_id: str,
        now: Optional[int] = None,
        ttl_seconds: Optional[int] = None,
    ) -> tuple[str, SessionContext]:
        """Issue an HMAC-signed session token for an authenticated agent/client."""
        ts = int(time.time()) if now is None else int(now)
        ttl = self.ttl_seconds if ttl_seconds is None else int(ttl_seconds)
        sid = f"sess-{uuid.uuid4().hex[:16]}"
        exp = ts + ttl
        payload = f"{sid}|{client_id}|{agent_id}|{exp}"
        sig = self._sign(payload)
        token = f"{payload}|{sig}"
        ctx = SessionContext(
            session_id=sid,
            client_id=client_id,
            agent_id=agent_id,
            identity_assurance="VERIFIED",
            created_at=ts,
            expires_at=exp,
            is_verified=True,
        )
        with self._lock:
            self._store_session(ctx, ts)
        return token, ctx

    def _evict_expired(self, now: int) -> None:
        expired = [sid for sid, ctx in self._sessions.items() if ctx.expires_at <= now]
        for sid in expired:
            self._sessions.pop(sid, None)
        if expired:
            expired_set = set(expired)
            self._flow_to_session = {
                fid: sid for fid, sid in self._flow_to_session.items() if sid not in expired_set
            }

    def _store_session(self, ctx: SessionContext, now: int) -> None:
        self._evict_expired(now)
        self._sessions[ctx.session_id] = ctx
        self._sessions.move_to_end(ctx.session_id)
        while len(self._sessions) > self.max_sessions:
            evicted_sid, _ = self._sessions.popitem(last=False)
            self._flow_to_session = {
                fid: sid for fid, sid in self._flow_to_session.items() if sid != evicted_sid
            }

    def resolve(
        self,
        *,
        auth_token: Optional[str] = None,
        controlled_client_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        untrusted_session_header: Optional[str] = None,
        source_ip: Optional[str] = None,
        flow_id: Optional[str] = None,
        now: Optional[int] = None,
    ) -> SessionContext:
        """Resolve a SessionContext safely.

        - Verified HMAC token -> VERIFIED session (unless expired/tampered).
        - Explicit registered controlled_client_id -> CONTROLLED session.
        - Spoofed/untrusted X-Session-Id header -> ignored; isolated UNVERIFIED session.
        - Missing identity (even with same source_ip) -> isolated MISSING session.
        """
        _ = source_ip  # Explicitly never used to merge sessions (NAT-safe).
        ts = int(time.time()) if now is None else int(now)

        with self._lock:
            self._evict_expired(ts)

            # 1. Authenticated HMAC token
            if auth_token:
                parts = auth_token.split("|")
                if len(parts) == 5:
                    sid, cid, aid, exp_str, sig = parts
                    payload = f"{sid}|{cid}|{aid}|{exp_str}"
                    expected_sig = self._sign(payload)
                    try:
                        exp = int(exp_str)
                    except ValueError:
                        exp = 0
                    if hmac.compare_digest(sig, expected_sig) and exp > ts:
                        existing = self._sessions.get(sid)
                        if existing is not None and existing.expires_at > ts:
                            ctx = existing
                        else:
                            ctx = SessionContext(
                                session_id=sid,
                                client_id=cid,
                                agent_id=aid,
                                identity_assurance="VERIFIED",
                                created_at=ts,
                                expires_at=exp,
                                is_verified=True,
                            )
                            self._store_session(ctx, ts)
                        if flow_id:
                            self._flow_to_session[flow_id] = ctx.session_id
                        return ctx

            # 2. Explicit registered controlled client identity
            if controlled_client_id and controlled_client_id in self._controlled_clients:
                aid = (agent_id or "controlled-client").strip()
                sid = f"ctrl-{hashlib.sha256(f'{controlled_client_id}:{aid}'.encode()).hexdigest()[:16]}"
                existing = self._sessions.get(sid)
                if existing is not None and existing.expires_at > ts:
                    ctx = existing
                else:
                    ctx = SessionContext(
                        session_id=sid,
                        client_id=controlled_client_id,
                        agent_id=aid,
                        identity_assurance="CONTROLLED",
                        created_at=ts,
                        expires_at=ts + self.ttl_seconds,
                        is_verified=True,
                    )
                    self._store_session(ctx, ts)
                if flow_id:
                    self._flow_to_session[flow_id] = ctx.session_id
                return ctx

            # 3. Untrusted/spoofed X-Session-Id or missing identity -> isolated ephemeral session
            assurance = "UNVERIFIED" if untrusted_session_header else "MISSING"
            ephemeral_sid = f"iso-{uuid.uuid4().hex[:16]}"
            ctx = SessionContext(
                session_id=ephemeral_sid,
                client_id="UNKNOWN",
                agent_id="UNKNOWN",
                identity_assurance=assurance,
                created_at=ts,
                expires_at=ts + self.ttl_seconds,
                is_verified=False,
            )
            self._store_session(ctx, ts)
            if flow_id:
                self._flow_to_session[flow_id] = ctx.session_id
            return ctx

    def get_flow_session(self, flow_id: str, *, now: Optional[int] = None) -> Optional[SessionContext]:
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            self._evict_expired(ts)
            sid = self._flow_to_session.get(flow_id)
            if not sid:
                return None
            return self._sessions.get(sid)

    def active_session_count(self, *, now: Optional[int] = None) -> int:
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            self._evict_expired(ts)
            return len(self._sessions)
