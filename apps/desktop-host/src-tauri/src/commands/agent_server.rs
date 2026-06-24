use crate::services::{
    config_store::{default_capability_registry_path, default_tool_runtime_state_path},
    process_supervisor::{spawn_agent_server, AgentServerRuntimePaths},
};

#[tauri::command]
pub async fn start_agent_server() -> Result<(), String> {
    let runtime_paths = AgentServerRuntimePaths {
        capability_registry_path: default_capability_registry_path(),
        tool_runtime_state_path: default_tool_runtime_state_path(),
    };
    spawn_agent_server(runtime_paths)
        .await
        .map_err(|error| error.to_string())
}
