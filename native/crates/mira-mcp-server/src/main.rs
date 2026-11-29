use mira_ipc::{read_frame, write_frame, IpcRequest, IpcResponse};
use rmcp::{
    handler::server::{router::tool::ToolRouter, wrapper::Parameters},
    model::{CallToolResult, ContentBlock, ServerCapabilities, ServerConfig},
    schemars, tool, tool_handler, tool_router,
    transport::stdio,
    ErrorData as McpError, ServerHandler, ServiceExt,
};
use serde::Deserialize;
use serde_json::{json, Value};
use std::path::PathBuf;
use tokio::net::UnixStream;

#[derive(Clone)]
pub struct MiraMcpServer {
    sock_path: PathBuf,
    ipc_token: String,
    tool_router: ToolRouter<Self>,
}

#[derive(Debug, Deserialize, schemars::JsonSchema)]
pub struct ScopeParam {
    pub target: String,
}

#[derive(Debug, Deserialize, schemars::JsonSchema)]
pub struct QueryParam {
    pub query: String,
    pub entity_id: Option<String>,
}

#[derive(Debug, Deserialize, schemars::JsonSchema)]
pub struct AssessParam {
    pub url: String,
    pub http_method: Option<String>,
    pub body_text: Option<String>,
}

#[derive(Debug, Deserialize, schemars::JsonSchema)]
pub struct SimulateParam {
    pub denylisted_hosts: Vec<String>,
}

#[derive(Debug, Deserialize, schemars::JsonSchema)]
pub struct EmptyParam {}

impl MiraMcpServer {
    pub fn new(sock_path: PathBuf, ipc_token: String) -> Self {
        Self {
            sock_path,
            ipc_token,
            tool_router: Self::tool_router(),
        }
    }

    async fn call_daemon(&self, method: &str, params: Value) -> Result<CallToolResult, McpError> {
        let req = IpcRequest {
            request_id: format!("mcp-{method}"),
            client_id: "mira-mcp-server".to_string(),
            token: self.ipc_token.clone(),
            method: method.to_string(),
            params,
        };
        let mut stream = UnixStream::connect(&self.sock_path)
            .await
            .map_err(|e| McpError::internal_error(format!("mira-daemon unreachable: {e}"), None))?;
        let bytes = serde_json::to_vec(&req)
            .map_err(|e| McpError::internal_error(e.to_string(), None))?;
        write_frame(&mut stream, &bytes)
            .await
            .map_err(|e| McpError::internal_error(e.to_string(), None))?;
        let resp_bytes = read_frame(&mut stream)
            .await
            .map_err(|e| McpError::internal_error(e.to_string(), None))?;
        let resp: IpcResponse = serde_json::from_slice(&resp_bytes)
            .map_err(|e| McpError::internal_error(e.to_string(), None))?;
        if !resp.ok {
            return Err(McpError::invalid_request(
                resp.error.unwrap_or_else(|| "daemon error".into()),
                None,
            ));
        }
        let body = serde_json::to_string_pretty(&resp.result.unwrap_or(Value::Null))
            .unwrap_or_else(|_| "{}".into());
        Ok(CallToolResult::success(vec![ContentBlock::text(body)]))
    }
}

#[tool_router]
impl MiraMcpServer {
    #[tool(description = "Assess domain trust, provenance, and policy status via shared MIRA Core")]
    async fn mira_check_domain(&self, Parameters(p): Parameters<ScopeParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("trust.assess", json!({ "scope": format!("https://{}", p.target.trim_start_matches("https://").trim_start_matches("http://")) })).await
    }

    #[tool(description = "Assess URL security, trust score, and evidence coverage")]
    async fn mira_check_url(&self, Parameters(p): Parameters<ScopeParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("trust.assess", json!({ "scope": p.target })).await
    }

    #[tool(description = "Check reviewed software catalog and publisher trust")]
    async fn mira_check_software(&self, Parameters(p): Parameters<ScopeParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("software.check", json!({ "q": p.target })).await
    }

    #[tool(description = "Check artifact hash or identifier in MIRA knowledge store")]
    async fn mira_check_artifact(&self, Parameters(p): Parameters<ScopeParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("knowledge.retrieve", json!({ "query": p.target })).await
    }

    #[tool(description = "Check known vulnerability evidence for a software package or CVE")]
    async fn mira_check_vulnerability(&self, Parameters(p): Parameters<ScopeParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("knowledge.retrieve", json!({ "query": p.target })).await
    }

    #[tool(description = "Get Trust Passport breakdown for an origin or software entity")]
    async fn mira_get_trust_passport(&self, Parameters(p): Parameters<ScopeParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("trust.passport", json!({ "scope": p.target })).await
    }

    #[tool(description = "Retrieve security evidence via Adaptive GraphRAG")]
    async fn mira_retrieve_evidence(&self, Parameters(p): Parameters<QueryParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("knowledge.retrieve", json!({ "query": p.query, "entity_id": p.entity_id })).await
    }

    #[tool(description = "Get related Knowledge Graph entities and relationships")]
    async fn mira_get_related_entities(&self, Parameters(p): Parameters<ScopeParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("knowledge.graph", json!({ "q": p.target })).await
    }

    #[tool(description = "Assess an action non-destructively using MIRA security policy & AI")]
    async fn mira_assess_action(&self, Parameters(p): Parameters<AssessParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("assessment.execute", json!({
            "url": p.url,
            "http_method": p.http_method.unwrap_or_else(|| "GET".into()),
            "body_text": p.body_text.unwrap_or_default(),
        })).await
    }

    #[tool(description = "Run a non-mutating policy simulation against recent telemetry")]
    async fn mira_simulate_policy(&self, Parameters(p): Parameters<SimulateParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("policy.simulate", json!({ "denylisted_hosts": p.denylisted_hosts })).await
    }

    #[tool(description = "Explain a recorded security event and its evidence")]
    async fn mira_explain_decision(&self, Parameters(p): Parameters<ScopeParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("events.explain", json!({ "event_id": p.target })).await
    }

    #[tool(description = "Verify recorded receipt/event provenance in MIRA Core")]
    async fn mira_verify_receipt(&self, Parameters(p): Parameters<ScopeParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("events.explain", json!({ "event_id": p.target })).await
    }

    #[tool(description = "Get MIRA daemon, protection, knowledge, and model runtime status")]
    async fn mira_get_runtime_status(&self, Parameters(_p): Parameters<EmptyParam>) -> Result<CallToolResult, McpError> {
        self.call_daemon("daemon.status", json!({})).await
    }
}

#[tool_handler]
impl ServerHandler for MiraMcpServer {
    fn get_info(&self) -> ServerConfig {
        ServerConfig::new(ServerCapabilities::builder().enable_tools().build())
            .with_instructions("MIRA Security Intelligence MCP Server (read-only intelligence via shared mira-daemon)")
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    tracing_subscriber::fmt().with_writer(std::io::stderr).init();
    let sock = std::env::var("MIRA_IPC_SOCKET")
        .map(PathBuf::from)
        .unwrap_or_else(|_| std::env::temp_dir().join("mira-daemon.sock"));
    let tok = std::env::var("MIRA_IPC_TOKEN").unwrap_or_else(|_| "mira-local-dev-token".to_string());
    let server = MiraMcpServer::new(sock, tok);
    let service = server.serve(stdio()).await?;
    service.waiting().await?;
    Ok(())
}
