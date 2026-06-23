use anyhow::Result;

use crate::{
    domain::{tool_manifest::ToolRegistrySnapshot, tool_runtime_state::ToolRuntimeStateSnapshot},
    services::{
        config_store::{default_tool_registry_path, default_tool_runtime_state_path},
        tool_registry_store::ToolRegistryStore,
        tool_runtime_state_store::ToolRuntimeStateStore,
    },
};

#[tauri::command]
pub async fn get_tool_runtime_state() -> Result<ToolRuntimeStateSnapshot, String> {
    let registry_store = ToolRegistryStore::new(default_tool_registry_path());
    let runtime_store = ToolRuntimeStateStore::new(default_tool_runtime_state_path());
    runtime_state_from_stores(&registry_store, &runtime_store).map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn set_runtime_tool_enabled(
    provider_id: String,
    tool_name: String,
    enabled: bool,
) -> Result<ToolRuntimeStateSnapshot, String> {
    let registry_store = ToolRegistryStore::new(default_tool_registry_path());
    let runtime_store = ToolRuntimeStateStore::new(default_tool_runtime_state_path());
    set_runtime_tool_enabled_in_stores(
        &registry_store,
        &runtime_store,
        &provider_id,
        &tool_name,
        enabled,
    )
    .map_err(|error| error.to_string())
}

pub fn runtime_state_from_stores(
    registry_store: &ToolRegistryStore,
    runtime_store: &ToolRuntimeStateStore,
) -> Result<ToolRuntimeStateSnapshot> {
    let registry = registry_store.read_or_default()?;
    runtime_state_from_snapshot(&registry, runtime_store)
}

pub fn set_runtime_tool_enabled_in_stores(
    registry_store: &ToolRegistryStore,
    runtime_store: &ToolRuntimeStateStore,
    provider_id: &str,
    tool_name: &str,
    enabled: bool,
) -> Result<ToolRuntimeStateSnapshot> {
    runtime_state_from_stores(registry_store, runtime_store)?;
    runtime_store.set_tool_enabled(provider_id, tool_name, enabled)
}

pub fn runtime_state_from_snapshot(
    registry: &ToolRegistrySnapshot,
    runtime_store: &ToolRuntimeStateStore,
) -> Result<ToolRuntimeStateSnapshot> {
    runtime_store.read_or_project_from_registry(registry)
}
