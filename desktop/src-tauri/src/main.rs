#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use mira_ipc::{read_frame, write_frame, IpcRequest, IpcResponse};
use serde_json::Value;
use std::net::TcpListener;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Mutex};
use tauri::{
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    Manager, State, WindowEvent,
};
use tokio::net::UnixStream;

struct RuntimeSupervisorState {
    core_url: Mutex<String>,
    children: Mutex<Vec<(String, Child)>>,
}

fn pick_free_port(preferred: u16) -> u16 {
    if TcpListener::bind(("127.0.0.1", preferred)).is_ok() {
        return preferred;
    }
    TcpListener::bind(("127.0.0.1", 0))
        .and_then(|l| l.local_addr())
        .map(|a| a.port())
        .unwrap_or(preferred)
}

fn mira_home_dir() -> PathBuf {
    std::env::var("HOME")
        .map(PathBuf::from)
        .unwrap_or_else(|_| std::env::temp_dir())
        .join(".mira")
}

fn daemon_socket_path() -> PathBuf {
    std::env::var("MIRA_IPC_SOCKET")
        .map(PathBuf::from)
        .unwrap_or_else(|_| mira_home_dir().join("mira-daemon.sock"))
}

fn daemon_ipc_token() -> String {
    std::env::var("MIRA_IPC_TOKEN").unwrap_or_else(|_| "mira-local-dev-token".to_string())
}

