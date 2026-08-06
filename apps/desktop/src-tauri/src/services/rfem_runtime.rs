use std::{
    collections::BTreeMap,
    ffi::OsString,
    fs,
    path::{Path, PathBuf},
};

use anyhow::{anyhow, Context, Result};
use tokio::process::Command;

use super::mcp_server_runtime::{
    McpServerHealthSpec, McpServerInstallResult, McpServerLaunchSpec, McpServerProcessSpec,
    McpServerRuntimeAdapter,
};

pub const RFEM_MCP_SERVER_ID: &str = "dlubal-rfem-mcp_server";
pub const RFEM_MCP_ENDPOINT_PATH: &str = "/mcp";

#[derive(Debug, Clone)]
pub struct RfemInstallRuntime {
    pub python: PathBuf,
    pub package_dir: PathBuf,
}

impl RfemInstallRuntime {
    pub async fn preflight(&self) -> Result<()> {
        let status = Command::new(&self.python)
            .arg("-c")
            .arg(
                "from fastmcp import FastMCP; ".to_string()
                    + "from dlubal.api.rfem.application import Application; "
                    + "from dlubal_rfem_mcp.server import create_app",
            )
            .current_dir(&self.package_dir)
            .status()
            .await
            .context("Failed to execute RFEM MCP install preflight")?;
        if !status.success() {
            return Err(anyhow!("RFEM MCP Python import preflight failed"));
        }
        Ok(())
    }

    pub fn preflight_spec(&self) -> McpServerProcessSpec {
        McpServerProcessSpec {
            program: self.python.clone(),
            args: vec!["-c".to_string(), rfem_import_check()],
            cwd: self.package_dir.clone(),
            env: BTreeMap::new(),
        }
    }
}

#[derive(Debug, Clone)]
pub struct RfemRuntime {
    pub python: PathBuf,
    pub package_dir: PathBuf,
    pub env_file: PathBuf,
}

impl RfemRuntime {
    pub fn launch_spec(&self, port: u16) -> McpServerProcessSpec {
        let mut env = BTreeMap::new();
        env.insert(
            "OPENDESIGN_ENV_FILE".to_string(),
            self.env_file.clone().into_os_string(),
        );
        env.insert("PORT".to_string(), OsString::from(port.to_string()));
        env.insert("PYTHONUNBUFFERED".to_string(), OsString::from("1"));
        McpServerProcessSpec {
            program: self.python.clone(),
            args: vec!["-m".to_string(), "dlubal_rfem_mcp".to_string()],
            cwd: self.package_dir.clone(),
            env,
        }
    }

    pub fn preflight_spec(&self) -> McpServerProcessSpec {
        let mut env = BTreeMap::new();
        env.insert(
            "OPENDESIGN_ENV_FILE".to_string(),
            self.env_file.clone().into_os_string(),
        );
        McpServerProcessSpec {
            program: self.python.clone(),
            args: vec!["-c".to_string(), rfem_import_check()],
            cwd: self.package_dir.clone(),
            env,
        }
    }

    pub async fn preflight(&self) -> Result<()> {
        let status = Command::new(&self.python)
            .arg("-c")
            .arg(
                "from fastmcp import FastMCP; ".to_string()
                    + "from dlubal.api.rfem.application import Application; "
                    + "from dlubal_rfem_mcp.server import create_app",
            )
            .current_dir(&self.package_dir)
            .env("OPENDESIGN_ENV_FILE", &self.env_file)
            .status()
            .await
            .context("Failed to execute RFEM MCP preflight")?;
        if !status.success() {
            return Err(anyhow!("RFEM MCP Python import preflight failed"));
        }
        Ok(())
    }

    pub fn validate_configuration(&self) -> Result<()> {
        let process_rfem_value = std::env::var("DLUBAL_RFEM_API_KEY").ok();
        self.validate_configuration_from_sources(process_rfem_value.as_deref(), None, true)
    }

    pub fn validate_configuration_from(&self, process_value: Option<&str>) -> Result<()> {
        self.validate_configuration_from_sources(process_value, None, false)
    }

    pub fn validate_configuration_from_sources(
        &self,
        process_rfem_value: Option<&str>,
        _process_official_value: Option<&str>,
        allow_config_ini: bool,
    ) -> Result<()> {
        if process_rfem_value.is_some_and(|value| !value.trim().is_empty()) {
            return Ok(());
        }

        let entries = self.env_entries()?;
        if entries
            .iter()
            .any(|(name, value)| name == "DLUBAL_RFEM_API_KEY" && !value.trim().is_empty())
        {
            return Ok(());
        }

        if allow_config_ini {
            let api_key_name = entries
                .iter()
                .find_map(|(name, value)| {
                    if name == "DLUBAL_RFEM_API_KEY_NAME" && !value.trim().is_empty() {
                        Some(value.trim())
                    } else {
                        None
                    }
                })
                .unwrap_or("default");
            if self.official_config_ini_has_api_key(api_key_name, &entries) {
                return Ok(());
            }
        }

        Err(anyhow!(
            "Set DLUBAL_RFEM_API_KEY or Dlubal config.ini in {} and retry",
            self.env_file.display()
        ))
    }

