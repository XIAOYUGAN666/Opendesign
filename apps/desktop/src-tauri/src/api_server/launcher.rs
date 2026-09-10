use std::{
    ffi::OsStr,
    net::SocketAddr,
    path::{Path, PathBuf},
    process::Stdio,
    time::Duration,
};

use tokio::process::{Child, Command};

use super::{
    types::{ApiServerInternalError, ApiServerLaunchConfig},
    ApiServerFuture,
};
use crate::process_tree::ProcessTreeGuard;

const PREFLIGHT_TIMEOUT: Duration = Duration::from_secs(5);
const MAX_LOG_PAYLOAD_BYTES: usize = 4096;
const SENSITIVE_LOG_MARKERS: [&str; 12] = [
    "authorization",
    "bearer ",
    "api_key",
    "api-key",
    "apikey",
    "password",
    "secret",
    "token",
    "api_server_public_token",
    "api_server_tauri_token",
    "api_server_agent_token",
    "api_server_data_dir",
];

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ApiServerCommand {
    pub program: &'static str,
    pub args: Vec<String>,
    pub cwd: PathBuf,
}

pub fn development_api_server_command(port: u16) -> ApiServerCommand {
    ApiServerCommand {
        program: "uv",
        args: [
            "run",
            "--frozen",
            "uvicorn",
            "src.interfaces.main:app",
            "--loop",
            "src.infrastructure.app_factory:uvicorn_selector_event_loop_factory",
            "--host",
            "127.0.0.1",
            "--port",
            &port.to_string(),
        ]
        .into_iter()
        .map(str::to_string)
        .collect(),
        cwd: default_api_server_cwd(),
    }
}

fn default_api_server_cwd() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("..")
        .join("..")
        .join("apps")
        .join("backend")
        .join("api-server")
}

pub(crate) trait ApiServerChild: Send + 'static {
    fn has_exited(&mut self) -> ApiServerFuture<'_, Result<bool, ApiServerInternalError>>;
    fn force_shutdown(&mut self) -> ApiServerFuture<'_, Result<(), ApiServerInternalError>>;
}

pub(crate) trait ApiServerLauncher: Send + Sync + 'static {
    fn preflight(&self) -> ApiServerFuture<'_, Result<(), ApiServerInternalError>>;
    fn spawn(
        &self,
        address: SocketAddr,
        config: ApiServerLaunchConfig,
    ) -> ApiServerFuture<'_, Result<Box<dyn ApiServerChild>, ApiServerInternalError>>;
}

#[derive(Debug, Clone, Copy, Default)]
pub(crate) struct DevelopmentApiServerLauncher;

impl ApiServerLauncher for DevelopmentApiServerLauncher {
    fn preflight(&self) -> ApiServerFuture<'_, Result<(), ApiServerInternalError>> {
        let project_dir = default_api_server_cwd();
        Box::pin(async move { validate_development_environment(&project_dir).await })
    }

    fn spawn(
        &self,
        address: SocketAddr,
        config: ApiServerLaunchConfig,
    ) -> ApiServerFuture<'_, Result<Box<dyn ApiServerChild>, ApiServerInternalError>> {
        Box::pin(async move { spawn_development_child(address, config).await })
    }
}

async fn validate_development_environment(
    project_dir: &Path,
) -> Result<(), ApiServerInternalError> {
    if !project_dir.is_dir() {
        return Err(ApiServerInternalError::DevelopmentEnvironment(
            "API Server directory is unavailable",
        ));
    }
    for required_file in ["pyproject.toml", "uv.lock"] {
        let path = project_dir.join(required_file);
        if !path.is_file() || std::fs::File::open(&path).is_err() {
            return Err(ApiServerInternalError::DevelopmentEnvironment(
                "API Server project files are unavailable",
            ));
        }
    }

    let mut child = Command::new(OsStr::new("uv"));
    child
        .arg("--version")
        .current_dir(project_dir)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    install_reviewed_ambient_environment(&mut child, project_dir);
    let mut child = child
        .spawn()
        .map_err(|_| ApiServerInternalError::DevelopmentEnvironment("uv is unavailable"))?;
    let status = match tokio::time::timeout(PREFLIGHT_TIMEOUT, child.wait()).await {
        Ok(result) => result
            .map_err(|_| ApiServerInternalError::DevelopmentEnvironment("uv preflight failed"))?,
        Err(_) => {
            let _ = child.start_kill();
            let _ = child.wait().await;
            return Err(ApiServerInternalError::DevelopmentEnvironment(
                "uv preflight timed out",
            ));
        }
    };
    if !status.success() {
        return Err(ApiServerInternalError::DevelopmentEnvironment(
            "uv preflight returned a failure",
        ));
    }
    Ok(())
}

struct ProductionChild {
    child: Child,
    process_tree: Option<ProcessTreeGuard>,
}

