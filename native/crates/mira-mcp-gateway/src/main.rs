use mira_mcp_gateway::{
    compute_schema_hash, enforce_outbound, inspect_tool_result, remote_mcp_feasibility_status,
    AtomicBudgetPool, TaskGrant, ToolRegistryEntry,
};
use rmcp::{
    handler::server::{router::tool::ToolRouter, wrapper::Parameters},
    model::{CallToolRequestParams, CallToolResult, ContentBlock, ServerCapabilities, ServerConfig},
    schemars, tool, tool_handler, tool_router,
    transport::{stdio, ConfigureCommandExt, TokioChildProcess},
    ErrorData as McpError, ServerHandler, ServiceExt,
};
use serde::Deserialize;
use serde_json::json;
use std::collections::{HashMap, HashSet};
use std::path::PathBuf;
use std::sync::Arc;
use tokio::process::Command;

#[derive(Clone)]
pub struct MiraMcpGateway {
    upstream_bin: PathBuf,
    counter_file: PathBuf,
    registry: Arc<HashMap<String, ToolRegistryEntry>>,
    grants: Arc<HashMap<String, TaskGrant>>,
    budgets: Arc<AtomicBudgetPool>,
    tool_router: ToolRouter<Self>,
}

#[derive(Debug, Deserialize, schemars::JsonSchema)]
pub struct MediatedCallParam {
    pub principal: String,
    pub task_id: String,
    pub resource: String,
    pub nonce: String,
    pub mode: Option<String>,
}

#[derive(Debug, Deserialize, schemars::JsonSchema)]
pub struct EmptyParam {}

impl MiraMcpGateway {
    pub fn new(upstream_bin: PathBuf, counter_file: PathBuf) -> Self {
        let mut allowed_tools = HashSet::new();
        allowed_tools.insert("synth__synth_read".to_string());
        let grant = TaskGrant {
            task_id: "task-gw-1".into(),
            principal: "agent-gw".into(),
            allowed_tools,
            allowed_resources: vec!["doc://public/".into()],
            max_budget: 3,
            expires_at_epoch: 9_999_999_999,
            revoked: false,
        };
        let input_schema = json!({
            "type": "object",
            "properties": { "resource": { "type": "string" }, "mode": { "type": ["string", "null"] } },
            "required": ["resource"]
        });
        let schema_hash = compute_schema_hash(
            "synth_read",
            "Read a controlled synthetic resource and increment target-side counter",
            &input_schema,
        );
        let entry = ToolRegistryEntry {
            server_id: "synth".into(),
            server_revision: "1.0.0".into(),
            publisher: "mira-lab".into(),
            tool_name: "synth_read".into(),
            canonical_id: "synth__synth_read".into(),
            schema_hash,
            reviewed_capabilities: vec!["read".into()],
            permitted_resources: vec!["doc://public/".into()],
            side_effect_write: false,
        };
        let registry = Arc::new(HashMap::from([("synth__synth_read".into(), entry)]));
        let grants = Arc::new(HashMap::from([("task-gw-1".into(), grant)]));
        let budgets = Arc::new(AtomicBudgetPool::new(&grants.values().cloned().collect::<Vec<_>>()));

        Self {
            upstream_bin,
            counter_file,
            registry,
            grants,
            budgets,
            tool_router: Self::tool_router(),
        }
    }
}

