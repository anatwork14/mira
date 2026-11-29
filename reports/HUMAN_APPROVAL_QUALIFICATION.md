# Human Approval Protocol & Inbox Qualification (C05–C06)

**Implementation:** `mira/governance.py` (`request_approval`, `decide_approval`, `revalidate_and_consume_approval`), `mira/dashboard/app.py` (`/api/governance/approvals`, `/api/governance/approvals/{id}/decide`), `frontend/src/pages/PlatformControlPage.tsx`

## Verified Invariants
- Approvals bind to an immutable SHA-256 `action_digest` over principal, task, tool, tool revision, arguments, resource scope, destination, data classification, and policy.
- Modifying arguments after approval fails closed (`ACTION_DIGEST_MISMATCH_AFTER_APPROVAL`).
- Single-use replay fails closed (`APPROVAL_REPLAY_REJECTED`).
- Mandatory prohibitions cannot be overridden (`MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN`).
- No unrestricted `Allow Always` action is exposed.
