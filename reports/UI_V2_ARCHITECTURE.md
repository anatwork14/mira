# MIRA Intelligence Hub 2.0 — Architecture (UI01–UI03, UI17)

- **Frontend Stack:** Vite 6 + React 18 + TypeScript + Tailwind CSS v4 + Apache ECharts + Cytoscape.js + Lucide Icons, code-split via `React.lazy` per workspace (`Overview`, `Live Activity`, `Trust & Software`, `Knowledge Graph`, `Temporal & Traces`, `Logs & AI Metrics`, `Lab & Inbox`, `Agents & Admin`).
- **Build & Runtime Packaging:** Compiled into `mira/dashboard/static/dist/` during build; served directly by FastAPI (`mira/dashboard/app.py`) with **zero Node.js in the Python runtime container**.
- **Experience Modes:** `Personal`, `Developer`, and `Administrator` modes adapt navigation visibility and summary framing without altering server-side authorization.
- **Backend Observability:** `mira/router.py` records monotonic per-stage spans (`trust_lookup`, `exact_retrieval`, `deterministic_policy`, `hybrid_graph_retrieval`, `qwen_inference`, `smart_policy_eval`) and allowlisted `router` structured logs into bounded SQLite WAL tables (`request_traces` capped at 500, `structured_logs` capped at 2,000).
