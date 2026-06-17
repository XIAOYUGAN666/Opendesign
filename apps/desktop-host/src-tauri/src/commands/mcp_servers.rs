use crate::{
    domain::tool_manifest::ToolRegistrySnapshot,
    services::{
        config_store::default_tool_registry_path,
        port_allocator::default_rfem_mcp_port,
        process_supervisor::spawn_python_process,
        tool_registry_store::ToolRegistryStore,
    },
};

#[tauri::command]
pub async fn start_mcp_server(server_id: String) -> Result<ToolRegistrySnapshot, String> {
    if server_id != "dlubal-rfem" {
        return Err(format!("Unsupported MCP server: {server_id}"));
    }
    let port = default_rfem_mcp_port();
    spawn_python_process(
        "../../../packages/mcp-servers/dlubal-rfem",
        "server.py",
        ("OPENDESIGN_RFEM_MCP_PORT", port.to_string()),
    )
    .await
    .map_err(|error| error.to_string())?;

    let endpoint = format!("http://127.0.0.1:{port}/mcp");
    ToolRegistryStore::new(default_tool_registry_path())
        .register_rfem_running(endpoint)
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn stop_mcp_server(server_id: String) -> Result<ToolRegistrySnapshot, String> {
    if server_id != "dlubal-rfem" {
        return Err(format!("Unsupported MCP server: {server_id}"));
    }
    ToolRegistryStore::new(default_tool_registry_path())
        .read_or_default()
        .map_err(|error| error.to_string())
}
