"""Managed Endpoint Enrollment & Fleet Lifecycle (Phase 9 — Milestone E05).

Invariants:
- All endpoint operations are scoped by (tenant_id, org_id, device_id).
- Revoked endpoints can NEVER be reactivated via enroll().
- Never stores raw credentials in ManagedEndpoint records.
- Never auto-installs root CAs or modifies OS system routing.
"""
from __future__ import annotations

import secrets
import threading
import time
from typing import Any, Optional

from mira.contracts import EnrollmentStatus, InspectionStatus, ManagedEndpoint


class EndpointEnrollmentManager:
    """Manages tenant-scoped enterprise endpoint enrollment, heartbeats, offline caps, and rollback."""

    def __init__(self, *, max_offline_seconds: int = 86400) -> None:
        if max_offline_seconds <= 0:
            raise ValueError("max_offline_seconds must be positive")
        self.max_offline_seconds = max_offline_seconds
        self._lock = threading.RLock()
        self._endpoints: dict[tuple[str, str, str], ManagedEndpoint] = {}
        self._config_history: dict[tuple[str, str, str], list[dict[str, Any]]] = {}

    def enroll(
        self,
        *,
        device_id: str,
        org_id: str,
        tenant_id: str,
        dept_id: str = "general",
        runtime_version: str = "0.1.0",
        deployment_profile: str = "personal_explicit",
        now: Optional[int] = None,
    ) -> ManagedEndpoint:
        ts = int(time.time()) if now is None else int(now)
        key = (tenant_id, org_id, device_id)
        with self._lock:
            existing = self._endpoints.get(key)
            if existing is not None and existing.enrollment_status == EnrollmentStatus.REVOKED:
                raise ValueError(f"Revoked endpoint {device_id!r} cannot be reactivated")
            key_id = f"ekey-{secrets.token_hex(8)}"
            ep = ManagedEndpoint(
                device_id=device_id,
                org_id=org_id,
                tenant_id=tenant_id,
                dept_id=dept_id,
                enrollment_status=EnrollmentStatus.ACTIVE,
                credential_key_id=key_id,
                runtime_version=runtime_version,
                deployment_profile=deployment_profile,
                last_heartbeat_at=ts,
                health_status="healthy",
            )
            self._endpoints[key] = ep
            self._config_history[key] = [
                {
                    "deployment_profile": deployment_profile,
                    "policy_version": ep.policy_version,
                    "auto_install_ca": False,
                    "modify_system_routing": False,
                }
            ]
        return ep.model_copy(deep=True)

    def rotate_credential(self, device_id: str, *, tenant_id: str, org_id: str) -> ManagedEndpoint:
        key = (tenant_id, org_id, device_id)
        with self._lock:
            ep = self._endpoints.get(key)
            if ep is None or ep.enrollment_status != EnrollmentStatus.ACTIVE:
                raise ValueError(f"Endpoint {device_id!r} is not ACTIVE in scope")
            updated = ep.model_copy(update={"credential_key_id": f"ekey-{secrets.token_hex(8)}"})
            self._endpoints[key] = updated
            return updated.model_copy(deep=True)

    def heartbeat(
        self,
        device_id: str,
        *,
        tenant_id: str,
        org_id: str,
        policy_version: str,
        knowledge_revision: int,
        inspection_coverage: InspectionStatus = InspectionStatus.INSPECTED,
        health_status: str = "healthy",
        now: Optional[int] = None,
    ) -> ManagedEndpoint:
        ts = int(time.time()) if now is None else int(now)
        key = (tenant_id, org_id, device_id)
        with self._lock:
            ep = self._endpoints.get(key)
            if ep is None:
                raise KeyError(f"Unknown endpoint in scope: {device_id}")
            if ep.enrollment_status != EnrollmentStatus.ACTIVE:
                raise ValueError(f"Cannot accept heartbeat from {ep.enrollment_status.value} endpoint")
            updated = ep.model_copy(
                update={
                    "policy_version": policy_version,
                    "knowledge_revision": knowledge_revision,
                    "inspection_coverage": inspection_coverage,
                    "health_status": health_status,
                    "last_heartbeat_at": ts,
                }
            )
            self._endpoints[key] = updated
            return updated.model_copy(deep=True)

    def is_offline_expired(self, device_id: str, *, tenant_id: str, org_id: str, now: Optional[int] = None) -> bool:
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            ep = self._endpoints.get((tenant_id, org_id, device_id))
            if ep is None:
                return True
            return (ts - ep.last_heartbeat_at) > self.max_offline_seconds

    def revoke(self, device_id: str, *, tenant_id: str, org_id: str) -> ManagedEndpoint:
        key = (tenant_id, org_id, device_id)
        with self._lock:
            ep = self._endpoints.get(key)
            if ep is None:
                raise KeyError(f"Unknown endpoint in scope: {device_id}")
            updated = ep.model_copy(update={"enrollment_status": EnrollmentStatus.REVOKED, "health_status": "revoked"})
            self._endpoints[key] = updated
            return updated.model_copy(deep=True)

    def update_config(self, device_id: str, new_cfg: dict[str, Any], *, tenant_id: str, org_id: str) -> dict[str, Any]:
        if new_cfg.get("auto_install_ca") is True or new_cfg.get("modify_system_routing") is True:
            raise ValueError("Managed endpoints must NEVER auto-install CA or modify system routing")
        safe_cfg = {**new_cfg, "auto_install_ca": False, "modify_system_routing": False}
        key = (tenant_id, org_id, device_id)
        with self._lock:
            if key not in self._endpoints:
                raise KeyError(f"Unknown endpoint in scope: {device_id}")
            self._config_history[key].append(safe_cfg)
            return dict(safe_cfg)

    def rollback_config(self, device_id: str, *, tenant_id: str, org_id: str) -> dict[str, Any]:
        key = (tenant_id, org_id, device_id)
        with self._lock:
            hist = self._config_history.get(key, [])
            if len(hist) <= 1:
                raise ValueError("No previous endpoint config available for rollback")
            hist.pop()
            return dict(hist[-1])

    def get(self, device_id: str, *, tenant_id: str, org_id: str) -> Optional[ManagedEndpoint]:
        with self._lock:
            ep = self._endpoints.get((tenant_id, org_id, device_id))
            return ep.model_copy(deep=True) if ep is not None else None