impl ApiServerChild for ProductionChild {
    fn has_exited(&mut self) -> ApiServerFuture<'_, Result<bool, ApiServerInternalError>> {
        Box::pin(async move {
            self.child
                .try_wait()
                .map(|status| status.is_some())
                .map_err(ApiServerInternalError::Process)
        })
    }

    fn force_shutdown(&mut self) -> ApiServerFuture<'_, Result<(), ApiServerInternalError>> {
        Box::pin(async move {
            if self
                .child
                .try_wait()
                .map_err(ApiServerInternalError::Process)?
                .is_none()
            {
                self.child
                    .start_kill()
                    .map_err(ApiServerInternalError::Shutdown)?;
                self.child
                    .wait()
                    .await
                    .map_err(ApiServerInternalError::Shutdown)?;
            }
            self.process_tree.take();
            Ok(())
        })
    }
}

async fn spawn_development_child(
    address: SocketAddr,
    config: ApiServerLaunchConfig,
) -> Result<Box<dyn ApiServerChild>, ApiServerInternalError> {
    let command = development_api_server_command(address.port());
    std::fs::create_dir_all(&config.data_dir).map_err(ApiServerInternalError::DataDirectory)?;

    let mut process = Command::new(command.program);
    process
        .args(&command.args)
        .current_dir(&command.cwd)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    install_reviewed_ambient_environment(&mut process, &command.cwd);
    process.envs(api_server_child_environment(&config));
    configure_process_group(&mut process);

    let mut child = process.spawn().map_err(ApiServerInternalError::Spawn)?;
    let pid = child.id().ok_or_else(|| {
        ApiServerInternalError::Spawn(std::io::Error::other("API Server child has no PID"))
    })?;
    let process_tree = match ProcessTreeGuard::attach(pid) {
        Ok(guard) => guard,
        Err(error) => {
            let _ = child.start_kill();
            let _ = child.wait().await;
            return Err(ApiServerInternalError::Spawn(error));
        }
    };
    Ok(Box::new(ProductionChild {
        child,
        process_tree: Some(process_tree),
    }))
}

fn api_server_child_environment(config: &ApiServerLaunchConfig) -> Vec<(String, String)> {
    vec![
        (
            "API_SERVER_PUBLIC_TOKEN".to_string(),
            config.public_token.secret().to_string(),
        ),
        (
            "API_SERVER_TAURI_TOKEN".to_string(),
            config.tauri_token.secret().to_string(),
        ),
        (
            "API_SERVER_AGENT_TOKEN".to_string(),
            config.agent_token.secret().to_string(),
        ),
        (
            "API_SERVER_DATA_DIR".to_string(),
            config.data_dir.to_string_lossy().into_owned(),
        ),
    ]
}

fn install_reviewed_ambient_environment(command: &mut Command, project_dir: &Path) {
    command.env_clear();
    for variable in ["SystemRoot", "PATH", "TEMP", "TMP"] {
        if let Some(value) = std::env::var_os(variable) {
            command.env(variable, value);
        }
    }
    command.env("PYTHONUTF8", "1");
    command.env("UV_CACHE_DIR", project_dir.join(".uv-cache"));
}

pub fn sanitize_api_server_log_line(channel: &str, line: &str) -> String {
    if SENSITIVE_LOG_MARKERS
        .iter()
        .any(|marker| line.to_ascii_lowercase().contains(marker))
    {
        return format!("[api-server][{channel}] [REDACTED]");
    }
    let mut end = line.len().min(MAX_LOG_PAYLOAD_BYTES);
    while end > 0 && !line.is_char_boundary(end) {
        end -= 1;
    }
    format!("[api-server][{channel}] {}", &line[..end])
}

#[cfg(windows)]
fn configure_process_group(command: &mut Command) {
    command.creation_flags(0x0000_0200);
}

#[cfg(not(windows))]
fn configure_process_group(_command: &mut Command) {}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use super::api_server_child_environment;
    use crate::api_server::types::ApiServerCredentials;

    #[test]
    fn child_environment_contains_only_the_scoped_api_credentials() {
        let credentials = ApiServerCredentials::generate().expect("generate credentials");
        let config = credentials.launch_config(PathBuf::from("data"));
        let environment = api_server_child_environment(&config);
        let keys: Vec<_> = environment.iter().map(|(key, _)| key.as_str()).collect();
        assert_eq!(
            keys,
            vec![
                "API_SERVER_PUBLIC_TOKEN",
                "API_SERVER_TAURI_TOKEN",
                "API_SERVER_AGENT_TOKEN",
                "API_SERVER_DATA_DIR",
            ]
        );
        assert_eq!(environment[0].1, config.public_token.secret());
        assert_eq!(environment[1].1, credentials.internal_token().secret());
        assert_eq!(environment[2].1, credentials.agent_token().secret());
        for (key, value) in environment {
            let line = format!("{key}={value}");
            assert_eq!(
                super::sanitize_api_server_log_line("stderr", &line),
                "[api-server][stderr] [REDACTED]"
            );
        }
    }
}
