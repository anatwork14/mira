# Phase 6B Resource Profile Report (T11)

**Date:** 2026-11-27  
**Components:** `ObservationGraph` (`window=300s`, `max_observations_per_session=64`, `max_sessions=128/256`), `SequenceDetector`

## Session-Flooding Bounded Memory Benchmark
- **Workload:** 300 distinct sessions inserted sequentially into `ObservationGraph(max_sessions=128, max_observations_per_session=64)`.
- **Observed Retained State:**
  - `sessions_count`: **`128`** (capped at `max_sessions`)
  - `events_count`: **`128`**
  - `edges_count`: **`128`**
  - **Total Flood Execution Time:** **`25.78 ms`**
- **Per-Flow Temporal Overhead:** **`0.542 ms`** for interleaved 2-session `ObservationGraph` + `SequenceDetector` evaluation.
