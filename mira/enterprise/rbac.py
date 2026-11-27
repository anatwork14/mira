"""Enterprise Authentication & Role-Based Access Control (Phase 9 — Milestone E03).

Invariants:
- Explicit permission matrix for all 9 EnterpriseRoles; default-deny for all
  unspecified or admin operations.
- Expiring HMAC-SHA256 session tokens with key rotation and revocation.
- OIDC claim verification hook for enterprise IdP integration.
- Append-only sanitized audit log of auth and authorization decisions.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any, Mapping, Optional

from mira.contracts import EnterpriseRole


class PermissionDeniedError(PermissionError):
    """Raised when a principal lacks permission or has an invalid/revoked session."""


ROLE_PERMISSIONS: dict[EnterpriseRole, frozenset[str]] = {
    EnterpriseRole.ORG_ADMIN: frozenset(
        {
            "org:read", "org:write", "dept:read", "dept:write",
            "policy:read", "policy:write", "policy:publish",
            "endpoint:read", "endpoint:enroll", "endpoint:revoke",
            "approval:read", "approval:decide", "audit:read", "rbac:manage",
        }
    ),
    EnterpriseRole.SECURITY_ADMIN: frozenset(
        {
            "org:read", "dept:read",
            "policy:read", "policy:write", "policy:publish",
            "endpoint:read", "endpoint:revoke",
            "approval:read", "approval:decide", "audit:read", "knowledge:write",
        }
    ),
    EnterpriseRole.SECURITY_REVIEWER: frozenset(
        {
            "org:read", "policy:read", "endpoint:read",
            "approval:read", "approval:review", "audit:read",
        }
    ),
    EnterpriseRole.IT_HELPDESK: frozenset(
        {
            "dept:read", "endpoint:read", "endpoint:enroll", "approval:read",
        }
    ),
    EnterpriseRole.DEPT_ADMIN: frozenset(
        {
            "dept:read", "dept:write", "policy:read", "endpoint:read", "approval:read", "approval:request",
        }
    ),
    EnterpriseRole.STANDARD_USER: frozenset(
        {
            "policy:read", "approval:request",
        }
    ),
    EnterpriseRole.AUDITOR: frozenset(
        {
            "org:read", "dept:read", "policy:read", "endpoint:read", "approval:read", "audit:read",
        }
    ),
    EnterpriseRole.MANAGED_DEVICE: frozenset(
        {
            "endpoint:heartbeat", "policy:pull", "receipt:submit",
        }
    ),
    EnterpriseRole.MANAGED_AGENT: frozenset(
        {
            "agent:execute", "policy:pull", "receipt:submit",
        }
    ),
}


@dataclass(frozen=True)
class AuthSession:
    session_id: str
    principal_id: str
    org_id: str
    tenant_id: str
    role: EnterpriseRole
    issued_at: int
    expires_at: int
    key_id: str


class EnterpriseAuthRBAC:
    """Default-deny enterprise RBAC with expiring tokens, key rotation, OIDC hook, and audit log."""

    def __init__(self, *, session_ttl_seconds: int = 3600) -> None:
        if session_ttl_seconds <= 0:
            raise ValueError("session_ttl_seconds must be positive")
        self.session_ttl_seconds = session_ttl_seconds
        self._lock = threading.RLock()
        self._active_key_id = "k1"
        self._keys: dict[str, bytes] = {"k1": secrets.token_bytes(32)}
        self._issued_sessions: dict[str, AuthSession] = {}
        self._revoked_principals: set[str] = set()
        self._revoked_sessions: set[str] = set()
        self.audit_log: list[dict[str, Any]] = []

    def _record_audit(self, action: str, principal_id: str, tenant_id: str, allowed: bool, reason: str, now: int) -> None:
        self.audit_log.append(
            {
                "timestamp": now,
                "action": action,
                "principal_id": principal_id,
                "tenant_id": tenant_id,
                "allowed": allowed,
                "reason": reason,
            }
        )

    def rotate_signing_key(self, new_key_id: str, *, invalidate_previous: bool = False) -> str:
        with self._lock:
            if invalidate_previous:
                self._keys.clear()
            self._keys[new_key_id] = secrets.token_bytes(32)
            self._active_key_id = new_key_id
            return new_key_id

    def revoke_principal(self, principal_id: str) -> None:
        with self._lock:
            self._revoked_principals.add(principal_id)

    def revoke_session(self, session_id: str) -> None:
        with self._lock:
            self._revoked_sessions.add(session_id)

    def issue_session_token(
        self,
        *,
        principal_id: str,
        org_id: str,
        tenant_id: str,
        role: EnterpriseRole,
        now: Optional[int] = None,
        ttl_seconds: Optional[int] = None,
    ) -> tuple[str, AuthSession]:
        ts = int(time.time()) if now is None else int(now)
        ttl = self.session_ttl_seconds if ttl_seconds is None else int(ttl_seconds)
        with self._lock:
            if principal_id in self._revoked_principals:
                raise PermissionDeniedError(f"Principal {principal_id!r} is revoked")
            sid = f"esess-{uuid.uuid4().hex[:16]}"
            kid = self._active_key_id
            exp = ts + ttl
            payload = f"{sid}|{principal_id}|{org_id}|{tenant_id}|{role.value}|{ts}|{exp}|{kid}"
            sig = hmac.new(self._keys[kid], payload.encode("utf-8"), hashlib.sha256).hexdigest()
            sess = AuthSession(sid, principal_id, org_id, tenant_id, role, ts, exp, kid)
            self._issued_sessions[sid] = sess
            self._record_audit("session:issue", principal_id, tenant_id, True, "ISSUED", ts)
            return f"{payload}|{sig}", sess

    def verify_session_token(self, token: str, *, now: Optional[int] = None) -> AuthSession:
        ts = int(time.time()) if now is None else int(now)
        parts = (token or "").split("|")
        if len(parts) != 9:
            raise PermissionDeniedError("Malformed session token")
        sid, pid, oid, tid, role_str, iat_s, exp_s, kid, sig = parts
        try:
            iat, exp = int(iat_s), int(exp_s)
            role = EnterpriseRole(role_str)
        except ValueError as exc:
            raise PermissionDeniedError("Invalid session claims") from exc

        with self._lock:
            key = self._keys.get(kid)
            if key is None:
                raise PermissionDeniedError("Unknown or retired signing key")
            payload = "|".join(parts[:8])
            expected = hmac.new(key, payload.encode("utf-8"), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, expected):
                raise PermissionDeniedError("Invalid session signature")
            if sid in self._revoked_sessions or pid in self._revoked_principals:
                raise PermissionDeniedError("Session or principal revoked")
            if not (iat <= ts < exp):
                raise PermissionDeniedError("Session token expired")
            return AuthSession(sid, pid, oid, tid, role, iat, exp, kid)

    def verify_oidc_claims(
        self,
        claims: Mapping[str, Any],
        *,
        expected_issuer: str,
        expected_audience: str,
        now: Optional[int] = None,
    ) -> dict[str, Any]:
        """Validate standard OIDC ID-token claims before minting a MIRA session."""
        ts = int(time.time()) if now is None else int(now)
        if claims.get("iss") != expected_issuer:
            raise PermissionDeniedError("OIDC issuer mismatch")
        aud = claims.get("aud")
        if aud != expected_audience and not (isinstance(aud, list) and expected_audience in aud):
            raise PermissionDeniedError("OIDC audience mismatch")
        exp = claims.get("exp")
        if not isinstance(exp, int) or exp <= ts:
            raise PermissionDeniedError("OIDC token expired")
        sub = str(claims.get("sub", "")).strip()
        if not sub:
            raise PermissionDeniedError("OIDC subject missing")
        role_raw = str(claims.get("mira_role", EnterpriseRole.STANDARD_USER.value))
        try:
            role = EnterpriseRole(role_raw)
        except ValueError as exc:
            raise PermissionDeniedError(f"Unknown OIDC role: {role_raw!r}") from exc
        return {"principal_id": sub, "role": role, "org_id": str(claims.get("org_id", "")), "tenant_id": str(claims.get("tenant_id", ""))}

    def authorize(
        self,
        session: AuthSession,
        permission: str,
        *,
        target_tenant_id: Optional[str] = None,
        now: Optional[int] = None,
    ) -> bool:
        """Default-deny authorization check with tenant match and audit logging."""
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            authoritative = self._issued_sessions.get(session.session_id)
            if authoritative is None or authoritative != session:
                self._record_audit(permission, session.principal_id, session.tenant_id, False, "TAMPERED_SESSION", ts)
                raise PermissionDeniedError("Unrecognized or tampered session")
            if session.key_id not in self._keys:
                self._record_audit(permission, session.principal_id, session.tenant_id, False, "RETIRED_KEY", ts)
                raise PermissionDeniedError("Session signed by retired or unknown key")
            if session.session_id in self._revoked_sessions or session.principal_id in self._revoked_principals:
                self._record_audit(permission, session.principal_id, session.tenant_id, False, "REVOKED", ts)
                raise PermissionDeniedError("Session or principal revoked")
            if not (session.issued_at <= ts < session.expires_at):
                self._record_audit(permission, session.principal_id, session.tenant_id, False, "NOT_YET_VALID_OR_EXPIRED", ts)
                raise PermissionDeniedError("Session not yet valid or expired")
            if target_tenant_id is not None and session.tenant_id != target_tenant_id:
                self._record_audit(permission, session.principal_id, session.tenant_id, False, "CROSS_TENANT", ts)
                raise PermissionDeniedError("Cross-tenant operation denied")
            allowed_perms = ROLE_PERMISSIONS.get(session.role, frozenset())
            if permission not in allowed_perms:
                self._record_audit(permission, session.principal_id, session.tenant_id, False, "DENY_ROLE", ts)
                raise PermissionDeniedError(f"Role {session.role.value} lacks permission {permission!r}")
            self._record_audit(permission, session.principal_id, session.tenant_id, True, "ALLOW", ts)
            return True
