# MIRA Enterprise Identity & RBAC

`mira/enterprise/rbac.py` (`EnterpriseAuthRBAC`) enforces default-deny role-based access control across 9 `EnterpriseRole`s (`ORG_ADMIN`, `SECURITY_ADMIN`, `SECURITY_REVIEWER`, `IT_HELPDESK`, `DEPT_ADMIN`, `STANDARD_USER`, `AUDITOR`, `MANAGED_DEVICE`, `MANAGED_AGENT`):

- **Session & Token Verification:** `issue_session_token()` binds `(principal_id, role, org_id, tenant_id, key_id, issued_at, expires_at)` with HMAC-SHA256 and stores an authoritative issued-session record.
- **Authorization Checks:** `authorize()` validates authoritative session equality, `issued_at <= now < expires_at`, non-revoked principal/session, active `key_id`, and explicit role-to-permission matrix.
- **OIDC Hook:** `verify_oidc_claims()` maps validated external OIDC claims into scoped enterprise sessions without implementing a custom general-purpose IdP.
