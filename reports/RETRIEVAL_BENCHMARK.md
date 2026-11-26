# MIRA Retrieval Benchmark Report

**Date:** 2026-11-26  
**Engine:** `mira/retrieval.py` (`KnowledgeStore` on SQLite WAL + FTS5)  
**Command:** `python3 -m benchmarks.run_eval`

## Observed Mode Latencies (Synthetic Benchmark KB)

| Mode | Hits | Direct Matches | `semantic_status` | Latency (ms) |
|---|---|---|---|---|
| `exact` | 1 | 1 | `not_requested` | 0.022 |
| `lexical` (FTS5 BM25) | 3 | 0 | `not_requested` | 0.070 |
| `hybrid` | 3 | 1 | `unavailable` | 0.067 |
| `graph` (2-hop) | 2 | 1 | `not_requested` | 0.051 |
| `hybrid_graph` | 3 | 1 | `unavailable` | 0.121 |

- **Dense Semantic Mode (`intfloat/multilingual-e5-small`):** Verified via synthetic `FixtureEncoder` in `tests/test_retrieval.py` (`8/8` + `2/2` audit tests passed). Real E5 weights were not downloaded in this offline session, so `hybrid` and `hybrid_graph` explicitly reported `semantic_status="unavailable"` without faking semantic scores.
