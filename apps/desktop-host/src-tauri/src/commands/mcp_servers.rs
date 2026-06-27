use crate::{
    domain::{mcp_server::McpServerSnapshot, plugin_catalog::PluginCatalogEntry},
    services::{
        mcp_server_runtime_registry::{
            install_mcp_server, refresh_mcp_server_health, start_registered_mcp_server,
            stop_registered_mcp_server,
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
pub async fn start_mcp_server(server_id: String) -> Result<McpServerSnapshot, String> {
    start_registered_mcp_server(&server_id)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn stop_mcp_server(server_id: String) -> Result<McpServerSnapshot, String> {
    stop_registered_mcp_server(&server_id)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn refresh_mcp_health(server_id: String) -> Result<McpServerSnapshot, String> {
    refresh_mcp_server_health(&server_id)
        .await
        .map_err(|error| error.to_string())
}
