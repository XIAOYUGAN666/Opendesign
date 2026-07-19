use crate::services::{
    mcp_server_runtime_registry::sync_agent_mcp_config_for_app,
    plugin_catalog::bootstrap_first_party_connector,
    process_supervisor::spawn_agent_server,
    rfem_runtime::{default_rfem_package_dir, RFEM_MCP_SERVER_ID},
};
use tauri::Manager;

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
    spawn_agent_server()
        .await
        .map_err(|error| error.to_string())
}
