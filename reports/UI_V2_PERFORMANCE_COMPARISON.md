# MIRA Intelligence Hub 2.0 — Performance Comparison (QA10)

**Candidate:** `v0.8.0-beta.3`  
**Environment:** Docker Compose on Apple Silicon (`linux/arm64`), live `mira-proxy`, `mira-dashboard`, `mira-embedding`, `mira-llm`, `mira-synthetic-target`, `mira-lab-client`

## 1. Proxy Fast-Path Latency (Dashboard Closed vs Open vs SSE)

Measured from `mira-lab-client` -> `mira-proxy:8080` -> `http://target.local:8080/hello` (`n=20` sequential requests per condition):

| Condition | Proxy p50 (ms) | Proxy p95 (ms) | Delta vs Idle (p50) |
| --- | --- | --- | --- |
| Dashboard closed (idle) | `3.81 ms` | `9.99 ms` | baseline |
| Dashboard open (`50ms` `/api/overview` polling) | `3.52 ms` | `13.44 ms` | `-0.29 ms` (within jitter) |
| Live Activity SSE stream open (`/api/activity/stream`) | `3.62 ms` | `9.29 ms` | `-0.19 ms` (within jitter) |

**Conclusion:** Dashboard UI and active SSE streaming introduce zero measurable fast-path regression on `mira-proxy`.

## 2. Dashboard API Latencies (`http://127.0.0.1:8088`, `n=15` each)

| Endpoint | p50 (ms) | p95 (ms) |
| --- | --- | --- |
| `GET /api/overview` | `4.69 ms` | `21.89 ms` |
| `GET /api/activity` | `4.95 ms` | `6.51 ms` |
| `GET /api/traces` | `2.83 ms` | `6.99 ms` |
| `GET /api/knowledge/graph` | `1.10 ms` | `2.90 ms` |
| `GET /api/logs` | `2.81 ms` | `3.61 ms` |
| `GET /api/metrics/models` | `3.97 ms` | `7.45 ms` |
| `GET /api/metrics/retrieval` | `0.99 ms` | `1.18 ms` |

## 3. Frontend Bundle & Browser Runtime

- `npm run build` (`vite build`, `2.27s`):
  - `dist/index.html`: `0.66 kB` (`0.43 kB` gzip)
  - `dist/assets/index-UO6R4VXN.css`: `24.85 kB` (`5.30 kB` gzip)
  - `dist/assets/index-Cw8iYtK2.js`: `1,206.73 kB` (`397.79 kB` gzip)
  - `dist/assets/KnowledgeGraphPage-Dprmbz7f.js`: `455.87 kB` (`146.15 kB` gzip)
  - Lazy page chunks (`OverviewPage`, `ActivityPage`, `TrustSoftwarePage`, `TemporalTracePage`, `DevOpsLogsPage`, `LabInboxPage`, `AgentsAdminPage`): `3.77 kB`–`7.91 kB` each (`1.46 kB`–`2.69 kB` gzip)
- Browser metrics (`qa_hub_v2.mjs`): `initial_load_ms = 695 ms`, `activity_nav_ms = 117 ms`, `dom_interactive_ms = 30 ms`, `load_event_ms = 90 ms`, `js_heap_mb = 22 MB`.

## 4. Container Memory (`docker stats --no-stream`)

- `mira-dashboard`: `51.25 MiB` (`0.25%` CPU)
- `mira-proxy`: `66.9 MiB` (`0.01%` CPU)
- `mira-embedding`: `850.2 MiB` (`0.25%` CPU)
- `mira-llm`: `977.4 MiB` (`0.00%` CPU)
- `mira-synthetic-target`: `20.35 MiB` (`0.05%` CPU)
- `mira-lab-client`: `2.238 MiB` (`0.00%` CPU)
