# Phase 8.5 H05/H06 ledger

Owner: Sol. Branch: `feat/mira-85-ai`. Base: `1cf13eb`.
Status: implemented and unit-tested; independent review/commit pending Hydrogen.

## H05

`bootstrap(store, observed_at=..., expires_at=..., registry=optional_registry)` publishes
edition `2026-11-27-v1` atomically through IncrementalUpdater. Identical replay is a
no-op. Changing timestamps/content under the same edition is rejected; replay does
not manufacture freshness. An operator must review a new edition before refreshing.

The initial catalog contains Python, Node.js, Git, VS Code, Firefox, Chrome, Ollama,
publisher metadata, an AI platform provider entry, five intelligence-source metadata
entries, and reviewed EN/VI defensive indicators, mitigations and a data-transfer
policy template. Metadata is authored locally. Upstream content licensing is not
inferred, and registry feed redistribution defaults restricted/NOASSERTION.

Only reviewed exact distribution URLs carry OFFICIAL_SOURCE_FOR relations. No
domain-wide relationship, current software version, install, vulnerability match,
policy activation or destination authorization is inferred. Security guidance is a
reviewed general procedure, not a claim of product-specific remediation efficacy.
Source references live in `SOFTWARE` and `SOURCE_METADATA`; primary pages were checked
for this edition. CISA returned HTTP 403 during verification and was not retried;
KEV remains source metadata, with no live catalog freshness or findings claimed.

`import_org_whitelist` takes CSV/JSON with configurable column mapping and explicit
organization scope/provenance. Administrative approved/eligible/listed flags never
grant permissions. Input verification claims require `reviewed=True`. Records retain
private visibility even when software IDs overlap public entries. The explicit
`export_public_records` boundary requires global scope AND public metadata, plus
current freshness. Private records are never candidates for this export.

`coverage_report(store, scope=..., now=...)` reports unique entity counts and evidence
counts by source, freshness, verification, and embedding availability. Entity/source
totals include stale rows so gaps remain visible; freshness is separately reported.
An embedding is usable only for the active embedder model ID. No private IDs or text
are exposed by reports requested in a different tenant scope.

## H06

`QueryEmbeddingCache` retains only process-keyed HMAC identifiers and numeric query
vectors. Exact query bytes, tenant scope, model ID and knowledge revision bind each
entry. TTL, LRU entry count and numeric-payload byte limits bound retention; this is
not a measurement of total Python process RSS. Clock rollback clears the cache.
Returned vectors are copies. `for_scope` integrates with KnowledgeStore and
AdaptiveRetriever; use a callable for current knowledge revision under the store
lock. Passage embeddings bypass the query cache. No result, trust, permission or raw
query text is cached.

`batch_embed` deduplicates exact texts within a bounded request, preserves original
order, uses encode_batch or the LocalE5 SentenceTransformer backend when available,
and otherwise uses an explicit scalar fallback. It validates dimensions and finite,
nonzero vectors. It never downloads or installs a model.

`fit_context_budget` counts the full serialized system/query/evidence envelope and
reserves output capacity. Supply the live tokenizer including chat-template overhead
for runtime qualification; the default UTF-8 byte estimate is conservative, not a
measured Qwen token count. Mandatory/deny/warn/conflicting cards stay whole. Missing
mandatory IDs or oversized mandatory context raises an explicit error for the caller
to hold; optional omissions are listed. It never silently truncates card text.

`benchmark_adaptive_retrieval` evaluates caller-supplied cases for insufficiency,
open-ended queries, wrong exact seeds, conflicts and aligned EN/VI queries. Reports
include paths, sufficiency/hold behavior, latency and top-K retrieval metrics, with
no query/evidence text. Sufficiency is advisory and never permission.

## Evidence / next action

- `tests/test_phase85_ai_knowledge.py`: 23 passed.
- Full repository pytest: 279 passed; one existing Starlette/AnyIO deprecation warning.
- Test embeddings are synthetic; no live E5/Qwen performance qualification claimed.
- Existing untracked `mira/knowledge/PHASE8.md` was present before this task and untouched.
- Next: independent review, then Hydrogen commit/integration. No Herdr or signing attempted.
