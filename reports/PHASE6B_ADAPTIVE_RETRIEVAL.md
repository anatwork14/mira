# Phase 6B Adaptive Retrieval Benchmark Report (T01, T02, T10 Experiment A)

**Date:** 2026-11-27  
**Embedding Model:** `intfloat/multilingual-e5-small` (`614241f622f53c4eeff9890bdc4f31cfecc418b3`)  
**Engine:** `AdaptiveRetriever` (`mira/ai/adaptive_retrieval.py`) + `SufficiencyEngine` (`mira/ai/sufficiency.py`)

## Experiment A Results (4-Query Mixed Suite: Exact Domain, Exact Software/CVE, EN Paraphrase, VI Paraphrase)

| Retrieval Strategy | Mean Recall@3 | E5 Invocations | E5 Reduction | Mean Latency (ms) | Paths Selected |
|---|---|---|---|---|---|
| `adaptive` (Graph-first + Sufficiency) | **1.0000** | **2 / 4** | **50.0%** | **3.531 ms** | `exact+graph` (×2), `exact+graph+bm25+semantic` (×2) |
| `hybrid` | 1.0000 | 4 / 4 | 0.0% | 5.940 ms | always invokes E5 |
| `hybrid_graph` | 1.0000 | 4 / 4 | 0.0% | 5.855 ms | always invokes E5 |

## Key Invariants Verified
- Absence of a threat match (`NO_MATCH`, `UNKNOWN`, or empty claims) returns `SufficiencyStatus.UNKNOWN` with `requires_hold=True`.
- Retrieved prose cannot create `EvidenceClaim`s; claims are bound strictly from reviewed `knowledge_metadata`.
- Graph budget truncation or mid-retrieval knowledge revision changes downgrade sufficiency to `PARTIAL`/`UNKNOWN` with `requires_hold=True`.
