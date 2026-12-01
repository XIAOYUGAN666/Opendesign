use super::super::{api::ApiServerLifecycleState, lifecycle};
use super::{
    AgentServerConnection, AgentServerLifecycleSnapshot, AgentServerLifecycleState,
    AgentServerPublicError,
};

pub const AGENT_SERVER_LIFECYCLE_EVENT: &str = "agent-server-lifecycle";

#[tauri::command]
pub(crate) async fn retry_agent_server(
    app: tauri::AppHandle,
    state: tauri::State<'_, AgentServerLifecycleState>,
    api_server: tauri::State<'_, ApiServerLifecycleState>,
) -> Result<AgentServerConnection, AgentServerPublicError> {
    lifecycle::retry_agent(&app, &state, &api_server).await
}

#[tauri::command]
pub async fn get_agent_server_status(
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<AgentServerLifecycleSnapshot, AgentServerPublicError> {
    Ok(state.snapshot().await)
}
