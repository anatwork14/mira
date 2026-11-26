# MIRA Live Hybrid GraphRAG Ablation Report (M36)

**Date:** 2026-11-26  
**Embedding Model:** `intfloat/multilingual-e5-small`  
**Pinned Revision:** `614241f622f53c4eeff9890bdc4f31cfecc418b3` (MIT License)  
**Weight SHA256 (`model.safetensors`):** `1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477` (`470,641,600` bytes)  
**Runtime:** CPU (`sentence-transformers==3.4.1`, `torch==2.15.0`, SQLite WAL + FTS5)

## 1. Live Multilingual Semantic Verification (`LocalE5`)

- **Model Cold Load Time:** `23,442.6 ms` (23.4s on CPU)
- **Two-Query Batch (EN + VI):** `12.9 ms` (~`6.45 ms`/query), `semantic_status: "ready"`
  - English query `"credential harvesting fake login"` → `#1 E-EN` (`0.0164`)
  - Vietnamese query `"lua dao danh cap mat khau"` → `#1 E-VI` (`0.0164`)

## 2. Six-Mode Ablation (`R0..R5`) on EN + VI + Multi-Hop Corpus

- **Corpus:** 10 evidence records (EN phishing, VI phishing, EN/VI prompt injection, 2-hop C2 mitigation, 2-hop CVE remediation, benign docs)
- **Index Construction Time:** `318.5 ms`
- **SQLite Database Size:** `4,096 bytes`

| Config | Mode | Mean Recall@3 | MRR | Mean Latency (ms) |
|---|---|---|---|---|
| `R0` | `exact` | 0.40 | 0.60 | 0.050 |
| `R1` | `lexical` (FTS5 BM25) | 0.50 | 0.50 | 0.116 |
| `R2` | `semantic` (Live E5) | 0.80 | 0.80 | 4.869 |
| `R3` | `hybrid` (Exact + BM25 + E5) | **1.00** | **0.90** | 4.685 |
| `R4` | `graph` (Exact + 2-hop Graph) | 0.60 | 0.60 | 0.044 |
| `R5` | `hybrid_graph` (Full Hybrid GraphRAG) | **1.00** | **0.90** | 4.751 |

## 3. Ablation Conclusions

- **When Graph Helps (`R4` vs `R0`):** On multi-hop mitigation/remediation queries (`multihop_c2`, `multihop_cve`), 2-hop graph traversal improved Recall@3 from `0.40` (`exact`) to `0.60` (`graph`) at `0.044 ms` without invoking dense embeddings.
- **When Hybrid Excels (`R3`, `R5`):** Combining Exact + BM25 + Live Multilingual E5 raised Recall@3 to `1.00` and MRR to `0.90` across EN/VI paraphrases and multi-hop queries (~`4.7 ms`/query).
- **Routing Recommendation:** Use `exact` (`0.050 ms`) or `graph` (`0.044 ms`) on Fast Path when typed keys suffice, and reserve `hybrid_graph` (`4.75 ms`) for Smart Path ambiguous/paraphrase queries.
