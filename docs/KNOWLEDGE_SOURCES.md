# MIRA Knowledge Source Registry (K01)

`mira/knowledge/sources.py` (`KnowledgeSourceRegistry`) maintains versioned metadata for intelligence feeds:
- CVE Program, NVD, OSV, CISA KEV, FIRST EPSS, vendor advisories, public domain/URL feeds, reviewed community packs, and private organizational packs.
- Each `KnowledgeSourceSpec` tracks `source_id`, `source_type`, `official_endpoint`, `auth_required`, `license`, `redistribution_rights`, `supported_entity_types`, `refresh_interval_seconds`, `freshness_ttl_seconds`, `verification_method`, `authority_weight`, `applicability_semantics`, `schema_version`, `last_success_at`, and `failure_state`.
- Source reliability is weighted explicitly; cryptographic integrity and popularity are never equated with factual truth.
