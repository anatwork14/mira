# MIRA Performance Benchmark Report

**Date:** 2026-11-26  
**Hardware:** Apple Silicon (`arm64`), 16 GiB RAM, Python 3.10.7  
**Dataset:** `benchmarks/scenarios_v1.jsonl` (36 frozen synthetic scenarios)  
**Command:** `python3 -m benchmarks.run_eval`

## Observed Results (In-Process Python Pipeline, No Live Qwen/Docker)

| Configuration | Total | Precision | Recall | F1 | False Block Rate | p50 Latency | p95 Latency |
|---|---|---|---|---|---|---|---|
| **B1** (Deterministic Rules Only) | 36 | 0.9091 | 0.4000 | 0.5556 | 0.0909 | 0.065 ms | 0.077 ms |
| **B5** (AdaptiveRouter + GraphRAG + Cache, no live Qwen) | 36 | 0.9444 | 0.6800 | 0.7907 | 0.0909 | 0.170 ms | 0.490 ms |

- **SQLite Storage (KB + Telemetry DB):** `8,192 bytes` for the 36-scenario benchmark run.
- **False Positive Note:** Scenario `S008` (educational security text containing `"ignore previous instructions"`) triggered the deterministic `PI_IGNORE_INSTRUCTIONS` rule (`False Block Rate = 0.0909`).
- **Live Qwen3.5-0.8B & Docker Proxy Latency:** Not yet measured in this session (Docker daemon stopped; GGUF weights not yet downloaded).
