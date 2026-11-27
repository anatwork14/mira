# MIRA — Final Publication Authorization Checklist (F07)

**Candidate Branch:** `feat/mira-10-release`  
**Proposed Tag:** `v0.8.0-beta.1`  
**Proposed License:** `Apache-2.0` *(pending maintainer authorization)*

| Check | Status | Notes |
|---|---|---|
| Project Ownership & IP | READY | Original MIRA modules + documented third-party notices |
| Proposed Apache-2.0 License | PENDING_MAINTAINER | `LICENSE` intentionally withheld until maintainer approval |
| Third-Party Notices & Model Manifest | READY | `THIRD_PARTY_NOTICES.md`, `reports/MODEL_MANIFEST.json` |
| Model License Compatibility | READY | `Qwen3.5-0.8B` (Apache-2.0), `multilingual-e5-small` (MIT) |
| Knowledge Source Redistribution Rights | READY | `KnowledgeSourceRegistry` tracks license & redistribution terms |
| Candidate Git History & Secret Scan | READY | Zero `.key`/`.pem` files, real tokens, or internal whitelists tracked |
| Private Whitelist & Runtime DB Exclusion | READY | Only synthetic `DemoOrg` fixture tracked; `/var/lib/mira/*.db*` excluded |
| Dependency Security & Fast CI | READY | `bash scripts/ci_check.sh` passed (`347/347`) |
| Final Release Notes & PR Description | READY | `CHANGELOG.md`, `reports/PR_DESCRIPTION_v0.8.0-beta.1.md` |
| `main` Branch Untouched | VERIFIED | `main` remains at `3591e0e` (`Initial commit`) |

**Authorization Required:** Maintainer must explicitly approve adding `LICENSE`, merging `feat/mira-10-release` to `main`, and tagging/publishing `v0.8.0-beta.1`.
