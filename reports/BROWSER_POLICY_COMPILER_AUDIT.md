# Browser Policy Compiler Audit (B02)

**Crate:** `native/crates/mira-browser-policy` (`compile_dnr_ruleset`, `validate_ruleset_update`)  
**Unit Tests:** `2/2 PASSED` (`cargo test -p mira-browser-policy`)

## Verified Controls
- Deterministic compilation producing SHA-256 `content_hash` over canonical DNR JSON, `schema_version="1.0.0"`, `policy_revision`, `rule_ids`, `expires_at_epoch`, `browser_compatibility=["chrome","edge"]`, and `issuing_authority="mira-daemon"`.
- Quota cap enforced (`MAX_DNR_RULES = 5000`).
- Wildcard-all (`*`, `*.*`), non-ASCII unnormalized hosts, and unsupported match modes fail closed (`CompilerError::Unsupported`).
- Anti-rollback (`policy_revision < active_revision`) and expired ruleset validation fail closed.
