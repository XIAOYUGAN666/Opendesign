use std::{sync::Arc, time::Duration};

use anyhow::Result;

use crate::{
    domain::{plugin_catalog::PluginCatalogEntry, tool_manifest::ToolRegistrySnapshot},
    services::{
        config_store::default_tool_registry_path,
        plugin_catalog::list_plugins_from,
        provider_runtime_registry::ProviderRuntimeRegistry,
        rfem_runtime::{default_rfem_package_dir, RfemProviderRuntimeAdapter, RfemRuntime},
        tool_registry_store::ToolRegistryStore,
        tool_runtime_state_store::ToolRuntimeStateStore,
    },
};

use super::providers::{
    install_provider_with_registry, require_installed_provider as require_installed,
    start_provider_with_registry, sync_runtime_state_with_store as sync_runtime_state,
};

pub use crate::services::rfem_runtime::RFEM_PROVIDER_ID;

#[tauri::command]
pub async fn list_plugins() -> Result<Vec<PluginCatalogEntry>, String> {
    list_plugins_from(
        &ToolRegistryStore::new(default_tool_registry_path()),
        &default_rfem_package_dir(),
    )
    .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn list_mcp_servers() -> Result<ToolRegistrySnapshot, String> {
    ToolRegistryStore::new(default_tool_registry_path())
        .read_or_default()
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn install_plugin(plugin_id: String) -> Result<ToolRegistrySnapshot, String> {
    super::providers::install_provider(plugin_id).await
}

#[tauri::command]
pub async fn start_mcp_server(server_id: String) -> Result<ToolRegistrySnapshot, String> {
    super::providers::start_provider(server_id).await
}

#[tauri::command]
pub async fn stop_mcp_server(server_id: String) -> Result<ToolRegistrySnapshot, String> {
    super::providers::stop_provider(server_id).await
}

#[tauri::command]
pub async fn refresh_mcp_health(server_id: String) -> Result<ToolRegistrySnapshot, String> {
    super::providers::refresh_provider_health(server_id).await
}

pub async fn start_mcp_server_with_runtime(
    server_id: &str,
    runtime: &RfemRuntime,
    store: &ToolRegistryStore,
    port: u16,
    readiness_timeout: Duration,
) -> Result<ToolRegistrySnapshot> {
    start_mcp_server_with_optional_runtime_state(
        server_id,
        runtime,
        store,
        None,
        port,
        readiness_timeout,
    )
    .await
}

pub async fn start_mcp_server_with_runtime_state(
    server_id: &str,
    runtime: &RfemRuntime,
    store: &ToolRegistryStore,
    runtime_store: &ToolRuntimeStateStore,
    port: u16,
    readiness_timeout: Duration,
) -> Result<ToolRegistrySnapshot> {
    start_mcp_server_with_optional_runtime_state(
        server_id,
        runtime,
        store,
        Some(runtime_store),
        port,
        readiness_timeout,
    )
    .await
}

async fn start_mcp_server_with_optional_runtime_state(
    server_id: &str,
    runtime: &RfemRuntime,
    store: &ToolRegistryStore,
    runtime_store: Option<&ToolRuntimeStateStore>,
    port: u16,
    readiness_timeout: Duration,
) -> Result<ToolRegistrySnapshot> {
    let mut registry = ProviderRuntimeRegistry::new();
    registry.register(Arc::new(RfemProviderRuntimeAdapter::from_runtime(
        runtime.clone(),
        port,
    )))?;
    install_provider_with_registry(server_id, &registry, store, None, false).await?;
    start_provider_with_registry(
        server_id,
        &registry,
        store,
        runtime_store,
        readiness_timeout,
    )
    .await
}

pub fn sync_runtime_state_with_store(
    snapshot: ToolRegistrySnapshot,
    runtime_store: &ToolRuntimeStateStore,
) -> Result<ToolRegistrySnapshot> {
    sync_runtime_state(snapshot, runtime_store)
}

pub fn require_installed_provider(store: &ToolRegistryStore, provider_id: &str) -> Result<()> {
    require_installed(store, provider_id)
}
