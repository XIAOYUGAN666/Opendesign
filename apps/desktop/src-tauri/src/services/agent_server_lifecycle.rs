use std::{
    collections::VecDeque,
    future::Future,
    net::{SocketAddr, TcpStream},
    path::PathBuf,
    pin::Pin,
    process::Stdio,
    sync::Arc,
    time::Duration,
};

use serde_json::Value;
#[cfg(not(test))]
use tauri::Emitter;
use tokio::{
    io::{AsyncBufReadExt, AsyncRead, BufReader},
    process::{Child, Command},
    sync::{watch, Mutex},
    time::Instant,
};

use crate::domain::agent_server::{
    AgentServerConnection, AgentServerErrorCategory, AgentServerLauncherConfig,
    AgentServerLifecycleSnapshot, AgentServerPublicError,
};

use super::{process_supervisor::default_agent_server_cwd, process_tree::ProcessTreeGuard};

const POLL_INTERVAL: Duration = Duration::from_millis(100);
const EXIT_MONITOR_INTERVAL: Duration = Duration::from_millis(250);
const SHUTDOWN_TIMEOUT: Duration = Duration::from_secs(2);
const MAX_DIAGNOSTIC_LINES: usize = 40;
const MAX_DIAGNOSTIC_LINE_BYTES: usize = 256;

pub const AGENT_SERVER_LIFECYCLE_EVENT: &str = "opendesign://agent-server-lifecycle";

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AgentServerCommand {
    pub program: &'static str,
    pub args: Vec<String>,
    pub cwd: PathBuf,
}

pub fn production_agent_server_command(host: &str, port: u16) -> AgentServerCommand {
    AgentServerCommand {
        program: "uv",
        args: [
            "run",
            "langgraph",
            "dev",
            "--config",
            "langgraph.json",
            "--no-browser",
            "--no-reload",
            "--host",
            host,
            "--port",
            &port.to_string(),
        ]
        .into_iter()
        .map(str::to_string)
        .collect(),
        cwd: default_agent_server_cwd(),
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum DiagnosticKind {
    Spawn,
    Process,
    Shutdown,
}

#[derive(Debug, Clone)]
pub(crate) struct AgentServerDiagnosticError {
    kind: DiagnosticKind,
}

impl AgentServerDiagnosticError {
    fn spawn() -> Self {
        Self {
            kind: DiagnosticKind::Spawn,
        }
    }

    fn process() -> Self {
        Self {
            kind: DiagnosticKind::Process,
        }
    }

    fn shutdown() -> Self {
        Self {
            kind: DiagnosticKind::Shutdown,
        }
    }
}

pub(crate) trait AgentServerChild: Send + 'static {
    fn has_exited(
        &mut self,
    ) -> Pin<Box<dyn Future<Output = Result<bool, AgentServerDiagnosticError>> + Send + '_>>;

    fn request_graceful_shutdown(
        &mut self,
    ) -> Pin<Box<dyn Future<Output = Result<(), AgentServerDiagnosticError>> + Send + '_>>;

    fn force_shutdown(
        &mut self,
    ) -> Pin<Box<dyn Future<Output = Result<(), AgentServerDiagnosticError>> + Send + '_>>;
}

pub(crate) trait AgentServerProcessPort: Send + Sync + 'static {
    type Child: AgentServerChild;

    fn spawn<'a>(
        &'a self,
        config: &'a AgentServerLauncherConfig,
    ) -> Pin<Box<dyn Future<Output = Result<Self::Child, AgentServerDiagnosticError>> + Send + 'a>>;
}

pub(crate) trait AgentServerHealthPort: Send + Sync + 'static {
    fn is_ready(&self, address: SocketAddr) -> Pin<Box<dyn Future<Output = bool> + Send + '_>>;
}

#[derive(Clone, Default)]
struct ProductionProcessPort;

#[derive(Clone)]
struct ProductionHealthPort {
    assistant_id: String,
}

struct ProductionChild {
    child: Child,
    process_tree: Option<ProcessTreeGuard>,
    _diagnostics: Arc<Mutex<VecDeque<String>>>,
}

impl AgentServerChild for ProductionChild {
    fn has_exited(
        &mut self,
    ) -> Pin<Box<dyn Future<Output = Result<bool, AgentServerDiagnosticError>> + Send + '_>> {
        Box::pin(async move {
            self.child
                .try_wait()
                .map(|status| status.is_some())
                .map_err(|_| AgentServerDiagnosticError::process())
        })
    }

    fn request_graceful_shutdown(
        &mut self,
    ) -> Pin<Box<dyn Future<Output = Result<(), AgentServerDiagnosticError>> + Send + '_>> {
        Box::pin(async move {
            if self.child.try_wait().ok().flatten().is_some() {
                return Ok(());
            }
            request_graceful_shutdown(&mut self.child)
        })
    }

    fn force_shutdown(
        &mut self,
    ) -> Pin<Box<dyn Future<Output = Result<(), AgentServerDiagnosticError>> + Send + '_>> {
        Box::pin(async move {
            if self.child.try_wait().ok().flatten().is_none() {
                self.child
                    .start_kill()
                    .map_err(|_| AgentServerDiagnosticError::shutdown())?;
                self.child
                    .wait()
                    .await
                    .map_err(|_| AgentServerDiagnosticError::shutdown())?;
            }
            self.process_tree.take();
            Ok(())
        })
    }
}

impl AgentServerProcessPort for ProductionProcessPort {
    type Child = ProductionChild;

    fn spawn<'a>(
        &'a self,
        config: &'a AgentServerLauncherConfig,
    ) -> Pin<Box<dyn Future<Output = Result<Self::Child, AgentServerDiagnosticError>> + Send + 'a>>
    {
        Box::pin(async move {
            let connection = config.connection();
            let address = connection_address(&connection)?;
            let command =
                production_agent_server_command(&address.ip().to_string(), address.port());
            let mut process = Command::new(command.program);
            process
                .args(&command.args)
                .current_dir(&command.cwd)
                .stdin(Stdio::null())
                .stdout(Stdio::piped())
                .stderr(Stdio::piped());
            configure_process_group(&mut process);
            let mut child = process
                .spawn()
                .map_err(|_| AgentServerDiagnosticError::spawn())?;
            let pid = child.id().ok_or_else(AgentServerDiagnosticError::spawn)?;
            let process_tree = match ProcessTreeGuard::attach(pid) {
                Ok(guard) => guard,
                Err(_) => {
                    let _ = child.start_kill();
                    let _ = child.wait().await;
                    return Err(AgentServerDiagnosticError::spawn());
                }
            };

            let diagnostics = Arc::new(Mutex::new(VecDeque::new()));
            if let Some(stdout) = child.stdout.take() {
                spawn_bounded_diagnostic_reader(stdout, diagnostics.clone());
            }
            if let Some(stderr) = child.stderr.take() {
                spawn_bounded_diagnostic_reader(stderr, diagnostics.clone());
            }
            Ok(ProductionChild {
                child,
                process_tree: Some(process_tree),
                _diagnostics: diagnostics,
            })
        })
    }
}

