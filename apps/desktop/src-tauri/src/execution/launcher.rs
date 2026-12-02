use std::io;
use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::time::Duration;

use serde::{Deserialize, Serialize};
use tauri::Manager;
use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};
use tokio::process::{Child, Command};
use tokio::sync::Mutex;
use tokio::task::JoinHandle;
use uuid::Uuid;
use windows_sys::Win32::System::Threading::CREATE_NO_WINDOW;

use super::RunnerConnection;
use crate::backend::api::ApiServerLifecycleState;
use crate::process_tree::ProcessTreeGuard;
use crate::workspace::LocalWorkspaceIntentClient;

#[derive(Default)]
pub(crate) struct ExecutionRunner {
    owned: Mutex<Option<OwnedRunner>>,
}

struct OwnedRunner {
    connection: RunnerConnection,
    child: Child,
    _tree: ProcessTreeGuard,
    control: JoinHandle<io::Result<()>>,
}

impl Drop for OwnedRunner {
    fn drop(&mut self) {
        self.control.abort();
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Startup<'a> {
    receipt_directory: &'a Path,
    token: &'a str,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Announcement {
    port: u16,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct BindingRequest {
    workspace_id: Uuid,
    binding_version: u64,
}

#[derive(Serialize)]
struct BindingReply {
    path: Option<String>,
}

impl ExecutionRunner {
    pub(crate) async fn connect(
        &self,
        app: &tauri::AppHandle,
        api_endpoint: &str,
    ) -> io::Result<RunnerConnection> {
        let mut owner = self.owned.lock().await;
        if let Some(runner) = owner.as_mut() {
            if runner.child.try_wait()?.is_none() && !runner.control.is_finished() {
                return Ok(runner.connection.clone());
            }
        }
        owner.take();
        let runner = start(app, api_endpoint).await?;
        let connection = runner.connection.clone();
        *owner = Some(runner);
        Ok(connection)
    }

    pub(crate) async fn shutdown(&self) {
        if let Some(mut runner) = self.owned.lock().await.take() {
            let _ = runner.child.kill().await;
        }
    }
}

fn runner_binary() -> io::Result<PathBuf> {
    let installed = std::env::current_exe()?.with_file_name("execution-runner.exe");
    if installed.is_file() {
        return Ok(installed);
    }
    Err(io::Error::new(
        io::ErrorKind::NotFound,
        "execution runner binary missing",
    ))
}

async fn start(app: &tauri::AppHandle, endpoint: &str) -> io::Result<OwnedRunner> {
    let receipt_directory = app
        .path()
        .app_local_data_dir()
        .map_err(io::Error::other)?
        .join("execution");
    tokio::fs::create_dir_all(&receipt_directory).await?;
    let token = format!("{}{}", Uuid::new_v4().simple(), Uuid::new_v4().simple());
    let client = LocalWorkspaceIntentClient::new()
        .map_err(|_| io::Error::other("desktop workspace API unavailable"))?;
    let api_token = app
        .state::<ApiServerLifecycleState>()
        .internal_access_token()
        .map_err(|_| io::Error::other("desktop API token unavailable"))?;
    let mut child = Command::new(runner_binary()?)
        .arg("--serve")
        .creation_flags(CREATE_NO_WINDOW)
        .kill_on_drop(true)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()?;
    let tree = ProcessTreeGuard::attach(
        child
            .id()
            .ok_or_else(|| io::Error::other("execution runner did not start"))?,
    )?;
    let mut stdin = child
        .stdin
        .take()
        .ok_or_else(|| io::Error::other("missing runner control input"))?;
    let mut stdout = BufReader::new(
        child
            .stdout
            .take()
            .ok_or_else(|| io::Error::other("missing runner control output"))?,
    )
    .lines();
    let mut startup = serde_json::to_vec(&Startup {
        receipt_directory: &receipt_directory,
        token: &token,
    })?;
    startup.push(b'\n');
    stdin.write_all(&startup).await?;
    let announcement = tokio::time::timeout(Duration::from_secs(10), stdout.next_line()).await??;
    let announced: Announcement = serde_json::from_str(
        &announcement.ok_or_else(|| io::Error::other("execution runner closed"))?,
    )?;
    if announced.port == 0 {
        return Err(io::Error::other("invalid execution runner port"));
    }
    let connection = RunnerConnection {
        endpoint: format!("http://127.0.0.1:{}/mcp", announced.port),
        token,
    };
    let endpoint = endpoint.to_owned();
    let control = tokio::spawn(async move {
        while let Some(line) = stdout.next_line().await? {
            let query: BindingRequest = serde_json::from_str(&line)?;
            let path = client
                .display(&endpoint, api_token.clone(), query.workspace_id)
                .await
                .ok()
                .filter(|binding| binding.workspace_binding_version == query.binding_version)
                .map(|binding| binding.display_path);
            let mut reply = serde_json::to_vec(&BindingReply { path })?;
            reply.push(b'\n');
            stdin.write_all(&reply).await?;
        }
        Ok(())
    });
    Ok(OwnedRunner {
        connection,
        child,
        _tree: tree,
        control,
    })
}
