use super::{
    AgentServerConnection, AgentServerLifecycleSnapshot, AgentServerLifecycleState,
    AgentServerPublicError,
};
use crate::agent_server::ApiServerEndpoint;
use crate::api_server::{ApiServerLifecycleSnapshot, ApiServerLifecycleState};
use crate::plugins::manager::PluginManagerState;
use crate::skills::commands::SkillManagerState;
use std::sync::Arc;
use tauri::Emitter;

pub const AGENT_SERVER_LIFECYCLE_EVENT: &str = "agent-server-lifecycle";

#[tauri::command]
pub(crate) async fn retry_agent_server(
    app: tauri::AppHandle,
    state: tauri::State<'_, AgentServerLifecycleState>,
    api_server: tauri::State<'_, ApiServerLifecycleState>,
    plugins: tauri::State<'_, PluginManagerState>,
    skills: tauri::State<'_, SkillManagerState>,
) -> Result<AgentServerConnection, AgentServerPublicError> {
    let (endpoint, agent_token) = match api_server.snapshot().await {
        ApiServerLifecycleSnapshot::Ready { connection } => (
            ApiServerEndpoint::parse(connection.endpoint()).ok(),
            api_server.agent_access_token().ok().map(Into::into),
        ),
        _ => (None, None),
    };
    let connection = state.retry(Some(&app), endpoint, agent_token).await?;
    if let Ok(manager) = skills.manager() {
        if let Ok(pending) = manager.pending_uninstalls() {
            for (id, revision) in pending {
                let _ = manager.ack_uninstall(&id, revision);
            }
        }
    }
    if let Ok(client) = state.plugin_runtime_client().await {
        if let Ok(manager) = plugins.manager() {
            let event_app = app.clone();
            manager
                .configure_agent(
                    client,
                    Arc::new(move |hint| {
                        let _ = event_app.emit("plugin-lifecycle", hint);
                    }),
                )
                .await;
        }
    }
    Ok(connection)
}

#[tauri::command]
pub async fn get_agent_server_status(
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<AgentServerLifecycleSnapshot, AgentServerPublicError> {
    Ok(state.snapshot().await)
}
