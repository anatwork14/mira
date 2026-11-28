# Native Proxy Runtime Qualification (ND03 / ND14)

- **Artifact:** `dist/native-full/MIRA.app/Contents/Resources/sidecars/mira-proxy-sidecar/mira-proxy-sidecar`
- **Architecture:** `Mach-O 64-bit executable arm64` (PyInstaller 6.12.0 `--onedir`, `mitmproxy==12.0.1` / `mitmdump`)
- **Bundled Addon:** `_internal/docker/proxy/mitm_entry.py` + `mira/knowledge` + `mira.*` modules
- **Default Native Data Directory:** `~/.mira/data/` (`MIRA_OBSERVATION_GRAPH_DB`, `MIRA_AGENT_AUTH_DB`, `MIRA_TASK_MANIFEST_DB`, `MIRA_BUDGETS_DB`, `MIRA_TELEMETRY_DB`, `MIRA_KNOWLEDGE_DB`)

## Qualification Results (Docker Stopped, `PATH=/usr/bin:/bin`)
- Benign HTTP `GET /hello` through native proxy: `200 OK` (`native_proxy_ok_hits = 1`)
- Prohibited secret exfiltration `POST /upload` (`AKIA1234567890ABCDEF`): `403 Forbidden` before upstream (`native_proxy_blocked_hits = 0`)
- Process RSS Memory: `57.8 MB`
- External Homebrew / `/usr/local` dylib dependencies: `0`
