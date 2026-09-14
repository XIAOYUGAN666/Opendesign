use std::{
    collections::BTreeMap,
    path::PathBuf,
    process::Stdio,
    sync::atomic::{AtomicBool, Ordering},
    time::Duration,
};

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use tokio::{
    io::{AsyncBufReadExt, AsyncReadExt, AsyncWriteExt, BufReader},
    process::{Child, Command},
    sync::Mutex,
};
use zeroize::Zeroize;

use super::{
    secrets::SecretValue,
    types::{valid_connector_id, valid_digest, PluginError, MAX_REVISION},
};
use crate::process_tree::ProcessTreeGuard;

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

#[derive(Clone)]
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
    child: Child,
    _tree: ProcessTreeGuard,
    pub ready: ProviderReadyV1,
}

impl ProviderProcess {
    pub async fn start(
        launch: &ProviderLaunch,
        secret: &SecretValue,
        timeout: Duration,
    ) -> Result<Self, PluginError> {
        validate_launch(launch)?;
        let executable = provider_process_path(&launch.executable)?;
        let working_directory = provider_process_path(&launch.working_directory)?;
        let mut command = Command::new(executable);
        command
            .args(["-I", "-s", "-B", "-m", &launch.module])
            .current_dir(working_directory)
            .env_clear()
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .kill_on_drop(true);
        for name in [
            "SystemRoot",
            "WINDIR",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "APPDATA",
            "LOCALAPPDATA",
        ] {
            if let Some(value) = std::env::var_os(name) {
                command.env(name, value);
            }
        }
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            command
                .as_std_mut()
                .creation_flags(0x0000_0004 | 0x0000_0200);
        }
        let mut child = command
            .spawn()
            .map_err(|_| PluginError::ProviderStartFailed)?;
        let pid = child.id().ok_or(PluginError::ProviderStartFailed)?;
        let tree = ProcessTreeGuard::attach_and_resume(pid)
            .map_err(|_| PluginError::ProviderStartFailed)?;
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
        let mut stdin = child.stdin.take().ok_or(PluginError::ProviderStartFailed)?;
        let write = stdin.write_all(&bytes).await.map(|_| ());
        bytes.zeroize();
        write.map_err(|_| PluginError::ProviderStartFailed)?;
        stdin
            .shutdown()
            .await
            .map_err(|_| PluginError::ProviderStartFailed)?;
        drop(stdin);
        let stdout = child
            .stdout
            .take()
            .ok_or(PluginError::ProviderStartFailed)?;
        let mut reader = BufReader::new(stdout).take((READY_LIMIT + 1) as u64);
        let mut line = Vec::new();
        let length = tokio::time::timeout(timeout, reader.read_until(b'\n', &mut line))
            .await
            .map_err(|_| {
                eprintln!("[plugin][start] readyTimeout");
                PluginError::ProviderStartFailed
            })?
            .map_err(|_| {
                eprintln!("[plugin][start] readyReadFailed");
                PluginError::ProviderStartFailed
            })?;
        if length == 0 || length > READY_LIMIT || line.last() != Some(&b'\n') {
            eprintln!("[plugin][start] readyMissing");
            return Err(PluginError::ProviderStartFailed);
        }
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
        if child
            .try_wait()
            .map_err(|_| PluginError::ProviderStartFailed)?
            .is_some()
        {
            eprintln!("[plugin][start] providerExitedAfterReady");
            return Err(PluginError::ProviderExited);
        }
        Ok(Self {
            child,
            _tree: tree,
            ready,
        })
    }

    pub async fn stop(mut self, timeout: Duration) -> Result<(), PluginError> {
        if self
            .child
            .try_wait()
            .map_err(|_| PluginError::ProviderExited)?
            .is_some()
        {
            return Ok(());
        }
        let _ = self.child.start_kill();
        tokio::time::timeout(timeout, self.child.wait())
            .await
            .map_err(|_| PluginError::ProviderExited)?
            .map_err(|_| PluginError::ProviderExited)?;
        Ok(())
    }
}

#[cfg(windows)]
fn provider_process_path(path: &std::path::Path) -> Result<PathBuf, PluginError> {
    use std::os::windows::ffi::{OsStrExt, OsStringExt};
    use windows_sys::Win32::Storage::FileSystem::GetShortPathNameW;

    let source = path
        .as_os_str()
        .encode_wide()
        .chain(std::iter::once(0))
        .collect::<Vec<_>>();
    let mut target = vec![0_u16; 32_768];
    // The Store runtime can redirect AppData to a much deeper physical path.
    // CPython's import traversal must receive the existing directory's short
    // Windows spelling so generated Dlubal SDK module paths remain addressable.
    let length =
        unsafe { GetShortPathNameW(source.as_ptr(), target.as_mut_ptr(), target.len() as u32) }
            as usize;
    if length == 0 || length >= target.len() {
        return Err(PluginError::ProviderStartFailed);
    }
    Ok(std::ffi::OsString::from_wide(&target[..length]).into())
}

#[cfg(not(windows))]
fn provider_process_path(path: &std::path::Path) -> Result<PathBuf, PluginError> {
    Ok(path.to_path_buf())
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
            if process
                .child
                .try_wait()
                .map_err(|_| PluginError::ProviderExited)?
                .is_none()
            {
                return Ok(process.ready.clone());
            }
            processes.remove(&launch.connector_instance_id);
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
        if process
            .child
            .try_wait()
            .map_err(|_| PluginError::ProviderExited)?
            .is_none()
        {
            return Ok(true);
        }
        processes.remove(connector);
        Ok(false)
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
