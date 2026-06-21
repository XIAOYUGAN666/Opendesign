use std::{fs, path::Path};

use anyhow::{Context, Result};
use serde::Deserialize;

use super::tool_manifest::InterruptPolicy;

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct McpManifest {
    pub id: String,
    pub name: String,
    pub version: String,
    pub description: String,
    pub transport: McpTransportManifest,
    pub command: McpCommandManifest,
    pub tools: Vec<McpToolManifest>,
}

impl McpManifest {
    pub fn from_path(path: &Path) -> Result<Self> {
        let raw = fs::read_to_string(path)
            .with_context(|| format!("Failed to read MCP manifest: {}", path.display()))?;
        serde_json::from_str(&raw)
            .with_context(|| format!("Invalid MCP manifest: {}", path.display()))
    }
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct McpTransportManifest {
    pub r#type: String,
    pub host: String,
    pub port_env: String,
    pub path: String,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct McpCommandManifest {
    pub program: String,
    pub args: Vec<String>,
    pub cwd: String,
    pub env_file_env: String,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct McpToolManifest {
    pub name: String,
    pub display_name: String,
    pub category: String,
    pub risk: String,
    pub enabled_by_default: bool,
    pub description: String,
    pub interrupt: InterruptPolicy,
}
