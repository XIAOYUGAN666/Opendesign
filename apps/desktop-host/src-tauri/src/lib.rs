pub mod commands;
pub mod domain;
pub mod services;

use commands::{
    agent_server::start_agent_server,
    mcp_servers::{start_mcp_server, stop_mcp_server},
    permissions::resume_interrupt,
    tool_registry::get_tool_registry,
};

pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            start_agent_server,
            start_mcp_server,
            stop_mcp_server,
            get_tool_registry,
            resume_interrupt
        ])
        .run(tauri::generate_context!())
        .expect("failed to run OpenDesign Agent Host");
}
