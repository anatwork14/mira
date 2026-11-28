use mira_browser_policy::{compile_dnr_ruleset, CanonicalPolicyRule};
use mira_contracts::{CapabilityScope, DaemonState};
use mira_ipc::{read_frame, required_scope_for_method, write_frame, IpcRequest, IpcResponse};
use mira_runtime::CoreAdapter;
use serde_json::json;
use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use tokio::net::{UnixListener, UnixStream};
use tokio::sync::{RwLock, Semaphore};
use tracing::{info, warn};

#[derive(Clone)]
pub struct ClientRegistration {
    pub client_id: String,
    pub token: String,
    pub scopes: HashSet<CapabilityScope>,
}

pub struct DaemonContext {
    pub state: RwLock<DaemonState>,
    pub protection_paused: RwLock<bool>,
    pub clients: RwLock<HashMap<String, ClientRegistration>>,
    pub core: CoreAdapter,
    pub inflight: Semaphore,
}

impl DaemonContext {
    pub fn new(core_url: String, admin_token: Option<String>, clients: Vec<ClientRegistration>) -> Arc<Self> {
        let map = clients.into_iter().map(|c| (c.client_id.clone(), c)).collect();
        Arc::new(Self {
            state: RwLock::new(DaemonState::Starting),
            protection_paused: RwLock::new(false),
            clients: RwLock::new(map),
            core: CoreAdapter::new(core_url, admin_token),
            inflight: Semaphore::new(64),
        })
    }

    pub async fn authorize(&self, req: &IpcRequest) -> Result<(), String> {
        let scope = required_scope_for_method(&req.method)
            .ok_or_else(|| format!("unknown or disallowed IPC method: {}", req.method))?;
        let clients = self.clients.read().await;
        let reg = clients
            .get(&req.client_id)
            .ok_or_else(|| "unknown client_id".to_string())?;
        if reg.token != req.token || reg.token.is_empty() {
            return Err("invalid client token".to_string());
        }
        if !reg.scopes.contains(&scope) {
            return Err(format!("missing capability scope for {}", req.method));
        }
        Ok(())
    }

