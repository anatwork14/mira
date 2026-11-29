# MIRA Phase 8 — Exposure & Supply-Chain Benchmark (K06 / K07)

**Tests:** `tests/test_phase8_knowledge.py`, `tests/test_phase8_security.py`

## Verified Capabilities

- **Ecosystem-Aware Version Matching:**
  - `pypi` PEP 440 canonical equivalence (`1.2.0a1 == 1.2.0alpha1`, `1.2 == 1.2.0`).
  - `npm` / SemVer build-metadata equivalence (`1.0.0+build1 == 1.0.0+build2`).
  - Missing or unsupported ecosystems conservatively return `ExposureClassification.UNKNOWN` rather than false `NOT_APPLICABLE`.
- **Active Evidence Window Enforcement:** Rejects future-dated (`observed_at > now`) and expired (`expires_at <= now`) vulnerability evidence.
- **Supply-Chain Isolation:** `SBOMImporter` parses CycloneDX/SPDX/lockfiles as data only (`installed_confirmed=False` for network downloads), and `TrustReassessmentEngine` binds CVEs to explicit `release:`/`artifact:` entities so unrelated software on the same domain is never degraded.
