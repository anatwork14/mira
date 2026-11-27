# MIRA `0.8.0-beta.2` — Security & Distribution Hotfix Report (HF01–HF07)

**Branch:** `feat/mira-final-integration`  
**Preserved `0.8.0-beta.1` Baseline:** `c868a09` (Docker Hub `khanhan14/mira-*:0.8.0-beta.1` untouched)  
**Untouched Main:** `3591e0e`  
**Status:** **`READY_PENDING_AUTHORIZATION`** *(Ready for maintainer authorization to push `0.8.0-beta.2` to Docker Hub.)*

---

## HF01 — Container Vulnerability Remediation (`docker scout`)

Replaced `mitmproxy/mitmproxy:10.4.2` (Debian Bullseye + Go `1.15.9` `gosu`) and `python:3.11-slim` with `python:3.12-slim` (Debian Trixie, `apt-get upgrade -y`), `mitmproxy>=11.0.0`, `h11>=0.16.0`, `certifi>=2026.10.19`, `brotli>=1.2.1`, `setuptools>=78.1.1`, `fastapi>=0.115.12`, and `starlette>=0.49.1`:

| Image | `0.8.0-beta.1` CVEs | `0.8.0-beta.2` CVEs | Reduction |
|---|---:|---:|---|
| `khanhan14/mira-proxy` | `13C / 109H / 85M / 14L` (incl. `CVE-2026-111497` CISA KEV `brotli`, `CVE-2025-43859` `h11`, Go `1.15.9`) | `0C / 1H / 4M / 29L` | **100% Critical eliminated; 99.1% High eliminated** |
| `khanhan14/mira-dashboard` | `0C / 5H / 10M / 29L` | `0C / 1H / 2M / 27L` | **0 Critical** |
| `khanhan14/mira-embedding` | `0C / 5H / 10M / 29L` | `0C / 1H / 2M / 27L` | **0 Critical** |
| `khanhan14/mira-demo-target` | `0C / 2H / 7M / 28L` | `0C / 0H / 6M / 27L` | **0 Critical, 0 High** |
| `khanhan14/mira-demo-client` | `0C / 2H / 7M / 28L` | `0C / 0H / 6M / 27L` | **0 Critical, 0 High** |
| `ghcr.io/ggml-org/llama.cpp:server` (upstream) | `0C / 0H / 1M / 0L` | `0C / 0H / 1M / 0L` | **0 Critical, 0 High** |

- **SPDX SBOMs:** Generated for all 5 images in `reports/sbom/mira-*-0.8.0-beta.2.spdx.json`.
- **Full Scout Output:** `reports/HF01_SCOUT_REPORT.txt`.

## HF02 — Container Runtime Hardening
Verified in `dist/mira-tester-bundle-beta2/compose.yaml`:
- **Non-root:** `user: "10001:10001"` (`mira`) baked into all 5 images and enforced in Compose (`uid=10001` verified).
- **Capabilities & Privileges:** `cap_drop: ["ALL"]`, `security_opt: ["no-new-privileges:true"]`, zero privileged containers, zero Docker socket mounts.
- **Read-only Rootfs:** `read_only: true` with bounded `tmpfs` (`/tmp:rw,noexec,nosuid`) and explicit writable volumes (`mira_certs`, `mira_runtime`).
- **Resource Bounds & Network Isolation:** Explicit `cpus` and `mem_limit` on all 6 containers; `client_net` and `target_net` `internal: true`; dashboard bound to `127.0.0.1:8088` only; `mira-llm` and `mira-embedding` have zero host ports.

## HF03 — Multi-Architecture Matrix
| Architecture | Build Status | Runtime Qualification | Notes |
|---|---|---|---|
| `linux/arm64` | Built (`0.8.0-beta.2`) | **Native Host Qualified** | Full CI (`352/352`), Lite & Balanced hardened acceptance passed |
| `linux/amd64` | Cross-built (`buildx`) | **Startup Emulated Only** (`x86_64`) | Full native AMD64 host soak/qualification unavailable on ARM64 host |

## HF04 & HF05 — Simplified Model Init & Hardened Bundle (`mira-v0.8.0-beta.2-docker.zip`)
- `init_models.sh` verifies pinned SHA-256 checksums, reuses valid local artifacts, prints Apache-2.0 / MIT license notices, refuses silent downloads (`NO_SILENT_DOWNLOAD_OK`), and supports explicit resumable `--download` (`curl -fL -C -`).
- Both **Lite** and **Balanced** hardened profiles passed end-to-end acceptance (`uid=10001`, 7 security/software flows, 6 GraphRAG modes, 130-product catalog, live Qwen HTTP 200, live ONNX FP32 E5).

## HF06 — Public Data Independence
- Zero MoMo data, private whitelists, internal domains, credentials, or baked runtime DBs/keys across source, `compose.yaml`, `MODEL_MANIFEST.json`, or image layers. MIT `LICENSE` embedded in all 5 images and the tester ZIP.
