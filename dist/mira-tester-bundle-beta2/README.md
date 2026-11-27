# MIRA Standalone Tester Bundle (`0.8.0-beta.2`)

Hardened, non-root, read-only-rootfs Docker Compose deployment requiring **no source-code checkout**.

## 1. Model Initialization (Pinned Revisions + SHA-256 Verification)
- **Offline / Pre-downloaded:**
  ```bash
  export MIRA_MODELS_DIR=./models
  ./scripts/init_models.sh
  ```
- **Explicit Resumable Download (no silent network access):**
  ```bash
  ./scripts/init_models.sh --download
  ```

## 2. Deployment Modes
- **Balanced (Live Qwen3.5-0.8B + Live ONNX FP32 E5):**
  ```bash
  docker compose --profile balanced up -d
  ./scripts/health_check.sh
  ./scripts/run_demo.sh
  ```
- **Lite (Deterministic Policy + Software Catalog + Exact/BM25/Graph Only):**
  ```bash
  docker compose up -d
  ```

## 3. Cleanup
```bash
docker compose --profile balanced down -v
```
