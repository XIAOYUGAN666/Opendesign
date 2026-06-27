use std::{
    collections::HashMap,
    io::{Read, Write},
    net::{SocketAddr, TcpStream},
    path::PathBuf,
    sync::{Mutex, OnceLock},
    time::Duration,
};

use anyhow::Result;
use tokio::{process::Child, process::Command, sync::Mutex as AsyncMutex, task};

use super::mcp_server_runtime::{ProviderLaunchSpec, ProviderProcessSpec};

static AGENT_SERVER_CHILD: OnceLock<Mutex<Option<Child>>> = OnceLock::new();
static MCP_SERVER_CHILDREN: OnceLock<AsyncMutex<HashMap<String, Child>>> = OnceLock::new();

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AgentServerSpawnDecision {
    AlreadyRunning,
    Spawn,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AgentServerRuntimePaths {
    pub capability_registry_path: PathBuf,
    pub tool_runtime_state_path: PathBuf,
}

pub fn agent_server_environment(paths: &AgentServerRuntimePaths) -> HashMap<String, String> {
    HashMap::from([
        (
            "OPENDESIGN_CAPABILITY_REGISTRY_PATH".to_string(),
            paths.capability_registry_path.to_string_lossy().to_string(),
        ),
        (
            "OPENDESIGN_TOOL_RUNTIME_STATE_PATH".to_string(),
            paths.tool_runtime_state_path.to_string_lossy().to_string(),
        ),
    ])
}

pub async fn spawn_python_process(cwd: &str, script: &str, port_env: (&str, String)) -> Result<()> {
    Command::new("python")
        .arg(script)
        .current_dir(cwd)
        .env(port_env.0, port_env.1)
        .spawn()?;
    Ok(())
}

pub async fn spawn_agent_server(runtime_paths: AgentServerRuntimePaths) -> Result<()> {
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

    let child = Command::new(agent_server_langgraph_path())
        .arg("dev")
        .arg("--host")
        .arg("127.0.0.1")
        .arg("--port")
        .arg("2024")
        .current_dir(default_agent_server_cwd())
        .envs(agent_server_environment(&runtime_paths))
        .spawn()?;

    *child_slot = Some(child);
    Ok(())
}

pub async fn spawn_mcp_server(provider_id: &str, spec: &ProviderLaunchSpec) -> Result<()> {
    let children = mcp_server_children();
    let mut children = children.lock().await;
    if let Some(child) = children.get_mut(provider_id) {
        if child_is_still_running(child) {
            return Ok(());
        }
        children.remove(provider_id);
    }

    if let Some(preflight) = spec.preflight.as_ref() {
        run_provider_process_check(preflight).await?;
    }
    let child = Command::new(&spec.process.program)
        .args(&spec.process.args)
        .current_dir(&spec.process.cwd)
        .envs(&spec.process.env)
        .spawn()?;
    children.insert(provider_id.to_string(), child);
    Ok(())
}

pub async fn run_provider_process_check(spec: &ProviderProcessSpec) -> Result<()> {
    let status = Command::new(&spec.program)
        .args(&spec.args)
        .current_dir(&spec.cwd)
        .envs(&spec.env)
        .status()
        .await?;
    if status.success() {
        Ok(())
    } else {
        anyhow::bail!("Provider process check failed with status: {status}");
    }
}

pub async fn stop_mcp_server_process(provider_id: &str) -> Result<()> {
    let child = mcp_server_children().lock().await.remove(provider_id);
    if let Some(mut child) = child {
        child.kill().await?;
        let _ = child.wait().await?;
    }
    Ok(())
}

pub async fn mcp_server_is_tracked(provider_id: &str) -> bool {
    let mut children = mcp_server_children().lock().await;
    let running = children
        .get_mut(provider_id)
        .is_some_and(child_is_still_running);
    if !running {
        children.remove(provider_id);
    }
    running
}

fn mcp_server_children() -> &'static AsyncMutex<HashMap<String, Child>> {
    MCP_SERVER_CHILDREN.get_or_init(|| AsyncMutex::new(HashMap::new()))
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

pub fn default_agent_server_langgraph_path() -> PathBuf {
    workspace_root().join(".venvs/agent-server/Scripts/langgraph.exe")
}

pub fn default_agent_server_cwd() -> PathBuf {
    workspace_root().join("apps/agent-server")
}

fn agent_server_langgraph_path() -> PathBuf {
    configured_path("OPENDESIGN_AGENT_SERVER_LANGGRAPH")
        .unwrap_or_else(default_agent_server_langgraph_path)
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
