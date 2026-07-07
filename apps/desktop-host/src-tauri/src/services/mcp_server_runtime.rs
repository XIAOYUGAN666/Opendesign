use std::{collections::BTreeMap, ffi::OsString, path::PathBuf};

use anyhow::Result;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct McpServerProcessSpec {
    pub program: PathBuf,
    pub args: Vec<String>,
    pub cwd: PathBuf,
    pub env: BTreeMap<String, OsString>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct McpServerInstallResult {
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
    pub readiness_error: String,
}

pub trait McpServerRuntimeAdapter: Send + Sync {
    fn server_id(&self) -> &str;
    fn install(&self) -> Result<McpServerInstallResult>;
    fn launch_spec(&self) -> Result<McpServerLaunchSpec>;
    fn health_spec(&self) -> Result<McpServerHealthSpec>;
}
