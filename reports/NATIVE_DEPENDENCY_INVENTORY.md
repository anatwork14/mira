# MIRA Native Dependency Inventory (D01)

**Target Platform:** `macOS Apple Silicon (aarch64-apple-darwin)`

| Component | Version | Source | License | Packaging Strategy | Native Compatibility | Security Findings |
| --- | --- | --- | --- | --- | --- | --- |
| `mira-desktop` (Tauri 2) | `2.12.7` | crates.io | MIT / Apache-2.0 | Native ARM64 Mach-O in `MIRA.app/Contents/MacOS/` | Qualified (`aarch64-apple-darwin`) | Ad-hoc signed only (`0` Dev IDs) |
| `mira-daemon`, `mira-ipc`, `mira-browser-policy`, `mira-native-host`, `mira-mcp-server`, `mira-mcp-gateway` | `0.9.0-alpha.1` | Workspace Rust (`rmcp 3.12.0`, `tokio 1.54`, `reqwest 0.12`) | MIT | Native ARM64 Mach-O in `MIRA.app/Contents/MacOS/` | Qualified (`aarch64-apple-darwin`) | `cargo test` 8/8 passed |
| Hub 2.1 Static Frontend | `0.8.0-beta.4` | Vite 6 + React 18 + ECharts `6.1.0` + Cytoscape `3.30.4` | MIT / Apache-2.0 | Packaged static `dist/` in `Resources/dist/` (zero Node/node_modules) | Qualified | `npm audit` 0 vulnerabilities |
| Browser Companion MV3 | `0.9.0` | TypeScript `5.7.3` | MIT | Unpacked MV3 in `Resources/extension/` | Qualified (Chromium) | `npm audit` 0 vulnerabilities |
| Python Intelligence Core (`mira/`) | `0.9.0` | `fastapi 0.115.8`, `pydantic 2.10.6`, `starlette 0.45.3`, `uvicorn 0.34.0`, `pyyaml 6.0.4` | MIT / BSD | Packaged in `Resources/core/`; requires Python 3.11+ runtime when PyInstaller is absent | Qualified in Lite mode | `362/362` Python CI passed |
| `mitmproxy` (Proxy Guard) | `12.3.1` | Docker `mira-proxy` | MIT | **Not natively bundled** (`mitmdump` absent on host) | Docker-qualified only | `BETA3_SCOUT_PROXY.txt` (0 Crit) |
| `llama.cpp` (Qwen3.5-0.8B) | `Q4_0` | Docker `mira-llm` | MIT | **Not natively bundled** (`llama-server` absent on host) | Docker-qualified only | Model weights local (`models/`) |
| `onnxruntime` (E5-small) | `FP32` | Docker `mira-embedding` | MIT | **Not natively bundled** (`onnxruntime` absent in `.venv`) | Docker-qualified only | Model weights local (`models/`) |
