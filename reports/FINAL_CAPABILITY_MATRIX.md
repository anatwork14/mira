# MIRA — Final Capability & Runtime Wiring Matrix (F02)

| Capability | Classification | Live Entry Point / Evidence | Notes / Limitations |
|---|---|---|---|
| HTTP/HTTPS Interception & Pre-Upstream/Pre-Delivery Enforcement | **Live-Wired & Qualified** | `docker/proxy/mitm_entry.py`, `qualify_live.py` (12/12) | Explicit HTTP/HTTPS only; QUIC/pinned TLS unsupported |
| Deterministic Policy & Secret Redaction | **Live-Wired & Qualified** | `mira/policy/engine.py`, `mitm_entry.py` | `4.63 ms` deterministic prompt-injection block |
| Real `Qwen3.5-0.8B` Inference (`mira-llm`) | **Live-Wired & Qualified** | `mira/ai/classifier.py`, `mira-llm:8080` (`643.66 ms`) | Strictly advisory; never grants permissions |
| Real `multilingual-e5-small` (`LocalE5`) Retrieval | **Host-Wired & Graceful Fallback** | `mira/knowledge/live_bootstrap.py`, `mira/runtime.py`, `mitm_entry.py` | Active on host `.venv` (`167/167` embedded, `semantic_status="ready"`); graceful `unavailable` fallback in slim Docker images without `torch` |
| Software Download Policy & `ReviewedSoftwareCatalog` | **Live-Wired & Qualified** | `mitm_entry.py`, `mira/runtime.py` (`/api/software`), `qualify_6a.py` (7/7) | `130` products & `137` relationships bootstrapped into `knowledge.db` + `SoftwareAwareMiraAddon` |
| Temporal Observation Graph & Sessions | **Live-Wired & Qualified** | `mitm_entry.py:137-173`, `qualify_6b.py` (5/5) | Bounded 300s sliding window |
| AI Agent Auth, Manifests, Budgets, IFC, Intent | **Live-Wired & Qualified** | `mitm_entry.py:61-135`, `qualify_7.py` (8/8) | Single-host SQLite `BEGIN IMMEDIATE` budgets |
| Controlled Agent & MCP Adapters | **Library & Unit-Tested** | `mira/adapters/{agent_adapter,mcp_adapter}.py` | Fail-closed JSON-RPC 2.0 & signed headers |
| Knowledge Packs, Exposure, Standards, Inventory, Personal Proxy | **Library & Qualification Tested** | `mira/knowledge/`, `qualify_8.py` (6/6) | macOS inventory & personal proxy manager remain host-side CLI/library tools |
| Enterprise Modules (`tenancy`, `rbac`, `policy_bundle`, `receipts`) | **Standalone Library & Pilot Qualified** | `mira/enterprise/`, `qualify_9.py` (5/5) | Explicitly labeled standalone library + pilot-qualified (not auto-enforced in `mitm_entry.py` hot path) |
| Personal & Enterprise Intelligence Hubs | **Live-Wired & Qualified** | `mira/runtime.py`, `mira/dashboard/app.py` (`/` & `/enterprise`) | Live FastAPI `HTTP 200` on `/api/overview` & `/enterprise` |
