# Phase 8 knowledge implementation ledger

Owner: Sol. Branch: `feat/mira-8-ai`. Contracts frozen at `9e5edeb`; unchanged.

| Milestone | Artifact | Behavior | Status |
| --- | --- | --- | --- |
| K01 | sources.py | SQLite source revisions, owner-supplied authority/license/rights, freshness and sanitized failure codes | Implemented |
| K02 | packs.py | Deterministic file maps, SHA-256 and pinned Ed25519 publisher verification, scoped staging, inactive policies | Implemented |
| K04 | updater.py | Injected conditional fetch, scoped cursors, content deduplication, atomic publication, bounded backoff/storage/concurrency | Implemented |
| K06 | sbom.py | CycloneDX/SPDX JSON, npm locks/manifests, Python requirements/Poetry/uv/pyproject, Cargo locks, CSV/JSON | Implemented |
| K08 | trust_reassessment.py | Direct evidence-to-release bindings, selective change events, permanent revocation, expiry and claim-specific conflicts | Implemented |

## Integration boundaries

- `KnowledgeSourceRegistry.register(KnowledgeSourceSpec(...))` is a trusted-owner metadata API. It supports cve, nvd, osv, cisa-kev, first-epss, vendor, domain-feed, url-feed, community-pack and org-pack. It does not guess licensing or grant redistribution rights; source owners must supply reviewed terms and weights.
- `KnowledgePackBuilder.build(manifest, private_key=..., ...)` returns the exact standard filename-to-bytes map. `KnowledgePackValidator({publisher: pinned_public_key}).import_pack(bundle, now=..., scope=..., local=..., dependencies=..., revocations=...)` returns `ValidatedPack` with a STAGED `PackLifecycleRecord` and `policy_activated=False`. Private evidence scope must match import scope; local-only also requires explicit local import. Dependency IDs are `pack_id@version`; the caller supplies the available, already validated dependency set and revocation set. No dependency downloads or policy activation occur.
- Pack JSONL entities use typed `id`; relationships have `id`, `source`, `relation`, `target`, `evidence_id`; evidence has `id`, `source`, `observed_at`, `expires_at`, `verified`, optional `scope` and factual fields. Policies belong exclusively in `policies.json`. File readers refuse symlinks, extra files and oversized packs. Imports do not write to KnowledgeStore; staging/activation remains the lifecycle owner's responsibility.
- `ContinuousKnowledgeUpdater` defaults offline. An explicit injected fetcher receives `spec`, `headers`, `cursor`, `timeout`, `max_bytes` and returns `FetchResponse`. The fetcher must enforce its own network timeout/streaming limits and HTTPS policy. No built-in network or background retry is started. Call `refresh(source_id, adapter, scope=..., now=..., reviewed=True)` after source review. Unverified/LLM-generated output is withheld. Existing OSV/CVE/NVD/KEV/EPSS adapters are reused; other structured adapters can implement the same parse protocol. Registered sources and tenant scopes get distinct evidence namespaces.
- Updater cursor/ETag/evidence/revision publication shares one KnowledgeStore transaction. Registry health is separate operational metadata. Unchanged payloads do not silently extend evidence expiry. Unchanged text retains its embedding even when provenance changes. Checkpoints and operation history retain only the configured latest entries; rollback outside retention is unavailable. Revocation tombstones remain permanent. Backoff is caller-clock driven; no sleeping/retry loop.
- `SBOMImporter.parse(..., format=..., installed_confirmed=False, identity_verified=False)` never executes packages. Installation and identity verification require explicit trusted inventory assertions; `from_download=True` always clears installation confirmation. Unsupported version ranges remain UNKNOWN. `assess()` reuses existing ecosystem-aware vulnerability matching, retaining CVSS, EPSS and KEV separately. Checksums are declarations, not proof of artifact integrity. npm dependencies resolve to lockfile component IDs when available; unresolved dependencies remain package candidates.
- `TrustReassessmentEngine.upsert(...)`, `revoke(...)`, and `expire(now=...)` consume explicit reviewed evidence events. Vulnerability labels require direct release/artifact identities, with optional `claim_id='CVE-...'` to distinguish conflicting claims about the same CVE. No traversal from a CVE to other software on its hosting domain occurs. `affected_entities()` provides the scoped reverse index; `history()` returns frozen `TrustChangeEvent` records. `not_affected` for one CVE never establishes general positive trust. The integration owner maps changed feed IDs to version-aware assessments before publishing these events.

## Verification and handoff

Tests: `tests/test_phase8_knowledge.py`, plus the complete repository suite using
`.venv/bin/python -m pytest`.
All fixtures are synthetic and all fetches are injected; no live-feed or live-model
qualification is claimed. Independent review and commit are pending Hydrogen.
No Herdr calls or signed commits were attempted.

Verified: focused suite **52 passed**; full suite **246 passed**, with one existing
Starlette/AnyIO dependency deprecation warning. `git diff --check` is clean;
`git diff 9e5edeb -- mira/contracts.py` is empty. Next action: independent review,
then Hydrogen commit/integration. Artifact commit: uncommitted owner-scope changes.
