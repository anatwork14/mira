# MIRA — Final Operational Runtime & Resource Profile (F04)

**Environment:** macOS ARM64 + 5-Container Docker Compose Stack (`mira-proxy`, `mira-llm`, `mira-dashboard`, `mira-synthetic-target`, `mira-lab-client`).

## 1. Idle 5-Container Stack (`docker stats --no-stream`)
| Container | CPU % | Memory Usage | Memory % |
|---|---:|---:|---:|
| `mira-llm` (`Qwen3.5-0.8B-Q4_0`) | 0.00% | 937.4 MiB | 11.97% |
| `mira-proxy` | 0.04% | 63.43 MiB | 0.81% |
| `mira-dashboard` | 0.29% | 43.39 MiB | 0.55% |
| `mira-synthetic-target` | 0.05% | 19.99 MiB | 0.26% |
| `mira-lab-client` | 0.00% | 2.023 MiB | 0.03% |
| **Total Stack** | **0.38%** | **1,066.23 MiB (~1.04 GiB)** | **13.62%** |

## 2. Observed Live Latencies & Throughput
- **HTTP Fast-Path (`GET /ok`):** `36.09 ms` (HTTP 200)
- **HTTPS Fast-Path (`GET /ok`):** `17.58 ms` (HTTP 200)
- **Prompt-Injection Deterministic Block (`GET /prompt-injection`):** `4.63 ms` (HTTP 403)
- **Live Qwen3.5-0.8B Completion (`mira-llm:8080`):** `643.66 ms` (`45` tokens)
- **10-Flow Concurrent HTTP Burst:** `10/10` HTTP 200, `p50 = 26.38 ms`, `p95 = 30.05 ms`, `wall = 35.08 ms`
- **Invalid Agent Auth Rejection:** `12.47 ms` (HTTP 403)
- **Dashboard Endpoints:** `GET /api/overview` -> HTTP 200; `GET /enterprise` -> HTTP 200

## 3. Disk & SQLite/WAL Footprint
- `models/`: `1.8 GB` (`qwen3.5-0.8b-gguf` + `multilingual-e5-small`)
- `mira/`: `2.3 MB`
- `/var/lib/mira/*.db*` inside `mira-proxy`: `1.8 MB` total (`telemetry.db` `1.1M` + WAL `117K`, `observation_graph.db` `116K` + WAL `137K`, `knowledge.db` `76K`, `agent_auth.db` `32K`, `task_manifest.db` `32K`, `budgets.db` `20K`, `feedback.db` `12K`, `sources.db` `12K`).
