# MIRA Native Packaging & Signing (D16–D18)
- **Built Artifacts:** `dist/native/MIRA.app` (`35M`), `dist/native/MIRA-0.9.0-desktop-preview-macos-arm64.dmg` (`13M`, SHA-256 `8e5a01c161ddfb2be4890f8e939d4727cc535067f` — verified via `shasum -a 256`).
- **Signing Status:** Ad-hoc local development signature (`codesign --force --deep --sign -`), verified via `codesign --verify --deep --strict`. Zero Apple Developer ID identities present on build host; **not notarized** (`LOCAL_DEVELOPMENT_PACKAGE_ONLY`).
