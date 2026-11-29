# MIRA Phase 8 — Continuous Security Knowledge Architecture

**Branch:** `feat/mira-8-integration`  
**Prior Baseline:** `v0.4.0-phase7` (`3b94fff`)

## Modules Implemented

- **K01 Source Registry (`mira/knowledge/sources.py`):** Versioned SQLite registry (`KnowledgeSourceRegistry`) tracking `KnowledgeSourceSpec` (source identity, type, official endpoint, license, redistribution rights, authority weight, refresh interval, freshness TTL, last success, failure state).
- **K02 Standardized Pack Format (`mira/knowledge/packs.py`):** `KnowledgePackBuilder` and K02 8-file bundle (`manifest.json`, `entities.jsonl`, `relationships.jsonl`, `evidence.jsonl`, `mitigations.jsonl`, `policies.json`, `checksums.json`, `signature`) separating security evidence from inactive policies (`policy_activated=False`).
- **K03 / K05 Secure Pack Loader & Poisoning Defense (`mira/knowledge/pack_loader.py`):** `SecurePackManager` with Ed25519 signature verification (`cryptography`), SHA-256 checksum coverage, streaming TAR decompression limits, traversal/executable rejection, strict SemVer rollback prevention, transitive pinned dependency closure, and intra-pack conflict/injection quarantine.
- **K04 Continuous Threat Intelligence (`mira/knowledge/updater.py`):** `ContinuousKnowledgeUpdater` with cursor persistence, content-digest deduplication, offline default, and atomic revision publication without unverified LLM auto-promotion.
- **K06 Software Supply-Chain Intelligence (`mira/knowledge/sbom.py`):** `SBOMImporter` for CycloneDX JSON, SPDX JSON, lockfiles/manifests, and inventory CSV/JSON without package execution or inferring install from download observations.
- **K07 Continuous Exposure Analysis (`mira/knowledge/exposure.py`):** `ContinuousExposureAnalyzer` with ecosystem-aware version matching (PEP 440, npm/SemVer, conservative `UNKNOWN`), active evidence windows, and `ExposureFinding` classification without raw payload retention.
- **K08 Event-Driven Trust Reassessment (`mira/knowledge/trust_reassessment.py`):** `TrustReassessmentEngine` using reverse evidence-to-entity indexes with explicit version/artifact binding so CVEs on one software version never degrade unrelated software on the same domain.
- **K09 Security Feedback (`mira/knowledge/feedback.py`):** `SecurityFeedbackStore` with secret redaction and audited `PENDING_REVIEW -> ACCEPTED/REJECTED/SUPERSEDED` transitions that never directly mutate hard policy or trust.
- **K10 Knowledge Management Dashboard (`mira/dashboard/`, `mira/runtime.py`):** `/api/knowledge/{sources,packs,exposures,health}`, `/api/feedback`, admin-token-protected `/api/knowledge/packs/revoke` and `/api/feedback/{id}/review`, and the Knowledge Management UI tab.
- **K11 Interoperability (`mira/interoperability/standards.py`):** JSONL `SecurityEvent`/`ExposureFinding` export, STIX 2.1 bundle import/export filtering out `private`/`local-only` records, and OpenTelemetry-compatible metrics snapshots.
