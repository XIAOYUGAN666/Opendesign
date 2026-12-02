use std::{
    net::SocketAddr,
    path::{Path, PathBuf},
    process::Stdio,
    time::Duration,
};

use tokio::{
    io::{AsyncBufReadExt, AsyncRead, BufReader},
    process::{Child, Command},
};

use super::super::development::backend_dir;
use super::ApiServerEndpoint;
use super::{
    types::{AgentServerInternalError, AgentServerLaunchConfig},
    AgentServerFuture,
};
use crate::process_tree::ProcessTreeGuard;

const PREFLIGHT_TIMEOUT: Duration = Duration::from_secs(5);
const MAX_LOG_PAYLOAD_BYTES: usize = 4096;
const TAURI_TEST_MODE_ENV: &str = "TAURI_TEST_MODE";
const TEST_AGENT_STATE_DIR_ENV: &str = "AGENT_SERVER_TEST_STATE_DIR";
const TEST_AGENT_CONFIG_ENV: &str = "AGENT_SERVER_TEST_CONFIG";
const TEST_AGENT_STATE_DIR_PREFIX: &str = "opendesign-phase6-agent-";
const SENSITIVE_LOG_MARKERS: [&str; 15] = [
    "authorization",
    "bearer ",
    "api_key",
    "api-key",
    "apikey",
    "password",
    "secret",
    "token",
    "api_server_url",
    "api_server_agent_token",
    "agent_server_ui_token",
    "agent_server_runtime_token",
    "agent_server_control_token",
    "agent_server_url",
    "agent_server_state_dir",
];

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AgentServerCommand {
    pub program: PathBuf,
    pub args: Vec<String>,
    pub cwd: PathBuf,
    pub environment: Vec<(String, String)>,
}

pub fn development_agent_server_command(
    port: u16,
    api_server_endpoint: Option<ApiServerEndpoint>,
) -> AgentServerCommand {
    let cwd = backend_dir();
    let mut environment: Vec<_> = api_server_endpoint
        .into_iter()
        .map(|endpoint| ("API_SERVER_URL".to_string(), endpoint.as_str().to_string()))
        .collect();
    environment.push((
        "AGENT_SERVER_STATE_DIR".to_string(),
        cwd.join(".langgraph_api").to_string_lossy().into_owned(),
    ));
    AgentServerCommand {
        program: agent_server_python(&cwd),
        args: [
            "-m",
            "langgraph_cli",
            "dev",
            "--config",
            "langgraph.json",
            "--no-browser",
            "--no-reload",
            "--allow-blocking",
            "--n-jobs-per-worker",
            "8",
            "--host",
            "127.0.0.1",
            "--port",
            &port.to_string(),
        ]
        .into_iter()
        .map(str::to_string)
        .collect(),
        cwd,
        environment,
    }
}

fn development_agent_server_command_with_config(
    port: u16,
    config: &AgentServerLaunchConfig,
) -> Result<AgentServerCommand, AgentServerInternalError> {
    let (cwd, test_config) = resolve_agent_server_launch_paths()?;
    let state_dir = cwd.join(".langgraph_api");
    let mut args = Vec::with_capacity(14);
    args.extend(
        ["-m", "langgraph_cli", "dev", "--config"]
            .into_iter()
            .map(str::to_string),
    );
    args.push(
        test_config
            .as_deref()
            .map(|path| path.to_string_lossy().into_owned())
            .unwrap_or_else(|| "langgraph.json".to_string()),
    );
    args.extend(
        [
            "--no-browser",
            "--no-reload",
            "--allow-blocking",
            "--n-jobs-per-worker",
            "8",
            "--host",
            "127.0.0.1",
            "--port",
        ]
        .into_iter()
        .map(str::to_string),
    );
    args.push(port.to_string());
    Ok(AgentServerCommand {
        program: agent_server_python(&backend_dir()),
        args,
        cwd,
        environment: agent_server_child_environment(config, &state_dir),
    })
}

