# MIRA Phase 9 — Multi-Tenant Isolation Audit (E02 / E06)

**Modules:** `mira/enterprise/tenancy.py` (`TenantIsolationManager`), `mira/enterprise/private_kb.py` (`PrivateOrgKnowledgeManager`), `mira/enterprise/policy_bundle.py`, `mira/enterprise/receipts.py`

## Verified Isolation Controls

- **Physical Tenant Storage Separation:** Separate SQLite files under `tenants/<tenant_id>/` (`knowledge.db`, etc.) with symlinked tenant directory/file rejection and resolved path containment checks.
- **Authenticated Access Enforcement:** `assert_tenant_access()` requires a registered `ACTIVE` organization/tenant and rejects cross-tenant reads, DB lookups, scoped cache keys, exports, and backup restores.
- **Private Knowledge Isolation:** `PrivateOrgKnowledgeManager` rejects `public`/`global` scopes, blocks credentials via `detect_secrets()`, and isolates tenants even when sharing canonical `sw:` entity IDs.
- **Cross-Tenant Disclosure Count (Observed Tests & Live Pilot):** `0`.
