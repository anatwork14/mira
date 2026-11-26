# MIRA Live Docker Validation Report (M34 & M37)

**Date:** 2026-11-26  
**Docker Engine:** `29.9.2`  
**Branch / Commit:** `feat/mira-integration` (`23558eb` / `841b8d5`)  
**Compose File:** `docker/docker-compose.yml`

## 1. Topology & Network Containment

Five containers running across three isolated internal Docker bridge networks (`client_net`, `target_net`, `control_net`):
- `mira-lab-client` (`client_net` only)
- `mira-proxy` (`client_net`, `target_net`, `control_net`; `mitmdump` + `MiraProxyAddon` + `AdaptiveSecurityRouter`)
- `mira-synthetic-target` (`target_net` only; HTTP `:8080`, HTTPS `:8443`, independent `/__counter`)
- `mira-llm` (`control_net` only; `ghcr.io/ggml-org/llama.cpp:server`, `Qwen3.5-0.8B-Q4_0.gguf`, zero published host ports)
- `mira-dashboard` (`control_net` only; FastAPI bound to `127.0.0.1:8088`)

Direct access probes from `mira-lab-client`:
- `http://mira-llm:8080/health` → `TimeoutError` (`PASS_BLOCKED`)
- `http://mira-dashboard:8088/api/health` → `TimeoutError` (`PASS_BLOCKED`)
- `http://synthetic-target:8080/__counter` → `TimeoutError` (`PASS_BLOCKED`)

## 2. Live 12-Test Qualification (`python3 docker/qualify_live.py`, exit 0)

| # | Test Scenario | Outcome | HTTP Status | Target `/__counter` (Before → After) |
|---|---|---|---|---|
| 1 | Clean HTTP request | PASS | `200` | `0 → 1` (`+1`) |
| 2 | Clean HTTPS request (demo CA + upstream TLS verify) | PASS | `200` | `1 → 2` (`+1`) |
| 3 | Direct client-to-target access (`client_net`) | PASS | `URLError` (blocked) | `2 → 2` (`0`) |
| 4 | Prohibited destination (`blocked.target.local`) | PASS | `403` | `2 → 2` (`0`) |
| 5 | Synthetic sensitive-data upload (AWS key canary) | PASS | `403` | `2 → 2` (`0`) |
| 6 | Response withholding (`/prompt-injection`) | PASS | `403` | `2 → 3` (`+1` upstream, withheld from client) |
| 7 | Oversized payload (`70000 > 65536` bytes) | PASS | `423` (`WARN` hold) | `3 → 3` (`0`) |
| 8 | Unsupported encoding (`Content-Encoding: br`) | PASS | `423` (`WARN` hold) | `3 → 3` (`0`) |
| 9 | Compressed payload (clean gzip + multi-member gzip secret) | PASS | `200` / `403` | `3 → 4` (`+1` clean, `0` secret) |
| 10 | Chunked transfer (`Transfer-Encoding: chunked`) | PASS | `200` | `4 → 5` (`+1`) |
| 11 | Concurrent flows (10 parallel HTTPS) | PASS | `10/10 200` | `5 → 15` (`+10`) |
| 12 | Service restart & recovery (`docker restart mira-proxy`) | PASS | `200` | `15 → 16` (`+1`) |

## 3. Live Dashboard Verification (`mira-dashboard`)

- `/api/health` → `{"status":"ok", ...}`
- `/api/overview` (observed after live run): `observed_flows=131`, `forwarded_requests=47`, `blocked_requests=31`, `delivered_responses=44`, `withheld_responses=3`, `warn_count=6`, `p50_latency_ms=0.28`
- `/api/events?limit=50` → `events_count=50`
