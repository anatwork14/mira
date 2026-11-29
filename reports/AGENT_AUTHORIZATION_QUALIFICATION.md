# Agent Authorization & Budget Ledger Qualification (C02–C04)

**Authoritative Module:** `mira/governance.py` (`GovernanceStore`) + `mira/proxy/agent_auth.py`  
**Verified By:** `tests/test_milestone_c_governance.py` (`362/362` Python CI)

## Verified Controls
- **Principal & Capability Registry (C02):** Enrollment, SHA-256 token verification, TTL expiration, revocation (`PRINCIPAL_REVOKED`), and capability-scope enforcement (`MISSING_CAPABILITY_SCOPE`).
- **20-Worker Concurrent Budget Ledger (C04):** 20 concurrent threads raced against a shared `max_calls=5` budget via SQLite WAL `BEGIN IMMEDIATE` transactions: **5 reserved, 15 rejected (`BUDGET_EXHAUSTED`), 0 overspend**.
- **Restart Durability:** Closing and reopening `GovernanceStore` preserved `committed_calls=5` and continued rejecting new reservations (`BUDGET_EXHAUSTED`).
