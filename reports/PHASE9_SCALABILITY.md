# MIRA Phase 9 — Enterprise Scalability & Stack Resource Profile (E12)

**Runner:** `benchmarks/run_phase9_eval.py`  
**Metrics Artifact:** `reports/phase9_eval_metrics.json`

## Simulated Endpoint Scaling (1 / 5 / 20 / 100 Simulated Endpoints)

*(RBAC auth + endpoint enrollment + heartbeat + Ed25519 signed policy bundle check + Ed25519 receipt signing & verification)*

| Simulated Endpoints | Total Time | p50 Latency | p95 Latency | p99 Latency | SQLite Size |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.59 ms | 0.592 ms | 0.592 ms | 0.592 ms | 57,496 B |
| 5 | 2.72 ms | 0.536 ms | 0.573 ms | 0.573 ms | 57,496 B |
| 20 | 10.52 ms | 0.523 ms | 0.546 ms | 0.546 ms | 57,496 B |
| 100 | 53.67 ms | 0.528 ms | 0.564 ms | 0.609 ms | 57,496 B |

## Live 5-Container Docker Stack Resource Usage (`docker stats --no-stream`)

| Container | CPU % | Memory Usage | Memory % |
|---|---:|---:|---:|
| `mira-llm` (`Qwen3.5-0.8B`) | 0.01% | 937.9 MiB | 11.97% |
| `mira-proxy` | 0.04% | 63.38 MiB | 0.81% |
| `mira-dashboard` | 0.30% | 42.64 MiB | 0.54% |
| `mira-synthetic-target` | 0.05% | 20.33 MiB | 0.26% |
| `mira-lab-client` | 0.00% | 1.652 MiB | 0.02% |
| **Total Deployed Stack** | **0.40%** | **~1,065.9 MiB** | **13.60%** |

- **Benchmark Process Peak RSS:** `56,934,400` bytes (~54.3 MiB).
- **Infrastructure Decision:** SQLite + Ed25519 scales to 100 simulated endpoints at sub-millisecond per-endpoint control-plane latency without introducing Kubernetes, Kafka, Redis, or Neo4j.
