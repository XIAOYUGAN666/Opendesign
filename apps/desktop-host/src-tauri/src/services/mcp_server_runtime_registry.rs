use std::{collections::HashMap, fs, path::Path, sync::Arc, time::Duration};

use anyhow::{anyhow, Context, Result};
use serde_json::json;

use crate::domain::{mcp_manifest::McpManifest, mcp_server::McpServerSnapshot};

use super::{
    config_store::default_mcp_server_config_path,
    health_check::wait_for_mcp_tools_endpoint,
    mcp_server_runtime::McpServerRuntimeAdapter,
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
    let registry = default_mcp_server_runtime_registry();
    start_mcp_server_with_registry(server_id, &registry, Duration::from_secs(15)).await
}

pub async fn stop_registered_mcp_server(server_id: &str) -> Result<McpServerSnapshot> {
    let registry = default_mcp_server_runtime_registry();
    stop_mcp_server_with_registry(server_id, &registry).await
}

pub async fn refresh_mcp_server_health(server_id: &str) -> Result<McpServerSnapshot> {
    let registry = default_mcp_server_runtime_registry();
    refresh_mcp_server_health_with_registry(server_id, &registry, Duration::from_millis(500)).await
}

pub async fn install_mcp_server_with_registry(
    server_id: &str,
    registry: &McpServerRuntimeRegistry,
    run_preflight: bool,
) -> Result<McpServerSnapshot> {
    let adapter = registry.get(server_id)?;
    let install = adapter.install()?;
    read_matching_mcp_manifest(server_id, &install.manifest_path)?;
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
    let adapter = registry.get(server_id)?;
    read_matching_mcp_manifest(server_id, &adapter.manifest_path())?;

    let launch = match adapter.launch_spec() {
        Ok(launch) => launch,
        Err(error) => return Ok(error_snapshot(server_id, error.to_string())),
    };
    if let Err(error) = spawn_mcp_server(server_id, &launch).await {
        return Ok(error_snapshot(server_id, error.to_string()));
    }

    let health = match adapter.health_spec() {
        Ok(health) => health,
        Err(error) => {
            let _ = stop_mcp_server_process(server_id).await;
            return Ok(error_snapshot(server_id, error.to_string()));
        }
    };
    if !wait_for_mcp_tools_endpoint(
        &health.endpoint,
        readiness_timeout,
        health.expected_tool_count,
    )
    .await
    {
        let _ = stop_mcp_server_process(server_id).await;
        return Ok(error_snapshot(server_id, health.readiness_error));
    }

    persist_mcp_config(&launch.endpoint)?;
    Ok(snapshot(server_id, "running", Some(launch.endpoint), None))
}

pub async fn stop_mcp_server_with_registry(
    server_id: &str,
    registry: &McpServerRuntimeRegistry,
) -> Result<McpServerSnapshot> {
    registry.get(server_id)?;
    stop_mcp_server_process(server_id).await?;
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
    let ready = tracked
        && wait_for_mcp_tools_endpoint(
            &health.endpoint,
            readiness_timeout,
            health.expected_tool_count,
        )
        .await;
    if ready {
        Ok(snapshot(server_id, "running", Some(health.endpoint), None))
    } else if tracked {
        Ok(error_snapshot(server_id, health.readiness_error))
    } else {
        Ok(snapshot(server_id, "stopped", None, None))
    }
}

fn persist_mcp_config(endpoint: &str) -> Result<()> {
    let path = default_mcp_server_config_path();
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)?;
    }
    let config = json!({
        "transport": "http",
        "url": endpoint,
    });
    fs::write(
        &path,
        serde_json::to_string_pretty(&config).context("Failed to serialize MCP server config")?
            + "\n",
    )
    .with_context(|| format!("Failed to write MCP server config: {}", path.display()))
}

fn read_matching_mcp_manifest(server_id: &str, manifest_path: &Path) -> Result<McpManifest> {
    let manifest = McpManifest::from_path(manifest_path)?;
    if manifest.id != server_id {
        return Err(anyhow!(
            "MCP manifest ID does not match requested server: {server_id}"
        ));
    }
    Ok(manifest)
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
