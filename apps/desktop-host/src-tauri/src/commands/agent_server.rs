use crate::services::{
    config_store::default_mcp_server_config_path,
    process_supervisor::{spawn_agent_server, AgentServerRuntimePaths},
};

#[tauri::command]
pub async fn start_agent_server() -> Result<(), String> {
    let runtime_paths = AgentServerRuntimePaths {
        mcp_server_config_path: default_mcp_server_config_path(),
    };
    spawn_agent_server(runtime_paths)
        .await
        .map_err(|error| error.to_string())
}
