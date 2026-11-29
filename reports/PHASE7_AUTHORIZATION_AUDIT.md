# MIRA Phase 7 — Independent Cross-Review & Authorization Audit

## Cross-Review Record

1. **Neon (`wB:p3`) -> Sol (`feat/mira-7-ai @ ea5e979`):**
   - **Verdict:** `PASS` (0 P0/P1 findings).
   - Verified `IntentAssessment.advisory_only = True` in both `mira/ai/intent.py` and `INTENT_OUTPUT_SCHEMA`, EN/VI prompt injection detection within the 16 KiB input budget, keyed HMAC-SHA256 pseudonymization in `AgentGraphRAG`, and bounded subgraph retrieval (`hops <= 2`, `max_nodes <= 100`, `max_edges <= 256`).

2. **Sol (`wB:p2`) -> Neon (`feat/mira-7-proxy @ 8e3c409`):**
   - **Initial Verdict:** `CHANGES_REQUESTED` (6 P1 findings):
     1. Empty child allowlists bypassing delegation attenuation (`task_manifest.py`, `agent_policy.py`).
     2. Ancestor revocation not enforced on active child tasks (`task_manifest.py`, `agent_policy.py`).
     3. Negative reservation amounts creating budget headroom (`budgets.py`).
     4. `commit()` accepting usage beyond reservations/limits and missing `max_bytes_in` enforcement (`budgets.py`).
     5. Nonce retention expiring before signed timestamp acceptance window closed (`agent_auth.py`).
     6. `CONFIDENTIAL` content marker lowering `UNKNOWN` classification and removing hold (`ifc.py`).
   - **First Re-Review (`b60aa13`):** `CHANGES_REQUESTED` (2 remaining P1 findings):
     1. Missing `ALTER TABLE` migration for `max_bytes_in` on pre-existing budget DBs (`budgets.py`).
     2. `UNKNOWN` hold bypass when `SECRET` markers were detected under `max_data_class=SECRET` (`ifc.py`).
   - **Final Re-Review (`36caa60`):** `PASS` (0 remaining P0/P1 findings; verified 40 `UNKNOWN` combinations, legacy DB migration, and `5/5` regression tests in `tests/test_phase7_proxy.py`).

## Non-Authorization Invariant

- `IntentAssessment.advisory_only` is `Literal[True]`.
- `AgentPolicyEngine.evaluate()` never weakens `DENY` or `WARN` based on `IntentAssessment.alignment == CONSISTENT`, and only allows `INCONSISTENT` to escalate `ALLOW -> WARN/DENY`.
