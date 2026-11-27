# MIRA Multi-Tenant Isolation

- **Storage Isolation (`mira/enterprise/tenancy.py`):** Each tenant is provisioned under `tenants/<tenant_id>/` with symlink rejection and resolved-path containment checks.
- **Access & Cache Isolation:** `assert_tenant_access()` requires a registered `ACTIVE` organization/tenant; `scoped_cache_key()` binds tenant identity into cache keys; `validate_export_records()` and `validate_backup_restore()` block unscoped or cross-tenant records.
- **Private Knowledge Isolation (`mira/enterprise/private_kb.py`):** Private organizational records are keyed by `(tenant, org, id)` and return `()` from `export_public()` and `shared_index_records()`.
