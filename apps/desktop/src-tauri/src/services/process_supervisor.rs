use std::{
    collections::HashMap,
    io::{Read, Write},
    net::{SocketAddr, TcpStream},
    path::PathBuf,
    process::Stdio,
    sync::{Mutex, OnceLock},
    time::Duration,
};

use anyhow::Result;
use tokio::{
    io::{AsyncBufReadExt, AsyncRead, BufReader},
    process::Child,
    process::Command,
    sync::Mutex as AsyncMutex,
    task,
};

use super::{
    mcp_server_logs::append_and_emit_mcp_server_log,
    mcp_server_runtime::{McpServerLaunchSpec, McpServerProcessSpec},
    process_tree::ProcessTreeGuard,
};

static AGENT_SERVER_CHILD: OnceLock<Mutex<Option<Child>>> = OnceLock::new();
const CONTROL_TOKEN_ENV: &str = "OPENDESIGN_MCP_CONTROL_TOKEN";

static MCP_SERVER_CHILDREN: OnceLock<AsyncMutex<HashMap<String, TrackedMcpServer>>> =
    OnceLock::new();

#[derive(Clone)]
pub(crate) struct ControlToken(String);

impl ControlToken {
    pub(crate) fn expose(&self) -> &str {
        &self.0
    }
}

impl std::fmt::Debug for ControlToken {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("ControlToken([REDACTED])")
    }
}

struct TrackedMcpServer {
    child: Child,
    _process_tree: ProcessTreeGuard,
    control_token: ControlToken,
}

