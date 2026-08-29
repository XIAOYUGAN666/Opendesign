use std::sync::OnceLock;

use crate::infrastructure::agent_server_launcher_config::load_agent_server_launcher_config;
use crate::services::{
    agent_server_lifecycle::AgentServerLifecycleState,
    mcp_server_runtime_registry::sync_agent_mcp_config_for_app,
    plugin_catalog::bootstrap_first_party_connector,
    rfem_runtime::{default_rfem_package_dir, RFEM_MCP_SERVER_ID},
};
use tauri::Manager;

static AGENT_SERVER_LIFECYCLE: OnceLock<AgentServerLifecycleState> = OnceLock::new();

#[tauri::command]
pub async fn start_agent_server(app: tauri::AppHandle) -> Result<(), String> {
    let app_data_dir = app
        .path()
        .app_data_dir()
        .map_err(|error| error.to_string())?;
    bootstrap_first_party_connector(
        &app_data_dir,
        &default_rfem_package_dir(),
        RFEM_MCP_SERVER_ID,
    )
    .map_err(|error| error.to_string())?;
    sync_agent_mcp_config_for_app(&app).map_err(|error| error.to_string())?;
    let lifecycle = if let Some(lifecycle) = AGENT_SERVER_LIFECYCLE.get() {
        lifecycle
    } else {
        let config = load_agent_server_launcher_config().map_err(|error| error.to_string())?;
        let _ = AGENT_SERVER_LIFECYCLE.set(AgentServerLifecycleState::new(config));
        AGENT_SERVER_LIFECYCLE
            .get()
            .expect("Agent Server lifecycle was initialized")
    };
    lifecycle
        .start(Some(&app))
        .await
        .map(|_| ())
        .map_err(|error| error.to_string())
}
