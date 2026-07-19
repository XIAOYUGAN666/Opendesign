use std::{collections::HashMap, sync::Arc, time::Duration};

use crate::domain::mcp_server::{McpServerSnapshot, McpVisibleToolsSnapshot};
use anyhow::{anyhow, Result};
use tauri::Manager;

use super::{
    agent_mcp_config::{remove_legacy_rfem_agent_mcp_connection, write_rfem_agent_mcp_connection},
    connector_instance_registry::{ensure_connector_instance_id, load_connector_instance_registry},
    health_check::wait_for_mcp_tools_endpoint,
    mcp_server_logs::append_and_emit_mcp_server_log,
    mcp_server_runtime::McpServerRuntimeAdapter,
    mcp_tool_visibility::{list_visible_mcp_tools, set_mcp_tool_visibility},
    port_allocator::default_rfem_mcp_port,
    process_supervisor::{
        mcp_server_control_token, mcp_server_is_tracked, run_mcp_server_process_check,
        spawn_mcp_server, stop_mcp_server_process,
    },
    rfem_runtime::{RfemMcpServerRuntimeAdapter, RFEM_MCP_SERVER_ID},
};

#[derive(Default)]
pub struct McpServerRuntimeRegistry {
    adapters: HashMap<String, Arc<dyn McpServerRuntimeAdapter>>,
}

impl McpServerRuntimeRegistry {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn register(&mut self, adapter: Arc<dyn McpServerRuntimeAdapter>) -> Result<()> {
        let server_id = adapter.server_id().to_string();
        if self.adapters.contains_key(&server_id) {
            return Err(anyhow!(
                "MCP server runtime adapter is already registered: {server_id}"
            ));
        }
        self.adapters.insert(server_id, adapter);
        Ok(())
    }

    pub fn get(&self, server_id: &str) -> Result<Arc<dyn McpServerRuntimeAdapter>> {
        self.adapters
            .get(server_id)
            .cloned()
            .ok_or_else(|| anyhow!("MCP server runtime adapter is not registered: {server_id}"))
    }
}

pub fn default_mcp_server_runtime_registry() -> McpServerRuntimeRegistry {
    let mut registry = McpServerRuntimeRegistry::new();
    registry
        .register(Arc::new(RfemMcpServerRuntimeAdapter::from_environment(
            default_rfem_mcp_port(),
        )))
        .expect("built-in RFEM MCP server adapter must register");
    registry
}

pub async fn install_mcp_server(server_id: &str) -> Result<McpServerSnapshot> {
    let registry = default_mcp_server_runtime_registry();
    install_mcp_server_with_registry(server_id, &registry, true).await
}

pub async fn install_registered_mcp_server_with_app(
    server_id: &str,
    app_handle: tauri::AppHandle,
) -> Result<McpServerSnapshot> {
    let snapshot = install_mcp_server(server_id).await?;
    if server_id == RFEM_MCP_SERVER_ID {
        ensure_connector_instance_id(&app_data_dir(&app_handle)?, server_id)?;
    }
    Ok(snapshot)
}

pub async fn start_registered_mcp_server(server_id: &str) -> Result<McpServerSnapshot> {
    start_registered_mcp_server_with_app(server_id, None).await
}

pub async fn start_registered_mcp_server_with_app(
    server_id: &str,
    app_handle: Option<tauri::AppHandle>,
) -> Result<McpServerSnapshot> {
    let registry = default_mcp_server_runtime_registry();
    let snapshot = start_mcp_server_with_registry_and_logs(
        server_id,
        &registry,
        Duration::from_secs(15),
        app_handle.clone(),
    )
    .await?;
    if snapshot.status == "running" {
        if let Some(app_handle) = app_handle.as_ref() {
            if let Err(error) =
                sync_running_mcp_connection(app_handle, server_id, snapshot.url.as_deref())
            {
                let _ = stop_mcp_server_process(server_id, Some(app_handle.clone())).await;
                return Err(error);
            }
        }
    }
    Ok(snapshot)
}

