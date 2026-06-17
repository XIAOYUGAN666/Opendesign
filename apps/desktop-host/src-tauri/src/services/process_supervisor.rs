use anyhow::Result;
use tokio::process::Command;

pub async fn spawn_python_process(cwd: &str, script: &str, port_env: (&str, String)) -> Result<()> {
    Command::new("python")
        .arg(script)
        .current_dir(cwd)
        .env(port_env.0, port_env.1)
        .spawn()?;
    Ok(())
}

pub async fn spawn_agent_server(registry_path: String) -> Result<()> {
    Command::new("langgraph")
        .arg("dev")
        .arg("--host")
        .arg("127.0.0.1")
        .arg("--port")
        .arg("2024")
        .current_dir("../../../apps/agent-server")
        .env("OPENDESIGN_TOOL_REGISTRY_PATH", registry_path)
        .spawn()?;
    Ok(())
}
