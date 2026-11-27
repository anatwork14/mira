# MIRA Standalone Tester Bundle (`0.8.0-beta.1`)

Self-contained Docker Compose deployment requiring **no source-code checkout**.

## Deployment Modes
- **Balanced (Default Recommended):** Includes live `Qwen3.5-0.8B-Q4_0` (`mira-llm`) + live `multilingual-e5-small` ONNX FP32 (`mira-embedding`):
  ```bash
  ./scripts/init_models.sh
  docker compose --profile balanced up -d
  ./scripts/health_check.sh
  ./scripts/run_demo.sh
  ```
- **Lite (Deterministic + Knowledge Catalog Only):** Omits LLM & E5 containers (reduced semantic coverage; deterministic policy, software catalog, BM25/exact/graph remain active, `degraded_reason="EMBEDDING_RUNTIME_UNAVAILABLE"`):
  ```bash
  docker compose up -d
  ```

## Cleanup
```bash
docker compose --profile balanced down -v
```
