# Multi-Surface Performance Qualification (B16)

**Environment:** Apple Silicon macOS (`aarch64-apple-darwin`) + Docker Core (`127.0.0.1:8088`)

| Surface / Operation | Sample Count | Measured Latency / Overhead |
| --- | --- | --- |
| UDS IPC + DNR Rule Compilation (`browser.rules.get`) | `n = 15` | `p50 = 0.14 ms`, `p95 = 0.35 ms` |
| MCP Gateway full stdio session (`initialize` + `status` + 6 tool calls) | `1` session (`6` calls) | `20.24 ms` total |
| Hub 2.1 Browser Load (`qa_hub_v21.mjs`) | `n = 1` run (`8` themes) | `720 ms` load, `17.4 MB` JS heap, `6.8–27.2 ms` theme switch |
| Docker Proxy Fast Path (baseline `beta.3`) | `n = 30` | `3.98 ms` p50 (`18.39 ms` p95) |

**Measurement Boundaries:** Native `mira-daemon`, `mira-browser-policy`, and `mira-mcp-gateway` were measured natively on macOS; Proxy Guard traffic was measured against the containerized `mitmproxy` reference deployment.
