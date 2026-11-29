# Native Proxy Guard Qualification (B05, B06)

**Integration:** `mira-daemon` (`proxy.status` IPC) + qualified `mitmproxy` (`mira/proxy/addon.py`)  
**Live Qualification:** `43/43 PASSED` (`qualify_live.py`, `6a`, `6b`, `7`, `8`, `9`)

## Verified Properties
- Explicit inspection modes (`deep_inspection` opt-in CA vs `metadata_only` TLS tunnel).
- `auto_install_ca: false` and `auto_modify_system_proxy: false` preserved.
- Request-before-upstream (`HTTP 403`) and response-withholding-before-client (`HTTP 403` with upstream counter incremented) verified separately; oversized/unsupported encoding fail closed (`HTTP 423`).
- `QUIC/HTTP3`, pinned TLS, and non-HTTP TCP/UDP remain explicitly documented as `UNSUPPORTED`.
