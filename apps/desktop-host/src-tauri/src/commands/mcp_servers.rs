use std::time::Duration;

use anyhow::{anyhow, Result};

use crate::{
    domain::{
        mcp_manifest::McpManifest, plugin_catalog::PluginCatalogEntry,
        tool_manifest::ToolRegistrySnapshot,
    },
    services::{
        config_store::{default_tool_registry_path, default_tool_runtime_state_path},
        health_check::wait_for_mcp_tools_endpoint,
        plugin_catalog::{install_plugin_with_runtime, list_plugins_from},
        port_allocator::default_rfem_mcp_port,
        process_supervisor::{mcp_server_is_tracked, spawn_mcp_server, stop_mcp_server_process},
        rfem_runtime::{
            default_rfem_package_dir, resolve_rfem_install_runtime, resolve_rfem_runtime,
            RfemRuntime,
        },
        tool_registry_store::ToolRegistryStore,
        tool_runtime_state_store::ToolRuntimeStateStore,
    },
};

pub const RFEM_PROVIDER_ID: &str = "dlubal-rfem-mcp_server";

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
    let runtime = resolve_rfem_install_runtime().map_err(|error| error.to_string())?;
    install_plugin_with_runtime(
        &plugin_id,
        &runtime,
        &ToolRegistryStore::new(default_tool_registry_path()),
        true,
    )
    .await
    .and_then(sync_runtime_state)
    .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn start_mcp_server(server_id: String) -> Result<ToolRegistrySnapshot, String> {
    let store = ToolRegistryStore::new(default_tool_registry_path());
    require_installed_provider(&store, &server_id).map_err(|error| error.to_string())?;
    let runtime = match resolve_rfem_runtime() {
        Ok(runtime) => runtime,
        Err(error) => {
            return register_resolution_error(&server_id, &store, error)
                .and_then(sync_runtime_state)
                .map_err(|error| error.to_string())
        }
    };
    let runtime_store = ToolRuntimeStateStore::new(default_tool_runtime_state_path());
    start_mcp_server_with_runtime_state(
        &server_id,
        &runtime,
        &store,
        &runtime_store,
        default_rfem_mcp_port(),
        Duration::from_secs(15),
    )
    .await
    .map_err(|error| error.to_string())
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
    validate_provider_id(server_id)?;
    let manifest = McpManifest::from_path(&runtime.manifest_path())?;
    if manifest.id != server_id {
        return Err(anyhow!(
            "MCP manifest provider ID does not match {server_id}"
        ));
    }

    sync_runtime_state_option(
        store.register_manifest(&manifest, None, "starting")?,
        runtime_store,
    )?;
    if let Err(error) = runtime.validate_configuration() {
        return sync_runtime_state_option(
            store.set_provider_status(server_id, "error", None, Some(error.to_string()))?,
            runtime_store,
        );
    }
    if let Err(error) = spawn_mcp_server(server_id, runtime, port).await {
        return sync_runtime_state_option(
            store.set_provider_status(server_id, "error", None, Some(error.to_string()))?,
            runtime_store,
        );
    }

    let endpoint = format!("http://127.0.0.1:{port}/mcp");
    if !wait_for_mcp_tools_endpoint(&endpoint, readiness_timeout, manifest.tools.len()).await {
        let _ = stop_mcp_server_process(server_id).await;
        return sync_runtime_state_option(
            store.set_provider_status(
                server_id,
                "error",
                None,
                Some(
                    "RFEM MCP server did not complete MCP initialize/tools/list before timeout"
                        .to_string(),
                ),
            )?,
            runtime_store,
        );
    }
    sync_runtime_state_option(
        store.set_provider_status(server_id, "running", Some(endpoint), None)?,
        runtime_store,
    )
}

#[tauri::command]
pub async fn stop_mcp_server(server_id: String) -> Result<ToolRegistrySnapshot, String> {
    validate_provider_id(&server_id).map_err(|error| error.to_string())?;
    let store = ToolRegistryStore::new(default_tool_registry_path());
    require_installed_provider(&store, &server_id).map_err(|error| error.to_string())?;
    stop_mcp_server_process(&server_id)
        .await
        .map_err(|error| error.to_string())?;
    store
        .set_provider_status(&server_id, "stopped", None, None)
        .and_then(sync_runtime_state)
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn refresh_mcp_health(server_id: String) -> Result<ToolRegistrySnapshot, String> {
    validate_provider_id(&server_id).map_err(|error| error.to_string())?;
    let store = ToolRegistryStore::new(default_tool_registry_path());
    require_installed_provider(&store, &server_id).map_err(|error| error.to_string())?;
    let port = default_rfem_mcp_port();
    let endpoint = format!("http://127.0.0.1:{port}/mcp");
    let tracked = mcp_server_is_tracked(&server_id).await;
    let manifest = McpManifest::from_path(&default_rfem_package_dir().join("manifest.json"))
        .map_err(|error| error.to_string())?;
    let mcp_ready = tracked
        && wait_for_mcp_tools_endpoint(&endpoint, Duration::from_millis(500), manifest.tools.len())
            .await;
    let (status, endpoint, error) = if mcp_ready {
        ("running", Some(endpoint), None)
    } else if tracked {
        (
            "error",
            None,
            Some("RFEM MCP server did not respond to MCP initialize/tools/list".to_string()),
        )
    } else {
        ("stopped", None, None)
    };
    store
        .set_provider_status(&server_id, status, endpoint, error)
        .and_then(sync_runtime_state)
        .map_err(|error| error.to_string())
}

fn register_resolution_error(
    server_id: &str,
    store: &ToolRegistryStore,
    error: anyhow::Error,
) -> Result<ToolRegistrySnapshot> {
    validate_provider_id(server_id)?;
    let manifest = McpManifest::from_path(&default_rfem_package_dir().join("manifest.json"))?;
    store.register_manifest(&manifest, None, "error")?;
    store.set_provider_status(server_id, "error", None, Some(error.to_string()))
}

fn sync_runtime_state(snapshot: ToolRegistrySnapshot) -> Result<ToolRegistrySnapshot> {
    sync_runtime_state_with_store(
        snapshot,
        &ToolRuntimeStateStore::new(default_tool_runtime_state_path()),
    )
}

pub fn sync_runtime_state_with_store(
    snapshot: ToolRegistrySnapshot,
    runtime_store: &ToolRuntimeStateStore,
) -> Result<ToolRegistrySnapshot> {
    runtime_store.read_or_project_from_registry(&snapshot)?;
    Ok(snapshot)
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

pub fn require_installed_provider(store: &ToolRegistryStore, provider_id: &str) -> Result<()> {
    validate_provider_id(provider_id)?;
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

fn validate_provider_id(server_id: &str) -> Result<()> {
    if server_id != RFEM_PROVIDER_ID {
        return Err(anyhow!("Unsupported MCP server: {server_id}"));
    }
    Ok(())
}
