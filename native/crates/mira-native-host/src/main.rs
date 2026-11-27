use mira_ipc::{read_frame, write_frame, IpcRequest, IpcResponse};
use serde_json::{json, Value};
use std::io::{self, Read, Write};
use std::path::PathBuf;
use tokio::net::UnixStream;

const MAX_NM_BYTES: usize = 1024 * 1024;

pub fn read_native_message<R: Read>(reader: &mut R) -> io::Result<Option<Value>> {
    let mut len_bytes = [0u8; 4];
    match reader.read_exact(&mut len_bytes) {
        Ok(()) => {}
        Err(e) if e.kind() == io::ErrorKind::UnexpectedEof => return Ok(None),
        Err(e) => return Err(e),
    }
    let len = u32::from_ne_bytes(len_bytes) as usize;
    if len == 0 || len > MAX_NM_BYTES {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "invalid native messaging length"));
    }
    let mut buf = vec![0u8; len];
    reader.read_exact(&mut buf)?;
    let val: Value = serde_json::from_slice(&buf)
        .map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))?;
    Ok(Some(val))
}

pub fn write_native_message<W: Write>(writer: &mut W, val: &Value) -> io::Result<()> {
    let bytes = serde_json::to_vec(val)
        .map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))?;
    if bytes.len() > MAX_NM_BYTES {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "response exceeds 1 MiB"));
    }
    let len = (bytes.len() as u32).to_ne_bytes();
    writer.write_all(&len)?;
    writer.write_all(&bytes)?;
    writer.flush()?;
    Ok(())
}

async fn forward_to_daemon(sock_path: &PathBuf, token: &str, msg: Value) -> Value {
    let req_id = msg.get("request_id").and_then(|v| v.as_str()).unwrap_or("nm-1").to_string();
    let method = msg.get("method").and_then(|v| v.as_str()).unwrap_or("");
    let allowed = matches!(
        method,
        "daemon.status" | "trust.assess" | "trust.passport" | "software.check" | "knowledge.retrieve" | "assessment.execute"
    );
    if !allowed {
        return json!({ "request_id": req_id, "ok": false, "error": "DISALLOWED_NATIVE_HOST_METHOD" });
    }
    let params = msg.get("params").cloned().unwrap_or_else(|| json!({}));
    let ipc_req = IpcRequest {
        request_id: req_id.clone(),
        client_id: "mira-native-host".to_string(),
        token: token.to_string(),
        method: method.to_string(),
        params,
    };
    let mut stream = match UnixStream::connect(sock_path).await {
        Ok(s) => s,
        Err(e) => {
            return json!({ "request_id": req_id, "ok": false, "error": format!("DAEMON_UNAVAILABLE: {e}") });
        }
    };
    let payload = match serde_json::to_vec(&ipc_req) {
        Ok(p) => p,
        Err(e) => return json!({ "request_id": req_id, "ok": false, "error": e.to_string() }),
    };
    if let Err(e) = write_frame(&mut stream, &payload).await {
        return json!({ "request_id": req_id, "ok": false, "error": e.to_string() });
    }
    match read_frame(&mut stream).await {
        Ok(resp_bytes) => serde_json::from_slice::<IpcResponse>(&resp_bytes)
            .map(|r| serde_json::to_value(r).unwrap_or_else(|_| json!({ "ok": false })))
            .unwrap_or_else(|e| json!({ "request_id": req_id, "ok": false, "error": e.to_string() })),
        Err(e) => json!({ "request_id": req_id, "ok": false, "error": e.to_string() }),
    }
}

#[tokio::main]
async fn main() {
    let sock = std::env::var("MIRA_IPC_SOCKET")
        .map(PathBuf::from)
        .unwrap_or_else(|_| std::env::temp_dir().join("mira-daemon.sock"));
    let tok = std::env::var("MIRA_IPC_TOKEN").unwrap_or_else(|_| "mira-local-dev-token".to_string());

    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut reader = stdin.lock();
    let mut writer = stdout.lock();

    while let Ok(Some(msg)) = read_native_message(&mut reader) {
        let resp = forward_to_daemon(&sock, &tok, msg).await;
        if write_native_message(&mut writer, &resp).is_err() {
            break;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    #[test]
    fn native_messaging_length_prefix_roundtrip() {
        let mut buf = Vec::new();
        let msg = json!({ "request_id": "1", "method": "trust.assess", "params": { "scope": "https://target.local" } });
        write_native_message(&mut buf, &msg).unwrap();
        let mut cur = Cursor::new(buf);
        let decoded = read_native_message(&mut cur).unwrap().unwrap();
        assert_eq!(decoded["method"], "trust.assess");
    }
}