impl AgentServerHealthPort for ProductionHealthPort {
    fn is_ready(&self, address: SocketAddr) -> Pin<Box<dyn Future<Output = bool> + Send + '_>> {
        let assistant_id = self.assistant_id.clone();
        Box::pin(async move {
            tokio::task::spawn_blocking(move || {
                verified_langgraph_server_healthy_blocking(address, &assistant_id)
            })
            .await
            .unwrap_or(false)
        })
    }
}

pub struct AgentServerLifecycleState {
    core: Option<Arc<LifecycleCore<ProductionProcessPort, ProductionHealthPort>>>,
    launcher_error: Option<AgentServerPublicError>,
}

impl AgentServerLifecycleState {
    pub fn new(config: AgentServerLauncherConfig) -> Self {
        let health = ProductionHealthPort {
            assistant_id: config.connection().assistant_id,
        };
        Self {
            core: Some(LifecycleCore::new(config, ProductionProcessPort, health)),
            launcher_error: None,
        }
    }

    pub fn from_launcher_result(
        result: Result<AgentServerLauncherConfig, AgentServerPublicError>,
    ) -> Self {
        match result {
            Ok(config) => Self::new(config),
            Err(error) => Self {
                core: None,
                launcher_error: Some(error),
            },
        }
    }

    pub async fn start(
        &self,
        app: Option<&tauri::AppHandle>,
    ) -> Result<AgentServerConnection, AgentServerPublicError> {
        if let Some(core) = self.core.as_ref() {
            return core.start(app).await;
        }
        let error = self
            .launcher_error
            .clone()
            .expect("invalid lifecycle has a public launcher error");
        #[cfg(not(test))]
        if let Some(app) = app {
            let _ = app.emit(
                AGENT_SERVER_LIFECYCLE_EVENT,
                AgentServerLifecycleSnapshot::Failed {
                    error: error.clone(),
                },
            );
        }
        #[cfg(test)]
        let _ = app;
        Err(error)
    }

    pub async fn snapshot(&self) -> AgentServerLifecycleSnapshot {
        if let Some(core) = self.core.as_ref() {
            core.snapshot().await
        } else {
            AgentServerLifecycleSnapshot::Failed {
                error: self
                    .launcher_error
                    .clone()
                    .expect("invalid lifecycle has a public launcher error"),
            }
        }
    }

    pub async fn stop_owned(&self) -> Result<(), AgentServerPublicError> {
        if let Some(core) = self.core.as_ref() {
            core.stop_owned().await
        } else {
            Ok(())
        }
    }

    pub async fn stop_owned_for_exit(&self) -> Result<(), AgentServerPublicError> {
        if let Some(core) = self.core.as_ref() {
            core.stop_owned_for_exit().await
        } else {
            Ok(())
        }
    }
}

struct LifecycleCore<P, H>
where
    P: AgentServerProcessPort,
    H: AgentServerHealthPort,
{
    config: AgentServerLauncherConfig,
    process: P,
    health: H,
    operation_gate: Mutex<()>,
    state: Mutex<LifecycleInner<P::Child>>,
    poll_interval: Duration,
    readiness_timeout: Duration,
    exit_monitor_interval: Duration,
    shutdown_timeout: Duration,
}

struct LifecycleInner<C> {
    snapshot: AgentServerLifecycleSnapshot,
    generation: u64,
    owned: Option<Arc<Mutex<C>>>,
    inflight: Option<watch::Sender<bool>>,
    event_sink: Option<LifecycleEventSink>,
    events_closed: bool,
    #[cfg(test)]
    transition_phases: Vec<&'static str>,
}

