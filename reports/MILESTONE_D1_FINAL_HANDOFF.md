# MIRA Desktop Milestone D.1 — Final Handoff

## Verdicts
- **Functional Verdict:** `SELF_CONTAINED_NATIVE_PACKAGE_QUALIFIED`
- **Distribution Signing Verdict:** `LOCAL_AD_HOC_SIGNED_ONLY` (host has `0` Apple Developer ID identities; ad-hoc signed with `codesign --force --deep --sign -` and verified with `--verify --deep --strict`)

## Artifacts
- **App Bundle:** `dist/native-full/MIRA.app` (`441 MB`, `aarch64-apple-darwin`)
- **DMG Installer:** `dist/native-full/MIRA-0.9.0-desktop-preview-full-macos-arm64.dmg` (`196 MB`)
- **DMG SHA-256:** `d5c6f50fd60458e48fa0a42b0298f8325a1f94e877ba584204345d64526f0ea0`
- **Build & Packaging Scripts:**
  - `scripts/bootstrap_native_build_macos.sh`
  - `scripts/sidecar_core.py`, `scripts/sidecar_proxy.py`, `scripts/sidecar_embedding.py`
  - `scripts/build_macos_full_bundle.sh`
  - `scripts/qualify_milestone_d1_full.py`

## Regression & Qualification Summary
- **Python suite (`bash scripts/ci_check.sh`):** `362/362` passed
- **Rust workspace (`cargo test`):** `8/8` passed
- **MV3 Extension (`npm test`):** `3/3` passed
- **Hub 2.1 Frontend (`vitest run`):** `4/4` passed
- **ND14 Clean Restricted-PATH Acceptance (`qualify_milestone_d1_full.py`):** `SELF_CONTAINED_NATIVE_PACKAGE_QUALIFIED` (`docker_running_containers = 0`, `PATH=/usr/bin:/bin`)
- **ND15/ND16 Dylib & Leak Audit:** `0` external `/opt/homebrew` or `/usr/local` dylib dependencies across `107` Mach-O binaries/libs; `0` MoMo leak matches.

## Scope & Constraints Honored
- Stopped after Milestone D.1; did not advance to Milestone E.
- Did not publish installers, Docker images, browser extensions, or source code.
- Preserved `main` (`3591e0e82e9fdc81d6e9478883c70b7eb80969d3`) and Milestone D baseline (`da7576700c8cee817dc37be41e82c2c5297b7990`).
