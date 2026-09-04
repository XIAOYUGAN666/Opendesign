pub mod agent_server;

use agent_server::{
    commands::{get_agent_server_status, start_agent_server},
    AgentServerLifecycleState,
};
use tauri::Manager;

fn cleanup_agent_server_on_exit(app: &tauri::AppHandle) {
    let lifecycle = app.state::<AgentServerLifecycleState>();
    if let Err(error) = tauri::async_runtime::block_on(lifecycle.shutdown_for_exit()) {
        eprintln!("[agent-server][shutdown] {error}");
    }
}

pub fn run() {
    let app = tauri::Builder::default()
        .manage(AgentServerLifecycleState::new())
        .invoke_handler(tauri::generate_handler![
            start_agent_server,
            get_agent_server_status
        ])
        .build(tauri::generate_context!())
        .expect("failed to build OpenDesign");

    app.run(|app, event| {
        if matches!(event, tauri::RunEvent::Exit) {
            cleanup_agent_server_on_exit(app);
        }
    });
}
