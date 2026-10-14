//! Dlubal RFEM startup envelope and Provider readiness contract.

use std::{
    collections::BTreeMap,
    path::PathBuf,
    sync::atomic::{AtomicBool, Ordering},
    time::Duration,
};

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use tokio::sync::Mutex;
use zeroize::Zeroize;

use super::secrets::SecretValue;
use crate::plugins::host::{
    runtime::ManagedProviderProcess,
    types::{valid_connector_id, valid_digest, PluginError, MAX_REVISION},
};

const READY_LIMIT: usize = 64 * 1024;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum ProcessState {
    Stopped,
    Starting,
    Running,
    Stopping,
    Failed,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ProviderReadyV1 {
    pub schema_version: u32,
    pub kind: String,
    pub connector_instance_id: String,
    pub generation: u64,
    pub provider_build_id: String,
    pub port: u16,
}

#[derive(Clone, PartialEq, Eq)]
pub struct ProviderLaunch {
    pub executable: PathBuf,
    pub working_directory: PathBuf,
    pub module: String,
    pub connector_instance_id: String,
    pub generation: u64,
    pub port: u16,
    pub bearer_token: String,
    pub credential_revision: u64,
    pub execution_database: PathBuf,
    pub software_identity: String,
    pub software_build: String,
    pub provider_build_id: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Envelope<'a> {
    schema_version: u32,
    connector_instance_id: &'a str,
    generation: u64,
    bind: Bind,
    bearer_token: &'a str,
    credential: Credential<'a>,
    data: Data,
    software: Software<'a>,
    provider_build_id: &'a str,
}
#[derive(Serialize)]
struct Bind {
    host: &'static str,
    port: u16,
    path: &'static str,
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Credential<'a> {
    field_id: &'static str,
    revision: u64,
    value: &'a str,
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Data {
    execution_database: String,
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Software<'a> {
    safe_identity: &'a str,
    build: &'a str,
}

pub struct ProviderProcess {
    runtime: ManagedProviderProcess,
    launch: LaunchIdentity,
    pub ready: ProviderReadyV1,
}

struct LaunchIdentity(ProviderLaunch);

impl Drop for LaunchIdentity {
    fn drop(&mut self) {
        self.0.bearer_token.zeroize();
    }
}

impl ProviderProcess {
    pub async fn start(
        launch: &ProviderLaunch,
        secret: &SecretValue,
        timeout: Duration,
    ) -> Result<Self, PluginError> {
        validate_launch(launch)?;
        let envelope = Envelope {
            schema_version: 1,
            connector_instance_id: &launch.connector_instance_id,
            generation: launch.generation,
            bind: Bind {
                host: "127.0.0.1",
                port: launch.port,
                path: "/mcp",
            },
            bearer_token: &launch.bearer_token,
            credential: Credential {
                field_id: "dlubal-api-key",
                revision: launch.credential_revision,
                value: secret.expose_str(),
            },
            data: Data {
                execution_database: provider_path(&launch.execution_database)?,
            },
            software: Software {
                safe_identity: &launch.software_identity,
                build: &launch.software_build,
            },
            provider_build_id: &launch.provider_build_id,
        };
        let mut bytes = serde_json::to_vec(&envelope).map_err(|_| PluginError::InvalidContract)?;
        if bytes.len() > READY_LIMIT {
            bytes.zeroize();
            return Err(PluginError::InvalidContract);
        }
        let started = ManagedProviderProcess::start(
            &launch.executable,
            &launch.working_directory,
            &launch.module,
            &bytes,
            launch.generation,
            timeout,
        )
        .await;
        bytes.zeroize();
        let (mut runtime, line) = started?;
        let ready: ProviderReadyV1 = serde_json::from_slice(&line).map_err(|_| {
            eprintln!("[plugin][start] readyContractInvalid");
            PluginError::ProviderStartFailed
        })?;
        if ready.schema_version != 1
            || ready.kind != "ready"
            || ready.connector_instance_id != launch.connector_instance_id
            || ready.generation != launch.generation
            || ready.provider_build_id != launch.provider_build_id
            || ready.port != launch.port
        {
            eprintln!("[plugin][start] readyIdentityMismatch");
            return Err(PluginError::ProviderStartFailed);
        }
        if !runtime.is_running()? {
            return Err(PluginError::ProviderExited);
        }
        // No production typed status contract has been published yet; never infer idle.
        runtime.observe(None);
        Ok(Self {
            runtime,
            launch: LaunchIdentity(launch.clone()),
            ready,
        })
    }

    pub async fn stop(self, timeout: Duration) -> Result<(), PluginError> {
        self.runtime.stop(timeout).await
    }
}

fn provider_path(path: &std::path::Path) -> Result<String, PluginError> {
    let encoded = path.to_str().ok_or(PluginError::InvalidContract)?;
    #[cfg(windows)]
    {
        let encoded = encoded.strip_prefix(r"\\?\").unwrap_or(encoded);
        if encoded.len() < 3
            || encoded.as_bytes().get(1) != Some(&b':')
            || !matches!(encoded.as_bytes().get(2), Some(b'\\' | b'/'))
            || encoded.chars().any(char::is_control)
        {
            return Err(PluginError::InvalidContract);
        }
        Ok(encoded.to_owned())
    }
    #[cfg(not(windows))]
    {
        if !path.is_absolute() || encoded.chars().any(char::is_control) {
            return Err(PluginError::InvalidContract);
        }
        Ok(encoded.to_owned())
    }
}

fn validate_launch(value: &ProviderLaunch) -> Result<(), PluginError> {
    if !valid_connector_id(&value.connector_instance_id)
        || value.generation == 0
        || value.generation > MAX_REVISION
        || value.port < 1024
        || value.bearer_token.len() < 32
        || value.bearer_token.len() > 512
        || !value
            .bearer_token
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-'))
        || value.credential_revision == 0
        || !valid_digest(&value.provider_build_id)
        || value.module != "dlubal_rfem_mcp.managed_bootstrap"
        || value.software_build != "6.14.0013.249"
        || !value.software_identity.starts_with("si_")
        || !value.execution_database.is_absolute()
    {
        return Err(PluginError::InvalidContract);
    }
    for path in [
        &value.executable,
        &value.working_directory,
        &value.execution_database,
    ] {
        if !path.is_absolute() {
            return Err(PluginError::InvalidContract);
        }
        provider_path(path)?;
    }
    Ok(())
}

pub struct ProviderLifecycle {
    processes: Mutex<BTreeMap<String, ProviderProcess>>,
    closed: AtomicBool,
}

impl Default for ProviderLifecycle {
    fn default() -> Self {
        Self {
            processes: Mutex::new(BTreeMap::new()),
            closed: AtomicBool::new(false),
        }
    }
}

impl ProviderLifecycle {
    pub async fn start(
        &self,
        launch: ProviderLaunch,
        secret: &SecretValue,
    ) -> Result<ProviderReadyV1, PluginError> {
        if self.closed.load(Ordering::Acquire) {
            return Err(PluginError::OperationCancelled);
        }
        let mut processes = self.processes.lock().await;
        if let Some(process) = processes.get_mut(&launch.connector_instance_id) {
            if process.launch.0 != launch {
                return Err(PluginError::PluginBusy);
            }
            match process.runtime.is_running() {
                Ok(true) => return Ok(process.ready.clone()),
                Ok(false) => {
                    process.runtime.mark_unverifiable();
                    return Err(PluginError::PluginBusy);
                }
                Err(error) => {
                    process.runtime.mark_unverifiable();
                    return Err(error);
                }
            }
        }
        let process = ProviderProcess::start(&launch, secret, Duration::from_secs(30)).await?;
        let ready = process.ready.clone();
        processes.insert(launch.connector_instance_id, process);
        Ok(ready)
    }

    pub async fn stop(&self, connector: &str) -> Result<(), PluginError> {
        let process = self.processes.lock().await.remove(connector);
        match process {
            Some(process) => process.stop(Duration::from_secs(5)).await,
            None => Ok(()),
        }
    }

    pub async fn is_running(&self, connector: &str) -> Result<bool, PluginError> {
        let mut processes = self.processes.lock().await;
        let Some(process) = processes.get_mut(connector) else {
            return Ok(false);
        };
        let running = process.runtime.is_running();
        if !matches!(running, Ok(true)) {
            // Parent loss cannot settle logical references or descendant/background work.
            // Keep the Job owner and launch identity until trusted stop or Desktop shutdown.
            process.runtime.mark_unverifiable();
        }
        running
    }

    pub async fn shutdown(&self) {
        self.closed.store(true, Ordering::Release);
        let processes = std::mem::take(&mut *self.processes.lock().await);
        for (_, process) in processes {
            let _ = process.stop(Duration::from_secs(5)).await;
        }
    }
}

#[cfg(test)]
mod provider_path_tests {
    use std::path::Path;

    use super::provider_path;

    #[test]
    fn strips_windows_verbatim_prefix_from_provider_data_path() {
        assert_eq!(
            provider_path(Path::new(r"\\?\C:\plugin-data\executions.sqlite3")).unwrap(),
            r"C:\plugin-data\executions.sqlite3"
        );
    }
}