    pub async fn handle_request(&self, req: IpcRequest) -> IpcResponse {
        if let Err(msg) = self.authorize(&req).await {
            return IpcResponse::err(req.request_id, format!("UNAUTHORIZED: {msg}"));
        }
        let rid = req.request_id.clone();
        match req.method.as_str() {
            "daemon.status" => {
                let st = *self.state.read().await;
                let paused = *self.protection_paused.read().await;
                let kh = self.core.knowledge_health().await.ok();
                IpcResponse::ok(
                    rid,
                    json!({
                        "daemon_state": st,
                        "protection_active": !paused,
                        "core_url": self.core.base_url(),
                        "core_reachable": kh.is_some(),
                        "knowledge_health": kh,
                    }),
                )
            }
            "core.health" | "runtime.status" => match self.core.knowledge_health().await {
                Ok(v) => IpcResponse::ok(rid, v),
                Err(e) => IpcResponse::err(rid, format!("DEGRADED: {e}")),
            },
            "trust.assess" | "trust.passport" => {
                let scope = req.params.get("scope").and_then(|v| v.as_str()).unwrap_or("");
                if scope.is_empty() {
                    return IpcResponse::err(rid, "missing params.scope");
                }
                match self.core.trust_calc(scope).await {
                    Ok(v) => IpcResponse::ok(rid, v),
                    Err(e) => IpcResponse::err(rid, format!("CORE_ERROR: {e}")),
                }
            }
            "assessment.execute" => {
                let url = req.params.get("url").and_then(|v| v.as_str()).unwrap_or("");
                let method = req.params.get("http_method").and_then(|v| v.as_str()).unwrap_or("GET");
                let body = req.params.get("body_text").and_then(|v| v.as_str()).unwrap_or("");
                if url.is_empty() {
                    return IpcResponse::err(rid, "missing params.url");
                }
                match self.core.assess_action(url, method, body).await {
                    Ok(v) => IpcResponse::ok(rid, v),
                    Err(e) => IpcResponse::err(rid, format!("CORE_ERROR: {e}")),
                }
            }
            "software.check" => {
                let q = req.params.get("q").and_then(|v| v.as_str()).unwrap_or("");
                match self.core.software_catalog(q).await {
                    Ok(v) => IpcResponse::ok(rid, v),
                    Err(e) => IpcResponse::err(rid, format!("CORE_ERROR: {e}")),
                }
            }
            "knowledge.retrieve" => {
                let query = req.params.get("query").and_then(|v| v.as_str()).unwrap_or("");
                let entity_id = req.params.get("entity_id").and_then(|v| v.as_str());
                if query.is_empty() {
                    return IpcResponse::err(rid, "missing params.query");
                }
                match self.core.adaptive_retrieve(query, entity_id).await {
                    Ok(v) => IpcResponse::ok(rid, v),
                    Err(e) => IpcResponse::err(rid, format!("CORE_ERROR: {e}")),
                }
            }
            "knowledge.graph" => {
                let q = req.params.get("q").and_then(|v| v.as_str()).unwrap_or("");
                match self.core.knowledge_graph(q).await {
                    Ok(v) => IpcResponse::ok(rid, v),
                    Err(e) => IpcResponse::err(rid, format!("CORE_ERROR: {e}")),
                }
            }
            "events.list" => {
                let limit = req.params.get("limit").and_then(|v| v.as_u64()).unwrap_or(50) as u32;
                match self.core.list_events(limit).await {
                    Ok(v) => IpcResponse::ok(rid, v),
                    Err(e) => IpcResponse::err(rid, format!("CORE_ERROR: {e}")),
                }
            }
            "events.explain" => {
                let id = req.params.get("event_id").and_then(|v| v.as_str()).unwrap_or("");
                if id.is_empty() {
                    return IpcResponse::err(rid, "missing params.event_id");
                }
                match self.core.explain_event(id).await {
                    Ok(v) => IpcResponse::ok(rid, v),
                    Err(e) => IpcResponse::err(rid, format!("CORE_ERROR: {e}")),
                }
            }
            "policy.simulate" => {
                let hosts: Vec<String> = req
                    .params
                    .get("denylisted_hosts")
                    .and_then(|v| v.as_array())
                    .map(|arr| arr.iter().filter_map(|x| x.as_str().map(String::from)).collect())
                    .unwrap_or_default();
                match self.core.simulate_policy(hosts).await {
                    Ok(v) => IpcResponse::ok(rid, v),
                    Err(e) => IpcResponse::err(rid, format!("CORE_ERROR: {e}")),
                }
            }
            "browser.rules.get" => {
                let deny = vec![CanonicalPolicyRule {
                    host_pattern: "blocked.target.local".into(),
                    match_mode: "exact".into(),
                    action: "block".into(),
                    redirect_url: None,
                    resource_types: vec!["main_frame".into(), "xmlhttprequest".into()],
                    priority: 10,
                }];
                let now = std::time::SystemTime::now()
                    .duration_since(std::time::UNIX_EPOCH)
                    .unwrap_or_default()
                    .as_secs();
                match compile_dnr_ruleset(1, "browser-guard", now + 3600, &deny) {
                    Ok(snap) => IpcResponse::ok(rid, serde_json::to_value(snap).unwrap_or(json!({}))),
                    Err(e) => IpcResponse::err(rid, format!("COMPILER_ERROR: {e}")),
                }
            }
            "proxy.status" => {
                let paused = *self.protection_paused.read().await;
                let mode = std::env::var("MIRA_PROXY_MODE").unwrap_or_else(|_| "deep_inspection".into());
                IpcResponse::ok(
                    rid,
                    json!({
                        "proxy_active": !paused,
                        "inspection_mode": mode,
                        "auto_install_ca": false,
                        "auto_modify_system_proxy": false,
                        "supported_traffic": ["HTTP/1.1", "HTTPS (explicit opt-in CA)"],
                        "unsupported_traffic": ["QUIC/HTTP3", "Pinned TLS", "Non-HTTP TCP/UDP"]
                    }),
                )
            }
            "protection.pause" => {
                *self.protection_paused.write().await = true;
                IpcResponse::ok(rid, json!({ "protection_active": false }))
            }
            "protection.resume" => {
                *self.protection_paused.write().await = false;
                IpcResponse::ok(rid, json!({ "protection_active": true }))
            }
            _ => IpcResponse::err(rid, "unsupported method"),
        }
    }
}

pub fn default_clients_from_env() -> Vec<ClientRegistration> {
    let tok = std::env::var("MIRA_IPC_TOKEN").unwrap_or_else(|_| "mira-local-dev-token".to_string());
    let all_read_assess: HashSet<CapabilityScope> = [
        CapabilityScope::TrustRead,
        CapabilityScope::KnowledgeRead,
        CapabilityScope::EventsRead,
        CapabilityScope::AssessmentExecute,
        CapabilityScope::BrowserRulesRead,
    ]
    .into_iter()
    .collect();
    let mut desktop_scopes = all_read_assess.clone();
    desktop_scopes.insert(CapabilityScope::RuntimeManage);
    desktop_scopes.insert(CapabilityScope::AgentRevoke);

    vec![
        ClientRegistration {
            client_id: "mira-desktop".into(),
            token: tok.clone(),
            scopes: desktop_scopes,
        },
        ClientRegistration {
            client_id: "mira-native-host".into(),
            token: tok.clone(),
            scopes: all_read_assess.clone(),
        },
        ClientRegistration {
            client_id: "mira-mcp-server".into(),
            token: tok,
            scopes: all_read_assess,
        },
    ]
}

