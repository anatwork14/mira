# Clean Native Installation Acceptance (ND14)

- **Installer Tested:** `dist/native-full/MIRA-0.9.0-desktop-preview-full-macos-arm64.dmg`
- **Installer SHA-256:** `d5c6f50fd60458e48fa0a42b0298f8325a1f94e877ba584204345d64526f0ea0`
- **Verification Script:** `scripts/qualify_milestone_d1_full.py`
- **Environment:** Docker stopped (`docker_running_containers = 0`), restricted `PATH=/usr/bin:/bin`, DMG mounted via `hdiutil attach`, `MIRA.app` copied to clean temp directory.

## End-to-End Acceptance Checks
1. **ONNX E5 Sidecar:** Started from bundle; `/health` returned `backend=onnx_fp32`, `dim=384`.
2. **Qwen3.5-0.8B Metal Sidecar (`llama-server`):** Started from bundle; `/health` returned `status=ok`; `/v1/chat/completions` completed in `216.9 ms`.
3. **Python Core Sidecar:** Started from bundle; `kb_revision=167`; Hybrid GraphRAG search returned `5` hits.
4. **Native Proxy Sidecar (`mitmdump`):** Started from bundle; benign `GET /hello` -> `200`; prohibited `POST /upload` (`AKIA1234567890ABCDEF`) -> `403` before upstream (`target_hits["blocked"] == 0`).
5. **Rust Daemon, MCP Server, Desktop App:** `mira-daemon` IPC socket operational, `mira-mcp-server` initialized cleanly, `mira-desktop` launched (`desktop_launched = true`).

**Functional Verdict:** `SELF_CONTAINED_NATIVE_PACKAGE_QUALIFIED`
**Signing Verdict:** `LOCAL_AD_HOC_SIGNED_ONLY`