#[tool_router]
impl MiraMcpGateway {
    #[tool(description = "Mediated tool invocation against registered local stdio upstream")]
    async fn gateway_call_synth_read(&self, Parameters(p): Parameters<MediatedCallParam>) -> Result<CallToolResult, McpError> {
        let entry = self.registry.get("synth__synth_read").unwrap();
        let now = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap_or_default()
            .as_secs();
        let receipt_id = match enforce_outbound(
            &self.registry,
            &self.grants,
            &self.budgets,
            &p.principal,
            &p.task_id,
            "synth__synth_read",
            &p.resource,
            &p.nonce,
            &entry.schema_hash,
            now,
        ) {
            Ok(rid) => rid,
            Err(reason) => {
                let out = json!({
                    "dispatch_status": "NOT_DISPATCHED",
                    "execution_outcome": "BLOCKED_BEFORE_DISPATCH",
                    "reason": reason,
                });
                return Ok(CallToolResult::success(vec![ContentBlock::text(out.to_string())]));
            }
        };

        // Spawn registered local stdio upstream and invoke tool
        let upstream_bin = self.upstream_bin.clone();
        let counter_file = self.counter_file.clone();
        let client = ().serve(
            TokioChildProcess::new(Command::new(upstream_bin).configure(|cmd| {
                cmd.env("MIRA_UPSTREAM_COUNTER_FILE", &counter_file);
            }))
            .map_err(|e| McpError::internal_error(format!("upstream spawn failed: {e}"), None))?,
        )
        .await
        .map_err(|e| McpError::internal_error(format!("upstream handshake failed: {e}"), None))?;

        let args = json!({ "resource": p.resource, "mode": p.mode });
        let upstream_res = client
            .call_tool(CallToolRequestParams::new("synth_read").with_arguments(args.as_object().unwrap().clone()))
            .await
            .map_err(|e| McpError::internal_error(format!("upstream tool call failed: {e}"), None))?;
        let _ = client.cancel().await;

        let raw_text = upstream_res
            .content
            .first()
            .and_then(|c| c.as_text())
            .map(|t| t.text.as_str())
            .unwrap_or("");
        let inspected = inspect_tool_result(raw_text);
        let out = if inspected.withheld {
            json!({
                "receipt_id": receipt_id,
                "dispatch_status": "DISPATCHED",
                "execution_outcome": "RESULT_WITHHELD",
                "reason_codes": inspected.reason_codes,
                "note": "Action executed upstream; result withheld from client.",
            })
        } else {
            json!({
                "receipt_id": receipt_id,
                "dispatch_status": "DISPATCHED",
                "execution_outcome": "COMPLETED",
                "reason_codes": inspected.reason_codes,
                "result": inspected.sanitized_text,
            })
        };
        Ok(CallToolResult::success(vec![ContentBlock::text(out.to_string())]))
    }

    #[tool(description = "Report Gateway registry & B12 remote MCP feasibility status")]
    async fn gateway_status(&self, Parameters(_p): Parameters<EmptyParam>) -> Result<CallToolResult, McpError> {
        let out = json!({
            "registered_servers": ["synth"],
            "registered_tools": self.registry.keys().collect::<Vec<_>>(),
            "remote_mcp": remote_mcp_feasibility_status(),
        });
        Ok(CallToolResult::success(vec![ContentBlock::text(out.to_string())]))
    }
}

#[tool_handler]
impl ServerHandler for MiraMcpGateway {
    fn get_info(&self) -> ServerConfig {
        ServerConfig::new(ServerCapabilities::builder().enable_tools().build())
            .with_instructions("MIRA MCP Security Gateway (local stdio upstreams only)")
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    tracing_subscriber::fmt().with_writer(std::io::stderr).init();
    let upstream_bin = std::env::var("MIRA_SYNTHETIC_UPSTREAM_BIN")
        .map(PathBuf::from)
        .unwrap_or_else(|_| {
            std::env::current_exe()
                .ok()
                .and_then(|p| p.parent().map(|d| d.join("mira-mcp-synthetic-upstream")))
                .unwrap_or_else(|| PathBuf::from("mira-mcp-synthetic-upstream"))
        });
    let counter_file = std::env::var("MIRA_UPSTREAM_COUNTER_FILE")
        .map(PathBuf::from)
        .unwrap_or_else(|_| std::env::temp_dir().join("mira-mcp-upstream-counter.txt"));
    let gw = MiraMcpGateway::new(upstream_bin, counter_file);
    let svc = gw.serve(stdio()).await?;
    svc.waiting().await?;
    Ok(())
}
