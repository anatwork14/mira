# MCP Tool Registry Audit (B08)

**Implementation:** `native/crates/mira-mcp-gateway/src/lib.rs` (`ToolRegistryEntry`, `compute_schema_hash`, `verify_schema_no_drift`)

## Verified Controls
- Canonical tool identity `<server_id>__<tool_name>` (`synth__synth_read`) prevents naming collisions across upstream servers.
- SHA-256 `schema_hash` binds tool name, description, and input JSON Schema.
- `verify_schema_no_drift` rejects any modified schema hash with `SCHEMA_DRIFT_REVIEW_REQUIRED` before dispatch.
- Tool metadata/descriptions are treated as untrusted input; read-only annotations are never treated as authorization.