fn agent_server_python(workspace_dir: &Path) -> PathBuf {
    #[cfg(windows)]
    return workspace_dir
        .join(".venv")
        .join("Scripts")
        .join("python.exe");

    #[cfg(not(windows))]
    workspace_dir.join(".venv").join("bin").join("python")
}

fn development_test_mode_enabled() -> bool {
    cfg!(debug_assertions) && std::env::var(TAURI_TEST_MODE_ENV).ok().as_deref() == Some("1")
}

fn resolve_test_agent_state_dir(
    candidate: &Path,
    temp_dir: &Path,
) -> Result<PathBuf, AgentServerInternalError> {
    if !candidate.is_absolute() {
        return Err(AgentServerInternalError::DevelopmentEnvironment(
            "test Agent state directory must be absolute",
        ));
    }
    let canonical_temp = temp_dir.canonicalize().map_err(|_| {
        AgentServerInternalError::DevelopmentEnvironment("test temporary directory is unavailable")
    })?;
    let canonical_candidate = candidate.canonicalize().map_err(|_| {
        AgentServerInternalError::DevelopmentEnvironment(
            "test Agent state directory is unavailable",
        )
    })?;
    if !canonical_candidate.is_dir()
        || canonical_candidate.parent() != Some(canonical_temp.as_path())
    {
        return Err(AgentServerInternalError::DevelopmentEnvironment(
            "test Agent state directory must be a direct temporary child",
        ));
    }
    let name = canonical_candidate
        .file_name()
        .and_then(|name| name.to_str())
        .unwrap_or_default();
    let Some(run_id) = name.strip_prefix(TEST_AGENT_STATE_DIR_PREFIX) else {
        return Err(AgentServerInternalError::DevelopmentEnvironment(
            "test Agent state directory has an invalid name",
        ));
    };
    if run_id.is_empty()
        || !run_id
            .chars()
            .all(|character| character.is_ascii_alphanumeric() || character == '-')
    {
        return Err(AgentServerInternalError::DevelopmentEnvironment(
            "test Agent state directory has an invalid name",
        ));
    }
    Ok(canonical_candidate)
}

fn resolve_test_agent_config(
    candidate: &Path,
    state_dir: &Path,
) -> Result<PathBuf, AgentServerInternalError> {
    if !candidate.is_absolute() {
        return Err(AgentServerInternalError::DevelopmentEnvironment(
            "test Agent config must be absolute",
        ));
    }
    let canonical_candidate = candidate.canonicalize().map_err(|_| {
        AgentServerInternalError::DevelopmentEnvironment("test Agent config is unavailable")
    })?;
    if !canonical_candidate.is_file() || canonical_candidate.parent() != Some(state_dir) {
        return Err(AgentServerInternalError::DevelopmentEnvironment(
            "test Agent config must be inside the test state directory",
        ));
    }
    Ok(canonical_candidate)
}

fn resolve_agent_server_launch_paths(
) -> Result<(PathBuf, Option<PathBuf>), AgentServerInternalError> {
    let default_cwd = backend_dir();
    if !development_test_mode_enabled() {
        return Ok((default_cwd, None));
    }

    let state_dir = std::env::var_os(TEST_AGENT_STATE_DIR_ENV).ok_or(
        AgentServerInternalError::DevelopmentEnvironment(
            "test Agent state directory is not configured",
        ),
    )?;
    let config = std::env::var_os(TEST_AGENT_CONFIG_ENV).ok_or(
        AgentServerInternalError::DevelopmentEnvironment("test Agent config is not configured"),
    )?;
    let state_dir = resolve_test_agent_state_dir(Path::new(&state_dir), &std::env::temp_dir())?;
    let config = resolve_test_agent_config(Path::new(&config), &state_dir)?;
    Ok((state_dir, Some(config)))
}

pub(crate) trait AgentServerChild: Send + 'static {
    fn pid(&self) -> u32;
    fn has_exited(&mut self) -> AgentServerFuture<'_, Result<bool, AgentServerInternalError>>;
    fn request_graceful_shutdown(
        &mut self,
    ) -> AgentServerFuture<'_, Result<(), AgentServerInternalError>>;
    fn force_shutdown(&mut self) -> AgentServerFuture<'_, Result<(), AgentServerInternalError>>;
}

