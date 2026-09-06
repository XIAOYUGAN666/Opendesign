use super::{
    AgentServerConnection, AgentServerLifecycleSnapshot, AgentServerLifecycleState,
    AgentServerPublicError,
};

pub const AGENT_SERVER_LIFECYCLE_EVENT: &str = "agent-server-lifecycle";

#[tauri::command]
pub async fn retry_agent_server(
    app: tauri::AppHandle,
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<AgentServerConnection, AgentServerPublicError> {
    state.retry(Some(&app)).await
}

#[tauri::command]
pub async fn get_agent_server_status(
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<AgentServerLifecycleSnapshot, AgentServerPublicError> {
    Ok(state.snapshot().await)
}
