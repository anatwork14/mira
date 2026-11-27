#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use mira_ipc::{read_frame, write_frame, IpcRequest, IpcResponse};
use serde_json::Value;
use std::path::PathBuf;
use tauri::{
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    Manager, WindowEvent,
};
use tokio::net::UnixStream;

fn daemon_socket_path() -> PathBuf {
    std::env::var("MIRA_IPC_SOCKET")
        .map(PathBuf::from)
        .unwrap_or_else(|_| std::env::temp_dir().join("mira-daemon.sock"))
}

fn daemon_ipc_token() -> String {
    std::env::var("MIRA_IPC_TOKEN").unwrap_or_else(|_| "mira-local-dev-token".to_string())
}

#[tauri::command]
async fn mira_ipc_call(method: String, params: Value) -> Result<Value, String> {
    let allowed = matches!(
        method.as_str(),
        "daemon.status"
            | "core.health"
            | "runtime.status"
            | "trust.assess"
            | "trust.passport"
            | "software.check"
            | "knowledge.retrieve"
            | "knowledge.graph"
            | "events.list"
            | "events.explain"
            | "assessment.execute"
            | "policy.simulate"
            | "protection.pause"
            | "protection.resume"
    );
    if !allowed {
        return Err(format!("Disallowed desktop IPC method: {method}"));
    }
    let req = IpcRequest {
        request_id: format!("desktop-{method}"),
        client_id: "mira-desktop".to_string(),
        token: daemon_ipc_token(),
        method,
        params,
    };
    let mut stream = UnixStream::connect(daemon_socket_path())
        .await
        .map_err(|e| format!("mira-daemon unreachable: {e}"))?;
    let payload = serde_json::to_vec(&req).map_err(|e| e.to_string())?;
    write_frame(&mut stream, &payload).await.map_err(|e| e.to_string())?;
    let resp_bytes = read_frame(&mut stream).await.map_err(|e| e.to_string())?;
    let resp: IpcResponse = serde_json::from_slice(&resp_bytes).map_err(|e| e.to_string())?;
    if !resp.ok {
        return Err(resp.error.unwrap_or_else(|| "daemon error".into()));
    }
    Ok(resp.result.unwrap_or(Value::Null))
}

#[tauri::command]
fn mira_desktop_info() -> Value {
    serde_json::json!({
        "product": "MIRA Desktop",
        "version": "0.9.0-desktop-preview",
        "transport": "tauri-uds-ipc",
        "socket_path": daemon_socket_path().to_string_lossy(),
    })
}

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            let show_i = MenuItem::with_id(app, "show", "Open Intelligence Hub", true, None::<&str>)?;
            let pause_i = MenuItem::with_id(app, "pause", "Pause Protection", true, None::<&str>)?;
            let resume_i = MenuItem::with_id(app, "resume", "Resume Protection", true, None::<&str>)?;
            let quit_i = MenuItem::with_id(app, "quit", "Quit MIRA Desktop", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show_i, &pause_i, &resume_i, &quit_i])?;

            TrayIconBuilder::new()
                .menu(&menu)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "show" => {
                        if let Some(w) = app.get_webview_window("main") {
                            let _ = w.show();
                            let _ = w.set_focus();
                        }
                    }
                    "pause" => {
                        tauri::async_runtime::spawn(async {
                            let _ = mira_ipc_call("protection.pause".into(), serde_json::json!({})).await;
                        });
                    }
                    "resume" => {
                        tauri::async_runtime::spawn(async {
                            let _ = mira_ipc_call("protection.resume".into(), serde_json::json!({})).await;
                        });
                    }
                    "quit" => app.exit(0),
                    _ => {}
                })
                .build(app)?;
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { api, .. } = event {
                // Keep daemon and background protection alive when closing window
                let _ = window.hide();
                api.prevent_close();
            }
        })
        .invoke_handler(tauri::generate_handler![mira_ipc_call, mira_desktop_info])
        .run(tauri::generate_context!())
        .expect("error running MIRA Desktop");
}
