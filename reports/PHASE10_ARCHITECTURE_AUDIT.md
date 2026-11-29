# MIRA Phase 10 — Final Architecture & Codebase Traceability Audit (R01)

**Branch:** `feat/mira-10-release`  
**Prior Baseline:** `v0.7.0-phase9` (`e79a36f`)

## Execution Pipeline

`Client -> Proxy / Controlled Adapter -> Identity & Session -> Feature Extraction -> Deterministic Rules -> Entity Resolution -> Dynamic Trust -> Adaptive Retrieval -> Temporal Context -> Qwen3.5-0.8B (Smart Path) -> Independent Authorization -> Enforcement -> Execution Receipt -> Telemetry -> Dashboard`

## Capability Traceability Matrix

| Capability | Implementation Path | Runtime Entry Point | Verification Level | Unsupported / Limitations |
|---|---|---|---|---|
| HTTP/HTTPS Explicit Proxy & Enforcement | `mira/proxy/addon.py`, `mira/proxy/normalizer.py` | `docker/proxy/mitm_entry.py` | Unit + Integration + Live Docker (`12/12`) | QUIC/HTTP3, Pinned TLS, non-HTTP TCP/UDP |
| Deterministic Policy & Secret Scan | `mira/policy/engine.py`, `mira/policy/simulator.py` | `AdaptiveSecurityRouter` | Unit + Integration + Live Docker | Static rule patterns only |
| Qwen3.5-0.8B Smart Path Classifier | `mira/ai/classifier.py`, `mira/ai/prompts.py` | `mira-llm` (`llama.cpp` server) | Unit + Real Qwen + Live Docker | Bounded 64 KiB inspection cap |
| Hybrid GraphRAG & Adaptive Retrieval | `mira/retrieval.py`, `mira/embedding.py` | `KnowledgeStore.search` | Unit + Real E5 + Live Docker | Local SQLite scale |
| Software & Download Intelligence | `mira/proxy/downloads.py`, `mira/policy/software.py` | `SoftwareAwareMiraAddon.response` | Unit + Live Docker (`7/7`) | Network downloads only (not local exec) |
| Temporal Observation Graph & Sessions | `mira/proxy/session.py`, `mira/storage/observation_graph.py` | `TemporalProxyHooks` | Unit + Live Docker (`5/5`) | Bounded 300s sliding window |
| AI Agent & MCP Governance | `mira/proxy/agent_auth.py`, `mira/policy/{task_manifest,budgets,ifc,agent_policy}.py`, `mira/adapters/` | `SoftwareAwareMiraAddon.request` | Unit + Concurrency + Live Docker (`8/8`) | Single-host SQLite budget atomicity |
| Continuous Knowledge Ecosystem | `mira/knowledge/{sources,packs,pack_loader,updater,sbom,exposure,trust_reassessment,feedback}.py` | `create_live_dashboard_app` | Unit + Cross-Reviewed + Live Docker (`6/6`) | Offline-default feeds unless transport injected |
| Enterprise Tenancy, RBAC, Bundles & Receipts | `mira/enterprise/{tenancy,rbac,central_policy,endpoints,private_kb,software_governance,exposure_graph,policy_bundle,receipts}.py` | `/enterprise`, `/api/enterprise/overview` | Unit + Scale (`100` sim endpoints) + Live Pilot (`5/5`) | External corporate OIDC IdP & MDM exec block out of scope |
| Personal & Enterprise Hubs | `mira/dashboard/{app.py,static/index.html,static/enterprise.html}` | `docker/dashboard/run_dashboard.py` | Unit (`TestClient`) + Live Docker | Single-node FastAPI |
