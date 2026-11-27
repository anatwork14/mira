# MIRA Signed Policy Distribution

`mira/enterprise/policy_bundle.py` (`PolicyBundleManager`) distributes Ed25519-signed `SignedPolicyBundle`s:

- **Verification:** Validates Ed25519 signature, trusted non-revoked issuer/key, `org_id`/`tenant_id` envelope and nested policy matching, `created_at <= now < expires_at`, and offline validity cap (`offline_cap_seconds`).
- **Anti-Rollback:** Persists per-`(org_id, tenant_id)` high-water marks in SQLite (`BEGIN IMMEDIATE`), and `get_active()` revalidates expiry, issuer/key revocation, signature, and DB HWM at consumption time.
