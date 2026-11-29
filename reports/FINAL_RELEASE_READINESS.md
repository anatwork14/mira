# F17 — Milestone E.1 Final Release Readiness

- **Exact Final Commit:** (see git HEAD after Milestone E.1 commit on `feat/mira-desktop-unified-platform`)
- **Installer Artifact:** `dist/native-e1/MIRA-0.9.0-desktop-preview-e1-macos-arm64.dmg` (`196 MB`)
- **Installed App Bundle:** `dist/native-e1/MIRA.app` (`442 MB`)
- **Installer SHA-256:** `a86ab9dc7d81897aef877f49c12d6ee8a08ce44f0d66060d13282747666b13e8`
- **Supported Platform:** `macOS Apple Silicon (aarch64-apple-darwin)` (`SAME_HOST_CLEAN_ENVIRONMENT_QUALIFIED` — second physical Mac not available in local session)
- **SBOM:** `dist/native-full/MIRA-0.9.0-desktop-preview-sbom.json` (`78` PyPI components, `2` models, `llama.cpp 8e23278`)

## Verdicts
- **Functional Verdict:** `READY_FOR_CONTROLLED_LOCAL_PILOT`
- **Distribution Verdict:** `LOCAL_AD_HOC_SIGNED_ONLY` (`0` Apple Developer ID identities on host; notarization held until maintainer provides Apple Developer ID + notary credentials)

## Regression & Qualification Summary
- **Python (`bash scripts/ci_check.sh`):** `365/365` passed
- **Rust (`cargo test`):** `8/8` passed
- **MV3 Extension (`npm test`):** `3/3` passed
- **Frontend Hub 2.1 (`vitest run`):** `4/4` passed
- **Held-Out Security Benchmark (`540` cases):** `Precision=1.0`, `Recall=1.0`, `F1=1.0`, `FPR=0.0`, `FNR=0.0`
- **Simultaneous Full RSS:** `1418.0 MB` (`293.2 MB` in Lite after `1124.8 MB` reclaimed)
- **Clean Lifecycle (`E01-E03`):** `E01_E02_E03_LIFECYCLE_VERIFIED` (`2.86s`, `0` orphans)
