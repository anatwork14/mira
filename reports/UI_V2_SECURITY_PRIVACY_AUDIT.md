# MIRA Intelligence Hub 2.0 — Security & Privacy Audit (UI18)

- **Privacy Canaries (`tests/test_hub_v2.py`):** `TelemetryStore.record_trace()` and `TelemetryStore.record_log()` enforce `_validate_privacy_safe()`, rejecting `sk-*` secrets, `Authorization: Bearer` headers, cookies, and embedded URL credentials before SQLite write.
- **HTTP Security Headers (`mira/dashboard/app.py`):** Every response sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and `Content-Security-Policy`; `/api/*` sets `Cache-Control: no-store`.
- **Container & Network Isolation:** Preserves `0.8.0-beta.2` non-root `uid=10001`, `cap_drop: ["ALL"]`, `no-new-privileges:true`, `read_only: true`, loopback-only `127.0.0.1:8088`, zero Docker socket mounts, and zero shell/terminal endpoints.
- **Public Independence:** Zero MoMo data, branding, internal domains, or private credentials in frontend, backend, or static assets.
