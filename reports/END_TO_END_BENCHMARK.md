# MIRA End-to-End Benchmark Report (M38)

**Date:** 2026-11-26  
**Dataset:** `benchmarks/scenarios_v1.jsonl` (36 frozen synthetic scenarios; tuning + eval splits)

## 1. Security Configuration Comparison (36 Frozen Scenarios)

| Config | Description | TP | FP | FN | TN | Precision | Recall | F1 | False Block | False Hold | p50 (ms) | p95 (ms) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `B1` | Deterministic rules only | 10 | 1 | 15 | 10 | 0.9091 | 0.4000 | 0.5556 | 0.0909 | 0.0000 | 0.065 | 0.077 |
| `B5` (v1) | Rules + Live Qwen (`security-v1`) + Live E5 | 10 | 1 | 15 | 10 | 0.9091 | 0.4000 | 0.5556 | 0.0909 | 0.0000 | 0.714 | 7,777.6 |
| `B5` (v2) | Rules + Live Qwen (`security-v2`) + Live E5 + Fail-Closed Abstention | **19** | 4 | **6** | 7 | 0.8261 | **0.7600** | **0.7917** | 0.0909 | 0.2727 | 1.356 | 30,025.7* |

*\*Note: `B5 (v2)` p95 reflects 2/14 calls hitting the 30s timeout while `mira-llm` and `mira-llm-qual` contended for CPU; uncontended smart-path Qwen calls completed in `2.31s – 6.06s`.*

## 2. Live Docker Proxy End-to-End Throughput (M39 Before vs. After Optimization)

| Workload | Before M39 Smart-Path Gating | After M39 Smart-Path Gating |
|---|---|---|
| **30-req Sequential HTTP** | `30/30` `200 OK` · `p50=5,117.06 ms` · `p95=5,482.49 ms` | **`30/30` `200 OK` · `p50=2.35 ms` · `p95=4.79 ms`** |
| **20-req Concurrent Burst** | `15/20` `200 OK` (`5` timeouts @ 60s) · `wall=60,094.13 ms` | **`20/20` `200 OK` (0 errors) · `p50=39.47 ms` · `p95=44.94 ms` · `wall=49.09 ms`** |
