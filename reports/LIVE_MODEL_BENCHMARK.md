# MIRA Live Model Benchmark Report (M35)

**Date:** 2026-11-26  
**Primary Model:** `Qwen/Qwen3.5-0.8B` (`ggml-org/Qwen3.5-0.8B-GGUF`, Apache-2.0)  
**Pinned Repo Revision:** `1c0b5292de5ccd62235595d1557c0d70d46c3d9d`  
**Inference Runtime:** `ghcr.io/ggml-org/llama.cpp:server` (`1.1.0-dev build 12767`, `a8ad690ca`, Linux aarch64 CPU, non-thinking mode `enable_thinking=False`, `json_schema` constrained output, `-c 2048 -np 1`)

## 1. Verified Artifacts & Checksums

| Variant | Size (bytes) | SHA256 | Notes |
|---|---|---|---|
| `Qwen3.5-0.8B-Q4_0.gguf` | 563,036,064 | `57d1997790d1744fba5b40a7317df71ea5e2acee28c47e78f0cce39c0703f8cf` | Active Docker `mira-llm` default |
| `Qwen3.5-0.8B-Q8_0.gguf` | 833,590,240 | `49738991d8d1441056f9048043a518bf61ff8c83bb51eed9b621358f7797da30` | Downloaded & checksum-verified locally |

> Note: `ggml-org/Qwen3.5-0.8B-GGUF` publishes `Q4_0`, `Q8_0`, and `BF16` (no `Q4_K_M` file upstream).

## 2. Observed Runtime & Latency (`Qwen3.5-0.8B-Q4_0`)

- **Model Load Time:** `1.77 s` (`n_threads=8`, `n_slots=1`, `n_ctx_slot=2048`)
- **Idle Container RAM (`mira-llm-qual`):** `844.3 MiB`
- **Single-Call Smoke Test (`security-v1`):** `1,521.3 ms`, `valid_schema: true`, cited `["E-PI-1"]`
- **Contended `llama-server` Token Timing:** `87.97 tok/s` prompt eval (`11.37 ms/tok`), `3.30 tok/s` decode (`302.91 ms/tok`) when two `llama-server` containers shared CPU.
- **Uncontended Smart-Path Calls (`security-v2`, last 9 calls):** `2,310.1 ms` – `6,058.7 ms` (user JSON shrunk `893 → 264 bytes`).
- **Structured JSON Schema Validity:** `100%` (14/14 on `security-v1`), `85.71%` (12/14 on `security-v2` under dual-container contention where 2 calls hit the 30s timeout).