pub async fn stop_registered_mcp_server(server_id: &str) -> Result<McpServerSnapshot> {
    stop_registered_mcp_server_with_app(server_id, None).await
}

pub async fn stop_registered_mcp_server_with_app(
    server_id: &str,
    app_handle: Option<tauri::AppHandle>,
) -> Result<McpServerSnapshot> {
    let registry = default_mcp_server_runtime_registry();
    stop_mcp_server_with_registry_and_logs(server_id, &registry, app_handle).await
}

pub async fn refresh_mcp_server_health(server_id: &str) -> Result<McpServerSnapshot> {
    let registry = default_mcp_server_runtime_registry();
    refresh_mcp_server_health_with_registry(server_id, &registry, Duration::from_millis(500)).await
}

pub async fn list_registered_mcp_tools(server_id: &str) -> Result<McpVisibleToolsSnapshot> {
    let registry = default_mcp_server_runtime_registry();
    let endpoint = registry.get(server_id)?.health_spec()?.endpoint;
    let control_token = mcp_server_control_token(server_id).await?;
    list_visible_mcp_tools(&endpoint, &control_token).await
}

pub async fn set_registered_mcp_tool_visibility(
    server_id: &str,
    tool_name: &str,
    enabled: bool,
) -> Result<McpVisibleToolsSnapshot> {
    let registry = default_mcp_server_runtime_registry();
    let endpoint = registry.get(server_id)?.health_spec()?.endpoint;
    let control_token = mcp_server_control_token(server_id).await?;
    set_mcp_tool_visibility(&endpoint, &control_token, tool_name, enabled).await
}

pub async fn install_mcp_server_with_registry(
    server_id: &str,
    registry: &McpServerRuntimeRegistry,
    run_preflight: bool,
) -> Result<McpServerSnapshot> {
    let adapter = registry.get(server_id)?;
    let install = adapter.install()?;
    if run_preflight {
        if let Some(preflight) = install.preflight.as_ref() {
            run_mcp_server_process_check(preflight).await?;
        }
    }
    Ok(snapshot(server_id, "stopped", None, None))
}

pub async fn start_mcp_server_with_registry(
    server_id: &str,
    registry: &McpServerRuntimeRegistry,
    readiness_timeout: Duration,
) -> Result<McpServerSnapshot> {
    start_mcp_server_with_registry_and_logs(server_id, registry, readiness_timeout, None).await
}

pub async fn start_mcp_server_with_registry_and_logs(
    server_id: &str,
    registry: &McpServerRuntimeRegistry,
    readiness_timeout: Duration,
    app_handle: Option<tauri::AppHandle>,
) -> Result<McpServerSnapshot> {
    let adapter = registry.get(server_id)?;

    let launch = match adapter.launch_spec() {
        Ok(launch) => launch,
        Err(error) => {
            append_and_emit_mcp_server_log(
                app_handle.as_ref(),
                server_id,
                "lifecycle",
                format!("MCP launch spec failed: {error}"),
            );
            return Ok(error_snapshot(server_id, error.to_string()));
        }
    };
    if let Err(error) = spawn_mcp_server(server_id, &launch, app_handle.clone()).await {
        append_and_emit_mcp_server_log(
            app_handle.as_ref(),
            server_id,
            "lifecycle",
            format!("MCP server process failed to start: {error}"),
        );
        return Ok(error_snapshot(server_id, error.to_string()));
    }

    let health = match adapter.health_spec() {
        Ok(health) => health,
        Err(error) => {
            let _ = stop_mcp_server_process(server_id, app_handle.clone()).await;
            append_and_emit_mcp_server_log(
                app_handle.as_ref(),
                server_id,
                "lifecycle",
                format!("MCP health spec failed: {error}"),
            );
            return Ok(error_snapshot(server_id, error.to_string()));
        }
    };
    append_and_emit_mcp_server_log(
        app_handle.as_ref(),
        server_id,
        "lifecycle",
        "Waiting for MCP tools endpoint",
    );
    if !wait_for_mcp_tools_endpoint(&health.endpoint, readiness_timeout).await {
        let _ = stop_mcp_server_process(server_id, app_handle.clone()).await;
        append_and_emit_mcp_server_log(
            app_handle.as_ref(),
            server_id,
            "lifecycle",
            health.readiness_error.clone(),
        );
        return Ok(error_snapshot(server_id, health.readiness_error));
    }

    append_and_emit_mcp_server_log(
        app_handle.as_ref(),
        server_id,
        "lifecycle",
        "MCP server is ready",
    );
    Ok(snapshot(server_id, "running", Some(launch.endpoint), None))
}

