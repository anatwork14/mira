# R06 — Final Separated Performance Evidence

All measurements below are from `scripts/qualify_milestone_e1_benchmarks.py` (`540` cases) and `scripts/qualify_milestone_e1_perf.py` (`dist/native-e1/MIRA.app`), reported **separately** by execution path (never conflating Intelligence Lab latency with universal proxy or LLM latency):

| Path / Workload | Sample Count | p50 (ms) | p95 (ms) | p99 (ms) | Notes |
|---|---|---|---|---|---|
| **Deterministic Fast Path (`B0`)** | `540` | `0.018` | `0.024` | — | In-memory policy + secret/injection regex |
| **Exact Retrieval Path (`B1`)** | `540` | `0.460` | `0.801` | — | SQLite WAL `exact_keys` lookup |
| **Hybrid GraphRAG (`B6`)** | `540` | `0.456` | `0.798` | — | Exact + FTS + graph expansion |
| **Lab HTTP `/api/lab/assess` (Warm)** | `25` | `6.43` | `7.14` | `7.52` | Full FastAPI + SQLite + Trust + Policy round-trip |
| **Qwen3.5-0.8B Metal (`llama-server`)** | `1` | `345.0` | — | — | `Qwen3.5-0.8B-Q4_0` on Apple M3 Metal |

## Simultaneous Native Process Memory (`ps` RSS, Co-Running)
- **Balanced (All `6` processes live):** `e5=415.5 MB`, `qwen=709.3 MB`, `core=84.6 MB`, `proxy=103.9 MB`, `daemon=4.0 MB`, `desktop=100.7 MB` -> **`1418.0 MB` total**
- **Lite (Qwen + E5 unloaded):** `core + proxy + daemon + desktop` -> **`293.2 MB` total** (**`1124.8 MB` reclaimed**)
