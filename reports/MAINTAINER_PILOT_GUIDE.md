# R07 — MIRA Desktop Maintainer Pilot Package (`v0.9.0-desktop-preview-e1`)

> **Important Notice:** This is a **local ad-hoc-signed preview** (`LOCAL_AD_HOC_SIGNED_ONLY`). Do **not** disable Gatekeeper globally. Apple Developer ID signing and notarization are held pending maintainer credentials.

## 1. Package & Checksum
- **DMG Path:** `dist/native-e1/MIRA-0.9.0-desktop-preview-e1-macos-arm64.dmg` (`196 MB`)
- **SHA-256:** `a86ab9dc7d81897aef877f49c12d6ee8a08ce44f0d66060d13282747666b13e8`
- **E.1 SBOM:** `dist/native-e1/MIRA-0.9.0-desktop-preview-e1-macos-arm64-sbom.json`

## 2. Installation & First Launch
1. Mount `MIRA-0.9.0-desktop-preview-e1-macos-arm64.dmg` and drag `MIRA.app` to `/Applications`.
2. Right-click `MIRA.app` -> **Open** (first launch only for ad-hoc local preview).
3. MIRA automatically starts `mira-embedding-sidecar`, `mira-core-sidecar`, and `mira-daemon` (with port-conflict fallback and PID lockfile at `~/.mira/mira-desktop.pid`).
4. Explicit Proxy (`mira-proxy-sidecar`) and Root CA remain **disabled by default** (`ca_auto_installed=False`) until explicitly enabled.

## 3. Browser & MCP Connection
- **Browser Companion (MV3):** Load `MIRA.app/Contents/Resources/extension` as an unpacked extension in Chromium/Chrome (`chrome://extensions` -> Developer Mode -> Load unpacked) and pair with `mira-native-host`.
- **MCP Security Server & Gateway:** Point local stdio MCP clients to `MIRA.app/Contents/MacOS/mira-mcp-gateway` (or `mira-mcp-server`). Remote MCP servers remain `UNSUPPORTED`.

## 4. Runtime Profiles & Uninstall
- **Profiles:** `Lite` (`~293 MB` RSS, deterministic + exact/lexical), `Adaptive` (loads E5/Qwen on demand), `Balanced` (`~1418 MB` simultaneous RSS, E5 + Qwen resident).
- **Uninstall:** Quit MIRA Desktop from the tray menu (terminates all child sidecars), remove `/Applications/MIRA.app` and `~/.mira/`, and if you manually installed the proxy CA or system proxy, run `sudo security delete-certificate -c 'mitmproxy' /Library/Keychains/System.keychain` and turn off HTTP/HTTPS proxy in macOS Network Settings.

## 5. Known Limitations & Reproducible Demo
- `SAME_HOST_CLEAN_ENVIRONMENT_QUALIFIED` (not yet tested on a second physical Apple Silicon Mac).
- `LOCAL_AD_HOC_SIGNED_ONLY` (requires Apple Developer ID + `notarytool` for public distribution).
- Run `.venv/bin/python scripts/demo_milestone_e.py` for the 5-scenario live demonstration.
