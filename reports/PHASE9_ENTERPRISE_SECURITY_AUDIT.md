# MIRA Phase 9 — Enterprise Security & Cross-Review Audit (E03 / E04 / E07 / E09 / E10)

## Independent Cross-Review Record

1. **Neon (`wB:p3`) -> Sol (`feat/mira-9-ai @ a9f3a6c`):**
   - **Verdict:** `PASS` (0 P0/P1 findings; `329 passed`).
   - Verified selective guidance-only embeddings, strict `(tenant, org, id)` private KB isolation, and exposure graph non-conflation (`CONFIRMED_COMPROMISE`, `CONFIRMED_AFFECTED_INSTALLATION`, `HISTORICAL_DOWNLOAD`, `NETWORK_EXPOSURE`, `POTENTIALLY_AFFECTED`, `UNKNOWN`, `asset_criticality=None`).

2. **Sol (`wB:p2`) -> Neon (`feat/mira-9-proxy @ 0c7e18e -> 847a2a1 -> c1bb005 -> 674f935`):**
   - **Resolved P1 Findings:**
     1. Symlinked tenant dir/DB rejection (`tenancy.py`).
     2. Registered active `(tenant_id, org_id)` and mandatory `tenant_id` on exports (`tenancy.py`).
     3. Authoritative issued-session verification, retired-key invalidation, and `issued_at <= now < expires_at` enforcement (`rbac.py`).
     4. `(tenant_id, org_id, device_id)` endpoint keying, no `REVOKED` reactivation, and defensive deep copies (`endpoints.py`).
     5. `BEGIN IMMEDIATE` persistent HWM serialization, consumption-time HWM/expiry/issuer-revocation revalidation, and nested-policy tenancy checks (`policy_bundle.py`).
     6. `(tenant_id, org_id)` receipt chain scoping (`receipts.py`).
   - **Final Re-Review (`674f935`):** `PASS` (0 remaining P0/P1 findings; `6/6` `tests/test_phase9_enterprise_sec.py`).

## Governance & Receipt Trust Boundaries

- **Human-Only Approvals (`E04`/`E07`):** `CentralPolicyManager` and `SoftwareGovernanceWorkflow` reject `"qwen"`, `"llm"`, `"ai"`, `"knowledge_pack"` as policy/software approvers.
- **Receipt Chain (`E10`):** Ed25519 signatures authenticate each issued receipt; local hash chaining detects internal tampering but cannot alone prevent an attacker with full local disk control from truncating tail entries without external checkpointing.
