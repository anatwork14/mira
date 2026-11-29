# MIRA Resource Profile Report (M39)

**Date:** 2026-11-26  
**Host:** Apple Silicon (`arm64`), 16 GiB RAM, Docker Engine `29.9.2` (7.651 GiB Docker VM limit)

## 1. Container Memory & CPU (`docker stats --no-stream`)

| Container | Idle / Light Load RAM | Active Load RAM | Notes |
|---|---|---|---|
| `mira-proxy` | `66.36 MiB` (`0.85%`) | `67.00 MiB` (`0.86%`) | `mitmdump` + `AdaptiveSecurityRouter` + SQLite WAL |
| `mira-llm` | `844.3 MiB` (`10.78%`, `mira-llm-qual` idle) | `3.165 GiB` – `4.71 GiB` | `Qwen3.5-0.8B-Q4_0.gguf`, `-c 2048 -np 1` |
| `mira-dashboard` | `40.71 MiB` (`0.52%`) | `40.77 MiB` (`0.52%`) | FastAPI + Uvicorn on `127.0.0.1:8088` |
| `mira-synthetic-target` | `23.03 MiB` (`0.29%`) | `23.05 MiB` (`0.29%`) | Python HTTP/HTTPS synthetic target |
| `mira-lab-client` | `1.97 MiB` (`0.03%`) | `19.50 MiB` (`0.25%`) | Isolated `client_net` runner |

## 2. Storage Footprint

- **SQLite Benchmark DB (`kb.db` + `tel.db`):** `8,192 bytes` (36 scenarios)
- **Live Docker Telemetry DB (`telemetry.db` + WAL):** `233,472 bytes` + `4,124,152 bytes` WAL after 180+ live test flows
- **Model Weights on Disk (read-only mount):**
  - `Qwen3.5-0.8B-Q4_0.gguf`: `563 MB`
  - `Qwen3.5-0.8B-Q8_0.gguf`: `834 MB`
  - `multilingual-e5-small`: `471 MB` (`model.safetensors`)
