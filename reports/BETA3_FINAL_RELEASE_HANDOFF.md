# MIRA Intelligence Hub 2.0 (`0.8.0-beta.3`) — Final Release Handoff (F01–F10)

**Status:** `READY_AND_PUBLISHED`  
**Branch:** `feat/mira-intelligence-hub-v2`  
**Preserved Baselines:** `main` (`3591e0e82e9fdc81d6e9478883c70b7eb80969d3`), `0.8.0-beta.2` (`4682d15eb1a1343d8bc1f086c8b4ee2330d3ed4c`), `0.8.0-beta.1` (`c868a09`)  
**Supported Architecture:** `linux/arm64` only (`linux/amd64` not published; not natively qualified)

---

## 1. Published Docker Hub Artifacts (F07)

| Service | Docker Hub URL | Immutable Digest (`0.8.0-beta.3`) | Size (bytes) |
| --- | --- | --- | --- |
| `mira-proxy` | https://hub.docker.com/r/khanhan14/mira-proxy | `sha256:1511ef969afe548a3ab8fd0f9276cfeb7f8c363045c87bd2e710a7f29b044f41` | `262015456` |
| `mira-dashboard` | https://hub.docker.com/r/khanhan14/mira-dashboard | `sha256:3ad136d0013c55b9721522188110c4fce219a7d89d6f9588ad3e4b9ca3d94f79` | `191372800` |
| `mira-embedding` *(reused)* | https://hub.docker.com/r/khanhan14/mira-embedding | `sha256:2ef34ee73759971c719e7dc3a3e8e524032ded0535ae5bb24874d8f85eb457f6` | `398123843` |
| `mira-demo-target` *(reused)* | https://hub.docker.com/r/khanhan14/mira-demo-target | `sha256:5af155d2b4a69e67acfaf5f25cec5590a971391c9f2fb00c75f37a109dab6dc1` | `149031790` |
| `mira-demo-client` *(reused)* | https://hub.docker.com/r/khanhan14/mira-demo-client | `sha256:e8a26e4fad9790ce7c1310dd9c70fa28fbca0fd338f28e289036288591e61588` | `149025539` |

## 2. Standalone Tester Bundle (F08)

- **Absolute Path:** `/Users/teobun/Desktop/workspace/projects/mira/dist/mira-v0.8.0-beta.3-docker.zip`
- **SHA-256:** `69ede372a94b44e91141a4dac6e3c2f49091f3700391644f23b5670f71f30161`
- **Quickstart (Balanced):**
  ```bash
  unzip mira-v0.8.0-beta.3-docker.zip && cd mira-tester-bundle-beta3
  ./scripts/init_models.sh --download
  docker compose --profile balanced pull
  docker compose --profile balanced up -d
  ./scripts/health_check.sh
  ./scripts/run_demo.sh
  ```

## 3. Clean Registry Acceptance & Regressions (F09)

- **Python CI (`bash scripts/ci_check.sh`):** `355/355 PASSED`
- **Frontend Unit Test (`npm test`):** `1/1 PASSED`
- **Playwright Browser QA (`frontend/e2e/qa_hub_v2.mjs`):** `PASS` (`errors: []`, 11 screenshots in `/Users/teobun/Desktop/workspace/projects/mira/reports/screenshots`)
- **Clean Pulled Registry Stack:**
  - Lite profile health check: `PASS` (`uid=10001` non-root across all containers)
  - Balanced profile health check: `PASS` (`e5_status="ready"`, `onnx_fp32`, `embedded_evidence_count=37`)
  - Flagship `run_demo.sh`: `ALL ACCEPTANCE CHECKS PASSED` (7/7 demos, 6-mode GraphRAG, 130 catalog products, Qwen `status: 200`)
  - Cumulative live Docker regressions: `43/43 PASSED` (`12/12` + `7/7` + `5/5` + `8/8` + `6/6` + `5/5`)

## 4. Security, SBOMs & Vulnerability Summary (F05, F06)

- **Runtime Hardening:** Multi-stage Node 22 build -> Python 3.12-slim non-root (`uid=10001`), `read_only: true`, `cap_drop: ["ALL"]`, `no-new-privileges: true`, zero `node`/`npm`/`node_modules` in runtime image.
- **Docker Scout (`beta.3` rebuilt images):**
  - `mira-dashboard:0.8.0-beta.3`: `0` Critical, `1` High (`setuptools 70.3.0` CVE-2025-47273, build/packaging artifact unused at runtime) — see `reports/BETA3_SCOUT_DASHBOARD.txt`.
  - `mira-proxy:0.8.0-beta.3`: `0` Critical, `1` High (`setuptools 70.3.0` CVE-2025-47273, unused at runtime) — see `reports/BETA3_SCOUT_PROXY.txt`.
- **Frontend `npm audit --omit=dev --audit-level=high`:** `0` Critical, `0` High (`1` Moderate `echarts <6.1.0` mitigated by strict CSP).
- **SBOMs:** `reports/sbom/mira-dashboard-0.8.0-beta.3.spdx.json`, `reports/sbom/mira-proxy-0.8.0-beta.3.spdx.json`, plus preserved `beta.2` SPDX SBOMs for reused services.
- **Public Data Independence:** Zero MoMo-related data, branding, domains, or private credentials in source, knowledge packs, or images; MIT `LICENSE` included in all artifacts.

## 5. Repeated Performance Profile (F04)

- **Proxy Fast Path (`n=30` sequential each):** Idle `3.98 ms` p50 (`18.39 ms` p95); 3 concurrent dashboard polling sessions `3.81 ms` p50 (`8.75 ms` p95); 2 concurrent SSE streams `3.90 ms` p50 (`8.29 ms` p95).
- **Browser Runtime (`qa_hub_v2.mjs`):** `initial_load_ms: 695–748 ms`, `activity_nav_ms: 117 ms`, `js_heap_mb: 22 MB`.
- **Container Memory (`docker stats --no-stream`):** `mira-dashboard` `48.43 MiB`, `mira-proxy` `68.28 MiB`, `mira-embedding` `850.2 MiB`, `mira-llm` `1.221 GiB`, `mira-synthetic-target` `16.14 MiB`, `mira-lab-client` `2.383 MiB`.