pub(crate) trait AgentServerLauncher: Send + Sync + 'static {
    fn preflight(&self) -> AgentServerFuture<'_, Result<(), AgentServerInternalError>>;
    fn spawn(
        &self,
        address: SocketAddr,
        config: AgentServerLaunchConfig,
    ) -> AgentServerFuture<'_, Result<Box<dyn AgentServerChild>, AgentServerInternalError>>;
}

#[derive(Debug, Clone, Copy, Default)]
pub(crate) struct DevelopmentAgentServerLauncher;

impl AgentServerLauncher for DevelopmentAgentServerLauncher {
    fn preflight(&self) -> AgentServerFuture<'_, Result<(), AgentServerInternalError>> {
        let workspace_dir = backend_dir();
        let python = agent_server_python(&workspace_dir);
        let launch_paths = resolve_agent_server_launch_paths();
        Box::pin(async move {
            let _ = launch_paths?;
            validate_development_environment(&workspace_dir, &python).await
        })
    }

    fn spawn(
        &self,
        address: SocketAddr,
        config: AgentServerLaunchConfig,
    ) -> AgentServerFuture<'_, Result<Box<dyn AgentServerChild>, AgentServerInternalError>> {
        Box::pin(async move { spawn_development_child(address, config).await })
    }
}

async fn validate_development_environment(
    workspace_dir: &Path,
    python: &Path,
) -> Result<(), AgentServerInternalError> {
    if !workspace_dir.is_dir() {
        return Err(AgentServerInternalError::DevelopmentEnvironment(
            "Agent Server directory is unavailable",
        ));
    }
    let config = workspace_dir.join("langgraph.json");
    if !config.is_file() || std::fs::File::open(&config).is_err() {
        return Err(AgentServerInternalError::DevelopmentEnvironment(
            "langgraph.json is unavailable",
        ));
    }

    if !python.is_file() {
        return Err(AgentServerInternalError::DevelopmentEnvironment(
            "Agent Server Python environment is unavailable",
        ));
    }
    let mut command = Command::new(python);
    command
        .args(["-m", "langgraph_cli", "--help"])
        .current_dir(workspace_dir)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    install_reviewed_ambient_environment(&mut command, workspace_dir);
    let mut child = command.spawn().map_err(|_| {
        AgentServerInternalError::DevelopmentEnvironment("Agent Server Python is unavailable")
    })?;

    let status = match tokio::time::timeout(PREFLIGHT_TIMEOUT, child.wait()).await {
        Ok(result) => result.map_err(|_| {
            AgentServerInternalError::DevelopmentEnvironment("Agent Server Python preflight failed")
        })?,
        Err(_) => {
            let _ = child.start_kill();
            let _ = child.wait().await;
            return Err(AgentServerInternalError::DevelopmentEnvironment(
                "Agent Server Python preflight timed out",
            ));
        }
    };
    if !status.success() {
        return Err(AgentServerInternalError::DevelopmentEnvironment(
            "Agent Server Python preflight returned a failure",
        ));
    }
    Ok(())
}

struct ProductionChild {
    child: Child,
    pid: u32,
    process_tree: Option<ProcessTreeGuard>,
}

impl AgentServerChild for ProductionChild {
    fn pid(&self) -> u32 {
        self.pid
    }

