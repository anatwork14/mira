# MCP Tool Trust Passport Qualification (C07)

**Model:** `ToolTrustPassport` (`mira/governance.py`), `/api/governance/tool-passports`  
**Dimensions Preserved (10/10, never collapsed into one score):**
1. `publisher_provenance`
2. `server_identity`
3. `package_integrity`
4. `tool_schema_integrity`
5. `reviewed_capabilities`
6. `known_side_effects`
7. `vulnerability_evidence`
8. `evidence_coverage`
9. `task_authorization`
10. `current_tool_revision`

Schema drift detection (`SCHEMA_DRIFT_REVIEW_REQUIRED`) and untrusted tool description handling remain enforced in `mira-mcp-gateway`.
