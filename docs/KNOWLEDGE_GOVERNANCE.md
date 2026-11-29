# MIRA Knowledge Governance & Review Policy (K05 / K09)

1. **Poisoning Defense:** Incoming pack records are screened for schema validity, intra-pack conflicts, and prompt-injection payloads across all text fields; suspicious records are quarantined for review rather than activated.
2. **Untrusted Retrieval Text:** Retrieved knowledge text passed to `Qwen3.5-0.8B` is treated strictly as untrusted data; graph relationships and LLM outputs never grant permissions or weaken deterministic policy.
3. **Human Feedback Workflow:** `SecurityFeedbackStore` records `FALSE_POSITIVE`, `MISSED_RISK`, `INCORRECT_ENTITY`, `INCORRECT_VERSION`, `STALE_EVIDENCE`, `INCORRECT_POLICY_SCOPE`, `INCORRECT_REMEDIATION`, and `KNOWLEDGE_CONFLICT` into `PENDING_REVIEW` without mutating policy or trust directly.
4. **Authorized Review:** Management mutations (`/api/tasks/{id}/revoke`, `/api/knowledge/packs/revoke`, `/api/feedback/{id}/review`) require `X-MIRA-Admin-Token` when configured.
