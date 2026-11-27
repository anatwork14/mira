# MIRA Platform & Deployment Compatibility Matrix (R06)

| Platform / OS | Lite (Deterministic) | Demo Lab (Docker Compose) | Personal Explicit Proxy | Enterprise Pilot | Status |
|---|---|---|---|---|---|
| **macOS (Apple Silicon / ARM64, Python 3.11)** | Verified | Verified (`Docker 29.9.2`, 12/12 live tests) | Verified (loopback-only, user-controlled CA) | Verified (unit & integration) | **VERIFIED** |
| **Linux (x86_64 / ARM64)** | Unverified | Unverified | Unverified | Unverified | **UNVERIFIED** |
| **Windows (x86_64)** | Unverified | Unverified | Unverified | Unverified | **UNVERIFIED** |

## Non-Negotiable Safety Boundaries (All Platforms)
- MIRA **never** auto-installs a root CA into the host OS trust store.
- MIRA **never** modifies system-wide OS proxy or routing settings automatically.
- Traffic bypassing explicit `HTTP_PROXY`/`HTTPS_PROXY` (including QUIC/HTTP3, pinned TLS, and raw non-HTTP TCP/UDP) is explicitly outside inspection coverage.
