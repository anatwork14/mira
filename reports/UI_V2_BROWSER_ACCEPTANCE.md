# MIRA Intelligence Hub 2.0 — Browser Acceptance Report

**Candidate:** `v0.8.0-beta.3` (branch `feat/mira-intelligence-hub-v2`)  
**Target URL:** `http://127.0.0.1:8088` (live Docker Compose stack)  
**Browser Engine:** Playwright Headless Chromium (`159.0.8154.6`)  
**Automation Script:** `frontend/e2e/qa_hub_v2.mjs`  
**Overall Result:** **PASS** (`errors: []`, 0 console errors, 0 uncaught page errors)

## 1. Environment & Connectivity Fix

During initial browser testing, `127.0.0.1:8088` returned `ERR_CONNECTION_REFUSED` because `docker_control_net` in `docker/docker-compose.yml` was configured with `internal: true`, preventing Docker from publishing host-bound ports (`127.0.0.1:8088:8088`). Restoring `internal: false` on `control_net` (matching `v0.8.0-beta.2`) and recreating the Compose network restored host loopback access to `mira-dashboard` while keeping `mira-synthetic-target` isolated on `target_net` (`internal: true`).

## 2. Verified Workspaces, Themes & Experience Modes

| Check | Coverage | Result | Screenshot |
| --- | --- | --- | --- |
| Overview (Dark, Developer Mode) | KPI cards, ECharts time series, Decision Distribution donut, Top Observed Destinations bar, Security Event Categories, `E5 Status: READY`, `KB rev: 167` | PASS | `reports/screenshots/01_overview_dark_dev.png` |
| Overview (Light, Personal Mode) | Experience switcher (`Personal Mode`), Light theme toggle, plain-language Protection Active banner | PASS | `reports/screenshots/02_overview_light_personal.png` |
| Live Activity | Real SQLite WAL flow table, SSE live stream indicator, search & decision filters | PASS | `reports/screenshots/03_activity_dark.png` |
| Connected Journey Step 1 | Row click opens Event Detail Drawer (`role="dialog"`) with evidence IDs, KB rev, provenance | PASS | `reports/screenshots/04_event_drawer.png` |
| Connected Journey Step 2 | "Inspect Request Trace" transitions directly to Temporal & Traces waterfall (`traceId`) | PASS | `reports/screenshots/05_trace_temporal.png` |
| Knowledge Graph | Bounded Cytoscape graph (`Nodes: 20 · Edges: 12`), search, Evidence & Provenance Inspector | PASS | `reports/screenshots/06_knowledge_graph.png` |
| Trust & Software | Reviewed Software Catalog search (`python`), publisher & version inspection | PASS | `reports/screenshots/07_trust_software.png` |
| Logs & AI Metrics | Structured Log Explorer, Qwen3.5-0.8B & ONNX FP32 E5 metrics, 6-mode Retrieval Comparison | PASS | `reports/screenshots/08_logs_ai_metrics.png` |
| Lab & Inbox | Retrieval Playground (including 7th `adaptive` mode via `POST /api/knowledge/adaptive`), Synthetic Sandbox, Non-Mutating Policy Simulator | PASS | `reports/screenshots/09_lab_inbox.png` |
| Agents & Admin (Admin Mode) | Agent Assurance & Governance Control Plane, active/revoked task badges, runtime boundaries | PASS | `reports/screenshots/10_agents_admin.png` |
| Responsive Viewports | `1440x900`, `1280x800`, `1920x1080`, `768x1024`, `390x844` mobile drawer (`horizontal_overflow: false` on all) | PASS | `reports/screenshots/11_mobile_390x844.png` |

## 3. Observed Browser Metrics

- `initial_load_ms`: `695 ms`
- `activity_nav_ms`: `117 ms`
- `dom_interactive_ms`: `30 ms`
- `load_event_ms`: `90 ms`
- `js_heap_mb`: `22 MB`
- Horizontal overflow (`scrollWidth > innerWidth`): `false` across `1280x800`, `1920x1080`, `768x1024`, `390x844`