pub async fn stop_mcp_server_with_registry(
    server_id: &str,
    registry: &McpServerRuntimeRegistry,
) -> Result<McpServerSnapshot> {
    stop_mcp_server_with_registry_and_logs(server_id, registry, None).await
}

pub async fn stop_mcp_server_with_registry_and_logs(
    server_id: &str,
    registry: &McpServerRuntimeRegistry,
    app_handle: Option<tauri::AppHandle>,
) -> Result<McpServerSnapshot> {
    registry.get(server_id)?;
    stop_mcp_server_process(server_id, app_handle).await?;
    Ok(snapshot(server_id, "stopped", None, None))
}

pub async fn refresh_mcp_server_health_with_registry(
    server_id: &str,
    registry: &McpServerRuntimeRegistry,
    readiness_timeout: Duration,
) -> Result<McpServerSnapshot> {
    let adapter = registry.get(server_id)?;
    let health = adapter.health_spec()?;
    let tracked = mcp_server_is_tracked(server_id).await;
    let ready = tracked && wait_for_mcp_tools_endpoint(&health.endpoint, readiness_timeout).await;
    if ready {
        Ok(snapshot(server_id, "running", Some(health.endpoint), None))
    } else if tracked {
        Ok(error_snapshot(server_id, health.readiness_error))
    } else {
        Ok(snapshot(server_id, "stopped", None, None))
    }
}

fn error_snapshot(server_id: &str, error: String) -> McpServerSnapshot {
    snapshot(server_id, "error", None, Some(error))
}

fn snapshot(
    server_id: &str,
    status: &str,
    url: Option<String>,
    error: Option<String>,
) -> McpServerSnapshot {
    McpServerSnapshot {
        server_id: server_id.to_string(),
        status: status.to_string(),
        url,
        error,
    }
}

pub fn sync_agent_mcp_config_for_app(app_handle: &tauri::AppHandle) -> Result<()> {
    let registry = default_mcp_server_runtime_registry();
    let endpoint = registry.get(RFEM_MCP_SERVER_ID)?.health_spec()?.endpoint;
    sync_running_mcp_connection(app_handle, RFEM_MCP_SERVER_ID, Some(&endpoint))
}

fn sync_running_mcp_connection(
    app_handle: &tauri::AppHandle,
    server_id: &str,
    endpoint: Option<&str>,
) -> Result<()> {
    if server_id != RFEM_MCP_SERVER_ID {
        return Ok(());
    }
    let app_data_dir = app_data_dir(app_handle)?;
    let config_path = super::process_supervisor::default_agent_server_cwd().join(".mcp.json");
    let registry = load_connector_instance_registry(&app_data_dir)?;
    match (registry.instances.get(server_id), endpoint) {
        (Some(connector_instance_id), Some(endpoint)) => {
            write_rfem_agent_mcp_connection(&config_path, connector_instance_id, endpoint)
        }
        (None, _) => remove_legacy_rfem_agent_mcp_connection(&config_path),
        (Some(_), None) => Err(anyhow!("Running MCP server did not report an endpoint")),
    }
}

fn app_data_dir(app_handle: &tauri::AppHandle) -> Result<std::path::PathBuf> {
    app_handle
        .path()
        .app_data_dir()
        .map_err(|error| anyhow!("Failed to locate application data directory: {error}"))
}
