use crate::{
    domain::tool_manifest::ToolRegistrySnapshot,
    services::{config_store::default_tool_registry_path, tool_registry_store::ToolRegistryStore},
};

#[tauri::command]
pub async fn get_tool_registry() -> Result<ToolRegistrySnapshot, String> {
    ToolRegistryStore::new(default_tool_registry_path())
        .read_or_default()
        .map_err(|error| error.to_string())
}
