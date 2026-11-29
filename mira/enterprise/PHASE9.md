# Phase 9 AI / knowledge handoff

- Task: MIRA-9-SOL-001; owner: Sol.
- Branch: feat/mira-9-ai; base: af46664 (v0.6.0-phase85).
- Status: implementation and local qualification complete; independent review pending.
- Frozen dependency: mira/contracts.py, unchanged.
- Scope: catalog.py (E01), private_kb.py (E06), exposure_graph.py (E08),
  tests/test_phase9_enterprise_ai.py, package initializer, this ledger.
- Artifacts: uncommitted files in this worktree; Hydrogen handles commit/signing.

## Interfaces and boundaries

`ReviewedSoftwareCatalog(observed_at=..., expires_at=..., embedder=None)` exposes
`exact`, `relationships`, `search_guidance`, `coverage_report`, `export_public`.
It has 30 software records, ten categories and 16 EN/VI defensive guidance cards.
Only the seven existing bootstrap URLs have reviewed source relationships.
The 23 additional identity entries explicitly lack official URL coverage.
Only guidance prose enters the optional LocalE5-compatible index. No software
facts, URLs, hashes, version ranges, CVEs or graph relationships are embedded.
Curated metadata establishes neither current release status nor permission.

`PrivateOrgKnowledgeManager(path)` accepts `register_org(OrganizationSpec)` and
`put(PrivateKnowledgeRecord)`. All queries/revocations require both tenant_id and
org_id. Department records also require matching dept_id on retrieval. Public
export and shared-index interfaces always return empty tuples. No private record
enters KnowledgeStore, the public catalog or a shared embedding index.
The authenticated governance layer supplies tenant/org context and reviewer
identity; this module is a scoped repository, not an authentication service.
Knowledge never activates policy or grants permission. Revisions, revocation and
expiry remain separate from listed/eligible/approved/identity verification.

`EnterpriseExposureGraph(path)` accepts `register_endpoint(ManagedEndpoint)`,
`upsert_asset(AssetObservation)`, `apply_vulnerability(VulnerabilityEvidence, now=...)`,
`record_compromise(CompromiseEvidence, now=...)`, `revoke`, `assess`, `subgraph`.
VulnerabilityEvidence uses structured OSV affected-package/range metadata and the
existing ecosystem-aware comparator. Reviewed intelligence ingestion is a trusted
control-plane operation; no model output is automatically published.
Selective updates include directly bound software and explicit reverse dependency
links. Reads reevaluate expiry. Shared publisher/source/domain IDs never propagate
applicability or compromise. Confirmed compromise requires separate verified,
fresh incident evidence. Missing criticality remains None. Prioritization exposes
its heuristic base weights and keeps CVSS, EPSS and KEV distinct.
SQLite BEGIN IMMEDIATE protects revision checks across connections. Storage,
dependency traversal, subgraph nodes and subgraph edges are bounded.

## Verification / progress log

1. Catalog slice: two tests passed.
2. Private knowledge slice: 20 tests passed.
3. Exposure slice plus isolation/concurrency/conflict/bounds regressions:
   focused suite **42 passed**.
4. Full suite: **329 passed**, one existing Starlette/AnyIO deprecation warning.

Commands (offline; no live E5/model qualification claimed):

    /Users/teobun/Desktop/workspace/projects/mira/.venv/bin/python -B -m pytest tests/test_phase9_enterprise_ai.py -q -p no:cacheprovider
    /Users/teobun/Desktop/workspace/projects/mira/.venv/bin/python -B -m pytest -q -p no:cacheprovider

Next action: Hydrogen commits the scoped artifacts and requests independent
review of E01/E06/E08 before integration. Existing untracked PHASE8.md and
PHASE85.md in mira/knowledge/ are unrelated and were left untouched.
