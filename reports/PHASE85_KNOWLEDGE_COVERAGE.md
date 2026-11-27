# MIRA Phase 8.5 — Practical Knowledge Coverage (H05)

**Module:** `mira/knowledge/bootstrap.py`

## Bootstrap Coverage (`scope="public"`)

- **Total Verified Fresh Records:** `16`
- **By Entity Type:** `url`: 12, `publisher`: 8, `software`: 7, `mitigation`: 3, `threat`: 2, `policy`: 1
- **By Source:** `official-source-metadata`: 7, `feed-source-metadata`: 5, `mira-reviewed-security-guidance`: 3, `mira-reviewed-catalog`: 1
- **Freshness & Verification:** `16/16` fresh, `16/16` verified.
- **Private Org Whitelist Isolation:** `import_org_whitelist()` enforces concrete non-public scopes (`visibility='private'`, `policy_activated=False`) and is strictly excluded from `export_public_records()`.
