use crate::services::{
    config_store::default_tool_registry_path,
    process_supervisor::spawn_agent_server,
};

#[tauri::command]
pub async fn start_agent_server() -> Result<(), String> {
    let registry_path = default_tool_registry_path().to_string_lossy().to_string();
    spawn_agent_server(registry_path)
        .await
        .map_err(|error| error.to_string())
}
