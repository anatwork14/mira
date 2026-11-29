# MIRA-6A-SOL-001 implementation handoff

Owner: Sol. Base: 4ad234f8a10201ddeaf52f27da71b9f4defcd4bf.
Branch: feat/mira-6a-knowledge. Status: implemented and locally tested; independent
review pending. Frozen mira/contracts.py unchanged. No network clients, scheduler,
credentials, global configuration, policy changes or deployment added.

## Integration interfaces

U02: mira.retrieval.ENTITY_TYPES and RELATIONS include every requested type and
relation, preserving indicator and all six retrieval modes. normalize_key handles
IDNA domains, HTTP(S) origins/URLs, IP literals, CVEs and SHA256 artifacts. Opaque
package/software/release IDs retain their case and namespace. Graph paths retain
edge evidence IDs and scope/time/verification filtering. A relation is evidence
association, never transitive identity, trust, or action authorization.

U03: mira.knowledge.feeds provides OSVAdapter, KEVAdapter, NVDAdapter, CVEAdapter,
EPSSAdapter. Each parse(payload, FeedProvenance(...)) accepts already acquired
structured JSON; EPSS also accepts CSV. No network requests or model extraction.
Caller must provide license/terms and source reference; this implementation does
not assert that all underlying OSV sources share a license. FeedRecord includes
upstream modified time, source digest, scope, review status and provenance. Parsing
alone does not confer reviewed status. FeedCache(store).ingest(..., reviewed=True,
operation_id=..., cursor=...) atomically publishes reviewed source assertions via
the same KnowledgeStore authority. FeedCache.records(scope=..., now=...) reads
active records for vulnerability assessment. Unchanged payloads do not refresh
expiry. Older or conflicting same-revision payloads fail. Explicit withdrawal
creates a persistent tombstone. Missing records in a page/delta do not revoke them.

U04: WhitelistImporter(mapping={canonical_field: input_column}) supports CSV and
JSON arrays. parse(..., format='csv'|'json', reviewed=False) returns SoftwareListing.
Stable software_id and name are required; no automatic merging by product name.
Lists in CSV use semicolons. listed, eligible, approved, verification_claimed,
verified and technical_assessment are separate. Imported approvals never authorize
traffic. verified is true only for an explicit verified claim AND trusted review;
technical assessment stays UNKNOWN pending vulnerability analysis. records(listings,
provenance) emits KnowledgeRecords with direct relations and source metadata; publish
with IncrementalUpdater.apply. Synthetic public fixtures are in fixtures/; they
contain example domains and no real vendor endorsements.

U06: EntityResolver(store).resolve(url, scope=..., now=..., download=DownloadFeatures)
returns the frozen EntityResolutionResult. Only direct, active, reviewed official
source evidence or a reviewed exact artifact SHA256 binding verifies identity.
CDN/shared/mirror domain association alone cannot do so. Multiple products on a
host remain ambiguous unless an exact official URL or artifact disambiguates them.
Declared versions/names and lexical candidates cannot verify identity. Domain
identity does not establish a release version; only an exact artifact binding does.
Publisher and version metadata remain explicit evidence attributes, not trust
inherited by traversal. The caller must supply an actually computed artifact digest,
not a claimed digest from an untrusted filename/header. No semantic identity claims.

U07: assess_vulnerabilities(software_id, version, ecosystem=..., package_name=...,
records=FeedCache.records(...), scope=..., now=..., package_identity_verified=True,
cpe=None) returns the frozen VulnerabilityAssessment. Set package_identity_verified
only after an independently established software-to-package binding; an arbitrary
software name or domain cannot supply it. Missing/latest versions are UNKNOWN_VERSION.
Unreviewed/expired/withdrawn or wrong-scope data is not confirmed evidence. PyPI uses
packaging.version.Version; npm/crates.io/Go and explicit OSV SEMVER ranges use strict
SemVer ordering. OSV introduced/fixed/last_affected intervals, disjoint ranges and
explicit affected versions are supported. Nonmembership in an explicit affected
version list alone stays unknown. A limit boundary is not treated as a verified fix.
CVE JSON packageName requires a recognized collectionURL; vendor/product strings
alone cannot identify the package. NVD requires an explicitly bound CPE and supports
simple OR nodes, exact product identity and version bounds. Complex AND/negation,
platform/edition requirements, GIT/custom ranges and unsupported ecosystem comparators
abstain. CVSS severity, EPSS likelihood and KEV membership are distinct outputs, never
averaged or converted into safety or permission. Fixed versions are source candidates,
not automatic remediation commands or proof that all other advisories are resolved.

U10: IncrementalUpdater(store).apply(operation_id, records, revocations=(), cursor=(),
expected_cursor=...) uses savepoints on the existing SQLite authority. Duplicate
operation IDs replay only when the content agrees. Cache dependencies include both
old and new entity keys plus evidence IDs, filtered to affected scopes. cache_put
requires scope, dependencies and expiry; expiry is clamped to supporting evidence,
and cache_get rechecks dependency signatures to detect direct store mutations too.
Rollback(version, operation_id=...) restores an immutable hashed checkpoint into a
NEW monotonic revision. Revocation tombstones and source cursors are not rewound.
FTS, graph, vectors and metadata restore atomically. Explicit reviewed republishing
through older low-level ingestion APIs remains a trusted-owner capability; rollback
and the incremental API never reinstate revoked IDs. Cache users must declare every
evidence/entity dependency of their result; this is not automatic dependency tracing.

## Validation and remaining gates

Run `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest tests/test_unified_graph.py tests/test_software_intel.py -q`
and `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q`. Tests cover type normalization,
all modes and relation provenance, atomic failed batches, dedup/replay, scoped targeted
cache invalidation, source freshness, direct revocation, persistent rollback, separate
risk signals, ecosystem ordering, NVD/CVE ambiguity, shared hosting and exact artifact
resolution. See final task relay for executed counts.

No live feed acquisition, source authentication, complete upstream JSON-schema
certification, throughput qualification, hosted integration or independent review
is claimed. Adapters implement the documented structured subsets; malformed inputs
fail before publication, unsupported applicability stays unknown. Production callers
must obtain authorized public data, preserve license terms and use bounded/paginated
batches (incremental publication supports up to 5000 records per batch). Continuous
operation is a callable incremental pipeline; the owner supplies scheduling and
source acquisition. packaging is needed for PyPI ordering; if unavailable, that
comparator abstains. No new dependency installation occurred in this worktree.

Primary references used for field/range semantics:
- https://ossf.github.io/osv-schema/
- https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities_schema.json
- https://nvd.nist.gov/developers/vulnerabilities
- https://raw.githubusercontent.com/CVEProject/cve-schema/main/schema/CVE_Record_Format.json
- https://semver.org/
- https://packaging.pypa.io/en/stable/version.html

EPSS supports cve/epss/percentile/date JSON rows and dated CSV provenance; a live
FIRST endpoint and current upstream terms were not verified during this task.
