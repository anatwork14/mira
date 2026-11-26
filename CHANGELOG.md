# Changelog

## [0.1.0-rc1] — 2026-11-26

### Added
- **Shared Contracts (`mira/contracts.py`):** Frozen Pydantic v2 schemas and enums (`ALLOW`/`WARN`/`DENY`, inspection coverage, security categories, receipts, events, trust profiles, resource metrics).
- **Proxy, Policy & Telemetry (`mira/proxy/`, `mira/policy/`, `mira/storage/`, `docker/`):** Strict URL/host normalizer, bidirectional `MiraProxyAddon`, deterministic `PolicyEngine` with secret-pattern detection, SQLite WAL privacy-preserving `TelemetryStore`, and isolated Docker lab definitions.
- **AI, Knowledge & Trust (`mira/ai/`, `mira/knowledge/`, `mira/retrieval.py`):** Versioned prompt registry (`security-v1`), bounded `SecurityClassifier`, audited 6-mode `KnowledgeStore`, versioned `KnowledgeIngestor`, and `compute_trust` Dynamic Trust Score.
- **Adaptive Router & Dashboard (`mira/router.py`, `mira/dashboard/`):** Fast/Smart/Background routing with version-aware cache and 5-page MIRA Intelligence Hub FastAPI dashboard.
- **Benchmarks & Reports (`benchmarks/`, `reports/`):** 36 frozen synthetic scenarios, reproducible evaluation runner, and security/privacy/performance/retrieval/limitations reports.
