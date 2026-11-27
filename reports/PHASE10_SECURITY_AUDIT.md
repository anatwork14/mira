# MIRA Phase 10 — Internal Security & Privacy Canary Assessment (R02)

> **Scope & Disclaimer:** This report summarizes automated internal engineering
> security and privacy verification executed against the MIRA codebase and
> isolated Docker lab. MIRA has **not** undergone an external third-party
> penetration test or independent certification.

## 1. Enforcement & Isolation Verification Matrix

| Plane / Control | Verified Invariant | Test Evidence |
|---|---|---|
| **Proxy Data Plane (M03/M04)** | Pre-upstream secret blocking (`403`, upstream `/__counter` delta `0`); pre-delivery prompt-injection withholding (`403`); `WARN` holds (`423`, never silently becomes `ALLOW`); fail-closed on telemetry/inspection error. | `tests/test_proxy.py`, `tests/test_policy.py`, `docker/qualify_live.py` (12/12 PASS) |
| **Agent Governance (A01–A10)** | HMAC-SHA256 request auth, nonce replay retention `>= req_ts + max_skew_seconds`, strict delegation attenuation, cascading ancestor revocation, `BEGIN IMMEDIATE` atomic budget caps, conservative `UNKNOWN` IFC hold. | `tests/test_phase7_proxy.py`, `tests/test_phase10_security_audit.py` |
| **Knowledge Ecosystem (K02–K11)** | Ed25519 signature & full-file SHA-256 checksums, bounded TAR/ZIP extraction (PAX/bomb protection), strict SemVer anti-rollback, transitive pinned dependency invalidation, K05 poisoning quarantine, private/public STIX isolation. | `tests/test_phase8_security.py`, `tests/test_phase10_security_audit.py` |
| **Enterprise Governance (E02–E10)** | Per-tenant SQLite directories (`tenants/<tenant_id>/`), symlink rejection, 9-role default-deny RBAC with authoritative session & `issued_at` checks, `BEGIN IMMEDIATE` SQLite policy bundle HWM, Ed25519 hash-chained receipts. | `tests/test_phase9_enterprise_sec.py`, `tests/test_phase10_security_audit.py` |
| **Storage & Deployment (H02/H03/H04/H07)** | Loopback-only personal proxy, zero auto-CA installation or OS routing mutation, read-only macOS inventory refusing sensitive dirs/symlinks, SQLite `BEGIN EXCLUSIVE` restore preserving live revocations & tombstones. | `tests/test_phase85_deploy_storage.py`, `mira/audit/security_audit.py` |

## 2. Privacy Canary Audit

Synthetic canaries (`AKIAIOSFODNN7EXAMPLE`, `MIRA_P10_CANARY_999`, `COOKIE_CANARY_999`) were sent through `MiraProxyAddon` with active `TelemetryStore` (SQLite WAL), exported via `export_events_jsonl`, and backed up via `StorageLifecycleManager`:
- **Live SQLite DB + active `-wal` file (before close):** `0` canary leaks.
- **Closed SQLite DB + backup file:** `0` canary leaks.
- **JSONL & public STIX 2.1 exports:** `0` canary leaks; `private` and `local-only` records excluded.

## 3. Known Limitations & Boundaries
- **Explicit Proxy Boundary:** QUIC/HTTP3, pinned TLS certificates, non-HTTP TCP/UDP, and applications ignoring `HTTP_PROXY`/`HTTPS_PROXY` are outside explicit proxy inspection coverage and are reported in `PersonalProxyManager.coverage_matrix()`.
- **OS Coverage:** Verified on macOS ARM64; Linux and Windows deployment paths remain unverified (see `docs/COMPATIBILITY_MATRIX.md`).