fn stop_all_children(state: &RuntimeSupervisorState) {
    if let Ok(mut guard) = state.children.lock() {
        for (_name, mut child) in guard.drain(..) {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
    let pid_file = mira_home_dir().join("mira-desktop.pid");
    let _ = std::fs::remove_file(pid_file);
}

fn start_bundled_sidecars(state: &RuntimeSupervisorState) {
    if std::env::var("MIRA_AUTO_START_SIDECARS").as_deref() == Ok("0") {
        return;
    }
    let Ok(exe) = std::env::current_exe() else { return };
    let Some(macos_dir) = exe.parent() else { return };
    let Some(contents_dir) = macos_dir.parent() else { return };
    let sidecars_dir = contents_dir.join("Resources").join("sidecars");
    if !sidecars_dir.exists() {
        return;
    }
    // Duplicate process prevention: if daemon socket already responds, skip spawning
    if std::os::unix::net::UnixStream::connect(daemon_socket_path()).is_ok() {
        return;
    }
    let home = mira_home_dir();
    let data_dir = home.join("data");
    let _ = std::fs::create_dir_all(&data_dir);
    let _ = std::fs::write(home.join("mira-desktop.pid"), std::process::id().to_string());

    let core_port = pick_free_port(8088);
    let core_url_str = format!("http://127.0.0.1:{core_port}");
    if let Ok(mut u) = state.core_url.lock() {
        *u = core_url_str.clone();
    }
    let _ = std::fs::write(home.join("core_url"), &core_url_str);

    let mut spawned: Vec<(String, Child)> = Vec::new();
    let e5_bin = sidecars_dir.join("mira-embedding-sidecar").join("mira-embedding-sidecar");
    let e5_port = pick_free_port(18090);
    if e5_bin.exists() {
        if let Ok(c) = Command::new(&e5_bin)
            .env("EMBED_HOST", "127.0.0.1")
            .env("EMBED_PORT", e5_port.to_string())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
        {
            spawned.push(("mira-embedding-sidecar".into(), c));
        }
    }

    let core_bin = sidecars_dir.join("mira-core-sidecar").join("mira-core-sidecar");
    if core_bin.exists() {
        if let Ok(c) = Command::new(&core_bin)
            .env("DASHBOARD_HOST", "127.0.0.1")
            .env("DASHBOARD_PORT", core_port.to_string())
            .env("MIRA_TELEMETRY_DB", data_dir.join("telemetry.db"))
            .env("MIRA_KNOWLEDGE_DB", data_dir.join("knowledge.db"))
            .env("MIRA_GOVERNANCE_DB", data_dir.join("governance.db"))
            .env("MIRA_EMBEDDING_ENDPOINT", format!("http://127.0.0.1:{e5_port}"))
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
        {
            spawned.push(("mira-core-sidecar".into(), c));
        }
    }

    let daemon_bin = macos_dir.join("mira-daemon");
    if daemon_bin.exists() {
        if let Ok(c) = Command::new(&daemon_bin)
            .env("MIRA_IPC_SOCKET", daemon_socket_path())
            .env("MIRA_IPC_TOKEN", daemon_ipc_token())
            .env("MIRA_CORE_URL", format!("http://127.0.0.1:{core_port}"))
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
        {
            spawned.push(("mira-daemon".into(), c));
        }
    }

    // Explicit consent gate: only start proxy sidecar if user explicitly opted in
    if std::env::var("MIRA_ENABLE_PROXY").as_deref() == Ok("1") {
        let proxy_bin = sidecars_dir.join("mira-proxy-sidecar").join("mira-proxy-sidecar");
        if proxy_bin.exists() {
            let proxy_port = pick_free_port(18080);
            if let Ok(c) = Command::new(&proxy_bin)
                .env("MIRA_PROXY_HOST", "127.0.0.1")
                .env("MIRA_PROXY_PORT", proxy_port.to_string())
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .spawn()
            {
                spawned.push(("mira-proxy-sidecar".into(), c));
            }
        }
    }

    if let Ok(mut guard) = state.children.lock() {
        guard.extend(spawned);
    }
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
fn mira_desktop_info(state: State<'_, Arc<RuntimeSupervisorState>>) -> Value {
    let core_url = state
        .core_url
        .lock()
        .map(|g| g.clone())
        .unwrap_or_else(|_| "http://127.0.0.1:8088".to_string());
    serde_json::json!({
        "product": "MIRA Desktop",
        "version": "0.9.0-desktop-preview",
        "transport": "tauri-uds-ipc",
        "socket_path": daemon_socket_path().to_string_lossy(),
        "core_url": core_url,
    })
}

#[tauri::command]
fn mira_runtime_lifecycle(action: String, state: State<'_, Arc<RuntimeSupervisorState>>) -> Value {
    match action.as_str() {
        "restart_core" => {
            stop_all_children(&state);
            start_bundled_sidecars(&state);
            serde_json::json!({ "status": "restarted" })
        }
        "shutdown" => {
            stop_all_children(&state);
            serde_json::json!({ "status": "stopped" })
        }
        _ => {
            let active: Vec<String> = state
                .children
                .lock()
                .map(|g| g.iter().map(|(n, _)| n.clone()).collect())
                .unwrap_or_default();
            serde_json::json!({ "status": "ok", "managed_children": active })
        }
    }
}

fn main() {
    let sup_state = Arc::new(RuntimeSupervisorState {
        core_url: Mutex::new("http://127.0.0.1:8088".to_string()),
        children: Mutex::new(Vec::new()),
    });
    let sup_setup = Arc::clone(&sup_state);
    let sup_quit = Arc::clone(&sup_state);
    let sup_sig = Arc::clone(&sup_state);
    let sup_exit = Arc::clone(&sup_state);

    let app = tauri::Builder::default()
        .manage(sup_state)
        .setup(move |app| {
            start_bundled_sidecars(&sup_setup);

            #[cfg(unix)]
            {
                let sup_unix = Arc::clone(&sup_sig);
                tauri::async_runtime::spawn(async move {
                    if let (Ok(mut sigterm), Ok(mut sigint)) = (
                        tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate()),
                        tokio::signal::unix::signal(tokio::signal::unix::SignalKind::interrupt()),
                    ) {
                        tokio::select! {
                            _ = sigterm.recv() => {}
                            _ = sigint.recv() => {}
                        }
                        stop_all_children(&sup_unix);
                        std::process::exit(0);
                    }
                });
            }

            let show_i = MenuItem::with_id(app, "show", "Open Intelligence Hub", true, None::<&str>)?;
            let pause_i = MenuItem::with_id(app, "pause", "Pause Protection", true, None::<&str>)?;
            let resume_i = MenuItem::with_id(app, "resume", "Resume Protection", true, None::<&str>)?;
            let quit_i = MenuItem::with_id(app, "quit", "Quit MIRA Desktop", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show_i, &pause_i, &resume_i, &quit_i])?;

            let sup_for_menu = Arc::clone(&sup_quit);
            TrayIconBuilder::new()
                .menu(&menu)
                .on_menu_event(move |app, event| match event.id.as_ref() {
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
                    "quit" => {
                        stop_all_children(&sup_for_menu);
                        app.exit(0);
                    }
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
        .invoke_handler(tauri::generate_handler![
            mira_ipc_call,
            mira_desktop_info,
            mira_runtime_lifecycle
        ])
        .build(tauri::generate_context!())
        .expect("error building MIRA Desktop");

    app.run(move |_app_handle, event| {
        if let tauri::RunEvent::Exit = event {
            stop_all_children(&sup_exit);
        }
    });
}