pub(crate) fn generate_control_token() -> Result<ControlToken> {
    let mut bytes = [0_u8; 32];
    getrandom::fill(&mut bytes)
        .map_err(|error| anyhow::anyhow!("failed to generate MCP control token: {error}"))?;
    Ok(ControlToken(
        bytes.iter().map(|byte| format!("{byte:02x}")).collect(),
    ))
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AgentServerSpawnDecision {
    AlreadyRunning,
    Spawn,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AgentServerCommand {
    pub program: PathBuf,
    pub args: Vec<String>,
}

pub fn agent_server_environment() -> HashMap<String, String> {
    HashMap::new()
}

pub async fn spawn_python_process(cwd: &str, script: &str, port_env: (&str, String)) -> Result<()> {
    Command::new("python")
        .arg(script)
        .current_dir(cwd)
        .env(port_env.0, port_env.1)
        .spawn()?;
    Ok(())
}

pub async fn spawn_agent_server() -> Result<()> {
    if tracked_agent_server_is_running() {
        return Ok(());
    }

    if agent_server_spawn_decision().await == AgentServerSpawnDecision::AlreadyRunning {
        return Ok(());
    }

    let mut child_slot = agent_server_child()
        .lock()
        .expect("agent server child mutex poisoned");

    if child_slot
        .as_mut()
        .is_some_and(|child| child_is_still_running(child))
    {
        return Ok(());
    }

    if is_langgraph_server_healthy_blocking(agent_server_addr()) {
        *child_slot = None;
        return Ok(());
    }

    let command = agent_server_command();
    let child = Command::new(command.program)
        .args(command.args)
        .arg("dev")
        .arg("--no-browser")
        .arg("--host")
        .arg("127.0.0.1")
        .arg("--port")
        .arg("2024")
        .current_dir(default_agent_server_cwd())
        .envs(agent_server_environment())
        .spawn()?;

    *child_slot = Some(child);
    Ok(())
}

pub async fn spawn_mcp_server(
    server_id: &str,
    spec: &McpServerLaunchSpec,
    app_handle: Option<tauri::AppHandle>,
) -> Result<()> {
    let children = mcp_server_children();
    let mut children = children.lock().await;
    if let Some(tracked) = children.get_mut(server_id) {
        if child_is_still_running(&mut tracked.child) {
            append_and_emit_mcp_server_log(
                app_handle.as_ref(),
                server_id,
                "lifecycle",
                "MCP server is already running",
            );
            return Ok(());
        }
        children.remove(server_id);
    }

    if let Some(preflight) = spec.preflight.as_ref() {
        append_and_emit_mcp_server_log(
            app_handle.as_ref(),
            server_id,
            "lifecycle",
            "Running MCP server preflight",
        );
        run_mcp_server_process_check(preflight).await?;
        append_and_emit_mcp_server_log(
            app_handle.as_ref(),
            server_id,
            "lifecycle",
            "MCP server preflight succeeded",
        );
    }
    append_and_emit_mcp_server_log(
        app_handle.as_ref(),
        server_id,
        "lifecycle",
        "Starting MCP server process",
    );
    let control_token = generate_control_token()?;
    let mut child = Command::new(&spec.process.program)
        .args(&spec.process.args)
        .current_dir(&spec.process.cwd)
        .envs(&spec.process.env)
        .env(CONTROL_TOKEN_ENV, control_token.expose())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;
    if let Some(stdout) = child.stdout.take() {
        spawn_log_reader(server_id.to_string(), "stdout", stdout, app_handle.clone());
    }
    if let Some(stderr) = child.stderr.take() {
        spawn_log_reader(server_id.to_string(), "stderr", stderr, app_handle.clone());
    }
    let pid = match child.id() {
        Some(pid) => pid,
        None => {
            let _ = child.kill().await;
            let _ = child.wait().await;
            anyhow::bail!("MCP server process did not provide a process id");
        }
    };
    let process_tree = match ProcessTreeGuard::attach(pid) {
        Ok(process_tree) => process_tree,
        Err(error) => {
            let _ = child.kill().await;
            let _ = child.wait().await;
            return Err(error);
        }
    };
    append_and_emit_mcp_server_log(
        app_handle.as_ref(),
        server_id,
        "lifecycle",
        "MCP server process spawned",
    );
    children.insert(
        server_id.to_string(),
        TrackedMcpServer {
            child,
            _process_tree: process_tree,
            control_token,
        },
    );
    spawn_mcp_exit_monitor(server_id.to_string(), app_handle);
    Ok(())
}

pub async fn run_mcp_server_process_check(spec: &McpServerProcessSpec) -> Result<()> {
    let status = Command::new(&spec.program)
        .args(&spec.args)
        .current_dir(&spec.cwd)
        .envs(&spec.env)
        .status()
        .await?;
    if status.success() {
        Ok(())
    } else {
        anyhow::bail!("MCP server process check failed with status: {status}");
    }
}

pub async fn stop_mcp_server_process(
    server_id: &str,
    app_handle: Option<tauri::AppHandle>,
) -> Result<()> {
    let tracked = mcp_server_children().lock().await.remove(server_id);
    if let Some(mut tracked) = tracked {
        append_and_emit_mcp_server_log(
            app_handle.as_ref(),
            server_id,
            "lifecycle",
            "Stopping MCP server process",
        );
        tracked.child.kill().await?;
        let _ = tracked.child.wait().await?;
        append_and_emit_mcp_server_log(
            app_handle.as_ref(),
            server_id,
            "lifecycle",
            "MCP server process stopped",
        );
    }
    Ok(())
}

pub async fn mcp_server_is_tracked(server_id: &str) -> bool {
    let (running, exited) = {
        let mut children = mcp_server_children().lock().await;
        let running = children
            .get_mut(server_id)
            .is_some_and(|tracked| child_is_still_running(&mut tracked.child));
        let exited = if running {
            None
        } else {
            children.remove(server_id)
        };
        (running, exited)
    };
    drop(exited);
    running
}

fn mcp_server_children() -> &'static AsyncMutex<HashMap<String, TrackedMcpServer>> {
    MCP_SERVER_CHILDREN.get_or_init(|| AsyncMutex::new(HashMap::new()))
}

pub(crate) async fn mcp_server_control_token(server_id: &str) -> Result<String> {
    mcp_server_children()
        .lock()
        .await
        .get(server_id)
        .map(|tracked| tracked.control_token.expose().to_string())
        .ok_or_else(|| anyhow::anyhow!("MCP server is not running"))
}

pub async fn mcp_server_has_control_token(server_id: &str) -> bool {
    mcp_server_children().lock().await.contains_key(server_id)
}

fn spawn_mcp_exit_monitor(server_id: String, app_handle: Option<tauri::AppHandle>) {
    task::spawn(async move {
        loop {
            tokio::time::sleep(Duration::from_millis(100)).await;
            let exited = {
                let mut children = mcp_server_children().lock().await;
                let finished = children
                    .get_mut(&server_id)
                    .is_some_and(|tracked| !child_is_still_running(&mut tracked.child));
                if finished {
                    children.remove(&server_id)
                } else {
                    None
                }
            };
            if exited.is_some() {
                append_and_emit_mcp_server_log(
                    app_handle.as_ref(),
                    &server_id,
                    "lifecycle",
                    "MCP server process exited; process tree released",
                );
                return;
            }
            if !mcp_server_children().lock().await.contains_key(&server_id) {
                return;
            }
        }
    });
}

fn spawn_log_reader<R>(
    server_id: String,
    stream: &'static str,
    reader: R,
    app_handle: Option<tauri::AppHandle>,
) where
    R: AsyncRead + Unpin + Send + 'static,
{
    task::spawn(async move {
        let mut lines = BufReader::new(reader).lines();
        loop {
            match lines.next_line().await {
                Ok(Some(line)) => {
                    append_and_emit_mcp_server_log(app_handle.as_ref(), &server_id, stream, line);
                }
                Ok(None) => break,
                Err(error) => {
                    append_and_emit_mcp_server_log(
                        app_handle.as_ref(),
                        &server_id,
                        "lifecycle",
                        format!("Failed reading {stream}: {error}"),
                    );
                    break;
                }
            }
        }
    });
}

pub async fn agent_server_spawn_decision() -> AgentServerSpawnDecision {
    agent_server_spawn_decision_for_addr(agent_server_addr()).await
}

pub async fn agent_server_spawn_decision_for_addr(addr: SocketAddr) -> AgentServerSpawnDecision {
    match task::spawn_blocking(move || is_langgraph_server_healthy_blocking(addr)).await {
        Ok(true) => AgentServerSpawnDecision::AlreadyRunning,
        Ok(false) | Err(_) => AgentServerSpawnDecision::Spawn,
    }
}

pub fn default_agent_server_command() -> AgentServerCommand {
    AgentServerCommand {
        program: PathBuf::from("uv"),
        args: vec!["run".to_string(), "langgraph".to_string()],
    }
}

pub fn default_agent_server_cwd() -> PathBuf {
    workspace_root().join("apps/backend/agent-server")
}

fn agent_server_command() -> AgentServerCommand {
    configured_path("OPENDESIGN_AGENT_SERVER_LANGGRAPH").map_or_else(
        default_agent_server_command,
        |program| AgentServerCommand {
            program,
            args: Vec::new(),
        },
    )
}

fn agent_server_child() -> &'static Mutex<Option<Child>> {
    AGENT_SERVER_CHILD.get_or_init(|| Mutex::new(None))
}

