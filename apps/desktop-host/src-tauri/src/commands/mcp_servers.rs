use crate::{
    domain::{
        mcp_server::{
            McpServerLogEntry, McpServerSnapshot, McpServerUninstallResult, McpVisibleToolsSnapshot,
        },
        plugin_catalog::PluginCatalogEntry,
    },
    services::{
        agent_mcp_config::remove_agent_mcp_connection,
        connector_instance_registry::remove_connector_instance_id,
        mcp_server_logs::{
            clear_mcp_server_logs as clear_mcp_server_log_buffer, list_mcp_server_logs,
        },
        mcp_server_runtime_registry::{
            install_registered_mcp_server_with_app, list_registered_mcp_tools,
            refresh_mcp_server_health, set_registered_mcp_tool_visibility,
            start_registered_mcp_server_with_app, stop_registered_mcp_server_with_app,
        },
        plugin_catalog::list_plugins_from_with_registry,
        process_supervisor::default_agent_server_cwd,
        rfem_runtime::{default_rfem_package_dir, RFEM_MCP_SERVER_ID},
    },
};
use tauri::Manager;

#[tauri::command]
pub async fn list_plugins(app: tauri::AppHandle) -> Result<Vec<PluginCatalogEntry>, String> {
    let app_data_dir = app
        .path()
        .app_data_dir()
        .map_err(|error| error.to_string())?;
    list_plugins_from_with_registry(&default_rfem_package_dir(), &app_data_dir)
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn install_plugin(
    app: tauri::AppHandle,
    plugin_id: String,
) -> Result<McpServerSnapshot, String> {
    install_registered_mcp_server_with_app(&plugin_id, app)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn uninstall_plugin(
    app: tauri::AppHandle,
    server_id: String,
) -> Result<McpServerUninstallResult, String> {
    let app_data_dir = app
        .path()
        .app_data_dir()
        .map_err(|error| error.to_string())?;
    let connector_instance_id =
        crate::services::connector_instance_registry::load_connector_instance_registry(
            &app_data_dir,
        )
        .map_err(|error| error.to_string())?
        .instances
        .get(&server_id)
        .cloned()
        .ok_or_else(|| "MCP connector is not installed".to_string())?;
    stop_registered_mcp_server_with_app(&server_id, Some(app.clone()))
        .await
        .map_err(|error| error.to_string())?;
    if server_id == RFEM_MCP_SERVER_ID {
        remove_agent_mcp_connection(
            &default_agent_server_cwd().join(".mcp.json"),
            &connector_instance_id,
        )
        .map_err(|error| error.to_string())?;
    }
    remove_connector_instance_id(&app_data_dir, &server_id).map_err(|error| error.to_string())?;
    Ok(McpServerUninstallResult {
        server_id,
        connector_instance_id,
    })
}

#[tauri::command]
pub async fn start_mcp_server(
    app: tauri::AppHandle,
    server_id: String,
) -> Result<McpServerSnapshot, String> {
    start_registered_mcp_server_with_app(&server_id, Some(app))
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn stop_mcp_server(
    app: tauri::AppHandle,
    server_id: String,
) -> Result<McpServerSnapshot, String> {
    stop_registered_mcp_server_with_app(&server_id, Some(app))
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn refresh_mcp_health(server_id: String) -> Result<McpServerSnapshot, String> {
    refresh_mcp_server_health(&server_id)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn list_mcp_tools(server_id: String) -> Result<McpVisibleToolsSnapshot, String> {
    list_registered_mcp_tools(&server_id)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn set_mcp_tool_visibility(
    server_id: String,
    tool_name: String,
    enabled: bool,
) -> Result<McpVisibleToolsSnapshot, String> {
    set_registered_mcp_tool_visibility(&server_id, &tool_name, enabled)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn get_mcp_server_logs(server_id: String) -> Result<Vec<McpServerLogEntry>, String> {
    Ok(list_mcp_server_logs(&server_id))
}

#[tauri::command]
pub async fn clear_mcp_server_logs(server_id: String) -> Result<(), String> {
    clear_mcp_server_log_buffer(&server_id);
    Ok(())
}
