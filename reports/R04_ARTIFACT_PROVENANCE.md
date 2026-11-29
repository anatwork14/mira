# R04 — Artifact Provenance & E.1 SBOM

- **Audited Source Commit (Milestone E.1):** `543da220f19ab25c39ceefad4cc5c5da0584547c` on `feat/mira-desktop-unified-platform`
- **E.1 Installer Artifact:** `dist/native-e1/MIRA-0.9.0-desktop-preview-e1-macos-arm64.dmg` (`196 MB`)
- **E.1 App Bundle:** `dist/native-e1/MIRA.app` (`442 MB`, `aarch64-apple-darwin`)
- **E.1 DMG SHA-256:** `a86ab9dc7d81897aef877f49c12d6ee8a08ce44f0d66060d13282747666b13e8`
- **E.1 SBOM:** `dist/native-e1/MIRA-0.9.0-desktop-preview-e1-macos-arm64-sbom.json` (`78` pinned PyPI components, `2` models, `llama.cpp` `8e23278`)
- **Preserved Historical Artifacts:**
  - Milestone D.1 DMG (`dist/native-full/MIRA-0.9.0-desktop-preview-full-macos-arm64.dmg`) preserved untouched
  - Milestone D Dev DMG (`dist/native/MIRA-0.9.0-desktop-preview-macos-arm64.dmg`) preserved untouched
  - `main` preserved at `3591e0e82e9fdc81d6e9478883c70b7eb80969d3`
- **Model Manifest (`dist/mira-tester-bundle-beta3/MODEL_MANIFEST.json`):**
  - `Qwen/Qwen3.5-0.8B` (`Qwen3.5-0.8B-Q4_0.gguf`, rev `1c0b5292de5ccd62235595d1557c0d70d46c3d9d`, Apache-2.0)
  - `intfloat/multilingual-e5-small` (`model.onnx`, rev `614241f622f53c4eeff9890bdc4f31cfecc418b3`, MIT)
- **Signing Status:** `LOCAL_AD_HOC_SIGNED_ONLY` (`0` Apple Developer ID identities on host)
