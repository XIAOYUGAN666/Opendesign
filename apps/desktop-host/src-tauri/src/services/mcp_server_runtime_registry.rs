use std::{collections::HashMap, fs, sync::Arc, time::Duration};

use crate::domain::mcp_server::{McpServerSnapshot, McpVisibleToolsSnapshot};
use anyhow::{anyhow, Context, Result};

use super::{
    config_store::default_mcp_server_config_path,
    health_check::wait_for_mcp_tools_endpoint,
    mcp_server_logs::append_and_emit_mcp_server_log,
    mcp_server_runtime::{official_mcp_config_document, McpServerRuntimeAdapter},
    mcp_tool_visibility::{list_visible_mcp_tools, set_mcp_tool_visibility},
    port_allocator::default_rfem_mcp_port,
    process_supervisor::{
        mcp_server_is_tracked, run_mcp_server_process_check, spawn_mcp_server,
        stop_mcp_server_process,
    },
    rfem_runtime::RfemMcpServerRuntimeAdapter,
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

pub async fn start_registered_mcp_server(server_id: &str) -> Result<McpServerSnapshot> {
    start_registered_mcp_server_with_app(server_id, None).await
}

pub async fn start_registered_mcp_server_with_app(
    server_id: &str,
    app_handle: Option<tauri::AppHandle>,
) -> Result<McpServerSnapshot> {
    let registry = default_mcp_server_runtime_registry();
    start_mcp_server_with_registry_and_logs(
        server_id,
        &registry,
        Duration::from_secs(15),
        app_handle,
    )
    .await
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
    list_visible_mcp_tools(&endpoint).await
}

pub async fn set_registered_mcp_tool_visibility(
    server_id: &str,
    tool_name: &str,
    enabled: bool,
) -> Result<McpVisibleToolsSnapshot> {
    let registry = default_mcp_server_runtime_registry();
    let endpoint = registry.get(server_id)?.health_spec()?.endpoint;
    set_mcp_tool_visibility(&endpoint, tool_name, enabled).await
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

    persist_mcp_config(server_id, &launch.endpoint)?;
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

fn persist_mcp_config(server_id: &str, endpoint: &str) -> Result<()> {
    let path = default_mcp_server_config_path();
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)?;
    }
    let config = official_mcp_config_document(server_id, endpoint);
    fs::write(
        &path,
        serde_json::to_string_pretty(&config).context("Failed to serialize MCP server config")?
            + "\n",
    )
    .with_context(|| format!("Failed to write MCP server config: {}", path.display()))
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