impl<P, H> LifecycleCore<P, H>
where
    P: AgentServerProcessPort,
    H: AgentServerHealthPort,
{
    fn new(config: AgentServerLauncherConfig, process: P, health: H) -> Arc<Self> {
        let timeout = Duration::from_millis(config.readiness_timeout_ms());
        Self::new_with_timings(
            config,
            process,
            health,
            POLL_INTERVAL,
            timeout,
            EXIT_MONITOR_INTERVAL,
        )
    }

    fn new_with_timings(
        config: AgentServerLauncherConfig,
        process: P,
        health: H,
        poll_interval: Duration,
        readiness_timeout: Duration,
        exit_monitor_interval: Duration,
    ) -> Arc<Self> {
        Arc::new(Self {
            config,
            process,
            health,
            operation_gate: Mutex::new(()),
            state: Mutex::new(LifecycleInner {
                snapshot: AgentServerLifecycleSnapshot::Stopped,
                generation: 0,
                owned: None,
                inflight: None,
                event_sink: None,
                events_closed: false,
                #[cfg(test)]
                transition_phases: vec!["stopped"],
            }),
            poll_interval,
            readiness_timeout,
            exit_monitor_interval,
            shutdown_timeout: readiness_timeout.min(SHUTDOWN_TIMEOUT),
        })
    }

    async fn start(
        self: &Arc<Self>,
        app: Option<&tauri::AppHandle>,
    ) -> Result<AgentServerConnection, AgentServerPublicError> {
        let _operation = self.operation_gate.lock().await;
        self.start_exclusive(app).await
    }

    async fn start_exclusive(
        self: &Arc<Self>,
        app: Option<&tauri::AppHandle>,
    ) -> Result<AgentServerConnection, AgentServerPublicError> {
        #[cfg(test)]
        let _ = app;
        loop {
            enum StartRole {
                Leader(u64),
                Follower(watch::Receiver<bool>),
                Ready(AgentServerConnection),
            }

            let role = {
                let mut state = self.state.lock().await;
                #[cfg(not(test))]
                if let Some(app) = app.filter(|_| !state.events_closed) {
                    let app = app.clone();
                    state.event_sink = Some(Arc::new(move |snapshot| {
                        let _ = app.emit(AGENT_SERVER_LIFECYCLE_EVENT, snapshot);
                    }));
                }
                match &state.snapshot {
                    AgentServerLifecycleSnapshot::Ready { connection } => {
                        StartRole::Ready(connection.clone())
                    }
                    AgentServerLifecycleSnapshot::Starting
                    | AgentServerLifecycleSnapshot::WaitingForReadiness => StartRole::Follower(
                        state
                            .inflight
                            .as_ref()
                            .expect("in-flight transition has a completion channel")
                            .subscribe(),
                    ),
                    AgentServerLifecycleSnapshot::Stopped
                    | AgentServerLifecycleSnapshot::Failed { .. } => {
                        state.generation = state.generation.wrapping_add(1);
                        let generation = state.generation;
                        let (completion, _) = watch::channel(false);
                        state.inflight = Some(completion);
                        set_snapshot(&mut state, AgentServerLifecycleSnapshot::Starting);
                        StartRole::Leader(generation)
                    }
                }
            };

            match role {
                StartRole::Ready(connection) => return Ok(connection),
                StartRole::Follower(mut completion) => {
                    if !*completion.borrow() {
                        let _ = completion.changed().await;
                    }
                }
                StartRole::Leader(generation) => return self.run_start(generation).await,
            }
        }
    }

    async fn run_start(
        self: &Arc<Self>,
        generation: u64,
    ) -> Result<AgentServerConnection, AgentServerPublicError> {
        let connection = self.config.connection();
        let address = connection_address(&connection).map_err(|diagnostic| {
            public_error_for_diagnostic(diagnostic, AgentServerErrorCategory::SpawnFailed)
        })?;

        if self.health.is_ready(address).await {
            if !self
                .finish_generation(
                    generation,
                    AgentServerLifecycleSnapshot::Ready {
                        connection: connection.clone(),
                    },
                    None,
                )
                .await
            {
                return Err(server_exited_error());
            }
            return Ok(connection);
        }

        let child = match self.process.spawn(&self.config).await {
            Ok(child) => Arc::new(Mutex::new(child)),
            Err(diagnostic) => {
                let error =
                    public_error_for_diagnostic(diagnostic, AgentServerErrorCategory::SpawnFailed);
                let _ = self
                    .finish_generation(
                        generation,
                        AgentServerLifecycleSnapshot::Failed {
                            error: error.clone(),
                        },
                        None,
                    )
                    .await;
                return Err(error);
            }
        };

        {
            let mut state = self.state.lock().await;
            if state.generation != generation {
                drop(state);
                let _ = shutdown_child(child, self.shutdown_timeout).await;
                return Err(server_exited_error());
            }
            state.owned = Some(child.clone());
            set_snapshot(
                &mut state,
                AgentServerLifecycleSnapshot::WaitingForReadiness,
            );
        }

        let deadline = Instant::now() + self.readiness_timeout;
        loop {
            let exited = child.lock().await.has_exited().await.unwrap_or(true);
            if exited {
                let error = server_exited_error();
                let _ = self
                    .finish_generation(
                        generation,
                        AgentServerLifecycleSnapshot::Failed {
                            error: error.clone(),
                        },
                        None,
                    )
                    .await;
                return Err(error);
            }

            if self.health.is_ready(address).await {
                if !self
                    .finish_generation(
                        generation,
                        AgentServerLifecycleSnapshot::Ready {
                            connection: connection.clone(),
                        },
                        Some(child.clone()),
                    )
                    .await
                {
                    let _ = shutdown_child(child, self.shutdown_timeout).await;
                    return Err(server_exited_error());
                }
                self.spawn_exit_monitor(generation, child);
                return Ok(connection);
            }

            if Instant::now() >= deadline {
                let _ = shutdown_child(child, self.shutdown_timeout).await;
                let error = readiness_timeout_error();
                let _ = self
                    .finish_generation(
                        generation,
                        AgentServerLifecycleSnapshot::Failed {
                            error: error.clone(),
                        },
                        None,
                    )
                    .await;
                return Err(error);
            }
            tokio::time::sleep(self.poll_interval).await;
        }
    }

    async fn finish_generation(
        &self,
        generation: u64,
        snapshot: AgentServerLifecycleSnapshot,
        owned: Option<Arc<Mutex<P::Child>>>,
    ) -> bool {
        let completion = {
            let mut state = self.state.lock().await;
            if state.generation != generation {
                return false;
            }
            state.owned = owned;
            set_snapshot(&mut state, snapshot);
            state.inflight.take()
        };
        if let Some(completion) = completion {
            completion.send_replace(true);
        }
        true
    }

    fn spawn_exit_monitor(self: &Arc<Self>, generation: u64, child: Arc<Mutex<P::Child>>) {
        let lifecycle = self.clone();
        tokio::spawn(async move {
            loop {
                tokio::time::sleep(lifecycle.exit_monitor_interval).await;
                let exited = child.lock().await.has_exited().await.unwrap_or(true);
                let mut state = lifecycle.state.lock().await;
                if state.generation != generation {
                    return;
                }
                if exited {
                    state.owned = None;
                    set_snapshot(
                        &mut state,
                        AgentServerLifecycleSnapshot::Failed {
                            error: server_exited_error(),
                        },
                    );
                    return;
                }
                if !matches!(state.snapshot, AgentServerLifecycleSnapshot::Ready { .. }) {
                    return;
                }
            }
        });
    }

    async fn snapshot(&self) -> AgentServerLifecycleSnapshot {
        self.state.lock().await.snapshot.clone()
    }

    async fn stop_owned(&self) -> Result<(), AgentServerPublicError> {
        let _operation = self.operation_gate.lock().await;
        self.stop_owned_exclusive().await
    }

    async fn stop_owned_for_exit(&self) -> Result<(), AgentServerPublicError> {
        let result = self.stop_owned_exclusive().await;
        let mut state = self.state.lock().await;
        state.event_sink = None;
        state.events_closed = true;
        result
    }

    async fn stop_owned_exclusive(&self) -> Result<(), AgentServerPublicError> {
        let (generation, owned, completion) = {
            let mut state = self.state.lock().await;
            state.generation = state.generation.wrapping_add(1);
            let generation = state.generation;
            let owned = state.owned.take();
            let completion = state.inflight.take();
            set_snapshot(&mut state, AgentServerLifecycleSnapshot::Stopped);
            (generation, owned, completion)
        };
        if let Some(completion) = completion {
            completion.send_replace(true);
        }
        if let Some(child) = owned {
            if shutdown_child(child, self.shutdown_timeout).await.is_err() {
                let error = shutdown_error();
                let mut state = self.state.lock().await;
                if state.generation == generation {
                    set_snapshot(
                        &mut state,
                        AgentServerLifecycleSnapshot::Failed {
                            error: error.clone(),
                        },
                    );
                }
                return Err(error);
            }
        }
        Ok(())
    }

    #[cfg(test)]
    async fn transition_phases(&self) -> Vec<&'static str> {
        self.state.lock().await.transition_phases.clone()
    }
}

