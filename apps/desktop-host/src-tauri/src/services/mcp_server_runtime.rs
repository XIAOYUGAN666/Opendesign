use std::{collections::BTreeMap, ffi::OsString, path::PathBuf};

use anyhow::Result;
use serde_json::json;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct McpServerProcessSpec {
    pub program: PathBuf,
    pub args: Vec<String>,
    pub cwd: PathBuf,
    pub env: BTreeMap<String, OsString>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct McpServerInstallResult {
    pub manifest_path: PathBuf,
    pub preflight: Option<McpServerProcessSpec>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct McpServerLaunchSpec {
    pub preflight: Option<McpServerProcessSpec>,
    pub process: McpServerProcessSpec,
    pub endpoint: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct McpServerHealthSpec {
    pub endpoint: String,
    pub expected_tool_count: usize,
    pub readiness_error: String,
}

pub fn official_mcp_config(host: &str, port: u16, path: &str) -> serde_json::Value {
    let normalized_path = if path.starts_with('/') {
        path.to_string()
    } else {
        format!("/{path}")
    };
    json!({
        "transport": "http",
        "url": format!("http://{host}:{port}{normalized_path}")
    })
}

pub trait McpServerRuntimeAdapter: Send + Sync {
    fn server_id(&self) -> &str;
    fn manifest_path(&self) -> PathBuf;
    fn install(&self) -> Result<McpServerInstallResult>;
    fn launch_spec(&self) -> Result<McpServerLaunchSpec>;
    fn health_spec(&self) -> Result<McpServerHealthSpec>;
}
