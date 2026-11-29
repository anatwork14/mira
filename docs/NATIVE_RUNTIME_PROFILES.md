# MIRA Native Runtime Profiles (D08)
- **Lite:** Deterministic policy, exact/BM25/graph retrieval, `KnowledgeStore` (`167` records), `GovernanceStore`. Verified Docker-free.
- **Adaptive / Balanced:** Requires `llama-server` (`Qwen3.5-0.8B-Q4_0`) and `onnxruntime` (`multilingual-e5-small`). Currently qualified via Docker reference containers; native host `llama-server`/`onnxruntime` sidecars are not bundled in this local preview.
