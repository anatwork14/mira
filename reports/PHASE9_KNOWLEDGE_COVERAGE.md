# MIRA Phase 9 — Enterprise Knowledge Coverage Report (E01 / E06 / E08)

**Catalog Module:** `mira/enterprise/catalog.py` (`ReviewedSoftwareCatalog`)  
**Metrics Artifact:** `reports/phase9_eval_metrics.json`

## Coverage Summary (`edition: phase9-reviewed-v1`)

- **Software Products:** `30` across `10` categories (`runtimes`: 4, `dev-tools`: 4, `browsers`: 4, `ai-apps-apis`: 4, `db-clients`: 2, `package-managers`: 3, `productivity`: 2, `communication`: 3, `remote-access`: 2, `os-utilities`: 2).
- **Publishers:** `23` reviewed publishers.
- **Official Source Coverage:** `7` reviewed official download URLs; `23` entries explicitly report `missing_official_sources` (never fabricated).
- **Security Guidance:** `16` reviewed guidance cards (`8` English, `8` Vietnamese).
- **Selective Embedding:** `embedded_exact_facts = 0`, `embedded_relationships = 0`; only natural-language guidance prose enters the semantic index.
- **Private Organizational Knowledge (`E06`):** `PrivateOrgKnowledgeManager` strictly isolates per-tenant/org/dept records (`export_public()` and `shared_index_records()` return `()`).
