use crate::{
    domain::agent_server::{
        AgentServerConnection, AgentServerLifecycleSnapshot, AgentServerPublicError,
    },
    services::agent_server_lifecycle::AgentServerLifecycleState,
};

pub use crate::services::agent_server_lifecycle::AGENT_SERVER_LIFECYCLE_EVENT;

#[tauri::command]
pub async fn start_agent_server(
    app: tauri::AppHandle,
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<AgentServerConnection, AgentServerPublicError> {
    state.start(Some(&app)).await
}

#[tauri::command]
pub async fn get_agent_server_status(
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<AgentServerLifecycleSnapshot, AgentServerPublicError> {
    Ok(state.snapshot().await)
}

#[tauri::command]
pub async fn stop_agent_server(
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<(), AgentServerPublicError> {
    state.stop_owned().await
}