    fn env_entries(&self) -> Result<Vec<(String, String)>> {
        let entries = dotenvy::from_path_iter(&self.env_file).map_err(|_| {
            anyhow!(
                "Unable to read OpenDesign environment file: {}",
                self.env_file.display()
            )
        })?;
        entries
            .map(|entry| {
                entry.map_err(|_| {
                    anyhow!(
                        "Unable to read OpenDesign environment file: {}",
                        self.env_file.display()
                    )
                })
            })
            .collect()
    }

    fn official_config_ini_has_api_key(
        &self,
        api_key_name: &str,
        entries: &[(String, String)],
    ) -> bool {
        self.official_config_ini_candidates(entries)
            .iter()
            .any(|path| {
                fs::read_to_string(path)
                    .map(|content| ini_api_keys_section_has_value(&content, api_key_name))
                    .unwrap_or(false)
            })
    }

    fn official_config_ini_candidates(&self, entries: &[(String, String)]) -> Vec<PathBuf> {
        let mut candidates = Vec::new();
        if let Some(local_app_data) =
            std::env::var_os("LOCALAPPDATA").filter(|value| !value.is_empty())
        {
            candidates.push(
                PathBuf::from(local_app_data)
                    .join("Dlubal")
                    .join("api")
                    .join("config.ini"),
            );
        }
        if let Some(rfem_exe_path) = rfem_exe_path_from_entries(entries)
            .or_else(|| std::env::var_os("DLUBAL_RFEM_EXE_PATH").map(PathBuf::from))
        {
            candidates.push(
                rfem_exe_path
                    .parent()
                    .unwrap_or_else(|| Path::new(""))
                    .join("Lib")
                    .join("site-packages")
                    .join("dlubal")
                    .join("api")
                    .join("config.ini"),
            );
        }
        candidates
    }
}

fn rfem_exe_path_from_entries(entries: &[(String, String)]) -> Option<PathBuf> {
    entries.iter().find_map(|(name, value)| {
        if name == "DLUBAL_RFEM_EXE_PATH" && !value.trim().is_empty() {
            Some(PathBuf::from(value.trim()))
        } else {
            None
        }
    })
}

fn ini_api_keys_section_has_value(content: &str, key_name: &str) -> bool {
    let mut in_api_keys = false;
    for line in content.lines() {
        let line = line.trim();
        if line.is_empty() || line.starts_with('#') || line.starts_with(';') {
            continue;
        }
        if line.starts_with('[') && line.ends_with(']') {
            in_api_keys = line[1..line.len() - 1].trim() == "api_keys";
            continue;
        }
        if in_api_keys {
            if let Some((name, value)) = line.split_once('=') {
                if name.trim() == key_name && !value.trim().is_empty() {
                    return true;
                }
            }
        }
    }
    false
}

#[derive(Debug, Clone)]
pub struct RfemMcpServerRuntimeAdapter {
    install_runtime: Option<RfemInstallRuntime>,
    install_error: Option<String>,
    runtime: Option<RfemRuntime>,
    runtime_error: Option<String>,
    port: u16,
}

impl RfemMcpServerRuntimeAdapter {
    pub fn from_environment(port: u16) -> Self {
        let install_result = resolve_rfem_install_runtime();
        let runtime_result = resolve_rfem_runtime();
        Self {
            install_runtime: install_result.as_ref().ok().cloned(),
            install_error: install_result.err().map(|error| error.to_string()),
            runtime: runtime_result.as_ref().ok().cloned(),
            runtime_error: runtime_result.err().map(|error| error.to_string()),
            port,
        }
    }

    pub fn from_runtimes(
        install_runtime: RfemInstallRuntime,
        runtime: RfemRuntime,
        port: u16,
    ) -> Self {
        Self {
            install_runtime: Some(install_runtime),
            install_error: None,
            runtime: Some(runtime),
            runtime_error: None,
            port,
        }
    }

    pub fn from_runtime(runtime: RfemRuntime, port: u16) -> Self {
        let install_runtime = RfemInstallRuntime {
            python: runtime.python.clone(),
            package_dir: runtime.package_dir.clone(),
        };
        Self::from_runtimes(install_runtime, runtime, port)
    }
}

impl McpServerRuntimeAdapter for RfemMcpServerRuntimeAdapter {
    fn server_id(&self) -> &str {
        RFEM_MCP_SERVER_ID
    }

    fn install(&self) -> Result<McpServerInstallResult> {
        let runtime = self.install_runtime.as_ref().ok_or_else(|| {
            anyhow!(self
                .install_error
                .clone()
                .unwrap_or_else(|| { "RFEM install runtime is unavailable".to_string() }))
        })?;
        Ok(McpServerInstallResult {
            preflight: Some(runtime.preflight_spec()),
        })
    }

