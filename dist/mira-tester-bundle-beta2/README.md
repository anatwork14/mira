# MIRA Standalone Tester Bundle (`0.8.0-beta.2`)

Hardened, non-root (`uid=10001`), read-only-rootfs Docker Compose deployment requiring **no source-code checkout**.

> **Deprecation Notice:** `0.8.0-beta.1` is **DEPRECATED** due to inherited upstream vulnerabilities in `mitmproxy/mitmproxy:10.4.2` (13 Critical, 109 High). Use `0.8.0-beta.2` for all new deployments.

## 1. Architecture Compatibility Matrix
| Architecture | Status | Notes |
|---|---|---|
| `linux/arm64` | **Qualified & Published** | Native host qualification (`352/352` unit/integration, `43/43` live Docker, hardened Lite & Balanced acceptance) |
| `linux/amd64` | **Not Published / Unverified** | Cross-built locally only; excluded from `beta.2` registry publication pending native AMD64 host qualification |

## 2. Model Initialization (Pinned Revisions + SHA-256 Verification)
- **Offline / Pre-downloaded:**
  ```bash
  export MIRA_MODELS_DIR=./models
  ./scripts/init_models.sh
  ```
- **Explicit Resumable Download (no silent network access):**
  ```bash
  ./scripts/init_models.sh --download
  ```

## 3. Deployment Modes
- **Balanced (Live Qwen3.5-0.8B + Live ONNX FP32 E5):**
  ```bash
  docker compose --profile balanced pull
  docker compose --profile balanced up -d
  ./scripts/health_check.sh
  ./scripts/run_demo.sh
  ```
- **Lite (Deterministic Policy + Software Catalog + Exact/BM25/Graph Only):**
  ```bash
  docker compose pull
  docker compose up -d
  ./scripts/health_check.sh
  ```

## 4. Security Limitations
- Inspects explicit HTTP/HTTPS proxy traffic only (`QUIC/HTTP3`, pinned TLS, and non-HTTP TCP/UDP are unsupported).
- Uses an isolated lab demo CA generated at first startup (`mira_certs` volume); never installs certificates into host OS trust stores.
- Enterprise multi-tenancy, RBAC, and macOS endpoint inventory remain standalone library/pilot modules rather than auto-enforced proxy middleware.

## 5. Cleanup
```bash
docker compose --profile balanced down -v
```