    fn has_exited(&mut self) -> AgentServerFuture<'_, Result<bool, AgentServerInternalError>> {
        Box::pin(async move {
            let root_exited = self
                .child
                .try_wait()
                .map_err(AgentServerInternalError::Process)?
                .is_some();
            if !root_exited {
                return Ok(false);
            }
            self.process_tree
                .as_ref()
                .map(ProcessTreeGuard::has_active_processes)
                .transpose()
                .map(|active| !active.unwrap_or(false))
                .map_err(AgentServerInternalError::Process)
        })
    }

    fn request_graceful_shutdown(
        &mut self,
    ) -> AgentServerFuture<'_, Result<(), AgentServerInternalError>> {
        Box::pin(async move {
            if self
                .child
                .try_wait()
                .map_err(AgentServerInternalError::Process)?
                .is_some()
            {
                return Ok(());
            }
            request_graceful_shutdown(&mut self.child, self.pid)
                .map_err(AgentServerInternalError::Shutdown)
        })
    }

    fn force_shutdown(&mut self) -> AgentServerFuture<'_, Result<(), AgentServerInternalError>> {
        Box::pin(async move {
            if self
                .child
                .try_wait()
                .map_err(AgentServerInternalError::Process)?
                .is_none()
            {
                self.child
                    .start_kill()
                    .map_err(AgentServerInternalError::Shutdown)?;
                self.child
                    .wait()
                    .await
                    .map_err(AgentServerInternalError::Shutdown)?;
            }
            self.process_tree.take();
            Ok(())
        })
    }
}

async fn spawn_development_child(
    address: SocketAddr,
    config: AgentServerLaunchConfig,
) -> Result<Box<dyn AgentServerChild>, AgentServerInternalError> {
    let command = development_agent_server_command_with_config(address.port(), &config)?;
    let mut process = Command::new(command.program);
    process
        .args(&command.args)
        .current_dir(&command.cwd)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    install_reviewed_ambient_environment(&mut process, &command.cwd);
    for (key, value) in &command.environment {
        process.env(key, value);
    }
    configure_process_group(&mut process);

    let mut child = process.spawn().map_err(AgentServerInternalError::Spawn)?;
    let pid = child.id().ok_or_else(|| {
        AgentServerInternalError::Spawn(std::io::Error::other("Agent Server child has no PID"))
    })?;
    let process_tree = match ProcessTreeGuard::attach(pid) {
        Ok(guard) => guard,
        Err(error) => {
            let _ = child.start_kill();
            let _ = child.wait().await;
            return Err(AgentServerInternalError::Spawn(error));
        }
    };

    if let Some(stdout) = child.stdout.take() {
        spawn_terminal_log_reader(stdout, "stdout");
    }
    if let Some(stderr) = child.stderr.take() {
        spawn_terminal_log_reader(stderr, "stderr");
    }
    Ok(Box::new(ProductionChild {
        child,
        pid,
        process_tree: Some(process_tree),
    }))
}

fn install_reviewed_ambient_environment(command: &mut Command, workspace_dir: &Path) {
    command.env_clear();
    for variable in ["SystemRoot", "PATH", "TEMP", "TMP"] {
        if let Some(value) = std::env::var_os(variable) {
            command.env(variable, value);
        }
    }
    // The Windows MCP SDK forwards this standard directory to local children.
    #[cfg(windows)]
    if let Some(profile) = std::env::var_os("USERPROFILE") {
        command.env("USERPROFILE", profile);
    }
    // LangGraph's UTF-8 resources must not inherit the Windows ANSI code page.
    command.env("PYTHONUTF8", "1");
    command.env("UV_CACHE_DIR", workspace_dir.join(".uv-cache"));
}

fn agent_server_child_environment(
    config: &AgentServerLaunchConfig,
    state_dir: &Path,
) -> Vec<(String, String)> {
    let mut environment = Vec::with_capacity(7);
    if let Some(runner) = &config.execution_runner {
        environment.push(("EXECUTION_RUNNER_URL".to_owned(), runner.endpoint.clone()));
        environment.push(("EXECUTION_RUNNER_TOKEN".to_owned(), runner.token.clone()));
    }
    if let Some(endpoint) = &config.api_server_endpoint {
        environment.push(("API_SERVER_URL".to_string(), endpoint.as_str().to_string()));
    }
    if let Some(token) = &config.api_server_agent_token {
        environment.push((
            "API_SERVER_AGENT_TOKEN".to_string(),
            token.secret().to_string(),
        ));
    }
    environment.push((
        "AGENT_SERVER_UI_TOKEN".to_string(),
        config.ui_token.secret().to_string(),
    ));
    environment.push((
        "AGENT_SERVER_RUNTIME_TOKEN".to_string(),
        config.runtime_token.secret().to_string(),
    ));
    environment.push((
        "AGENT_SERVER_CONTROL_TOKEN".to_string(),
        config.control_token.secret().to_string(),
    ));
    environment.push((
        "AGENT_SERVER_URL".to_string(),
        config.agent_server_url.clone(),
    ));
    environment.push((
        "AGENT_SERVER_STATE_DIR".to_string(),
        state_dir.to_string_lossy().into_owned(),
    ));
    environment
}

