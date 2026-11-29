# MIRA Standalone Tester Bundle (`0.8.0-beta.3` — Intelligence Hub 2.0)

Hardened, non-root (`uid=10001`), read-only-rootfs Docker Compose deployment requiring **no source-code checkout, Python, or Node.js**.

## 1. Architecture Compatibility Matrix

| Architecture | Status | Notes |
|---|---|---|
| `linux/arm64` | **Qualified & Published** | Native host qualification (`355/355` Python tests, `43/43` live Docker regressions, Playwright browser QA, hardened Lite & Balanced acceptance) |
| `linux/amd64` | **Not Published / Unverified** | Excluded pending native AMD64 host qualification |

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

## 3. Quickstart & Health Checks

- **Balanced (Live Qwen3.5-0.8B + Live ONNX FP32 E5 + Hub 2.0):**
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

## 4. Intelligence Hub 2.0 Navigation Guide (`http://127.0.0.1:8088`)

- **Top Controls:** Experience mode switcher (`Personal Mode`, `Developer Mode`, `Administrator Mode`), Time range (`15m`–`30d`), Dark/Light theme toggle, Command Palette (`⌘K` / `Ctrl+K`, `Escape` to close).
- **Overview:** Pipeline telemetry KPIs, Network Activity Time Series, Decision Distribution, Top Destinations, Security Event Categories.
- **Live Activity:** Real-time SSE flow stream; click any row for the Event Detail Drawer (`role="dialog"`), then click **Inspect Request Trace** to jump directly to the waterfall.
- **Trust & Software:** Searchable Reviewed Software Catalog (`130` products) and Trust Passport details.
- **Knowledge Graph:** Bounded interactive Cytoscape neighborhood explorer (`max 35 nodes`) with Evidence & Provenance Inspector.
- **Temporal & Traces:** End-to-End Request Trace Waterfall (`request_traces`).
- **Logs & AI Metrics:** Structured Log Explorer (`structured_logs`), Qwen3.5-0.8B & ONNX FP32 E5 runtime metrics, and retrieval mode comparison.
- **Lab & Inbox:** 7-mode Retrieval Playground (including `adaptive`), Synthetic Sandbox, Non-Mutating Policy Simulator, and Security Inbox.
- **Agents & Admin:** Agent task/delegation & knowledge pack governance (administrative mutations fail closed with HTTP `401` when `MIRA_ADMIN_TOKEN` is configured).

## 5. Known Limitations

- Inspects explicit HTTP/HTTPS proxy traffic only (`QUIC/HTTP3`, pinned TLS, and non-HTTP TCP/UDP are unsupported).
- Uses an isolated lab demo CA generated at first startup (`mira_certs` volume); never installs certificates into host OS trust stores.
- `mira-dashboard` binds exclusively to `127.0.0.1:8088` via `dashboard_net`, while `client_net`, `target_net`, and `control_net` remain `internal: true`.
- `linux/arm64` only for `0.8.0-beta.3`.

## 6. Safe Cleanup

```bash
docker compose --profile balanced down -v
```
