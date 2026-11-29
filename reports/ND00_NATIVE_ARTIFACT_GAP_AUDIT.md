# ND00 — Native Artifact Gap Audit

**Audited Artifacts:**
- `dist/native/MIRA.app` (`35M`)
- `dist/native/MIRA-0.9.0-desktop-preview-macos-arm64.dmg` (`13M`)
- Verified 64-char SHA-256 (`shasum -a 256`): `8e5a01c161ddfb2be4846f7b790c1d540ae5a2fe4890f8e939d4727cc535067f`
- `scripts/build_macos_bundle.sh`, `scripts/qualify_milestone_d_native.py`

## Exact Gap Inventory
1. **Packaged Binaries:** 6 ARM64 Rust Mach-O binaries (`mira-desktop`, `mira-daemon`, `mira-native-host`, `mira-mcp-server`, `mira-mcp-gateway`, `mira-mcp-synthetic-upstream`) + static Hub 2.1 `dist/` + unpacked MV3 `extension/`.
2. **Host Python Dependency:** `MIRA.app/Contents/Resources/core/` only copied Python source files (`mira/`) without a self-contained Python interpreter or site-packages; `qualify_milestone_d_native.py` invoked `sys.executable` (host `.venv` Python).
3. **Missing Native Proxy Runtime:** `mitmdump` / `mitmproxy` was not bundled in `MIRA.app` (`NATIVE_PROXY_DOCKER_FREE_QUALIFICATION.md` marked unsupported).
4. **Missing Native Qwen Runtime:** `llama-server` (`llama.cpp` with Metal) was not bundled in `MIRA.app`.
5. **Missing Native E5 Runtime:** `onnxruntime`, `tokenizers`, and `numpy` were not bundled in `MIRA.app`.
6. **Governance/Adaptive Reachability:** `GovernanceStore`, `SharedRuntimeSupervisor`, and `run_l0_to_l4_pipeline` were present in `mira/` and tested in unit tests, but needed end-to-end packaging inside the self-contained Core sidecar and daemon supervision.
