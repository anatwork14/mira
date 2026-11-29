# MIRA Phase 10 — SBOM, Licensing & IP/Privacy Hygiene Audit (R08)

**Proposed Project License:** `Apache-2.0` *(pending maintainer authorization; `LICENSE` file deferred until maintainer sign-off)*.

## 1. Dependency & License Compatibility
- Inspected `.venv` (`50` installed Python distributions). Core dependencies (`fastapi`, `pydantic`, `mitmproxy`, `cryptography`, `sentence-transformers`, `httpx`, `uvicorn`, `pytest`) use permissive MIT, BSD-3-Clause, or Apache-2.0 licenses compatible with Apache-2.0.
- `certifi` (`MPL-2.0`) is used as a transitive CA bundle dependency without modification.

## 2. Foundation Model Licensing
- `Qwen/Qwen3.5-0.8B` (GGUF): `Apache-2.0`.
- `intfloat/multilingual-e5-small`: `MIT`.

## 3. Git History & Public Repository Privacy Scan
- `git ls-files` verified zero `.key`, `.pem`, `.crt`, or real credential files tracked in the repository (`docker/ca/out/` is gitignored).
- `mira/knowledge/fixtures/software_whitelist.json` contains only synthetic `DemoOrg` / `demo-cli` fixtures.
- No internal company whitelists, user browsing histories, or real API tokens exist in tracked files.
