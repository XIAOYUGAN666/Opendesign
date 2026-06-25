pub mod commands;
pub mod domain;
pub mod services;

use commands::{
    agent_server::start_agent_server,
    capabilities::get_capability_registry,
    mcp_servers::{
        install_plugin, list_plugins, refresh_mcp_health, start_mcp_server, stop_mcp_server,
    },
    providers::{install_provider, refresh_provider_health, start_provider, stop_provider},
    tool_history::list_recent_tool_calls,
    tool_runtime_state::{get_tool_runtime_state, set_runtime_tool_enabled},
};

pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            start_agent_server,
            install_plugin,
            list_plugins,
            start_mcp_server,
            stop_mcp_server,
            refresh_mcp_health,
            install_provider,
            start_provider,
            stop_provider,
            refresh_provider_health,
            get_capability_registry,
            get_tool_runtime_state,
            set_runtime_tool_enabled,
            list_recent_tool_calls
        ])
        .run(tauri::generate_context!())
        .expect("failed to run OpenDesign Agent Host");
}