    fn launch_spec(&self) -> Result<McpServerLaunchSpec> {
        let runtime = self.runtime.as_ref().ok_or_else(|| {
            anyhow!(self
                .runtime_error
                .clone()
                .unwrap_or_else(|| "RFEM runtime is unavailable".to_string()))
        })?;
        runtime.validate_configuration()?;
        Ok(McpServerLaunchSpec {
            preflight: Some(runtime.preflight_spec()),
            process: runtime.launch_spec(self.port),
            endpoint: self.endpoint()?,
        })
    }

    fn health_spec(&self) -> Result<McpServerHealthSpec> {
        Ok(McpServerHealthSpec {
            endpoint: self.endpoint()?,
            readiness_error:
                "RFEM MCP server did not complete MCP initialize/tools/list before timeout"
                    .to_string(),
        })
    }
}

impl RfemMcpServerRuntimeAdapter {
    fn endpoint(&self) -> Result<String> {
        Ok(format!(
            "http://127.0.0.1:{}{}",
            self.port, RFEM_MCP_ENDPOINT_PATH
        ))
    }
}

pub fn resolve_rfem_runtime() -> Result<RfemRuntime> {
    let workspace_root = workspace_root();
    let python_candidates = configured_or_default(
        "OPENDESIGN_RFEM_PYTHON",
        workspace_root.join("apps/backend/mcp-providers/dlubal-rfem/.venv/Scripts/python.exe"),
    );
    let package_dir = configured_rfem_package_dir();
    let env_file =
        configured_path("OPENDESIGN_ENV_FILE").unwrap_or_else(default_rfem_env_file_path);
    resolve_rfem_runtime_from(python_candidates, package_dir, env_file)
}

pub fn resolve_rfem_install_runtime() -> Result<RfemInstallRuntime> {
    resolve_rfem_install_runtime_from(
        configured_or_default("OPENDESIGN_RFEM_PYTHON", default_rfem_python_path()),
        configured_rfem_package_dir(),
    )
}

pub fn default_rfem_python_path() -> PathBuf {
    workspace_root().join("apps/backend/mcp-providers/dlubal-rfem/.venv/Scripts/python.exe")
}

pub fn default_rfem_package_dir() -> PathBuf {
    workspace_root().join("apps/backend/mcp-providers/dlubal-rfem")
}

pub fn default_rfem_env_file_path() -> PathBuf {
    default_rfem_package_dir().join(".env")
}

pub fn configured_rfem_package_dir() -> PathBuf {
    configured_path("OPENDESIGN_RFEM_PACKAGE_DIR").unwrap_or_else(default_rfem_package_dir)
}

fn workspace_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..")
}

pub fn resolve_rfem_runtime_from(
    python_candidates: Vec<PathBuf>,
    package_dir: PathBuf,
    env_file: PathBuf,
) -> Result<RfemRuntime> {
    let python = first_matching(python_candidates, Path::is_file)
        .ok_or_else(|| anyhow!("RFEM MCP runtime Python executable was not found"))?;
    if !rfem_package_entrypoint(&package_dir).is_file() {
        return Err(anyhow!("RFEM MCP runtime package directory is incomplete"));
    }
    if !env_file.is_file() {
        return Err(anyhow!(
            "RFEM MCP runtime environment file was not found: {}",
            env_file.display()
        ));
    }
    Ok(RfemRuntime {
        python,
        package_dir,
        env_file,
    })
}

pub fn resolve_rfem_install_runtime_from(
    python_candidates: Vec<PathBuf>,
    package_dir: PathBuf,
) -> Result<RfemInstallRuntime> {
    let python = first_matching(python_candidates, Path::is_file)
        .ok_or_else(|| anyhow!("RFEM MCP runtime Python executable was not found"))?;
    if !rfem_package_entrypoint(&package_dir).is_file() {
        return Err(anyhow!("RFEM MCP runtime package directory is incomplete"));
    }
    Ok(RfemInstallRuntime {
        python,
        package_dir,
    })
}

fn configured_path(name: &str) -> Option<PathBuf> {
    std::env::var_os(name)
        .filter(|value| !value.is_empty())
        .map(PathBuf::from)
}

fn configured_or_default(name: &str, default: PathBuf) -> Vec<PathBuf> {
    configured_path(name).map_or_else(|| vec![default], |path| vec![path])
}

fn rfem_package_entrypoint(package_dir: &Path) -> PathBuf {
    package_dir.join("dlubal_rfem_mcp").join("__main__.py")
}

fn first_matching(candidates: Vec<PathBuf>, predicate: impl Fn(&Path) -> bool) -> Option<PathBuf> {
    candidates.into_iter().find(|path| predicate(path))
}

fn rfem_import_check() -> String {
    "from fastmcp import FastMCP; ".to_string()
        + "from dlubal.api.rfem.application import Application; "
        + "from dlubal_rfem_mcp.server import create_app"
}
