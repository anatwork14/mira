# MIRA Inspection Coverage Matrix (H03 / H10)

| Traffic / Protocol | Docker Lab | Personal Explicit Proxy | Behavior |
|---|---|---|---|
| Browser HTTP / HTTPS (with explicit CA) | Covered | Covered | Full request/response inspection |
| Terminal HTTP / HTTPS (`HTTP_PROXY`/`HTTPS_PROXY`) | Covered | Covered | Full inspection + agent header auth |
| QUIC / HTTP3 | Unsupported | Unsupported | Explicit degraded state; fail-closed where configured |
| Pinned TLS | Unsupported | Unsupported | Never bypassed; reported as `UNSUPPORTED` |
| WebSocket / Non-HTTP TCP/UDP | Unsupported | Unsupported | Out of HTTP proxy boundary |
| Direct IP / Proxy-Bypassing Traffic | Blocked in Lab | Out-of-scope (explicit proxy) | Lab isolates `mira-lab-client`; personal mode requires explicit proxy config |

## Runtime Profiles

- **Lite:** Deterministic policy + Exact/BM25 + bounded graph (no LLM/E5; disabled mandatory checks hold/deny).
- **Balanced (Recommended for Personal Use):** Adds `Qwen3.5-0.8B`, `multilingual-e5-small`, adaptive retrieval, dynamic trust, temporal intelligence.
- **Advanced:** Adds Agent & MCP governance, knowledge pack management, and exposure analysis.
