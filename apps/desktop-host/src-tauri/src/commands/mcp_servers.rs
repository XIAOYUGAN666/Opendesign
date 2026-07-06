use crate::{
    domain::{
        mcp_server::{McpServerLogEntry, McpServerSnapshot, McpVisibleToolsSnapshot},
        plugin_catalog::PluginCatalogEntry,
    },
    services::{
        mcp_server_logs::{
            clear_mcp_server_logs as clear_mcp_server_log_buffer, list_mcp_server_logs,
        },
        mcp_server_runtime_registry::{
            install_mcp_server, list_registered_mcp_tools, refresh_mcp_server_health,
            set_registered_mcp_tool_visibility, start_registered_mcp_server_with_app,
            stop_registered_mcp_server_with_app,
        },
        plugin_catalog::list_plugins_from,
        rfem_runtime::default_rfem_package_dir,
    },
};

#[tauri::command]
pub async fn list_plugins() -> Result<Vec<PluginCatalogEntry>, String> {
    list_plugins_from(&default_rfem_package_dir()).map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn install_plugin(plugin_id: String) -> Result<McpServerSnapshot, String> {
    install_mcp_server(&plugin_id)
        .await
        .map_err(|error| error.to_string())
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
