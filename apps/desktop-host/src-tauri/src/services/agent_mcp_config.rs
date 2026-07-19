use std::{fs, path::Path};

use anyhow::{anyhow, Context, Result};
use serde_json::{json, Map, Value};

use super::{
    connector_instance_registry::{atomic_write, validate_connector_instance_id},
    health_check::parse_http_endpoint,
};

const LEGACY_RFEM_SERVER_KEY: &str = "dlubal_rfem";

pub fn write_agent_mcp_connection(
    path: &Path,
    connector_instance_id: &str,
    endpoint: &str,
) -> Result<()> {
    validate_connector_instance_id(connector_instance_id)?;
    validate_loopback_endpoint(endpoint)?;
    let mut config = load_config(path)?;
    mcp_servers_mut(&mut config)?.insert(
        connector_instance_id.to_string(),
        json!({"type": "http", "url": endpoint}),
    );
    save_config(path, &config)
}

pub fn write_rfem_agent_mcp_connection(
    path: &Path,
    connector_instance_id: &str,
    endpoint: &str,
) -> Result<()> {
    write_agent_mcp_connection(path, connector_instance_id, endpoint)?;
    let mut config = load_config(path)?;
    mcp_servers_mut(&mut config)?.remove(LEGACY_RFEM_SERVER_KEY);
    save_config(path, &config)
}

pub fn remove_agent_mcp_connection(path: &Path, connector_instance_id: &str) -> Result<()> {
    validate_connector_instance_id(connector_instance_id)?;
    let mut config = load_config(path)?;
    mcp_servers_mut(&mut config)?.remove(connector_instance_id);
    save_config(path, &config)
}

pub fn remove_legacy_rfem_agent_mcp_connection(path: &Path) -> Result<()> {
    let mut config = load_config(path)?;
    mcp_servers_mut(&mut config)?.remove(LEGACY_RFEM_SERVER_KEY);
    save_config(path, &config)
}

fn load_config(path: &Path) -> Result<Value> {
    if !path.is_file() {
        return Ok(json!({"mcpServers": {}}));
    }
    let value: Value = serde_json::from_str(
        &fs::read_to_string(path)
            .with_context(|| format!("Failed to read MCP config: {}", path.display()))?,
    )
    .with_context(|| format!("Failed to parse MCP config: {}", path.display()))?;
    if !value.is_object() {
        return Err(anyhow!("MCP config root must be an object"));
    }
    Ok(value)
}

fn mcp_servers_mut(config: &mut Value) -> Result<&mut Map<String, Value>> {
    let object = config
        .as_object_mut()
        .ok_or_else(|| anyhow!("MCP config root must be an object"))?;
    let servers = object
        .entry("mcpServers")
        .or_insert_with(|| Value::Object(Map::new()));
    servers
        .as_object_mut()
        .ok_or_else(|| anyhow!("mcpServers must be an object"))
}

fn save_config(path: &Path, config: &Value) -> Result<()> {
    atomic_write(path, &serde_json::to_string_pretty(config)?)
}

fn validate_loopback_endpoint(endpoint: &str) -> Result<()> {
    let parsed = parse_http_endpoint(endpoint)?;
    if parsed.host != "127.0.0.1" {
        return Err(anyhow!(
            "MCP endpoint must use the 127.0.0.1 loopback address"
        ));
    }
    Ok(())
}
