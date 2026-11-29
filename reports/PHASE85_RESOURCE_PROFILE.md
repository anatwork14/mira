# MIRA Phase 8.5 — Resource & Storage Lifecycle Profile (H06 / H07)

- **Storage Lifecycle (`mira/storage/lifecycle.py`):** Separates logical data classes (`verified_knowledge`, `private_knowledge`, `telemetry`, `temporal_observations`, `agent_manifests`, `budgets`, `receipts`, `feedback`, `benchmarks`, `models`), enforces configurable storage budgets & TTL eviction, monitors WAL size, and executes live restores atomically inside SQLite `BEGIN EXCLUSIVE` (`ATTACH DATABASE`).
- **AI & Retrieval Optimization (`mira/ai/optimizer.py`):** Bounded `QueryEmbeddingCache` keyed by `(model_id, scope, revision, 'query', text)`, `batch_embed()`, and `fit_context_budget()` preserving mandatory security evidence without silent truncation.
- **Scale & Memory:** In-process soak peak RSS = `54,951,936` bytes (~52.4 MiB); 100k-record SQLite knowledge ingest = `460.9 ms` (`11.88 MB` DB+WAL); `models/` = `1.8 GB`.