type LifecycleEventSink = Arc<dyn Fn(&AgentServerLifecycleSnapshot) + Send + Sync>;

fn set_snapshot<C>(inner: &mut LifecycleInner<C>, snapshot: AgentServerLifecycleSnapshot) {
    #[cfg(test)]
    inner.transition_phases.push(snapshot_phase(&snapshot));
    if let Some(event_sink) = inner.event_sink.as_ref() {
        event_sink(&snapshot);
    }
    inner.snapshot = snapshot;
}

#[cfg(test)]
fn snapshot_phase(snapshot: &AgentServerLifecycleSnapshot) -> &'static str {
    match snapshot {
        AgentServerLifecycleSnapshot::Stopped => "stopped",
        AgentServerLifecycleSnapshot::Starting => "starting",
        AgentServerLifecycleSnapshot::WaitingForReadiness => "waitingForReadiness",
        AgentServerLifecycleSnapshot::Ready { .. } => "ready",
        AgentServerLifecycleSnapshot::Failed { .. } => "failed",
    }
}

async fn shutdown_child<C: AgentServerChild>(
    child: Arc<Mutex<C>>,
    timeout: Duration,
) -> Result<(), AgentServerDiagnosticError> {
    {
        let mut child = child.lock().await;
        let _ = child.request_graceful_shutdown().await;
    }
    let deadline = Instant::now() + timeout;
    loop {
        if child.lock().await.has_exited().await.unwrap_or(false) {
            return child.lock().await.force_shutdown().await;
        }
        if Instant::now() >= deadline {
            return child.lock().await.force_shutdown().await;
        }
        tokio::time::sleep(Duration::from_millis(25)).await;
    }
}

fn connection_address(
    connection: &AgentServerConnection,
) -> Result<SocketAddr, AgentServerDiagnosticError> {
    let host_port = connection
        .agent_server_url
        .strip_prefix("http://")
        .ok_or_else(AgentServerDiagnosticError::spawn)?;
    let (host, port) = host_port
        .rsplit_once(':')
        .ok_or_else(AgentServerDiagnosticError::spawn)?;
    let port = port
        .parse::<u16>()
        .map_err(|_| AgentServerDiagnosticError::spawn())?;
    let ip = match host {
        "127.0.0.1" | "localhost" => [127, 0, 0, 1].into(),
        _ => return Err(AgentServerDiagnosticError::spawn()),
    };
    Ok(SocketAddr::new(ip, port))
}

fn public_error_for_diagnostic(
    diagnostic: AgentServerDiagnosticError,
    fallback: AgentServerErrorCategory,
) -> AgentServerPublicError {
    let category = match diagnostic.kind {
        DiagnosticKind::Spawn => AgentServerErrorCategory::SpawnFailed,
        DiagnosticKind::Process => AgentServerErrorCategory::ServerExited,
        DiagnosticKind::Shutdown => AgentServerErrorCategory::ShutdownFailed,
    };
    let category = if matches!(category, AgentServerErrorCategory::SpawnFailed) {
        fallback
    } else {
        category
    };
    match category {
        AgentServerErrorCategory::SpawnFailed => spawn_error(),
        AgentServerErrorCategory::ServerExited => server_exited_error(),
        AgentServerErrorCategory::ShutdownFailed => shutdown_error(),
        AgentServerErrorCategory::ReadinessTimeout => readiness_timeout_error(),
        AgentServerErrorCategory::InvalidLauncherConfig => AgentServerPublicError {
            category,
            message: "The local Agent Server launcher configuration is invalid.".to_string(),
            retryable: false,
        },
    }
}

fn spawn_error() -> AgentServerPublicError {
    AgentServerPublicError {
        category: AgentServerErrorCategory::SpawnFailed,
        message: "The local Agent Server could not be started.".to_string(),
        retryable: true,
    }
}

fn readiness_timeout_error() -> AgentServerPublicError {
    AgentServerPublicError {
        category: AgentServerErrorCategory::ReadinessTimeout,
        message: "The local Agent Server did not become ready in time.".to_string(),
        retryable: true,
    }
}

fn server_exited_error() -> AgentServerPublicError {
    AgentServerPublicError {
        category: AgentServerErrorCategory::ServerExited,
        message: "The local Agent Server exited unexpectedly.".to_string(),
        retryable: true,
    }
}

fn shutdown_error() -> AgentServerPublicError {
    AgentServerPublicError {
        category: AgentServerErrorCategory::ShutdownFailed,
        message: "The local Agent Server could not be stopped safely.".to_string(),
        retryable: true,
    }
}

fn spawn_bounded_diagnostic_reader<R>(reader: R, diagnostics: Arc<Mutex<VecDeque<String>>>)
where
    R: AsyncRead + Unpin + Send + 'static,
{
    tokio::spawn(async move {
        let mut lines = BufReader::new(reader).lines();
        while let Ok(Some(mut line)) = lines.next_line().await {
            line.truncate(line.floor_char_boundary(MAX_DIAGNOSTIC_LINE_BYTES));
            let mut diagnostics = diagnostics.lock().await;
            if diagnostics.len() == MAX_DIAGNOSTIC_LINES {
                diagnostics.pop_front();
            }
            diagnostics.push_back(line);
        }
    });
}

fn verified_langgraph_server_healthy_blocking(address: SocketAddr, assistant_id: &str) -> bool {
    let ok = match get_local_json(address, "/ok") {
        Some(value) => value.get("ok").and_then(Value::as_bool) == Some(true),
        None => false,
    };
    if !ok {
        return false;
    }
    let assistant_path = format!("/assistants/{assistant_id}");
    get_local_json(address, &assistant_path)
        .and_then(|value| {
            value
                .get("assistant_id")
                .and_then(Value::as_str)
                .map(str::to_owned)
        })
        .is_some_and(|actual| actual == assistant_id && actual == "agent")
}

fn get_local_json(address: SocketAddr, path: &str) -> Option<Value> {
    use std::io::{Read, Write};

    let timeout = Duration::from_millis(500);
    let mut stream = TcpStream::connect_timeout(&address, timeout).ok()?;
    stream.set_read_timeout(Some(timeout)).ok()?;
    stream.set_write_timeout(Some(timeout)).ok()?;
    write!(
        stream,
        "GET {path} HTTP/1.1\r\nHost: {address}\r\nAccept: application/json\r\nConnection: close\r\n\r\n"
    )
    .ok()?;
    let mut raw = Vec::new();
    let _ = stream.read_to_end(&mut raw);
    let response = String::from_utf8_lossy(&raw);
    let (headers, body) = response.split_once("\r\n\r\n")?;
    let status = headers.lines().next()?;
    if !(status.starts_with("HTTP/1.1 200") || status.starts_with("HTTP/1.0 200")) {
        return None;
    }
    serde_json::from_str(body).ok()
}

