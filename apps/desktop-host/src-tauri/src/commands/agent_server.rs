use crate::services::process_supervisor::spawn_agent_server;

#[tauri::command]
pub async fn start_agent_server() -> Result<(), String> {
    spawn_agent_server()
        .await
        .map_err(|error| error.to_string())
}
