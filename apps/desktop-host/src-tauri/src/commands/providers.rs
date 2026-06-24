use std::time::Duration;

use anyhow::{anyhow, Result};

use crate::{
    domain::{
        mcp_manifest::McpManifest, provider_manifest::ProviderManifest,
        tool_manifest::ToolRegistrySnapshot,
    },
    services::{
        capability_registry_store::CapabilityRegistryStore,
        config_store::{
            default_capability_registry_path, default_tool_registry_path,
            default_tool_runtime_state_path,
        },
        health_check::wait_for_mcp_tools_endpoint,
        process_supervisor::{
            mcp_server_is_tracked, run_provider_process_check, spawn_mcp_server,
            stop_mcp_server_process,
        },
        provider_runtime_registry::{default_provider_runtime_registry, ProviderRuntimeRegistry},
        tool_registry_store::ToolRegistryStore,
        tool_runtime_state_store::ToolRuntimeStateStore,
    },
};

#[tauri::command]
pub async fn install_provider(provider_id: String) -> Result<ToolRegistrySnapshot, String> {
    let registry = default_provider_runtime_registry();
    install_provider_with_registry(
        &provider_id,
        &registry,
        &ToolRegistryStore::new(default_tool_registry_path()),
        Some(&CapabilityRegistryStore::new(
            default_capability_registry_path(),
        )),
        true,
    )
    .await
    .and_then(sync_runtime_state)
    .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn start_provider(provider_id: String) -> Result<ToolRegistrySnapshot, String> {
    let registry = default_provider_runtime_registry();
    start_provider_with_registry(
        &provider_id,
        &registry,
        &ToolRegistryStore::new(default_tool_registry_path()),
        Some(&ToolRuntimeStateStore::new(
            default_tool_runtime_state_path(),
        )),
        Duration::from_secs(15),
    )
    .await
    .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn stop_provider(provider_id: String) -> Result<ToolRegistrySnapshot, String> {
    let registry = default_provider_runtime_registry();
    stop_provider_with_registry(
        &provider_id,
        &registry,
        &ToolRegistryStore::new(default_tool_registry_path()),
        Some(&ToolRuntimeStateStore::new(
            default_tool_runtime_state_path(),
        )),
    )
    .await
    .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn refresh_provider_health(provider_id: String) -> Result<ToolRegistrySnapshot, String> {
    let registry = default_provider_runtime_registry();
    refresh_provider_health_with_registry(
        &provider_id,
        &registry,
        &ToolRegistryStore::new(default_tool_registry_path()),
        Some(&ToolRuntimeStateStore::new(
            default_tool_runtime_state_path(),
        )),
        Duration::from_millis(500),
    )
    .await
    .map_err(|error| error.to_string())
}

pub async fn install_provider_with_registry(
    provider_id: &str,
    registry: &ProviderRuntimeRegistry,
    store: &ToolRegistryStore,
    capability_store: Option<&CapabilityRegistryStore>,
    run_preflight: bool,
) -> Result<ToolRegistrySnapshot> {
    let adapter = registry.get(provider_id)?;
    let install = adapter.install()?;
    let manifest = read_matching_manifest(provider_id, &install.manifest_path)?;
    let provider_manifest = read_matching_provider_manifest(provider_id, &install.manifest_path)?;
    if run_preflight {
        if let Some(preflight) = install.preflight.as_ref() {
            run_provider_process_check(preflight).await?;
        }
    }
    if let Some(capability_store) = capability_store {
        capability_store.register_manifest(&provider_manifest)?;
    }
    store.register_manifest(&manifest, None, "stopped")
}

pub async fn start_provider_with_registry(
    provider_id: &str,
    registry: &ProviderRuntimeRegistry,
    store: &ToolRegistryStore,
    runtime_store: Option<&ToolRuntimeStateStore>,
    readiness_timeout: Duration,
) -> Result<ToolRegistrySnapshot> {
    let adapter = registry.get(provider_id)?;
    require_installed_provider(store, provider_id)?;
    let manifest = read_matching_manifest(provider_id, &adapter.manifest_path())?;
    sync_runtime_state_option(
        store.register_manifest(&manifest, None, "starting")?,
        runtime_store,
    )?;

    let launch = match adapter.launch_spec() {
        Ok(launch) => launch,
        Err(error) => {
            return set_provider_error(provider_id, store, runtime_store, error.to_string())
        }
    };
    if let Err(error) = spawn_mcp_server(provider_id, &launch).await {
        return set_provider_error(provider_id, store, runtime_store, error.to_string());
    }

    let health = match adapter.health_spec() {
        Ok(health) => health,
        Err(error) => {
            let _ = stop_mcp_server_process(provider_id).await;
            return set_provider_error(provider_id, store, runtime_store, error.to_string());
        }
    };
    if !wait_for_mcp_tools_endpoint(
        &health.endpoint,
        readiness_timeout,
        health.expected_tool_count,
    )
    .await
    {
        let _ = stop_mcp_server_process(provider_id).await;
        return set_provider_error(provider_id, store, runtime_store, health.readiness_error);
    }

    sync_runtime_state_option(
        store.set_provider_status(provider_id, "running", Some(launch.endpoint), None)?,
        runtime_store,
    )
}

pub async fn stop_provider_with_registry(
    provider_id: &str,
    registry: &ProviderRuntimeRegistry,
    store: &ToolRegistryStore,
    runtime_store: Option<&ToolRuntimeStateStore>,
) -> Result<ToolRegistrySnapshot> {
    registry.get(provider_id)?;
    require_installed_provider(store, provider_id)?;
    stop_mcp_server_process(provider_id).await?;
    sync_runtime_state_option(
        store.set_provider_status(provider_id, "stopped", None, None)?,
        runtime_store,
    )
}

pub async fn refresh_provider_health_with_registry(
    provider_id: &str,
    registry: &ProviderRuntimeRegistry,
    store: &ToolRegistryStore,
    runtime_store: Option<&ToolRuntimeStateStore>,
    readiness_timeout: Duration,
) -> Result<ToolRegistrySnapshot> {
    let adapter = registry.get(provider_id)?;
    require_installed_provider(store, provider_id)?;
    let health = adapter.health_spec()?;
    let tracked = mcp_server_is_tracked(provider_id).await;
    let ready = tracked
        && wait_for_mcp_tools_endpoint(
            &health.endpoint,
            readiness_timeout,
            health.expected_tool_count,
        )
        .await;
    let (status, endpoint, error) = if ready {
        ("running", Some(health.endpoint), None)
    } else if tracked {
        ("error", None, Some(health.readiness_error))
    } else {
        ("stopped", None, None)
    };
    sync_runtime_state_option(
        store.set_provider_status(provider_id, status, endpoint, error)?,
        runtime_store,
    )
}

pub fn require_installed_provider(store: &ToolRegistryStore, provider_id: &str) -> Result<()> {
    let installed = store
        .read_or_default()?
        .providers
        .iter()
        .any(|provider| provider.id == provider_id);
    if installed {
        Ok(())
    } else {
        Err(anyhow!("Plugin is not installed: {provider_id}"))
    }
}

pub fn sync_runtime_state_with_store(
    snapshot: ToolRegistrySnapshot,
    runtime_store: &ToolRuntimeStateStore,
) -> Result<ToolRegistrySnapshot> {
    runtime_store.read_or_project_from_registry(&snapshot)?;
    Ok(snapshot)
}

fn sync_runtime_state(snapshot: ToolRegistrySnapshot) -> Result<ToolRegistrySnapshot> {
    sync_runtime_state_with_store(
        snapshot,
        &ToolRuntimeStateStore::new(default_tool_runtime_state_path()),
    )
}

fn sync_runtime_state_option(
    snapshot: ToolRegistrySnapshot,
    runtime_store: Option<&ToolRuntimeStateStore>,
) -> Result<ToolRegistrySnapshot> {
    if let Some(runtime_store) = runtime_store {
        sync_runtime_state_with_store(snapshot, runtime_store)
    } else {
        Ok(snapshot)
    }
}

fn set_provider_error(
    provider_id: &str,
    store: &ToolRegistryStore,
    runtime_store: Option<&ToolRuntimeStateStore>,
    error: String,
) -> Result<ToolRegistrySnapshot> {
    sync_runtime_state_option(
        store.set_provider_status(provider_id, "error", None, Some(error))?,
        runtime_store,
    )
}

fn read_matching_manifest(
    provider_id: &str,
    manifest_path: &std::path::Path,
) -> Result<McpManifest> {
    let manifest = McpManifest::from_path(manifest_path)?;
    if manifest.id != provider_id {
        return Err(anyhow!(
            "Provider manifest ID does not match requested provider: {provider_id}"
        ));
    }
    Ok(manifest)
}

fn read_matching_provider_manifest(
    provider_id: &str,
    manifest_path: &std::path::Path,
) -> Result<ProviderManifest> {
    let manifest = ProviderManifest::from_path(manifest_path)?;
    if manifest.id != provider_id {
        return Err(anyhow!(
            "Provider manifest ID does not match requested provider: {provider_id}"
        ));
    }
    Ok(manifest)
}