#[cfg(windows)]
fn configure_process_group(command: &mut Command) {
    command.creation_flags(0x0000_0200);
}

#[cfg(not(windows))]
fn configure_process_group(_command: &mut Command) {}

#[cfg(windows)]
fn request_graceful_shutdown(child: &mut Child) -> Result<(), AgentServerDiagnosticError> {
    const CTRL_BREAK_EVENT: u32 = 1;
    #[link(name = "kernel32")]
    extern "system" {
        fn GenerateConsoleCtrlEvent(dw_ctrl_event: u32, dw_process_group_id: u32) -> i32;
    }
    let pid = child
        .id()
        .ok_or_else(AgentServerDiagnosticError::shutdown)?;
    let sent = unsafe { GenerateConsoleCtrlEvent(CTRL_BREAK_EVENT, pid) };
    if sent == 0 {
        Err(AgentServerDiagnosticError::shutdown())
    } else {
        Ok(())
    }
}

#[cfg(not(windows))]
fn request_graceful_shutdown(child: &mut Child) -> Result<(), AgentServerDiagnosticError> {
    child
        .start_kill()
        .map_err(|_| AgentServerDiagnosticError::shutdown())
}

#[cfg(test)]
mod tests {
    use std::{
        collections::VecDeque,
        io::{Read, Write},
        net::TcpListener,
        sync::Arc,
        thread,
        time::Duration,
    };

    use tokio::sync::{Mutex, Notify, Semaphore};

    use super::*;
    use crate::domain::agent_server::{AgentServerErrorCategory, AgentServerLauncherConfig};

    #[derive(Clone, Default)]
    struct FakeChild {
        state: Arc<Mutex<FakeChildState>>,
        graceful_entered: Option<Arc<Semaphore>>,
        graceful_release: Option<Arc<Semaphore>>,
        graceful_error: bool,
        force_error: bool,
    }

    #[derive(Default)]
    struct FakeChildState {
        exited: bool,
        ignore_graceful: bool,
        graceful_stops: usize,
        forced_stops: usize,
    }

    impl AgentServerChild for FakeChild {
        fn has_exited(
            &mut self,
        ) -> Pin<Box<dyn Future<Output = Result<bool, AgentServerDiagnosticError>> + Send + '_>>
        {
            Box::pin(async move { Ok(self.state.lock().await.exited) })
        }

        fn request_graceful_shutdown(
            &mut self,
        ) -> Pin<Box<dyn Future<Output = Result<(), AgentServerDiagnosticError>> + Send + '_>>
        {
            Box::pin(async move {
                if let Some(entered) = &self.graceful_entered {
                    entered.add_permits(1);
                }
                if let Some(release) = &self.graceful_release {
                    release
                        .acquire()
                        .await
                        .expect("graceful release semaphore")
                        .forget();
                }
                let mut state = self.state.lock().await;
                state.graceful_stops += 1;
                if !state.ignore_graceful {
                    state.exited = true;
                }
                if self.graceful_error {
                    Err(AgentServerDiagnosticError::shutdown())
                } else {
                    Ok(())
                }
            })
        }

        fn force_shutdown(
            &mut self,
        ) -> Pin<Box<dyn Future<Output = Result<(), AgentServerDiagnosticError>> + Send + '_>>
        {
            Box::pin(async move {
                if self.force_error {
                    return Err(AgentServerDiagnosticError::shutdown());
                }
                let mut state = self.state.lock().await;
                if !state.exited {
                    state.forced_stops += 1;
                    state.exited = true;
                }
                Ok(())
            })
        }
    }

    #[derive(Clone)]
    struct FakeProcessPort {
        child: FakeChild,
        children: Arc<Mutex<VecDeque<FakeChild>>>,
        spawn_count: Arc<Mutex<usize>>,
        spawn_error: bool,
        spawn_gate: Option<Arc<Notify>>,
    }

    impl FakeProcessPort {
        fn succeeds(child: FakeChild) -> Self {
            Self {
                child,
                children: Arc::default(),
                spawn_count: Arc::default(),
                spawn_error: false,
                spawn_gate: None,
            }
        }

        fn sequence(children: impl IntoIterator<Item = FakeChild>) -> Self {
            let children: VecDeque<_> = children.into_iter().collect();
            let child = children.front().cloned().unwrap_or_default();
            Self {
                child,
                children: Arc::new(Mutex::new(children)),
                spawn_count: Arc::default(),
                spawn_error: false,
                spawn_gate: None,
            }
        }
    }

    impl AgentServerProcessPort for FakeProcessPort {
        type Child = FakeChild;

