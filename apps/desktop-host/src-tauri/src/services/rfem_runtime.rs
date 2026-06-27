use std::{
    collections::BTreeMap,
    ffi::OsString,
    path::{Path, PathBuf},
};

use anyhow::{anyhow, Context, Result};
use tokio::process::Command;

use crate::domain::mcp_manifest::McpManifest;

use super::{
    config_store::default_tool_history_path,
    mcp_server_runtime::{
        ProviderHealthSpec, ProviderInstallResult, ProviderLaunchSpec, ProviderProcessSpec,
        ProviderRuntimeAdapter,
    },
};

pub const RFEM_PROVIDER_ID: &str = "dlubal-rfem-mcp_server";

#[derive(Debug, Clone)]
pub struct RfemInstallRuntime {
    pub python: PathBuf,
    pub package_dir: PathBuf,
}

impl RfemInstallRuntime {
    pub fn manifest_path(&self) -> PathBuf {
        self.package_dir.join("manifest.json")
    }

    pub async fn preflight(&self) -> Result<()> {
        let status = Command::new(&self.python)
            .arg("-c")
            .arg(
                "from fastmcp import FastMCP; ".to_string()
                    + "from dlubal.api.rfem.application import Application; "
                    + "from dlubal_rfem_mcp_server.app import create_app",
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

    pub fn preflight_spec(&self) -> ProviderProcessSpec {
        ProviderProcessSpec {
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
    pub history_path: PathBuf,
}

impl RfemRuntime {
    pub fn manifest_path(&self) -> PathBuf {
        self.package_dir.join("manifest.json")
    }

    pub fn launch_spec(&self, port: u16) -> ProviderProcessSpec {
        let mut env = BTreeMap::new();
        env.insert(
            "OPENDESIGN_ENV_FILE".to_string(),
            self.env_file.clone().into_os_string(),
        );
        env.insert(
            "OPENDESIGN_TOOL_HISTORY_PATH".to_string(),
            self.history_path.clone().into_os_string(),
        );
        env.insert(
            "OPENDESIGN_RFEM_MCP_PORT".to_string(),
            OsString::from(port.to_string()),
        );
        ProviderProcessSpec {
            program: self.python.clone(),
            args: vec![
                "server.py".to_string(),
                "--host".to_string(),
                "127.0.0.1".to_string(),
                "--port".to_string(),
                port.to_string(),
                "--transport".to_string(),
                "streamable-http".to_string(),
            ],
            cwd: self.package_dir.clone(),
            env,
        }
    }

    pub fn preflight_spec(&self) -> ProviderProcessSpec {
        let mut env = BTreeMap::new();
        env.insert(
            "OPENDESIGN_ENV_FILE".to_string(),
            self.env_file.clone().into_os_string(),
        );
        ProviderProcessSpec {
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
                    + "from dlubal_rfem_mcp_server.app import create_app",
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
        let process_value = std::env::var("DLUBAL_RFEM_API_KEY").ok();
        self.validate_configuration_from(process_value.as_deref())
    }

    pub fn validate_configuration_from(&self, process_value: Option<&str>) -> Result<()> {
        if process_value.is_some_and(|value| !value.trim().is_empty()) {
            return Ok(());
        }

        let entries = dotenvy::from_path_iter(&self.env_file).map_err(|_| {
            anyhow!(
                "Unable to read OpenDesign environment file: {}",
                self.env_file.display()
            )
        })?;
        for entry in entries {
            let (name, value) = entry.map_err(|_| {
                anyhow!(
                    "Unable to read OpenDesign environment file: {}",
                    self.env_file.display()
                )
            })?;
            if name == "DLUBAL_RFEM_API_KEY" && !value.trim().is_empty() {
                return Ok(());
            }
        }

        Err(anyhow!(
            "Set DLUBAL_RFEM_API_KEY in {} and retry",
            self.env_file.display()
        ))
    }
}

#[derive(Debug, Clone)]
pub struct RfemProviderRuntimeAdapter {
    install_runtime: Option<RfemInstallRuntime>,
    install_error: Option<String>,
    runtime: Option<RfemRuntime>,
    runtime_error: Option<String>,
    manifest_path: PathBuf,
    port: u16,
}

impl RfemProviderRuntimeAdapter {
    pub fn from_environment(port: u16) -> Self {
        let install_result = resolve_rfem_install_runtime();
        let runtime_result = resolve_rfem_runtime();
        let manifest_path = install_result
            .as_ref()
            .map(RfemInstallRuntime::manifest_path)
            .or_else(|_| runtime_result.as_ref().map(RfemRuntime::manifest_path))
            .unwrap_or_else(|_| configured_rfem_package_dir().join("manifest.json"));
        Self {
            install_runtime: install_result.as_ref().ok().cloned(),
            install_error: install_result.err().map(|error| error.to_string()),
            runtime: runtime_result.as_ref().ok().cloned(),
            runtime_error: runtime_result.err().map(|error| error.to_string()),
            manifest_path,
            port,
        }
    }

    pub fn from_runtimes(
        install_runtime: RfemInstallRuntime,
        runtime: RfemRuntime,
        port: u16,
    ) -> Self {
        Self {
            manifest_path: install_runtime.manifest_path(),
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

impl ProviderRuntimeAdapter for RfemProviderRuntimeAdapter {
    fn provider_id(&self) -> &str {
        RFEM_PROVIDER_ID
    }

    fn manifest_path(&self) -> PathBuf {
        self.manifest_path.clone()
    }

    fn install(&self) -> Result<ProviderInstallResult> {
        let runtime = self.install_runtime.as_ref().ok_or_else(|| {
            anyhow!(self
                .install_error
                .clone()
                .unwrap_or_else(|| { "RFEM install runtime is unavailable".to_string() }))
        })?;
        Ok(ProviderInstallResult {
            manifest_path: runtime.manifest_path(),
            preflight: Some(runtime.preflight_spec()),
        })
    }

    fn launch_spec(&self) -> Result<ProviderLaunchSpec> {
        let runtime = self.runtime.as_ref().ok_or_else(|| {
            anyhow!(self
                .runtime_error
                .clone()
                .unwrap_or_else(|| "RFEM runtime is unavailable".to_string()))
        })?;
        runtime.validate_configuration()?;
        Ok(ProviderLaunchSpec {
            preflight: Some(runtime.preflight_spec()),
            process: runtime.launch_spec(self.port),
            endpoint: self.endpoint()?,
        })
    }

    fn health_spec(&self) -> Result<ProviderHealthSpec> {
        let manifest = McpManifest::from_path(&self.manifest_path)?;
        Ok(ProviderHealthSpec {
            endpoint: self.endpoint()?,
            expected_tool_count: manifest.tools.len(),
            readiness_error:
                "RFEM MCP server did not complete MCP initialize/tools/list before timeout"
                    .to_string(),
        })
    }
}

impl RfemProviderRuntimeAdapter {
    fn endpoint(&self) -> Result<String> {
        let manifest = McpManifest::from_path(&self.manifest_path)?;
        Ok(format!(
            "http://{}:{}{}",
            manifest.transport.host, self.port, manifest.transport.path
        ))
    }
}

pub fn resolve_rfem_runtime() -> Result<RfemRuntime> {
    let workspace_root = workspace_root();
    let python_candidates = configured_or_default(
        "OPENDESIGN_RFEM_PYTHON",
        workspace_root.join(".venvs/dlubal-rfem-mcp/Scripts/python.exe"),
    );
    let package_dir = configured_rfem_package_dir();
    let env_file = configured_path("OPENDESIGN_ENV_FILE")
        .unwrap_or_else(|| workspace_root.join("apps/agent-server/.env"));
    resolve_rfem_runtime_from(
        python_candidates,
        package_dir,
        env_file,
        default_tool_history_path(),
    )
}

pub fn resolve_rfem_install_runtime() -> Result<RfemInstallRuntime> {
    let workspace_root = workspace_root();
    resolve_rfem_install_runtime_from(
        configured_or_default(
            "OPENDESIGN_RFEM_PYTHON",
            workspace_root.join(".venvs/dlubal-rfem-mcp/Scripts/python.exe"),
        ),
        configured_rfem_package_dir(),
    )
}

pub fn default_rfem_package_dir() -> PathBuf {
    workspace_root().join("packages/mcp-servers/dlubal-rfem")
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
    history_path: PathBuf,
) -> Result<RfemRuntime> {
    let python = first_matching(python_candidates, Path::is_file)
        .ok_or_else(|| anyhow!("RFEM MCP runtime Python executable was not found"))?;
    if !package_dir.join("server.py").is_file() || !package_dir.join("manifest.json").is_file() {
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
        history_path,
    })
}

pub fn resolve_rfem_install_runtime_from(
    python_candidates: Vec<PathBuf>,
    package_dir: PathBuf,
) -> Result<RfemInstallRuntime> {
    let python = first_matching(python_candidates, Path::is_file)
        .ok_or_else(|| anyhow!("RFEM MCP runtime Python executable was not found"))?;
    if !package_dir.join("server.py").is_file() || !package_dir.join("manifest.json").is_file() {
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

fn first_matching(candidates: Vec<PathBuf>, predicate: impl Fn(&Path) -> bool) -> Option<PathBuf> {
    candidates.into_iter().find(|path| predicate(path))
}

fn rfem_import_check() -> String {
    "from fastmcp import FastMCP; ".to_string()
        + "from dlubal.api.rfem.application import Application; "
        + "from dlubal_rfem_mcp_server.app import create_app"
}
