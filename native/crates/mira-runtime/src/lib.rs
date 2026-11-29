use reqwest::Client;
use serde_json::{json, Value};
use std::time::Duration;
use thiserror::Error;

#[derive(Debug, Error)]
pub enum CoreError {
    #[error("MIRA Core unreachable: {0}")]
    Unreachable(#[from] reqwest::Error),
    #[error("MIRA Core returned HTTP {0}: {1}")]
    Http(u16, String),
}

#[derive(Clone)]
pub struct CoreAdapter {
    base_url: String,
    client: Client,
    admin_token: Option<String>,
}

impl CoreAdapter {
    pub fn new(base_url: impl Into<String>, admin_token: Option<String>) -> Self {
        let client = Client::builder()
            .timeout(Duration::from_secs(5))
            .build()
            .expect("reqwest client");
        Self {
            base_url: base_url.into().trim_end_matches('/').to_string(),
            client,
            admin_token,
        }
    }

    pub fn base_url(&self) -> &str {
        &self.base_url
    }

    async fn get_json(&self, path: &str) -> Result<Value, CoreError> {
        let url = format!("{}{}", self.base_url, path);
        let res = self.client.get(&url).send().await?;
        let status = res.status();
        let text = res.text().await.unwrap_or_default();
        if !status.is_success() {
            return Err(CoreError::Http(status.as_u16(), text));
        }
        Ok(serde_json::from_str(&text).unwrap_or_else(|_| json!({ "raw": text })))
    }

    async fn post_json(&self, path: &str, body: Value, use_admin: bool) -> Result<Value, CoreError> {
        let url = format!("{}{}", self.base_url, path);
        let mut req = self.client.post(&url).json(&body);
        if use_admin {
            if let Some(tok) = &self.admin_token {
                req = req.header("X-MIRA-Admin-Token", tok);
            }
        }
        let res = req.send().await?;
        let status = res.status();
        let text = res.text().await.unwrap_or_default();
        if !status.is_success() {
            return Err(CoreError::Http(status.as_u16(), text));
        }
        Ok(serde_json::from_str(&text).unwrap_or_else(|_| json!({ "raw": text })))
    }

    pub async fn knowledge_health(&self) -> Result<Value, CoreError> {
        self.get_json("/api/knowledge/health").await
    }

    pub async fn overview(&self) -> Result<Value, CoreError> {
        self.get_json("/api/overview").await
    }

    pub async fn runtime_metrics(&self) -> Result<Value, CoreError> {
        self.get_json("/api/metrics/runtime").await
    }

    pub async fn model_metrics(&self) -> Result<Value, CoreError> {
        self.get_json("/api/metrics/models").await
    }

    pub async fn software_catalog(&self, q: &str) -> Result<Value, CoreError> {
        let encoded = q.replace(' ', "%20");
        self.get_json(&format!("/api/software?q={encoded}")).await
    }

    pub async fn knowledge_graph(&self, q: &str) -> Result<Value, CoreError> {
        let encoded = q.replace(' ', "%20");
        self.get_json(&format!("/api/knowledge/graph?q={encoded}&max_nodes=35")).await
    }

    pub async fn list_events(&self, limit: u32) -> Result<Value, CoreError> {
        self.get_json(&format!("/api/activity?limit={limit}")).await
    }

    pub async fn explain_event(&self, event_id: &str) -> Result<Value, CoreError> {
        self.get_json(&format!("/api/events/{event_id}")).await
    }

    pub async fn trust_calc(&self, scope: &str) -> Result<Value, CoreError> {
        self.post_json("/api/lab/trust-calc", json!({ "scope": scope }), false).await
    }

    pub async fn assess_action(&self, url: &str, method: &str, body_text: &str) -> Result<Value, CoreError> {
        self.post_json(
            "/api/lab/assess",
            json!({
                "url": url,
                "http_method": method,
                "direction": "REQUEST",
                "body_text": body_text,
            }),
            false,
        )
        .await
    }

    pub async fn adaptive_retrieve(&self, query: &str, entity_id: Option<&str>) -> Result<Value, CoreError> {
        self.post_json(
            "/api/knowledge/adaptive",
            json!({
                "query": query,
                "entity_id": entity_id,
                "top_k": 8,
            }),
            false,
        )
        .await
    }

    pub async fn simulate_policy(&self, denylisted_hosts: Vec<String>) -> Result<Value, CoreError> {
        self.post_json(
            "/api/policy/simulate",
            json!({ "denylisted_hosts": denylisted_hosts }),
            false,
        )
        .await
    }

    pub async fn revoke_agent_task(&self, task_id: &str) -> Result<Value, CoreError> {
        self.post_json(&format!("/api/tasks/{task_id}/revoke"), json!({}), true).await
    }
}
