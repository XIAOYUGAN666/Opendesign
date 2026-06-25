use anyhow::Result;

use crate::{
    domain::tool_runtime_state::ToolRuntimeStateSnapshot,
    services::{
        config_store::default_tool_runtime_state_path,
        tool_runtime_state_store::ToolRuntimeStateStore,
    },
};

#[tauri::command]
pub async fn get_tool_runtime_state() -> Result<ToolRuntimeStateSnapshot, String> {
    ToolRuntimeStateStore::new(default_tool_runtime_state_path())
        .read_or_default()
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn set_runtime_tool_enabled(
    provider_id: String,
    tool_name: String,
    enabled: bool,
) -> Result<ToolRuntimeStateSnapshot, String> {
    ToolRuntimeStateStore::new(default_tool_runtime_state_path())
        .set_runtime_tool_enabled(&provider_id, &tool_name, enabled)
        .map_err(|error| error.to_string())
}

pub fn runtime_state_from_store(
    runtime_store: &ToolRuntimeStateStore,
) -> Result<ToolRuntimeStateSnapshot> {
    runtime_store.read_or_default()
}

pub fn set_runtime_tool_enabled_in_store(
    runtime_store: &ToolRuntimeStateStore,
    provider_id: &str,
    tool_name: &str,
    enabled: bool,
) -> Result<ToolRuntimeStateSnapshot> {
    runtime_store.read_or_default()?;
    runtime_store.set_runtime_tool_enabled(provider_id, tool_name, enabled)
}
