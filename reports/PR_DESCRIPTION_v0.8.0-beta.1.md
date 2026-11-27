# Pull Request: MIRA `v0.8.0-beta.1` Release Candidate (`feat/mira-10-release`)

## Summary
Brings MIRA from initial MVP through Domain/Software Intelligence (Phase 6A), Temporal & Adaptive Retrieval (Phase 6B), Agent Security (Phase 7), Continuous Knowledge Ecosystem (Phase 8), Consolidation & Personal Beta (Phase 8.5), Enterprise Trust Infrastructure (Phase 9), and Final Open-Source Release Hardening (Phase 10).

## Key Architecture Changes
- Modular monolith across Data (`mitmproxy`), Knowledge (SQLite WAL + FTS5 + Hybrid GraphRAG + `multilingual-e5-small`), Intelligence (`Qwen3.5-0.8B` advisory-only), Control (deterministic policy, agent budgets, IFC, RBAC, signed bundles, verifiable receipts), and Product (Personal & Enterprise Hubs + CLI).
- Expanded reviewed software catalog (`130` products across `13` categories, `32` EN/VI guidance cards, guidance-only embeddings).

## Verification
- **CI / Unit & Integration Suite:** `bash scripts/ci_check.sh` -> **347 passed** (`0` failures).
- **Live 5-Container Docker Qualification:** **43 / 43 passed** (`qualify_9.py` 5/5, `qualify_8.py` 6/6, `qualify_7.py` 8/8, `qualify_6b.py` 5/5, `qualify_6a.py` 7/7, `qualify_live.py` 12/12).
- **Flagship 5-Part Demo:** `PYTHONPATH=. .venv/bin/python scripts/run_flagship_demo.py` -> all 5 demos passed.

## Maintainer Action Required Before Merge/Publish
1. Approve `Apache-2.0` and commit `LICENSE`.
2. Review [docs/LIMITATIONS.md](../docs/LIMITATIONS.md) and [reports/PHASE10_RELEASE_READINESS.md](./PHASE10_RELEASE_READINESS.md).
3. Authorize merge to `main` and tag `v0.8.0-beta.1`.
