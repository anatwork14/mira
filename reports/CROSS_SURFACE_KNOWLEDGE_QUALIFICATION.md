# Cross-Surface Knowledge & Continuous Trust Qualification (C15–C17)

**Verified By:** `test_c07_c12_c17_passport_adaptive_supervisor_and_cross_surface_update` + live `mira-daemon` / `mira-mcp-server` / `mira-native-host` parity (`kb_revision=329`).

- Ingesting a new verified `Evidence` record (`cve-synth-pkg-2026` for `software:syntheticpkg`) into `KnowledgeStore` atomically increments `revision` (`rev_after > rev_before`) and makes the advisory immediately retrievable via `exact` lookup without affecting unrelated products.
- Verified Knowledge Graph remains strictly separated from Temporal Observation Graph and authorization state.
