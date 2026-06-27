use std::time::Duration;

use anyhow::{anyhow, Result};

use crate::{
    domain::{
        provider_manifest::ProviderManifest, tool_runtime_state::ToolRuntimeStateSnapshot,
    },
    services::{
        capability_registry_store::CapabilityRegistryStore,
        config_store::{
            default_capability_registry_path, default_tool_runtime_state_path,
        },
        health_check::wait_for_mcp_tools_endpoint,
        process_supervisor::{
            mcp_server_is_tracked, run_provider_process_check, spawn_mcp_server,
            stop_mcp_server_process,
        },
        mcp_server_runtime_registry::{
            default_mcp_server_runtime_registry, ProviderRuntimeRegistry,
        },
        tool_runtime_state_store::ToolRuntimeStateStore,
    },
};

#[tauri::command]
pub async fn install_provider(provider_id: String) -> Result<ToolRuntimeStateSnapshot, String> {
    let registry = default_mcp_server_runtime_registry();
    install_provider_with_registry(
        &provider_id,
        &registry,
        &CapabilityRegistryStore::new(default_capability_registry_path()),
        &ToolRuntimeStateStore::new(default_tool_runtime_state_path()),
        true,
    )
    .await
    .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn start_provider(provider_id: String) -> Result<ToolRuntimeStateSnapshot, String> {
    let registry = default_mcp_server_runtime_registry();
    start_provider_with_registry(
        &provider_id,
        &registry,
        &ToolRuntimeStateStore::new(default_tool_runtime_state_path()),
        Duration::from_secs(15),
    )
    .await
    .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn stop_provider(provider_id: String) -> Result<ToolRuntimeStateSnapshot, String> {
    let registry = default_mcp_server_runtime_registry();
    stop_provider_with_registry(
        &provider_id,
        &registry,
        &ToolRuntimeStateStore::new(default_tool_runtime_state_path()),
    )
    .await
    .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn refresh_provider_health(
    provider_id: String,
) -> Result<ToolRuntimeStateSnapshot, String> {
    let registry = default_mcp_server_runtime_registry();
    refresh_provider_health_with_registry(
        &provider_id,
        &registry,
        &ToolRuntimeStateStore::new(default_tool_runtime_state_path()),
        Duration::from_millis(500),
    )
    .await
    .map_err(|error| error.to_string())
}

pub async fn install_provider_with_registry(
    provider_id: &str,
    registry: &ProviderRuntimeRegistry,
    capability_store: &CapabilityRegistryStore,
    runtime_store: &ToolRuntimeStateStore,
    run_preflight: bool,
) -> Result<ToolRuntimeStateSnapshot> {
    let adapter = registry.get(provider_id)?;
    let install = adapter.install()?;
    let manifest = read_matching_provider_manifest(provider_id, &install.manifest_path)?;
    if run_preflight {
        if let Some(preflight) = install.preflight.as_ref() {
            run_provider_process_check(preflight).await?;
        }
    }
    capability_store.register_manifest(&manifest)?;
    runtime_store.register_manifest(&manifest, "stopped", None)
}

pub async fn start_provider_with_registry(
    provider_id: &str,
    registry: &ProviderRuntimeRegistry,
    runtime_store: &ToolRuntimeStateStore,
    readiness_timeout: Duration,
) -> Result<ToolRuntimeStateSnapshot> {
    let adapter = registry.get(provider_id)?;
    require_installed_provider(runtime_store, provider_id)?;
    let manifest = read_matching_provider_manifest(provider_id, &adapter.manifest_path())?;
    runtime_store.register_manifest(&manifest, "starting", None)?;

    let launch = match adapter.launch_spec() {
        Ok(launch) => launch,
        Err(error) => {
            return set_provider_error(provider_id, runtime_store, error.to_string())
        }
    };
    if let Err(error) = spawn_mcp_server(provider_id, &launch).await {
        return set_provider_error(provider_id, runtime_store, error.to_string());
    }

    let health = match adapter.health_spec() {
        Ok(health) => health,
        Err(error) => {
            let _ = stop_mcp_server_process(provider_id).await;
            return set_provider_error(provider_id, runtime_store, error.to_string());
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
        return set_provider_error(provider_id, runtime_store, health.readiness_error);
    }

    runtime_store.set_provider_status(provider_id, "running", Some(launch.endpoint), None)
}

pub async fn stop_provider_with_registry(
    provider_id: &str,
    registry: &ProviderRuntimeRegistry,
    runtime_store: &ToolRuntimeStateStore,
) -> Result<ToolRuntimeStateSnapshot> {
    registry.get(provider_id)?;
    require_installed_provider(runtime_store, provider_id)?;
    stop_mcp_server_process(provider_id).await?;
    runtime_store.set_provider_status(provider_id, "stopped", None, None)
}

pub async fn refresh_provider_health_with_registry(
    provider_id: &str,
    registry: &ProviderRuntimeRegistry,
    runtime_store: &ToolRuntimeStateStore,
    readiness_timeout: Duration,
) -> Result<ToolRuntimeStateSnapshot> {
    let adapter = registry.get(provider_id)?;
    require_installed_provider(runtime_store, provider_id)?;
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
    runtime_store.set_provider_status(provider_id, status, endpoint, error)
}

pub fn require_installed_provider(
    runtime_store: &ToolRuntimeStateStore,
    provider_id: &str,
) -> Result<()> {
    let installed = runtime_store
        .read_or_default()?
        .providers
        .iter()
        .any(|provider| provider.provider_id == provider_id);
    if installed {
        Ok(())
    } else {
        Err(anyhow!("Provider is not installed: {provider_id}"))
    }
}

fn set_provider_error(
    provider_id: &str,
    runtime_store: &ToolRuntimeStateStore,
    error: String,
) -> Result<ToolRuntimeStateSnapshot> {
    runtime_store.set_provider_status(provider_id, "error", None, Some(error))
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
