# MIRA Phase 8.5 — Sustained Runtime & Live Qualification (H11)

**Runner:** `benchmarks/run_phase85_eval.py` (`run_h11_soak`) + Live Docker Qualification (`38/38`)

## Sustained Workload Results (`500` Flows, High-Cardinality Destinations)

- **Flows / Errors:** `500` / `0` errors
- **Duration / Throughput (in-process policy floor):** `0.0115 s` / `43,296.3 RPS`
- **Latency:** `p50 = 0.0179 ms`, `p95 = 0.0193 ms`, `p99 = 0.0218 ms`
- **SQLite + WAL Footprint:** `115,176` bytes (~112.5 KiB)
- **Peak RSS:** `54,951,936` bytes (~52.4 MiB)

## Live Docker Qualification (5-Container Stack)

- **Phase 8 (`docker/qualify_8.py`):** `6/6 PASSED`
- **Phase 7 (`docker/qualify_7.py`):** `8/8 PASSED`
- **Phase 6B (`docker/qualify_6b.py`):** `5/5 PASSED`
- **Phase 6A (`docker/qualify_6a.py`):** `7/7 PASSED`
- **v0.1 MVP (`docker/qualify_live.py`):** `12/12 PASSED`
- **Cumulative Live Docker Qualification:** **38 / 38 PASSED**

## Limitations

- Multi-hour external network soak and native Linux/Windows proxy runs were not executed in this sprint; results reflect macOS host + 5-container Docker stack measurements.
