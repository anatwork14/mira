"""Multi-Tenant & Organization Isolation Manager (Phase 9 — Milestone E02).

Invariants:
- Separate per-tenant SQLite directories: <base_dir>/tenants/<tenant_id>/.
- Enforces authenticated tenant_id and org_id on every operation.
- Blocks cross-tenant direct object access, search, graph traversal, cache
  lookup, export, and backup restore.
"""
from __future__ import annotations

import re
import threading
from pathlib import Path
from typing import Any, Optional

from mira.contracts import DepartmentSpec, OrganizationSpec

_TENANT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,62}$")
_ALLOWED_DB_NAMES = frozenset(
    {"knowledge.db", "telemetry.db", "policies.db", "receipts.db", "endpoints.db", "observations.db"}
)


class TenantIsolationError(PermissionError):
    """Raised on any cross-tenant access, invalid tenant ID, or boundary violation."""


class TenantIsolationManager:
    """Enforces strict physical (per-tenant directory) and logical tenant isolation."""

    def __init__(self, base_dir: str | Path) -> None:
        self.base_dir = Path(base_dir).resolve()
        self.tenants_root = (self.base_dir / "tenants").resolve()
        self.tenants_root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._orgs: dict[str, OrganizationSpec] = {}
        self._depts: dict[tuple[str, str], DepartmentSpec] = {}

    @staticmethod
    def validate_tenant_id(tenant_id: str) -> str:
        if not isinstance(tenant_id, str) or not _TENANT_ID_RE.fullmatch(tenant_id):
            raise TenantIsolationError(f"Invalid tenant_id format: {tenant_id!r}")
        return tenant_id

    def register_organization(self, org: OrganizationSpec) -> OrganizationSpec:
        self.validate_tenant_id(org.tenant_id)
        if not org.org_id.strip():
            raise TenantIsolationError("org_id must be non-empty")
        with self._lock:
            existing = self._orgs.get(org.tenant_id)
            if existing is not None and existing.org_id != org.org_id:
                raise TenantIsolationError(
                    f"Tenant {org.tenant_id!r} already bound to org {existing.org_id!r}"
                )
            tdir = (self.tenants_root / org.tenant_id).resolve()
            if not tdir.is_relative_to(self.tenants_root):
                raise TenantIsolationError("Tenant directory escapes tenants_root")
            tdir.mkdir(parents=True, exist_ok=True)
            self._orgs[org.tenant_id] = org
            return org

    def register_department(self, dept: DepartmentSpec) -> DepartmentSpec:
        self.validate_tenant_id(dept.tenant_id)
        with self._lock:
            org = self._orgs.get(dept.tenant_id)
            if org is None or org.org_id != dept.org_id:
                raise TenantIsolationError(
                    f"Department {dept.dept_id!r} does not match registered org for tenant {dept.tenant_id!r}"
                )
            self._depts[(dept.tenant_id, dept.dept_id)] = dept
            return dept

    def assert_tenant_access(
        self,
        *,
        actor_tenant_id: str,
        target_tenant_id: str,
        actor_org_id: Optional[str] = None,
        target_org_id: Optional[str] = None,
        operation: str = "access",
    ) -> None:
        """Enforce authenticated tenant/org match; raises TenantIsolationError on mismatch."""
        self.validate_tenant_id(actor_tenant_id)
        self.validate_tenant_id(target_tenant_id)
        if actor_tenant_id != target_tenant_id:
            raise TenantIsolationError(
                f"Cross-tenant {operation} denied: actor={actor_tenant_id!r} != target={target_tenant_id!r}"
            )
        if actor_org_id is not None and target_org_id is not None and actor_org_id != target_org_id:
            raise TenantIsolationError(
                f"Cross-org {operation} denied: actor={actor_org_id!r} != target={target_org_id!r}"
            )
        with self._lock:
            org = self._orgs.get(actor_tenant_id)
            if org is None:
                raise TenantIsolationError(f"Unregistered tenant: {actor_tenant_id!r}")
            if org.status != "ACTIVE":
                raise TenantIsolationError(f"Tenant {actor_tenant_id!r} is {org.status}")
            if actor_org_id is not None and org.org_id != actor_org_id:
                raise TenantIsolationError(f"Tenant {actor_tenant_id!r} org mismatch: {actor_org_id!r} != {org.org_id!r}")

    def tenant_db_path(
        self,
        *,
        actor_tenant_id: str,
        target_tenant_id: str,
        db_name: str,
    ) -> Path:
        """Return isolated SQLite DB path inside tenants/<tenant_id>/ after access check."""
        self.assert_tenant_access(
            actor_tenant_id=actor_tenant_id,
            target_tenant_id=target_tenant_id,
            operation=f"db:{db_name}",
        )
        if db_name not in _ALLOWED_DB_NAMES:
            raise TenantIsolationError(f"Unsupported tenant DB name: {db_name!r}")
        raw_tdir = self.tenants_root / target_tenant_id
        if raw_tdir.is_symlink():
            raise TenantIsolationError(f"Symlinked tenant directory forbidden: {target_tenant_id!r}")
        tdir = raw_tdir.resolve()
        if not tdir.is_relative_to(self.tenants_root):
            raise TenantIsolationError("Tenant directory escapes tenants_root")
        raw_db = tdir / db_name
        if raw_db.is_symlink():
            raise TenantIsolationError(f"Symlinked tenant DB forbidden: {db_name!r}")
        db_path = raw_db.resolve()
        if not db_path.is_relative_to(tdir):
            raise TenantIsolationError("Resolved DB path escapes tenant directory")
        tdir.mkdir(parents=True, exist_ok=True)
        return db_path

    def scoped_cache_key(self, *, tenant_id: str, raw_key: str) -> str:
        """Bind cache key strictly to tenant_id so cross-tenant cache hits are impossible."""
        self.validate_tenant_id(tenant_id)
        return f"tenant:{tenant_id}:{raw_key}"

    def validate_export_records(
        self,
        *,
        actor_tenant_id: str,
        records: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Block export if any record is missing tenant_id or belongs to another tenant."""
        self.assert_tenant_access(
            actor_tenant_id=actor_tenant_id,
            target_tenant_id=actor_tenant_id,
            operation="export",
        )
        for rec in records:
            rt = rec.get("tenant_id")
            if not rt or rt != actor_tenant_id:
                raise TenantIsolationError(
                    f"Cross-tenant or unscoped export blocked: record tenant {rt!r} != actor {actor_tenant_id!r}"
                )
        return list(records)

    def validate_backup_restore(
        self,
        *,
        actor_tenant_id: str,
        backup_tenant_id: str,
        dest_tenant_id: str,
    ) -> None:
        """Block cross-tenant backup restore."""
        self.assert_tenant_access(
            actor_tenant_id=actor_tenant_id,
            target_tenant_id=backup_tenant_id,
            operation="backup_restore_source",
        )
        self.assert_tenant_access(
            actor_tenant_id=actor_tenant_id,
            target_tenant_id=dest_tenant_id,
            operation="backup_restore_dest",
        )
