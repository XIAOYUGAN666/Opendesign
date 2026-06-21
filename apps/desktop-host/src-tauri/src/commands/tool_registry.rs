use crate::{
    domain::tool_manifest::{ToolCallHistoryRecord, ToolRegistrySnapshot},
    services::{
        config_store::{default_tool_history_path, default_tool_registry_path},
        tool_history_store::ToolHistoryStore,
        tool_registry_store::ToolRegistryStore,
    },
};

#[tauri::command]
pub async fn get_tool_registry() -> Result<ToolRegistrySnapshot, String> {
    ToolRegistryStore::new(default_tool_registry_path())
        .read_or_default()
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn set_mcp_tool_enabled(
    provider_id: String,
    tool_name: String,
    enabled: bool,
) -> Result<ToolRegistrySnapshot, String> {
    ToolRegistryStore::new(default_tool_registry_path())
        .set_tool_enabled(&provider_id, &tool_name, enabled)
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn list_recent_tool_calls(
    limit: Option<usize>,
) -> Result<Vec<ToolCallHistoryRecord>, String> {
    ToolHistoryStore::new(default_tool_history_path())
        .read_recent(limit.unwrap_or(100))
        .map_err(|error| error.to_string())
}
