# MIRA Phase 7 — Resource & Concurrency Profile (A12)

**Source:** `reports/phase7_eval_metrics.json` (`benchmarks/run_phase7_eval.py`)

## Measurements

- **Policy Evaluation Latency:** `p50 = 0.099 ms`, `p95 = 5.406 ms` (local SQLite WAL + in-process policy).
- **Concurrent Flooding (`max_workers=20` against `max_requests=5`):**
  - Wall-clock duration: `5.406 ms`
  - Accepted reservations: `5`
  - Denied reservations: `15`
  - Overspend: `0` (serialized via SQLite `BEGIN IMMEDIATE` transactions)
- **Combined SQLite Storage Footprint (`auth.db`, `manifest.db`, `budgets.db`, `agent_graph.db` + WAL/SHM):** `559,584 bytes` (~546 KiB).
- **Foundation Models Retained:** `Qwen3.5-0.8B` (`mira-llm`) and `multilingual-e5-small` only; zero additional models or databases introduced.
