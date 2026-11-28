# Model Residency Benchmark (C10–C12, C20)

**Supervisor:** `SharedRuntimeSupervisor` (`mira/adaptive_runtime.py`)  
**Profiles:** `lite` (`UNLOADED`), `adaptive` (warm E5 `READY`, idle Qwen `SLEEPING` after `min_residency_s` & `min_idle_s` hysteresis), `balanced` (warm E5 + Qwen `READY`).

- Verified in `test_c07_c12_c17_passport_adaptive_supervisor_and_cross_surface_update`: waking Qwen transitions `SLEEPING` -> `READY`, and exceeding `min_residency_s`/`min_idle_s` reclaims Qwen back to `SLEEPING`.
- Single shared `mira-llm` (`PID 30209`) and `mira-embedding` (`PID 30154`) instances serve Desktop, Browser, and 5 concurrent MCP clients with zero per-client model duplication.
