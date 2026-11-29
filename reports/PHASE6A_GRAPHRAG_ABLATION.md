# Phase 6A Unified GraphRAG Ablation Report (U11)

**Date:** 2026-11-26  
**Embedding Model:** `intfloat/multilingual-e5-small` (`614241f622f53c4eeff9890bdc4f31cfecc418b3`, MIT)  
**Corpus:** Unified Knowledge Graph (domains, software, releases, CVEs, policies, departments, mitigations, EN/VI threats, plus expired & revoked hard negatives; `index_ms = 296.3 ms`, `db_bytes = 4,096`)

| Config | Mode | Recall@3 | Precision@3 | MRR | nDCG@3 | Multi-hop Recall@3 | Mean Latency (ms) |
|---|---|---|---|---|---|---|---|
| `R0` | `exact` | 0.3333 | 0.6000 | 0.6000 | 0.3877 | 0.3333 | 0.034 |
| `R1` | `lexical` (BM25) | 0.7333 | 0.7333 | 0.8000 | 0.7408 | 0.8333 | 0.136 |
| `R2` | `semantic` (Live E5) | 0.6667 | 0.4000 | 0.8000 | 0.6939 | 0.6667 | 5.087 |
| `R3` | `hybrid` (no graph) | **0.9333** | 0.6667 | **1.0000** | **0.9531** | 0.8333 | 5.489 |
| `R4` | `exact + graph` | 0.5333 | 0.4000 | 0.6000 | 0.5408 | **0.8333** | 0.065 |
| `R5` | `hybrid_graph` | **0.9333** | 0.5333 | **1.0000** | **0.9531** | 0.8333 | 5.556 |

## Conclusion
- **Graph (`R4`) adds clear value on multi-hop structural queries:** `exact + graph` increased Multi-hop Recall@3 from **`0.3333` → `0.8333`** (`+0.50`) at **`0.065 ms`** — **85x faster** than running dense E5 embeddings (`5.489 ms`).
- **Routing Guidance:** Use `R4` (`exact + graph`) for known software/domain/CVE relationship traversal, and `R5` (`hybrid_graph`) when cross-lingual EN/VI paraphrase matching is also required.
