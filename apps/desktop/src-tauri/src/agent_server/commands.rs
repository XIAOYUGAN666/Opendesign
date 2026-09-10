use super::{
    AgentServerConnection, AgentServerLifecycleSnapshot, AgentServerLifecycleState,
    AgentServerPublicError,
};
use crate::agent_server::ApiServerEndpoint;
use crate::api_server::{ApiServerLifecycleSnapshot, ApiServerLifecycleState};

pub const AGENT_SERVER_LIFECYCLE_EVENT: &str = "agent-server-lifecycle";

#[tauri::command]
pub(crate) async fn retry_agent_server(
    app: tauri::AppHandle,
    state: tauri::State<'_, AgentServerLifecycleState>,
    api_server: tauri::State<'_, ApiServerLifecycleState>,
) -> Result<AgentServerConnection, AgentServerPublicError> {
    let (endpoint, agent_token) = match api_server.snapshot().await {
        ApiServerLifecycleSnapshot::Ready { connection } => (
            ApiServerEndpoint::parse(connection.endpoint()).ok(),
            api_server.agent_access_token().ok().map(Into::into),
        ),
        _ => (None, None),
    };
    state.retry(Some(&app), endpoint, agent_token).await
}

#[tauri::command]
pub async fn get_agent_server_status(
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<AgentServerLifecycleSnapshot, AgentServerPublicError> {
    Ok(state.snapshot().await)
}
