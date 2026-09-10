use super::{
    AgentServerConnection, AgentServerLifecycleSnapshot, AgentServerLifecycleState,
    AgentServerPublicError,
};
use crate::agent_server::ApiServerEndpoint;
use crate::api_server::{ApiServerLifecycleSnapshot, ApiServerLifecycleState};
use crate::project_migration::{MigrationTriggerOutcome, ProjectMigrationStartup};

pub const AGENT_SERVER_LIFECYCLE_EVENT: &str = "agent-server-lifecycle";

#[tauri::command]
pub(crate) async fn retry_agent_server(
    app: tauri::AppHandle,
    state: tauri::State<'_, AgentServerLifecycleState>,
    api_server: tauri::State<'_, ApiServerLifecycleState>,
    migration: tauri::State<'_, ProjectMigrationStartup>,
) -> Result<AgentServerConnection, AgentServerPublicError> {
    let (endpoint, agent_token) = match api_server.snapshot().await {
        ApiServerLifecycleSnapshot::Ready { connection } => (
            ApiServerEndpoint::parse(connection.endpoint()).ok(),
            api_server.agent_access_token().ok().map(Into::into),
        ),
        _ => (None, None),
    };
    let result = state.retry(Some(&app), endpoint, agent_token).await;
    if let Ok(connection) = result.as_ref() {
        if matches!(
            api_server.snapshot().await,
            ApiServerLifecycleSnapshot::Ready { .. }
        ) {
            let outcome = migration
                .retry_when_ready(
                    true,
                    Some(connection.agent_server_url.clone()),
                    state.migration_access_token().ok(),
                )
                .await;
            if matches!(
                outcome,
                MigrationTriggerOutcome::Failed(_) | MigrationTriggerOutcome::Cancelled
            ) {
                eprintln!("[project-migration][retry] trigger did not complete");
            }
        }
    }
    result
}

#[tauri::command]
pub async fn get_agent_server_status(
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<AgentServerLifecycleSnapshot, AgentServerPublicError> {
    Ok(state.snapshot().await)
}