fn spawn_terminal_log_reader<R>(reader: R, channel: &'static str)
where
    R: AsyncRead + Unpin + Send + 'static,
{
    tokio::spawn(async move {
        let mut reader = BufReader::new(reader);
        stream_terminal_log_lines(&mut reader, channel).await;
    });
}

async fn stream_terminal_log_lines<R>(reader: &mut BufReader<R>, channel: &str)
where
    R: AsyncRead + Unpin,
{
    let mut payload = Vec::with_capacity(MAX_LOG_PAYLOAD_BYTES);
    let mut rolling = Vec::new();
    let max_marker_len = SENSITIVE_LOG_MARKERS
        .iter()
        .map(|marker| marker.len())
        .max()
        .unwrap_or(0);
    let mut sensitive = false;

    loop {
        let chunk = match reader.fill_buf().await {
            Ok(chunk) if !chunk.is_empty() => chunk,
            Ok(_) | Err(_) => {
                if !payload.is_empty() || !rolling.is_empty() {
                    print_terminal_log_line(channel, &payload, sensitive);
                }
                break;
            }
        };
        let mut consumed = 0;
        for (index, byte) in chunk.iter().copied().enumerate() {
            consumed = index + 1;
            if byte == b'\n' {
                print_terminal_log_line(channel, &payload, sensitive);
                payload.clear();
                rolling.clear();
                sensitive = false;
                continue;
            }
            if payload.len() < MAX_LOG_PAYLOAD_BYTES {
                payload.push(byte);
            }
            rolling.push(byte.to_ascii_lowercase());
            if rolling.len() > max_marker_len {
                let excess = rolling.len() - max_marker_len;
                rolling.drain(..excess);
            }
            if SENSITIVE_LOG_MARKERS
                .iter()
                .any(|marker| rolling.ends_with(marker.as_bytes()))
            {
                sensitive = true;
            }
        }
        reader.consume(consumed);
    }
}

fn print_terminal_log_line(channel: &str, payload: &[u8], sensitive: bool) {
    let line = if sensitive {
        format!("[agent-server][{channel}] [REDACTED]")
    } else {
        let mut text = String::from_utf8_lossy(payload).into_owned();
        if text.ends_with('\r') {
            text.pop();
        }
        sanitize_agent_server_log_line(channel, &text)
    };
    if channel == "stderr" {
        eprintln!("{line}");
    } else {
        println!("{line}");
    }
}

pub fn sanitize_agent_server_log_line(channel: &str, line: &str) -> String {
    if SENSITIVE_LOG_MARKERS
        .iter()
        .any(|marker| line.to_ascii_lowercase().contains(marker))
    {
        return format!("[agent-server][{channel}] [REDACTED]");
    }
    let mut end = line.len().min(MAX_LOG_PAYLOAD_BYTES);
    while end > 0 && !line.is_char_boundary(end) {
        end -= 1;
    }
    format!("[agent-server][{channel}] {}", &line[..end])
}

#[cfg(test)]
mod credential_scope_tests {
    use super::agent_server_child_environment;
    use crate::backend::agent::types::{
        AgentServerApiToken, AgentServerCredentials, AgentServerLaunchConfig, ApiServerEndpoint,
    };

    #[test]
    fn child_environment_contains_only_the_scoped_agent_credentials() {
        let credentials = AgentServerCredentials::generate().expect("generate credentials");
        let endpoint = ApiServerEndpoint::parse("http://127.0.0.1:8124").expect("endpoint");
        let config = AgentServerLaunchConfig {
            api_server_endpoint: Some(endpoint),
            api_server_agent_token: Some(AgentServerApiToken::from_secret("agent-api-token")),
            execution_runner: None,
            agent_server_url: "http://127.0.0.1:8123".to_string(),
            ui_token: credentials.ui_token.clone(),
            runtime_token: credentials.runtime_token.clone(),
            control_token: credentials.control_token.clone(),
        };
        let state_dir = std::env::temp_dir().join("agent-state-test");
        let environment = agent_server_child_environment(&config, &state_dir);
        let keys: Vec<_> = environment.iter().map(|(key, _)| key.as_str()).collect();
        assert_eq!(
            keys,
            vec![
                "API_SERVER_URL",
                "API_SERVER_AGENT_TOKEN",
                "AGENT_SERVER_UI_TOKEN",
                "AGENT_SERVER_RUNTIME_TOKEN",
                "AGENT_SERVER_CONTROL_TOKEN",
                "AGENT_SERVER_URL",
                "AGENT_SERVER_STATE_DIR",
            ]
        );
        assert_eq!(environment[1].1, "agent-api-token");
        assert_eq!(environment[2].1, credentials.ui_token.secret());
        assert_eq!(environment[3].1, credentials.runtime_token.secret());
        assert_eq!(environment[4].1, credentials.control_token.secret());
        assert!(environment[6].1.ends_with("agent-state-test"));
        for (key, value) in environment {
            let line = format!("{key}={value}");
            assert_eq!(
                super::sanitize_agent_server_log_line("stderr", &line),
                "[agent-server][stderr] [REDACTED]"
            );
        }
    }
}

#[cfg(windows)]
fn configure_process_group(command: &mut Command) {
    command.creation_flags(0x0000_0200);
}

#[cfg(not(windows))]
fn configure_process_group(_command: &mut Command) {}

#[cfg(windows)]
fn request_graceful_shutdown(child: &mut Child, pid: u32) -> std::io::Result<()> {
    const CTRL_BREAK_EVENT: u32 = 1;
    #[link(name = "kernel32")]
    extern "system" {
        fn AttachConsole(dw_process_id: u32) -> i32;
        fn FreeConsole() -> i32;
        fn GenerateConsoleCtrlEvent(dw_ctrl_event: u32, dw_process_group_id: u32) -> i32;
        fn GetConsoleWindow() -> *mut std::ffi::c_void;
    }
    if child.id().is_none() {
        return Ok(());
    }
    if unsafe { GenerateConsoleCtrlEvent(CTRL_BREAK_EVENT, pid) } != 0 {
        return Ok(());
    }
    let initial_error = std::io::Error::last_os_error();
    if !unsafe { GetConsoleWindow().is_null() } {
        return Err(initial_error);
    }
    // Packaged Tauri is a GUI process and usually has no console. The child
    // gets its own console, so the host must attach before addressing its group.
    if unsafe { AttachConsole(pid) } == 0 {
        return Err(std::io::Error::last_os_error());
    }
    let result = if unsafe { GenerateConsoleCtrlEvent(CTRL_BREAK_EVENT, pid) } == 0 {
        Err(std::io::Error::last_os_error())
    } else {
        Ok(())
    };
    if unsafe { FreeConsole() } == 0 && result.is_ok() {
        return Err(std::io::Error::last_os_error());
    }
    result
}

#[cfg(not(windows))]
fn request_graceful_shutdown(child: &mut Child, _pid: u32) -> std::io::Result<()> {
    child.start_kill()
}

#[cfg(test)]
mod tests {
    use super::{
        development_agent_server_command, resolve_test_agent_config, resolve_test_agent_state_dir,
        validate_development_environment,
    };
    use tempfile::tempdir;

    #[cfg(windows)]
    #[test]
    fn child_can_resolve_the_current_windows_user_profile() {
        let workspace = tempdir().unwrap();
        let mut child = tokio::process::Command::new("python.exe");
        super::install_reviewed_ambient_environment(&mut child, workspace.path());
        let profile = std::env::var_os("USERPROFILE").expect("Windows user profile");
        assert!(child
            .as_std()
            .get_envs()
            .any(|(name, value)| { name == "USERPROFILE" && value == Some(profile.as_os_str()) }));
    }

    #[test]
    fn development_command_does_not_reload_during_package_installation() {
        let command = development_agent_server_command(2024, None);

        assert!(command
            .args
            .iter()
            .any(|argument| argument == "--no-reload"));
    }

    #[test]
    fn configured_development_command_does_not_reload_during_package_installation() {
        let config =
            super::super::types::AgentServerStartContext::for_test(None).launch_config(2024);
        let command = super::development_agent_server_command_with_config(2024, &config)
            .expect("configured development command");
        assert_eq!(&command.args[..3], ["-m", "langgraph_cli", "dev"]);
        assert!(command
            .args
            .iter()
            .any(|argument| argument == "--no-reload"));
    }

    #[test]
    fn test_agent_state_dir_is_limited_to_a_named_direct_temp_child() {
        let temp = tempdir().expect("temporary root");
        let state = temp.path().join("opendesign-phase6-agent-run-01");
        std::fs::create_dir(&state).expect("state directory");

        let resolved = resolve_test_agent_state_dir(&state, temp.path()).expect("valid state");
        assert_eq!(resolved, state.canonicalize().expect("canonical state"));

        let nested = temp
            .path()
            .join("nested")
            .join("opendesign-phase6-agent-run-02");
        std::fs::create_dir_all(&nested).expect("nested state directory");
        assert!(resolve_test_agent_state_dir(&nested, temp.path()).is_err());

        let wrong_name = temp.path().join("agent-state");
        std::fs::create_dir(&wrong_name).expect("wrong state directory");
        assert!(resolve_test_agent_state_dir(&wrong_name, temp.path()).is_err());
    }

    #[test]
    fn test_agent_config_must_live_inside_the_validated_state_dir() {
        let temp = tempdir().expect("temporary root");
        let state = temp.path().join("opendesign-phase6-agent-run-03");
        std::fs::create_dir(&state).expect("state directory");
        let state = resolve_test_agent_state_dir(&state, temp.path()).expect("valid state");
        let config = state.join("langgraph.json");
        std::fs::write(&config, "{}").expect("config");

        assert_eq!(
            resolve_test_agent_config(&config, &state).expect("valid config"),
            config.canonicalize().expect("canonical config")
        );
        assert!(resolve_test_agent_config(temp.path(), &state).is_err());
    }

    #[tokio::test]
    async fn preflight_rejects_a_missing_python_program_without_reading_process_environment() {
        let workspace = tempdir().expect("workspace tempdir");
        std::fs::write(workspace.path().join("langgraph.json"), "{}").expect("config");
        let error = validate_development_environment(
            workspace.path(),
            &workspace.path().join("definitely-missing-python"),
        )
        .await
        .expect_err("missing Python");
        assert!(error
            .to_string()
            .contains("development environment unavailable"));
    }

    #[tokio::test]
    async fn preflight_rejects_a_missing_langgraph_config() {
        let workspace = tempdir().expect("workspace tempdir");
        let error =
            validate_development_environment(workspace.path(), &workspace.path().join("python"))
                .await
                .expect_err("missing config");
        assert!(error
            .to_string()
            .contains("development environment unavailable"));
    }

    #[cfg(windows)]
    #[tokio::test]
    async fn owned_child_stays_alive_while_the_watcher_replaces_its_worker() {
        use std::process::Stdio;

        use tokio::{
            io::{AsyncBufReadExt, AsyncWriteExt, BufReader},
            process::Command,
            time::{timeout, Duration},
        };

        use super::{AgentServerChild, ProductionChild};
        use crate::process_tree::ProcessTreeGuard;

        const CREATE_SUSPENDED: u32 = 0x0000_0004;
        const CREATE_NEW_PROCESS_GROUP: u32 = 0x0000_0200;
        let script = "$first = Start-Process -FilePath powershell.exe -ArgumentList '-NoProfile','-NonInteractive','-Command','exit 0' -WindowStyle Hidden -PassThru; $first.WaitForExit(); Write-Output 'reloading'; [Console]::ReadLine() | Out-Null; $second = Start-Process -FilePath powershell.exe -ArgumentList '-NoProfile','-NonInteractive','-Command','Start-Sleep -Seconds 60' -WindowStyle Hidden -PassThru; Write-Output $second.Id; [Console]::ReadLine() | Out-Null";
        let mut watcher = Command::new("powershell.exe");
        watcher
            .args(["-NoProfile", "-NonInteractive", "-Command", script])
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .creation_flags(CREATE_SUSPENDED | CREATE_NEW_PROCESS_GROUP);
        let mut root = watcher.spawn().expect("owned watcher");
        let pid = root.id().expect("watcher pid");
        let process_tree = ProcessTreeGuard::attach_and_resume(pid).expect("owned watcher tree");
        let mut input = root.stdin.take().expect("watcher input");
        let mut output = BufReader::new(root.stdout.take().expect("watcher output"));
        let mut phase = String::new();
        timeout(Duration::from_secs(5), output.read_line(&mut phase))
            .await
            .expect("first worker exit deadline")
            .expect("reload phase read");
        assert_eq!(phase.trim(), "reloading");
        let mut owned = ProductionChild {
            child: root,
            pid,
            process_tree: Some(process_tree),
        };
        assert!(!owned
            .has_exited()
            .await
            .expect("watcher survives worker exit"));
        input
            .write_all(b"continue\n")
            .await
            .expect("allow worker replacement");
        phase.clear();
        timeout(Duration::from_secs(5), output.read_line(&mut phase))
            .await
            .expect("replacement worker deadline")
            .expect("replacement pid read");
        assert!(phase.trim().parse::<u32>().is_ok());
        assert!(!owned
            .has_exited()
            .await
            .expect("watcher owns replacement worker"));
        owned
            .force_shutdown()
            .await
            .expect("owned fixture tree cleanup");
    }

    #[cfg(windows)]
    #[tokio::test]
    async fn owned_child_waits_for_descendants_after_launcher_exits() {
        use std::process::Stdio;

        use tokio::{
            io::{AsyncBufReadExt, BufReader},
            process::Command,
            time::{timeout, Duration},
        };

        use super::{AgentServerChild, ProductionChild};
        use crate::process_tree::ProcessTreeGuard;

        const CREATE_SUSPENDED: u32 = 0x0000_0004;
        const CREATE_NEW_PROCESS_GROUP: u32 = 0x0000_0200;

        let script = "$child = Start-Process -FilePath powershell.exe -ArgumentList '-NoProfile','-NonInteractive','-Command','Start-Sleep -Seconds 60' -WindowStyle Hidden -PassThru; $child.Id";
        let mut launcher = Command::new("powershell.exe");
        launcher
            .args(["-NoProfile", "-NonInteractive", "-Command", script])
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .creation_flags(CREATE_SUSPENDED | CREATE_NEW_PROCESS_GROUP);
        let mut root = launcher.spawn().expect("launcher process");
        let pid = root.id().expect("launcher pid");
        let process_tree = ProcessTreeGuard::attach_and_resume(pid).expect("owned process tree");

        let mut output = BufReader::new(root.stdout.take().expect("launcher stdout"));
        let mut descendant_pid = String::new();
        timeout(
            Duration::from_secs(5),
            output.read_line(&mut descendant_pid),
        )
        .await
        .expect("descendant pid timeout")
        .expect("descendant pid read");
        descendant_pid
            .trim()
            .parse::<u32>()
            .expect("numeric descendant pid");
        timeout(Duration::from_secs(5), root.wait())
            .await
            .expect("launcher exit timeout")
            .expect("launcher exit");

        let mut owned = ProductionChild {
            child: root,
            pid,
            process_tree: Some(process_tree),
        };
        assert!(
            !owned.has_exited().await.expect("owned tree state"),
            "the Agent child is still alive while an owned descendant remains"
        );
        owned.force_shutdown().await.expect("owned tree cleanup");
    }
}