async fn handle_conn(mut stream: UnixStream, ctx: Arc<DaemonContext>) {
    // Verify peer UID matches current process UID on Unix
    #[cfg(unix)]
    {
        if let Ok(cred) = stream.peer_cred() {
            let my_uid = unsafe { libc_geteuid() };
            if cred.uid() != my_uid {
                warn!("Rejected IPC peer with mismatched UID {}", cred.uid());
                return;
            }
        }
    }

    loop {
        let frame = match read_frame(&mut stream).await {
            Ok(f) => f,
            Err(_) => break,
        };
        let _permit = match ctx.inflight.try_acquire() {
            Ok(p) => p,
            Err(_) => {
                let resp = IpcResponse::err("rate-limit", "BACKPRESSURE: too many concurrent IPC requests");
                let _ = write_frame(&mut stream, &serde_json::to_vec(&resp).unwrap_or_default()).await;
                continue;
            }
        };
        let resp = match serde_json::from_slice::<IpcRequest>(&frame) {
            Ok(req) => ctx.handle_request(req).await,
            Err(e) => IpcResponse::err("invalid", format!("SCHEMA_ERROR: {e}")),
        };
        if write_frame(&mut stream, &serde_json::to_vec(&resp).unwrap_or_default()).await.is_err() {
            break;
        }
    }
}

#[cfg(unix)]
unsafe fn libc_geteuid() -> u32 {
    extern "C" {
        fn geteuid() -> u32;
    }
    geteuid()
}

pub async fn run_uds_daemon(sock_path: &Path, ctx: Arc<DaemonContext>) -> std::io::Result<()> {
    if let Some(parent) = sock_path.parent() {
        std::fs::create_dir_all(parent)?;
    }
    if sock_path.exists() {
        let _ = std::fs::remove_file(sock_path);
    }
    let listener = UnixListener::bind(sock_path)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(sock_path, std::fs::Permissions::from_mode(0o600))?;
    }

    let core_ok = ctx.core.knowledge_health().await.is_ok();
    *ctx.state.write().await = if core_ok { DaemonState::Ready } else { DaemonState::Degraded };
    info!("mira-daemon listening on {:?} (state={:?})", sock_path, *ctx.state.read().await);

    loop {
        tokio::select! {
            accept_res = listener.accept() => {
                match accept_res {
                    Ok((stream, _)) => {
                        let c = Arc::clone(&ctx);
                        tokio::spawn(async move { handle_conn(stream, c).await; });
                    }
                    Err(e) => warn!("IPC accept error: {e}"),
                }
            }
            _ = tokio::signal::ctrl_c() => {
                *ctx.state.write().await = DaemonState::Stopping;
                let _ = std::fs::remove_file(sock_path);
                break;
            }
        }
    }
    Ok(())
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    tracing_subscriber::fmt().with_writer(std::io::stderr).init();
    let sock = std::env::var("MIRA_IPC_SOCKET")
        .map(PathBuf::from)
        .unwrap_or_else(|_| std::env::temp_dir().join("mira-daemon.sock"));
    let core_url = std::env::var("MIRA_CORE_URL").unwrap_or_else(|_| "http://127.0.0.1:8088".to_string());
    let admin_tok = std::env::var("MIRA_ADMIN_TOKEN").ok();
    let ctx = DaemonContext::new(core_url, admin_tok, default_clients_from_env());
    run_uds_daemon(&sock, ctx).await?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn unauthorized_and_unknown_methods_fail_closed() {
        let ctx = DaemonContext::new("http://127.0.0.1:9".into(), None, default_clients_from_env());
        *ctx.state.write().await = DaemonState::Degraded;
        let bad_tok = IpcRequest {
            request_id: "1".into(),
            client_id: "mira-mcp-server".into(),
            token: "wrong-token".into(),
            method: "daemon.status".into(),
            params: json!({}),
        };
        let r1 = ctx.handle_request(bad_tok).await;
        assert!(!r1.ok);
        assert!(r1.error.unwrap().contains("UNAUTHORIZED"));

        let priv_esc = IpcRequest {
            request_id: "2".into(),
            client_id: "mira-mcp-server".into(),
            token: "mira-local-dev-token".into(),
            method: "protection.pause".into(),
            params: json!({}),
        };
        let r2 = ctx.handle_request(priv_esc).await;
        assert!(!r2.ok);
        assert!(r2.error.unwrap().contains("missing capability scope"));
    }
}
