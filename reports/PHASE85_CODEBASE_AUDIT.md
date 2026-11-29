# MIRA Phase 8.5 — Codebase Consolidation Audit (H01)

**Branch:** `feat/mira-85-integration`  
**Prior Baseline:** `v0.5.0-phase8` (`1cf13eb`)

## Consolidation Findings

- **Single Authoritative Implementations Verified:**
  - Host canonicalization: `mira/proxy/normalizer.py:canonicalize_host` (1 definition).
  - Entity key normalization: `mira/retrieval.py:normalize_key` (1 definition).
  - Secret redaction: `mira/policy/engine.py:redact_secrets` (1 definition).
- **Codebase Footprint:** `mira/` = `1.8 MB`, `tests/` = `1.4 MB`, `benchmarks/` = `256 KB`, `models/` = `1.8 GB` (`Qwen3.5-0.8B` GGUF + `multilingual-e5-small`).
- **Modular Monolith Separation:** Operational runtime (`mira/`), Docker lab (`docker/`), benchmarks (`benchmarks/`), and unit/integration tests (`tests/`) remain cleanly separated with zero mock components reachable in production paths.
