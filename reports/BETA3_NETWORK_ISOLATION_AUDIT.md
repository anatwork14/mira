# MIRA v0.8.0-beta.3 — Final Network Isolation Audit (F02)

**Branch:** `feat/mira-intelligence-hub-v2`  
**Verified On:** Live Docker Compose stack (`docker/docker-compose.yml` and `dist/mira-tester-bundle-beta3/compose.yaml`)

## 1. Architecture Separation

To keep `mira-dashboard` accessible on host loopback (`127.0.0.1:8088:8088`) without weakening internal service isolation:
- `dashboard_net` (`internal: false`): attached **exclusively** to `mira-dashboard` for host loopback port publishing (`127.0.0.1:8088:8088`).
- `control_net` (`internal: true`): internal control, telemetry, Qwen (`mira-llm:8080`), and ONNX E5 (`mira-embedding:8090`) plane — zero outbound internet routing.
- `client_net` (`internal: true`): `mira-lab-client` <-> `mira-proxy` only.
- `target_net` (`internal: true`): `mira-proxy` <-> `mira-synthetic-target` only.

## 2. Live Connectivity Verification Results

| Check | Expected | Observed |
| --- | --- | --- |
| `127.0.0.1:8088` reachable from host | `true` | `true` (`HTTP 200`) |
| LAN IP `:8088` reachable from host | `false` | `false` (`127.0.0.1` loopback bind only) |
| Host ports exposed by `mira-llm` / `mira-embedding` | None | None (`localhost_8090_e5_open: false`, `localhost_18080_llm_open: false`) |
| Direct `mira-lab-client` -> `target.local:8080` (bypassing proxy) | Blocked | `true` (blocked) |
| Direct `mira-lab-client` -> `mira-dashboard:8088` (bypassing proxy) | Blocked | `true` (blocked) |
| Direct `mira-lab-client` -> `mira-llm:8080` (bypassing proxy) | Blocked | `true` (blocked) |
| Outbound `1.1.1.1:80` from `mira-embedding` | Blocked | `true` (blocked) |
| Outbound `1.1.1.1:80` from `mira-proxy` | Blocked | `true` (blocked) |
| Outbound `1.1.1.1:80` from `mira-synthetic-target` | Blocked | `true` (blocked) |
