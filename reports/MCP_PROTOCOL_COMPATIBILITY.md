# MCP Protocol Compatibility Report (D19)

**Server:** `mira-mcp-server` (`native/crates/mira-mcp-server`)  
**Official SDK:** `rmcp = "3.12.0"` (features: `server`, `transport-io`), `schemars = "1.0"`  
**Transport:** stdio (newline-delimited JSON-RPC 2.0 over stdin/stdout; diagnostics routed strictly to `stderr`)

## Verified Protocol & Security Properties

- **Capability Negotiation:** Advertises `tools` capability via `ServerCapabilities::builder().enable_tools().build()`.
- **Tool Discovery (`tools/list`):** Exposes 13 read-only intelligence tools (`mira_check_domain`, `mira_check_url`, `mira_check_software`, `mira_check_artifact`, `mira_check_vulnerability`, `mira_get_trust_passport`, `mira_retrieve_evidence`, `mira_get_related_entities`, `mira_assess_action`, `mira_simulate_policy`, `mira_explain_decision`, `mira_verify_receipt`, `mira_get_runtime_status`) with `schemars`-generated JSON Schemas.
- **Shared Core & Zero Model Duplication:** `mira-mcp-server` connects to `mira-daemon` over authenticated UDS IPC (`MIRA_IPC_SOCKET` + `MIRA_IPC_TOKEN`) with read/assess capability scopes (`RuntimeManage` and `AgentRevoke` withheld).
- **Error Handling & Input Rejection:** Invalid/missing params return JSON-RPC `-32602` / `invalid_request`; daemon unavailability returns explicit internal error; unauthorized scope attempts fail closed.
