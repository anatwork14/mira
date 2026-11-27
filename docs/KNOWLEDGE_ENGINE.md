# MIRA Knowledge Engine & Adaptive Hybrid GraphRAG

MIRA stores security intelligence in a single SQLite WAL database (`KnowledgeStore`) supporting 6 retrieval modes:
`EXACT`, `LEXICAL` (FTS5 BM25), `SEMANTIC` (`multilingual-e5-small`), `HYBRID`, `GRAPH` (bounded multi-hop), and `HYBRID_GRAPHRAG`.

- **Adaptive Evidence-Sufficient Retrieval:** Evaluates exact and graph evidence first (`SufficiencyResult`) before invoking dense E5 embeddings, avoiding unnecessary embedding compute when deterministic evidence is already sufficient.
- **Selective Embedding:** Machine identifiers (`domain:`, `cve:`, hashes, version ranges) use exact/graph indexes; only natural-language guidance is embedded.
- **Poisoning Defense:** `SecurePackManager` verifies Ed25519 signatures, exact SHA-256 checksums, bounded TAR streams, and quarantines intra-pack conflicts and prompt-injection payloads.
