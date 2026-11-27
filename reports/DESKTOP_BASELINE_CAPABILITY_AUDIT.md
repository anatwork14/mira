# MIRA Desktop & Unified Platform — Baseline Capability Audit (D00)

**Baseline Branch:** `feat/mira-intelligence-hub-v21` (`13df0a69b1e71a6aa75ae0f4ac1b6e463ff4d0b1`)  
**Target Branch:** `feat/mira-desktop-unified-platform`  
**Verified Baseline:** `355/355` Python tests, `4/4` frontend Vitest, `43/43` live Docker qualification checks

## Capability Traceability Matrix

| Capability | Existing Code | Runtime Interface | Reuse Strategy | Native Migration Requirement | Security Constraint | Test Coverage |
| --- | --- | --- | --- | --- | --- | --- |
| Dashboard UI | `frontend/src/*`, `mira/dashboard/static/dist/` | Static SPA served over HTTP | **Directly reusable** | Package in Tauri 2 WebView + dual HTTP/IPC client | Strict CSP, no remote origins, no Node in runtime | `App.test.tsx`, `qa_hub_v21.mjs` |
| Dashboard API | `mira/dashboard/app.py` | FastAPI HTTP + SSE (`127.0.0.1:8088`) | **Reusable through adapter** | Expose Core over local HTTP / UDS IPC via `mira-daemon` | `MIRA_ADMIN_TOKEN` `401` on admin mutations; loopback only | `test_hub_v2.py` |
| Adaptive Security Router | `mira/router.py` | Python `AdaptiveSecurityRouter` | **Directly reusable** | Invoked by Python Core sidecar (`mira.runtime`) | Fast-path deterministic policy cannot be overridden by Qwen | `test_router.py` |
| Policy Engine | `mira/policy/engine.py` | Python `PolicyEngine` | **Directly reusable** | Add browser DNR compiler adapter in Milestone B (D23) | Mandatory deny rules fail closed | `test_policy*.py` |
| Proxy Implementation | `mira/proxy/addon.py`, `docker/proxy/mitm_entry.py` | `mitmdump` HTTP/HTTPS addon | **Reusable through adapter** | Supervise via `mira-daemon` in Milestone B (D26) | Never auto-install root CA or silently bypass TLS | `qualify_live.py` |
| Knowledge & GraphRAG | `mira/retrieval.py`, `mira/knowledge/` | `KnowledgeStore` (SQLite WAL, 167 records, 306 entities, 137 rels) | **Directly reusable** | Single canonical DB owned by Core; no direct extension/MCP SQLite access | Provenance required; observations != verified facts | `test_retrieval*.py` |
| Dynamic Trust | `mira/ai/trust.py`, `mira/knowledge/live_bootstrap.py` | `compute_trust()`, `list_catalog_passports()` | **Directly reusable** | Shared across Desktop, Browser Companion, and MCP Server | High Trust Index != action authorization | `test_trust*.py`, `qualify_6a.py` |
| Adaptive Retrieval | `mira/retrieval.py` (`AdaptiveRetriever`) | 7 modes (`exact`..`adaptive`) | **Directly reusable** | Exposed via `mira-daemon` & MCP `mira_retrieve_evidence` | Evidence sufficiency reported explicitly | `test_hub_v2.py` |
| Qwen Assessment | `mira/ai/classifier.py`, `mira-llm` | HTTP `llama.cpp` server (`Qwen3.5-0.8B-Q4_0`) | **Directly reusable** | Single shared `llama-server` supervised by `mira-daemon` | Advisory only; never return raw chain-of-thought | `qualify_qwen.py` |
| E5 Embeddings | `mira/embedding.py`, `mira/embedding_service.py` | ONNX FP32 HTTP service (`:8090`) | **Directly reusable** | Single shared `mira-embedding` instance; zero per-client copies | Pinned model revision & SHA-256 | `bench_p0_e5.py` |
| Agent Authorization & Task Manifests | `mira/proxy/agent_auth.py`, `mira/policy/` | HMAC-signed task manifests & budgets | **Directly reusable** | Reused by `mira-daemon` & MCP Gateway (Milestone B) | Delegation preserves or reduces authority only | `qualify_7.py` |
| IFC (Information Flow Control) | `mira/contracts.py`, `mira/proxy/agent_auth.py` | Data classification & secret guards | **Directly reusable** | Applied to `SecurityActionEnvelope` | Client cannot assert trusted classification | `qualify_7.py` |
| Resource Budgets | `mira/proxy/agent_auth.py` | Atomic budget checks | **Directly reusable** | Preserved in Core; atomic reservation in D33 | Prevent concurrent overspend | `qualify_7.py` |
| Enterprise RBAC & Tenancy | `mira/enterprise/*.py` | `tenancy.py`, `rbac.py`, `receipts.py` | **Requires modification / adapter** | Bind authenticated principal in `SecurityActionEnvelope` | Default-deny RBAC; tenant isolation | `qualify_9.py` |
| Telemetry & Traces | `mira/storage/telemetry.py` | SQLite WAL (`500` traces, `2000` logs) | **Directly reusable** | `_validate_privacy_safe()` enforced on all surfaces | Zero raw secrets/cookies/prompts persisted | `test_hub_v2.py` |
| Security Receipts | `mira/enterprise/receipts.py` | Signed verification receipts | **Reusable through adapter** | Attach to `UnifiedDecision` / enforcement receipts | Receipt != proof of execution completion | `qualify_9.py` |
| Docker Networking & Packaging | `docker/docker-compose.yml`, `docker/dist/*` | 4 isolated networks (`dashboard_net`, `control_net`, `client_net`, `target_net`) | **Directly reusable** | Preserved as reference deployment alongside native binaries | Non-root `10001`, read-only rootfs | `BETA3_NETWORK_ISOLATION_AUDIT.md` |
| Browser Companion & Native Messaging | *(none)* | — | **Requires new implementation** | Chromium MV3 TS extension + Rust `mira-native-host` | Length-prefixed JSON, extension ID allowlist, minimal scopes | Milestone A (D14–D18) |
| MCP Server & Gateway | *(none)* | — | **Requires new implementation** | Rust `mira-mcp-server` (`rmcp` stdio -> `mira-daemon`) | Read-only tools default; shared Core/models | Milestone A (D19–D22) |
