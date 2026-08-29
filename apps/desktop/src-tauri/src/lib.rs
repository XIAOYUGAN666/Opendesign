pub mod commands;
pub mod domain;
pub mod infrastructure;
pub mod services;

use commands::{
    agent_server::start_agent_server,
    mcp_servers::{
        clear_mcp_server_logs, get_mcp_server_logs, install_plugin, list_mcp_tools, list_plugins,
        refresh_mcp_health, set_mcp_tool_visibility, start_mcp_server, stop_mcp_server,
        uninstall_plugin,
    },
};

pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            start_agent_server,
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
        .run(tauri::generate_context!())
        .expect("failed to run OpenDesign Agent Host");
}
