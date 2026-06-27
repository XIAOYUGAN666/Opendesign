use std::{sync::Arc, time::Duration};

use anyhow::Result;

use crate::{
    domain::{plugin_catalog::PluginCatalogEntry, tool_runtime_state::ToolRuntimeStateSnapshot},
    services::{
        capability_registry_store::CapabilityRegistryStore,
        config_store::default_capability_registry_path,
        plugin_catalog::list_plugins_from,
        mcp_server_runtime_registry::ProviderRuntimeRegistry,
        rfem_runtime::{default_rfem_package_dir, RfemProviderRuntimeAdapter, RfemRuntime},
        tool_runtime_state_store::ToolRuntimeStateStore,
    },
};

use super::providers::{
    install_provider_with_registry, require_installed_provider as require_installed,
    start_provider_with_registry,
};

pub use crate::services::rfem_runtime::RFEM_PROVIDER_ID;

#[tauri::command]
pub async fn list_plugins() -> Result<Vec<PluginCatalogEntry>, String> {
    list_plugins_from(
        &CapabilityRegistryStore::new(default_capability_registry_path()),
        &default_rfem_package_dir(),
    )
    .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn install_plugin(plugin_id: String) -> Result<ToolRuntimeStateSnapshot, String> {
    super::providers::install_provider(plugin_id).await
}

#[tauri::command]
pub async fn start_mcp_server(server_id: String) -> Result<ToolRuntimeStateSnapshot, String> {
    super::providers::start_provider(server_id).await
}

#[tauri::command]
pub async fn stop_mcp_server(server_id: String) -> Result<ToolRuntimeStateSnapshot, String> {
    super::providers::stop_provider(server_id).await
}

#[tauri::command]
pub async fn refresh_mcp_health(server_id: String) -> Result<ToolRuntimeStateSnapshot, String> {
    super::providers::refresh_provider_health(server_id).await
}

pub async fn start_mcp_server_with_runtime(
    server_id: &str,
    runtime: &RfemRuntime,
    capability_store: &CapabilityRegistryStore,
    runtime_store: &ToolRuntimeStateStore,
    port: u16,
    readiness_timeout: Duration,
) -> Result<ToolRuntimeStateSnapshot> {
    let mut registry = ProviderRuntimeRegistry::new();
    registry.register(Arc::new(RfemProviderRuntimeAdapter::from_runtime(
        runtime.clone(),
        port,
    )))?;
    install_provider_with_registry(server_id, &registry, capability_store, runtime_store, false)
        .await?;
    start_provider_with_registry(server_id, &registry, runtime_store, readiness_timeout).await
}

pub fn require_installed_provider(
    runtime_store: &ToolRuntimeStateStore,
    provider_id: &str,
) -> Result<()> {
    require_installed(runtime_store, provider_id)
}
