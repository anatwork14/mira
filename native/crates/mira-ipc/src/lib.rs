use mira_contracts::CapabilityScope;
use serde::{Deserialize, Serialize};
use thiserror::Error;
use tokio::io::{AsyncRead, AsyncReadExt, AsyncWrite, AsyncWriteExt};

pub const MAX_IPC_FRAME_BYTES: usize = 1024 * 1024; // 1 MiB bounded frame

#[derive(Debug, Error)]
pub enum IpcError {
    #[error("frame exceeds maximum size ({0} bytes)")]
    FrameTooLarge(usize),
    #[error("io error: {0}")]
    Io(#[from] std::io::Error),
    #[error("json error: {0}")]
    Json(#[from] serde_json::Error),
    #[error("unauthorized: {0}")]
    Unauthorized(String),
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct IpcRequest {
    pub request_id: String,
    pub client_id: String,
    pub token: String,
    pub method: String,
    #[serde(default)]
    pub params: serde_json::Value,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct IpcResponse {
    pub request_id: String,
    pub ok: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub result: Option<serde_json::Value>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub error: Option<String>,
}

impl IpcResponse {
    pub fn ok(request_id: impl Into<String>, result: serde_json::Value) -> Self {
        Self {
            request_id: request_id.into(),
            ok: true,
            result: Some(result),
            error: None,
        }
    }

    pub fn err(request_id: impl Into<String>, msg: impl Into<String>) -> Self {
        Self {
            request_id: request_id.into(),
            ok: false,
            result: None,
            error: Some(msg.into()),
        }
    }
}

pub fn required_scope_for_method(method: &str) -> Option<CapabilityScope> {
    match method {
        "daemon.status" | "core.health" | "runtime.status" | "proxy.status" => Some(CapabilityScope::KnowledgeRead),
        "trust.assess" | "trust.passport" | "software.check" => Some(CapabilityScope::TrustRead),
        "knowledge.retrieve" | "knowledge.graph" | "events.explain" | "receipt.verify" => Some(CapabilityScope::KnowledgeRead),
        "events.list" => Some(CapabilityScope::EventsRead),
        "assessment.execute" | "policy.simulate" => Some(CapabilityScope::AssessmentExecute),
        "browser.rules.get" => Some(CapabilityScope::BrowserRulesRead),
        "protection.pause" | "protection.resume" => Some(CapabilityScope::RuntimeManage),
        "agent.revoke" => Some(CapabilityScope::AgentRevoke),
        _ => None,
    }
}

pub async fn write_frame<W: AsyncWrite + Unpin>(writer: &mut W, payload: &[u8]) -> Result<(), IpcError> {
    if payload.len() > MAX_IPC_FRAME_BYTES {
        return Err(IpcError::FrameTooLarge(payload.len()));
    }
    let len = (payload.len() as u32).to_be_bytes();
    writer.write_all(&len).await?;
    writer.write_all(payload).await?;
    writer.flush().await?;
    Ok(())
}

pub async fn read_frame<R: AsyncRead + Unpin>(reader: &mut R) -> Result<Vec<u8>, IpcError> {
    let mut len_buf = [0u8; 4];
    reader.read_exact(&mut len_buf).await?;
    let len = u32::from_be_bytes(len_buf) as usize;
    if len > MAX_IPC_FRAME_BYTES {
        return Err(IpcError::FrameTooLarge(len));
    }
    let mut buf = vec![0u8; len];
    reader.read_exact(&mut buf).await?;
    Ok(buf)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn roundtrip_bounded_frame() {
        let (mut tx, mut rx) = tokio::io::duplex(4096);
        let req = IpcRequest {
            request_id: "r1".into(),
            client_id: "desktop".into(),
            token: "tok".into(),
            method: "daemon.status".into(),
            params: serde_json::json!({}),
        };
        let bytes = serde_json::to_vec(&req).unwrap();
        write_frame(&mut tx, &bytes).await.unwrap();
        let read = read_frame(&mut rx).await.unwrap();
        let decoded: IpcRequest = serde_json::from_slice(&read).unwrap();
        assert_eq!(decoded.method, "daemon.status");
    }

    #[tokio::test]
    async fn rejects_oversized_frame() {
        let (mut tx, _rx) = tokio::io::duplex(64);
        let big = vec![0u8; MAX_IPC_FRAME_BYTES + 1];
        let err = write_frame(&mut tx, &big).await.unwrap_err();
        assert!(matches!(err, IpcError::FrameTooLarge(_)));
    }
}
