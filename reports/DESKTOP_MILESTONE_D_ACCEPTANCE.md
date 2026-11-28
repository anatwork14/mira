# MIRA Desktop — Milestone D Acceptance Report (D28)

**Verdict:** `LOCAL_DEVELOPMENT_PACKAGE_ONLY`  
**Branch:** `feat/mira-desktop-unified-platform`  
**Target Version:** `v0.9.0-desktop-preview`  
**Qualified Architecture:** `macOS Apple Silicon (aarch64-apple-darwin)` (`Windows x86-64`: `UNQUALIFIED`)

## Why `LOCAL_DEVELOPMENT_PACKAGE_ONLY` (Honest Gap Disclosure)
1. **No Apple Developer ID / Notarization:** `security find-identity -v -p codesigning` reported `0` identities; `MIRA.app` is ad-hoc signed only (`codesign -s -`).
2. **Native Sidecar Binaries Not Bundled:** `pyinstaller`, `mitmdump`, `llama-server`, and `onnxruntime` are not installed natively on the build host, so `MIRA.app` runs Docker-free in **Lite mode** (requiring Python 3.11+ on host) while native proxy/Qwen/E5 sidecars remain Docker-dependent.

## Verified Results
- `MIRA.app` (`35M`) and `MIRA-0.9.0-desktop-preview-macos-arm64.dmg` (`13M`, SHA-256 `8e5a01c161ddfb2be4890f8e939d4727cc535067f`) built and verified via clean DMG mount/install/unmount with `0` Docker containers (`qualify_milestone_d_native.py`).
- Python CI: `362/362 PASSED`
- Rust 8-Crate Workspace: `8/8 PASSED`
- MV3 Extension: `3/3 PASSED`
- Frontend Vitest: `4/4 PASSED`