        fn spawn<'a>(
            &'a self,
            _config: &'a AgentServerLauncherConfig,
        ) -> Pin<
            Box<dyn Future<Output = Result<Self::Child, AgentServerDiagnosticError>> + Send + 'a>,
        > {
            Box::pin(async move {
                *self.spawn_count.lock().await += 1;
                if let Some(gate) = &self.spawn_gate {
                    gate.notified().await;
                }
                if self.spawn_error {
                    Err(AgentServerDiagnosticError::spawn())
                } else {
                    Ok(self
                        .children
                        .lock()
                        .await
                        .pop_front()
                        .unwrap_or_else(|| self.child.clone()))
                }
            })
        }
    }

    #[derive(Clone)]
    struct FakeHealthPort {
        answers: Arc<Mutex<VecDeque<bool>>>,
        fallback: bool,
    }

    impl FakeHealthPort {
        fn new(answers: impl IntoIterator<Item = bool>, fallback: bool) -> Self {
            Self {
                answers: Arc::new(Mutex::new(answers.into_iter().collect())),
                fallback,
            }
        }
    }

    impl AgentServerHealthPort for FakeHealthPort {
        fn is_ready(
            &self,
            _address: std::net::SocketAddr,
        ) -> Pin<Box<dyn Future<Output = bool> + Send + '_>> {
            Box::pin(async move {
                self.answers
                    .lock()
                    .await
                    .pop_front()
                    .unwrap_or(self.fallback)
            })
        }
    }

    #[derive(Clone)]
    struct GatedReadyHealthPort {
        entered: Arc<Semaphore>,
        release: Arc<Semaphore>,
    }

    impl AgentServerHealthPort for GatedReadyHealthPort {
        fn is_ready(
            &self,
            _address: std::net::SocketAddr,
        ) -> Pin<Box<dyn Future<Output = bool> + Send + '_>> {
            Box::pin(async move {
                self.entered.add_permits(1);
                self.release
                    .acquire()
                    .await
                    .expect("health release semaphore")
                    .forget();
                true
            })
        }
    }

    #[derive(Clone)]
    struct ShutdownRaceHealthPort {
        calls: Arc<Mutex<usize>>,
        old_child: Arc<Mutex<FakeChildState>>,
    }

    impl AgentServerHealthPort for ShutdownRaceHealthPort {
        fn is_ready(
            &self,
            _address: std::net::SocketAddr,
        ) -> Pin<Box<dyn Future<Output = bool> + Send + '_>> {
            Box::pin(async move {
                let mut calls = self.calls.lock().await;
                let call = *calls;
                *calls += 1;
                match call {
                    0 => false,
                    1 => true,
                    2 => !self.old_child.lock().await.exited,
                    _ => true,
                }
            })
        }
    }

    fn config(timeout_ms: &str) -> AgentServerLauncherConfig {
        AgentServerLauncherConfig::try_from_values("127.0.0.1", "2024", "agent", timeout_ms)
            .expect("valid launcher config")
    }

    #[tokio::test]
    async fn invalid_launcher_state_is_queryable_and_start_returns_the_safe_error() {
        let error = crate::domain::agent_server::invalid_launcher_config();
        let lifecycle = AgentServerLifecycleState::from_launcher_result(Err(error.clone()));

        assert_eq!(lifecycle.start(None).await, Err(error.clone()));
        assert_eq!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Failed { error }
        );
        lifecycle
            .stop_owned_for_exit()
            .await
            .expect("invalid launcher owns no process");
    }

    fn serve_json(responses: &'static [&'static str]) -> (SocketAddr, thread::JoinHandle<()>) {
        let listener = TcpListener::bind("127.0.0.1:0").expect("bind identity fixture");
        let address = listener.local_addr().expect("identity fixture address");
        let server = thread::spawn(move || {
            for body in responses {
                let (mut stream, _) = listener.accept().expect("accept identity probe");
                let mut request = Vec::new();
                loop {
                    let mut chunk = [0_u8; 256];
                    let bytes = stream.read(&mut chunk).expect("read identity probe");
                    request.extend_from_slice(&chunk[..bytes]);
                    if bytes == 0 || request.windows(4).any(|window| window == b"\r\n\r\n") {
                        break;
                    }
                }
                write!(
                    stream,
                    "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                    body.len(),
                    body
                )
                .expect("write identity response");
                stream.flush().expect("flush identity response");
            }
        });
        (address, server)
    }

    #[test]
    fn generic_ok_endpoint_is_not_trusted_as_an_external_agent_server() {
        let (address, server) = serve_json(&[r#"{"ok":true}"#]);

        let ready = verified_langgraph_server_healthy_blocking(address, "agent");
        server.join().expect("identity fixture");

        assert!(!ready);
    }

    #[test]
    fn verified_langgraph_agent_identity_is_accepted_as_external() {
        let (address, server) = serve_json(&[
            r#"{"ok":true}"#,
            r#"{"assistant_id":"agent","graph_id":"agent"}"#,
        ]);

        let ready = verified_langgraph_server_healthy_blocking(address, "agent");
        server.join().expect("identity fixture");

        assert!(ready);
    }

    #[tokio::test]
    async fn owned_start_transitions_from_stopped_through_waiting_to_ready() {
        let child = FakeChild::default();
        let lifecycle = LifecycleCore::new(
            config("1000"),
            FakeProcessPort::succeeds(child),
            FakeHealthPort::new([false, true], true),
        );

        lifecycle.start(None).await.expect("start");

        assert_eq!(
            lifecycle.transition_phases().await,
            ["stopped", "starting", "waitingForReadiness", "ready"]
        );
    }

    #[tokio::test]
    async fn every_lifecycle_transition_is_forwarded_to_the_event_sink() {
        let lifecycle = LifecycleCore::new(
            config("1000"),
            FakeProcessPort::succeeds(FakeChild::default()),
            FakeHealthPort::new([false, true], true),
        );
        let emitted = Arc::new(std::sync::Mutex::new(Vec::<String>::new()));
        let captured = emitted.clone();
        lifecycle.state.lock().await.event_sink = Some(Arc::new(move |snapshot| {
            captured
                .lock()
                .expect("event capture lock")
                .push(snapshot_phase(snapshot).to_string());
        }));

        lifecycle.start(None).await.expect("ready");
        lifecycle.stop_owned().await.expect("stopped");

        assert_eq!(
            *emitted.lock().expect("event capture lock"),
            ["starting", "waitingForReadiness", "ready", "stopped"]
        );
    }

    #[tokio::test]
    async fn healthy_verified_external_server_becomes_ready_without_owned_child() {
        let child = FakeChild::default();
        let process = FakeProcessPort::succeeds(child.clone());
        let lifecycle = LifecycleCore::new(
            config("1000"),
            process.clone(),
            FakeHealthPort::new([true], true),
        );

        lifecycle.start(None).await.expect("external ready");
        lifecycle.stop_owned().await.expect("local stop");

        assert_eq!(*process.spawn_count.lock().await, 0);
        assert_eq!(child.state.lock().await.graceful_stops, 0);
        assert!(matches!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Stopped
        ));
    }

    #[tokio::test]
    async fn spawn_error_becomes_safe_spawn_failed_snapshot() {
        let mut process = FakeProcessPort::succeeds(FakeChild::default());
        process.spawn_error = true;
        let lifecycle =
            LifecycleCore::new(config("1000"), process, FakeHealthPort::new([false], false));

        let error = lifecycle.start(None).await.expect_err("spawn failure");

        assert_eq!(error.category, AgentServerErrorCategory::SpawnFailed);
        assert!(matches!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Failed { .. }
        ));
    }

    #[tokio::test]
    async fn readiness_deadline_reaps_owned_child_and_reports_timeout() {
        let child = FakeChild::default();
        let lifecycle = LifecycleCore::new_with_timings(
            config("1000"),
            FakeProcessPort::succeeds(child.clone()),
            FakeHealthPort::new([false], false),
            Duration::from_millis(1),
            Duration::from_millis(5),
            Duration::from_millis(5),
        );

        let error = lifecycle.start(None).await.expect_err("readiness timeout");

        assert_eq!(error.category, AgentServerErrorCategory::ReadinessTimeout);
        assert_eq!(child.state.lock().await.graceful_stops, 1);
    }

    #[tokio::test]
    async fn child_exit_before_readiness_reports_server_exited() {
        let child = FakeChild::default();
        child.state.lock().await.exited = true;
        let lifecycle = LifecycleCore::new(
            config("1000"),
            FakeProcessPort::succeeds(child),
            FakeHealthPort::new([false], false),
        );

        let error = lifecycle.start(None).await.expect_err("early exit");

        assert_eq!(error.category, AgentServerErrorCategory::ServerExited);
    }

    #[tokio::test]
    async fn ready_owned_child_exit_is_observed_by_generation_monitor() {
        let child = FakeChild::default();
        let lifecycle = LifecycleCore::new_with_timings(
            config("1000"),
            FakeProcessPort::succeeds(child.clone()),
            FakeHealthPort::new([false, true], true),
            Duration::from_millis(1),
            Duration::from_secs(1),
            Duration::from_millis(2),
        );
        lifecycle.start(None).await.expect("ready");

        child.state.lock().await.exited = true;
        let deadline = Instant::now() + Duration::from_millis(100);
        loop {
            if matches!(
                lifecycle.snapshot().await,
                AgentServerLifecycleSnapshot::Failed { error }
                    if error.category == AgentServerErrorCategory::ServerExited
            ) {
                break;
            }
            assert!(
                Instant::now() < deadline,
                "exit monitor did not publish failure"
            );
            tokio::task::yield_now().await;
        }
    }

    #[tokio::test]
    async fn stop_owned_reaps_tree_and_returns_stopped() {
        let child = FakeChild::default();
        let lifecycle = LifecycleCore::new(
            config("1000"),
            FakeProcessPort::succeeds(child.clone()),
            FakeHealthPort::new([false, true], true),
        );
        lifecycle.start(None).await.expect("ready");

        lifecycle.stop_owned().await.expect("stop owned");

        assert_eq!(child.state.lock().await.graceful_stops, 1);
        assert!(matches!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Stopped
        ));
    }

    #[tokio::test]
    async fn exit_cleanup_reaps_an_owned_process_through_the_same_stop_path() {
        let child = FakeChild::default();
        let lifecycle = LifecycleCore::new(
            config("1000"),
            FakeProcessPort::succeeds(child.clone()),
            FakeHealthPort::new([false, true], true),
        );
        let sink_owner = Arc::new(());
        let sink_weak = Arc::downgrade(&sink_owner);
        let emitted = Arc::new(std::sync::Mutex::new(Vec::<String>::new()));
        let captured = emitted.clone();
        lifecycle.state.lock().await.event_sink = Some(Arc::new({
            let sink_owner = sink_owner.clone();
            move |snapshot| {
                let _keep_alive = &sink_owner;
                captured
                    .lock()
                    .expect("event capture lock")
                    .push(snapshot_phase(snapshot).to_string());
            }
        }));
        drop(sink_owner);
        lifecycle.start(None).await.expect("ready");

        lifecycle.stop_owned_for_exit().await.expect("exit cleanup");

        assert_eq!(child.state.lock().await.graceful_stops, 1);
        assert_eq!(
            emitted
                .lock()
                .expect("event capture lock")
                .last()
                .map(String::as_str),
            Some("stopped")
        );
        assert!(
            sink_weak.upgrade().is_none(),
            "terminal exit cleanup must release the event sink owner"
        );
        assert!(lifecycle.state.lock().await.events_closed);
        assert!(matches!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Stopped
        ));
    }

    #[tokio::test]
    async fn exit_cleanup_does_not_wait_for_an_inflight_start_operation() {
        let entered = Arc::new(Semaphore::new(0));
        let release = Arc::new(Semaphore::new(0));
        let lifecycle = LifecycleCore::new(
            config("1000"),
            FakeProcessPort::succeeds(FakeChild::default()),
            GatedReadyHealthPort {
                entered: entered.clone(),
                release: release.clone(),
            },
        );
        let start = {
            let lifecycle = lifecycle.clone();
            tokio::spawn(async move { lifecycle.start(None).await })
        };
        entered
            .acquire()
            .await
            .expect("health probe entered")
            .forget();

        tokio::time::timeout(Duration::from_millis(50), lifecycle.stop_owned_for_exit())
            .await
            .expect("exit cleanup must remain bounded")
            .expect("exit cleanup succeeds");
        release.add_permits(1);
        assert!(start.await.expect("start task").is_err());
        assert!(matches!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Stopped
        ));
    }

    #[tokio::test]
    async fn exit_cleanup_failure_uses_the_safe_shutdown_category() {
        let child = FakeChild {
            graceful_error: true,
            force_error: true,
            ..FakeChild::default()
        };
        child.state.lock().await.ignore_graceful = true;
        let lifecycle = LifecycleCore::new_with_timings(
            config("1000"),
            FakeProcessPort::succeeds(child),
            FakeHealthPort::new([false, true], true),
            Duration::from_millis(1),
            Duration::from_millis(5),
            Duration::from_millis(2),
        );
        let sink_owner = Arc::new(());
        let sink_weak = Arc::downgrade(&sink_owner);
        let emitted = Arc::new(std::sync::Mutex::new(Vec::<String>::new()));
        let captured = emitted.clone();
        lifecycle.state.lock().await.event_sink = Some(Arc::new({
            let sink_owner = sink_owner.clone();
            move |snapshot| {
                let _keep_alive = &sink_owner;
                captured
                    .lock()
                    .expect("event capture lock")
                    .push(snapshot_phase(snapshot).to_string());
            }
        }));
        drop(sink_owner);
        lifecycle.start(None).await.expect("ready");

        let error = lifecycle
            .stop_owned_for_exit()
            .await
            .expect_err("shutdown failure");

        assert_eq!(error.category, AgentServerErrorCategory::ShutdownFailed);
        assert_eq!(
            emitted
                .lock()
                .expect("event capture lock")
                .last()
                .map(String::as_str),
            Some("failed")
        );
        assert!(sink_weak.upgrade().is_none());
        assert!(lifecycle.state.lock().await.events_closed);
        assert!(matches!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Failed { error }
                if error.category == AgentServerErrorCategory::ShutdownFailed
        ));
    }

    #[tokio::test]
    async fn stop_owned_forces_the_tree_after_graceful_deadline() {
        let child = FakeChild::default();
        child.state.lock().await.ignore_graceful = true;
        let lifecycle = LifecycleCore::new_with_timings(
            config("1000"),
            FakeProcessPort::succeeds(child.clone()),
            FakeHealthPort::new([false, true], true),
            Duration::from_millis(1),
            Duration::from_millis(5),
            Duration::from_millis(2),
        );
        lifecycle.start(None).await.expect("ready");

        lifecycle.stop_owned().await.expect("forced stop");

        let state = child.state.lock().await;
        assert_eq!((state.graceful_stops, state.forced_stops), (1, 1));
    }

    #[tokio::test]
    async fn stop_external_changes_only_local_state() {
        let child = FakeChild::default();
        let lifecycle = LifecycleCore::new(
            config("1000"),
            FakeProcessPort::succeeds(child.clone()),
            FakeHealthPort::new([true], true),
        );
        lifecycle.start(None).await.expect("external ready");

        lifecycle.stop_owned().await.expect("stop external locally");

        let state = child.state.lock().await;
        assert_eq!((state.graceful_stops, state.forced_stops), (0, 0));
    }

    #[tokio::test]
    async fn concurrent_starts_share_one_inflight_spawn_and_final_snapshot() {
        let gate = Arc::new(Notify::new());
        let mut process = FakeProcessPort::succeeds(FakeChild::default());
        process.spawn_gate = Some(gate.clone());
        let lifecycle = LifecycleCore::new(
            config("1000"),
            process.clone(),
            FakeHealthPort::new([false, true], true),
        );
        let first = {
            let lifecycle = lifecycle.clone();
            tokio::spawn(async move { lifecycle.start(None).await })
        };
        while *process.spawn_count.lock().await == 0 {
            tokio::task::yield_now().await;
        }
        let second = {
            let lifecycle = lifecycle.clone();
            tokio::spawn(async move { lifecycle.start(None).await })
        };
        tokio::task::yield_now().await;
        gate.notify_one();

        let first = first.await.expect("first task").expect("first start");
        let second = second.await.expect("second task").expect("second start");

        assert_eq!(first, second);
        assert_eq!(*process.spawn_count.lock().await, 1);
    }

    #[tokio::test]
    async fn stale_exit_monitor_cannot_overwrite_newer_external_generation() {
        let child = FakeChild::default();
        let lifecycle = LifecycleCore::new_with_timings(
            config("1000"),
            FakeProcessPort::succeeds(child),
            FakeHealthPort::new([false, true, true], true),
            Duration::from_millis(1),
            Duration::from_secs(1),
            Duration::from_millis(2),
        );
        lifecycle.start(None).await.expect("first owned generation");
        lifecycle.stop_owned().await.expect("stop first generation");

        lifecycle
            .start(None)
            .await
            .expect("new external generation");
        tokio::time::sleep(Duration::from_millis(10)).await;

        assert!(matches!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Ready { .. }
        ));
    }

    #[tokio::test]
    async fn concurrent_stop_waits_for_readiness_then_becomes_authoritative() {
        let entered = Arc::new(Semaphore::new(0));
        let release = Arc::new(Semaphore::new(0));
        let lifecycle = LifecycleCore::new(
            config("1000"),
            FakeProcessPort::succeeds(FakeChild::default()),
            GatedReadyHealthPort {
                entered: entered.clone(),
                release: release.clone(),
            },
        );
        let start = {
            let lifecycle = lifecycle.clone();
            tokio::spawn(async move { lifecycle.start(None).await })
        };
        entered
            .acquire()
            .await
            .expect("health probe entered")
            .forget();

        let mut stop = {
            let lifecycle = lifecycle.clone();
            tokio::spawn(async move { lifecycle.stop_owned().await })
        };
        assert!(tokio::time::timeout(Duration::from_millis(10), &mut stop)
            .await
            .is_err());
        release.add_permits(1);
        start.await.expect("start task").expect("start completes");
        stop.await.expect("stop task").expect("stop completes");

        assert!(matches!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Stopped
        ));
    }

    #[tokio::test]
    async fn concurrent_start_waits_for_owned_shutdown_before_classifying_ownership() {
        let graceful_entered = Arc::new(Semaphore::new(0));
        let graceful_release = Arc::new(Semaphore::new(0));
        let old_child = FakeChild {
            graceful_entered: Some(graceful_entered.clone()),
            graceful_release: Some(graceful_release.clone()),
            ..FakeChild::default()
        };
        let new_child = FakeChild::default();
        let process = FakeProcessPort::sequence([old_child.clone(), new_child]);
        let lifecycle = LifecycleCore::new_with_timings(
            config("1000"),
            process.clone(),
            ShutdownRaceHealthPort {
                calls: Arc::default(),
                old_child: old_child.state.clone(),
            },
            Duration::from_millis(1),
            Duration::from_millis(50),
            Duration::from_millis(2),
        );
        lifecycle.start(None).await.expect("first owned start");
        let stop = {
            let lifecycle = lifecycle.clone();
            tokio::spawn(async move { lifecycle.stop_owned().await })
        };
        graceful_entered
            .acquire()
            .await
            .expect("graceful shutdown entered")
            .forget();
        let mut restart = {
            let lifecycle = lifecycle.clone();
            tokio::spawn(async move { lifecycle.start(None).await })
        };

        assert!(
            tokio::time::timeout(Duration::from_millis(10), &mut restart)
                .await
                .is_err()
        );
        graceful_release.add_permits(1);
        stop.await.expect("stop task").expect("owned stop");
        restart.await.expect("restart task").expect("restart");

        assert_eq!(*process.spawn_count.lock().await, 2);
        let state = lifecycle.state.lock().await;
        assert!(state.owned.is_some());
        assert!(matches!(
            state.snapshot,
            AgentServerLifecycleSnapshot::Ready { .. }
        ));
    }

    #[tokio::test]
    async fn stale_shutdown_failure_cannot_overwrite_a_newer_generation() {
        let graceful_entered = Arc::new(Semaphore::new(0));
        let graceful_release = Arc::new(Semaphore::new(0));
        let old_child = FakeChild {
            graceful_entered: Some(graceful_entered.clone()),
            graceful_release: Some(graceful_release.clone()),
            graceful_error: true,
            force_error: true,
            ..FakeChild::default()
        };
        old_child.state.lock().await.ignore_graceful = true;
        let process = FakeProcessPort::sequence([old_child, FakeChild::default()]);
        let lifecycle = LifecycleCore::new_with_timings(
            config("1000"),
            process,
            FakeHealthPort::new([false, true, false, true], true),
            Duration::from_millis(1),
            Duration::from_millis(5),
            Duration::from_millis(2),
        );
        lifecycle.start(None).await.expect("first owned start");
        let stop = {
            let lifecycle = lifecycle.clone();
            tokio::spawn(async move { lifecycle.stop_owned().await })
        };
        graceful_entered
            .acquire()
            .await
            .expect("failing shutdown entered")
            .forget();
        let restart = {
            let lifecycle = lifecycle.clone();
            tokio::spawn(async move { lifecycle.start(None).await })
        };

        graceful_release.add_permits(1);
        assert!(stop.await.expect("stop task").is_err());
        restart.await.expect("restart task").expect("restart");

        assert!(matches!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Ready { .. }
        ));
    }
}
