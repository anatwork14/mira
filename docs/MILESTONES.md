# MIRA Milestones & Ownership

| Milestone | Description | Owner(s) | Branch / Worktree | Gate |
|---|---|---|---|---|
| M00 | Repository audit, docs reconciliation, worktrees | Hydrogen | `feat/mira-integration` | G00 |
| M01 | Freeze shared contracts (`mira/contracts.py`) | Hydrogen | `feat/mira-integration` | G01 |
| M02 | Docker network (`client_net`, `target_net`, `control_net`), synthetic HTTPS target, demo CA | Neon | `feat/mira-proxy-core` | G02 |
| M03 | Bidirectional `mitmproxy` interception & bounded feature extraction | Neon | `feat/mira-proxy-core` | G03 |
| M04 | Deterministic policy engine & secret-pattern detection | Neon | `feat/mira-proxy-core` | G04 |
| M05 | `Qwen3.5-0.8B` local `llama.cpp` runtime & benchmarks | Sol | `feat/mira-ai-knowledge` | G05 |
| M06 | Security prompt registry & structured semantic classifier | Sol | `feat/mira-ai-knowledge` | G06 |
| M07 | Complete 6-mode Hybrid GraphRAG + real `multilingual-e5-small` | Sol | `feat/mira-ai-knowledge` | G07 |
| M08 | Versioned knowledge ingestion & revocation pipeline | Sol | `feat/mira-ai-knowledge` | G08 |
| M09 | Dynamic Trust Score engine | Sol + Neon | `feat/mira-ai-knowledge` | G09 |
| M10 | Adaptive Security Router (Fast / Smart / Background paths) | Neon + Sol + Hydrogen | `feat/mira-integration` | G10 |
| M11 | Privacy-preserving SQLite WAL telemetry & retention | Neon | `feat/mira-proxy-core` | G11 |
| M12 | MIRA Intelligence Hub Web Dashboard | Hydrogen | `feat/mira-integration` | G12 |
| M13-M15 | End-to-end optimization, 30+ scenario benchmark harness, security/privacy audits | All + Haiku | `test/mira-security-validation` | G05-RELEASE |
| M16-M18 | Clean Docker deployment, flagship demo, open-source docs & PR | All | `feat/mira-integration` | G05-RELEASE |
