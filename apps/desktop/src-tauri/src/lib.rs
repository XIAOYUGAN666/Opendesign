pub mod commands;
pub mod domain;
pub mod infrastructure;
pub mod services;

use commands::{
    agent_server::{get_agent_server_status, start_agent_server, stop_agent_server},
    mcp_servers::{
        clear_mcp_server_logs, get_mcp_server_logs, install_plugin, list_mcp_tools, list_plugins,
        refresh_mcp_health, set_mcp_tool_visibility, start_mcp_server, stop_mcp_server,
        uninstall_plugin,
    },
};
use infrastructure::agent_server_launcher_config::load_agent_server_launcher_config;
use services::agent_server_lifecycle::AgentServerLifecycleState;
use tauri::Manager;

fn cleanup_agent_server_on_exit(app: &tauri::AppHandle) {
    let lifecycle = app.state::<AgentServerLifecycleState>();
    let _ = tauri::async_runtime::block_on(lifecycle.stop_owned_for_exit());
}

pub fn run() {
    let config = load_agent_server_launcher_config();
    let app = tauri::Builder::default()
        .manage(AgentServerLifecycleState::from_launcher_result(config))
        .invoke_handler(tauri::generate_handler![
            start_agent_server,
            get_agent_server_status,
            stop_agent_server,
            install_plugin,
            uninstall_plugin,
            list_plugins,
            start_mcp_server,
            stop_mcp_server,
            refresh_mcp_health,
            list_mcp_tools,
            set_mcp_tool_visibility,
            get_mcp_server_logs,
            clear_mcp_server_logs
        ])
        .build(tauri::generate_context!())
        .expect("failed to build OpenDesign Agent Host");

    app.run(|app, event| {
        if matches!(event, tauri::RunEvent::Exit) {
            cleanup_agent_server_on_exit(app);
        }
    });
}