fn tracked_agent_server_is_running() -> bool {
    let mut child_slot = agent_server_child()
        .lock()
        .expect("agent server child mutex poisoned");

    if let Some(child) = child_slot.as_mut() {
        if child_is_still_running(child) {
            true
        } else {
            *child_slot = None;
            false
        }
    } else {
        false
    }
}

fn child_is_still_running(child: &mut Child) -> bool {
    match child.try_wait() {
        Ok(Some(_status)) => false,
        Ok(None) => true,
        Err(_) => true,
    }
}

fn agent_server_addr() -> SocketAddr {
    SocketAddr::from(([127, 0, 0, 1], 2024))
}

fn workspace_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..")
}

fn configured_path(name: &str) -> Option<PathBuf> {
    std::env::var_os(name)
        .filter(|value| !value.is_empty())
        .map(PathBuf::from)
}

fn is_langgraph_server_healthy_blocking(addr: SocketAddr) -> bool {
    let timeout = Duration::from_millis(500);
    let mut stream = match TcpStream::connect_timeout(&addr, timeout) {
        Ok(stream) => stream,
        Err(_) => return false,
    };

    let _ = stream.set_read_timeout(Some(timeout));
    let _ = stream.set_write_timeout(Some(timeout));

    let request = format!(
        "GET /ok HTTP/1.1\r\nHost: {}\r\nConnection: close\r\n\r\n",
        addr
    );
    if stream.write_all(request.as_bytes()).is_err() {
        return false;
    }

    let mut buffer = [0_u8; 512];
    let bytes_read = match stream.read(&mut buffer) {
        Ok(bytes_read) => bytes_read,
        Err(_) => return false,
    };
    let response = String::from_utf8_lossy(&buffer[..bytes_read]);

    (response.starts_with("HTTP/1.1 200") || response.starts_with("HTTP/1.0 200"))
        && response.contains(r#"{"ok":true}"#)
}

#[cfg(test)]
mod tests {
    use super::generate_control_token;

    #[test]
    fn control_token_uses_32_bytes_and_is_unique_per_generation() {
        let first = generate_control_token().expect("first token");
        let second = generate_control_token().expect("second token");

        assert_eq!(first.expose().len(), 64);
        assert!(first.expose().bytes().all(|byte| byte.is_ascii_hexdigit()));
        assert_ne!(first.expose(), second.expose());
        assert_eq!(format!("{first:?}"), "ControlToken([REDACTED])");
    }
}
