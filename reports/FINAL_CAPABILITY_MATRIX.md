# MIRA — Final Capability & Runtime Wiring Matrix (F02)

| Capability | Classification | Live Entry Point / Evidence | Notes / Limitations |
|---|---|---|---|
| HTTP/HTTPS Interception & Pre-Upstream/Pre-Delivery Enforcement | **Live-Wired & Qualified** | `docker/proxy/mitm_entry.py`, `qualify_live.py` (12/12) | Explicit HTTP/HTTPS only; QUIC/pinned TLS unsupported |
| Deterministic Policy & Secret Redaction | **Live-Wired & Qualified** | `mira/policy/engine.py`, `mitm_entry.py` | `4.63 ms` deterministic prompt-injection block |
| Real `Qwen3.5-0.8B` Inference (`mira-llm`) | **Live-Wired & Qualified** | `mira/ai/classifier.py`, `mira-llm:8080` (`643.66 ms`) | Strictly advisory; never grants permissions |
| Real `multilingual-e5-small` (`LocalE5`) Retrieval | **Library & Benchmark Qualified** | `mira/embedding.py`, `benchmarks/run_phase10_eval.py` | `mitm_entry.py` constructs `KnowledgeStore` without `embedder` |
| Software Download Policy & Resolution | **Live-Wired (Demo Cases)** | `mitm_entry.py:185-245`, `qualify_6a.py` (7/7) | Uses synthetic `demo-cli`/`other-app` cases in Docker lab |
| Temporal Observation Graph & Sessions | **Live-Wired & Qualified** | `mitm_entry.py:137-173`, `qualify_6b.py` (5/5) | Bounded 300s sliding window |
| AI Agent Auth, Manifests, Budgets, IFC, Intent | **Live-Wired & Qualified** | `mitm_entry.py:61-135`, `qualify_7.py` (8/8) | Single-host SQLite `BEGIN IMMEDIATE` budgets |
| Controlled Agent & MCP Adapters | **Library & Unit-Tested** | `mira/adapters/{agent_adapter,mcp_adapter}.py` | Fail-closed JSON-RPC 2.0 & signed headers |
| Knowledge Packs, Exposure, Standards, Inventory, Personal Proxy, Enterprise (`E02`-`E10`) | **Standalone Library & Pilot Qualified** | `mira/knowledge/`, `mira/enterprise/`, `qualify_8.py` (6/6), `qualify_9.py` (5/5) | Verified via tests & qualification scripts; not auto-wired into `mitm_entry.py` |
| Personal & Enterprise Intelligence Hubs | **Live-Wired & Qualified** | `mira/runtime.py`, `mira/dashboard/app.py` (`/` & `/enterprise`) | Live FastAPI `HTTP 200` on `/api/overview` & `/enterprise` |
