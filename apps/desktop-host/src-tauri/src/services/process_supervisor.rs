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
