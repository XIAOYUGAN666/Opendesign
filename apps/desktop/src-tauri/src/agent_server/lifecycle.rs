use std::sync::Arc;
use std::time::{Duration, Instant};

use tokio::sync::{watch, Mutex};

use super::{
    client::{
        AgentRuntimeReconcileClient, AgentRuntimeReconcilePort,
        UnavailableAgentRuntimeReconcilePort,
    },
    launcher::{AgentServerChild, AgentServerLauncher, DevelopmentAgentServerLauncher},
    readiness::{AgentServerReadinessPort, LangGraphReadinessPort, ReadinessObservation},
    types::{
        AgentServerApiToken, AgentServerConnection, AgentServerControlConnection,
        AgentServerCredentials, AgentServerErrorCategory, AgentServerInternalError,
        AgentServerLifecycleSnapshot, AgentServerPublicError, AgentServerStartContext,
        PREFERRED_AGENT_SERVER_PORT,
    },
    ApiServerEndpoint,
};
use crate::loopback_port::{LoopbackPortAllocator, PortAllocator};
use tauri::Manager;

const POLL_INTERVAL: Duration = Duration::from_millis(100);
const EXIT_MONITOR_INTERVAL: Duration = Duration::from_millis(250);
const READINESS_TIMEOUT: Duration = Duration::from_secs(30);
const SHUTDOWN_TIMEOUT: Duration = Duration::from_secs(30);

type OwnedChild = Arc<Mutex<Box<dyn AgentServerChild>>>;
type LifecycleEventSink = Arc<dyn Fn(AgentServerLifecycleSnapshot) + Send + Sync>;
type Completion = Result<AgentServerConnection, AgentServerPublicError>;

#[derive(Clone, Copy)]
struct LifecycleTiming {
    poll_interval: Duration,
    readiness_timeout: Duration,
    exit_monitor_interval: Duration,
    shutdown_timeout: Duration,
}

pub struct AgentServerLifecycleState {
    core: Arc<LifecycleCore>,
    credentials: Result<AgentServerCredentials, AgentServerErrorCategory>,
}

impl Default for AgentServerLifecycleState {
    fn default() -> Self {
        Self::new()
    }
}

impl AgentServerLifecycleState {
    pub fn new() -> Self {
        Self {
            core: LifecycleCore::production(),
            credentials: AgentServerCredentials::generate()
                .map_err(|_| AgentServerErrorCategory::DevelopmentEnvironmentUnavailable),
        }
    }

    async fn ensure_started(
        &self,
        app: Option<&tauri::AppHandle>,
        api_server_endpoint: Option<ApiServerEndpoint>,
        api_server_agent_token: Option<AgentServerApiToken>,
    ) -> Result<AgentServerConnection, AgentServerPublicError> {
        self.core.set_event_sink(app).await;
        let credentials = self
            .credentials
            .as_ref()
            .map_err(|category| AgentServerPublicError::for_category(*category))?;
        self.core
            .start_with_context(AgentServerStartContext {
                api_server_endpoint,
                api_server_agent_token,
                credentials: credentials.clone(),
                skill_manager: if let Some(app) = app {
                    Some(
                        app.state::<crate::skills::commands::SkillManagerState>()
                            .manager()
                            .map_err(|_| runtime_reconciliation_error())?,
                    )
                } else {
                    None
                },
            })
            .await
    }

    pub(crate) async fn start_on_app_setup(
        &self,
        app: &tauri::AppHandle,
        api_server_endpoint: Option<ApiServerEndpoint>,
        api_server_agent_token: Option<AgentServerApiToken>,
    ) -> Result<AgentServerConnection, AgentServerPublicError> {
        self.ensure_started(Some(app), api_server_endpoint, api_server_agent_token)
            .await
    }

    pub(crate) async fn retry(
        &self,
        app: Option<&tauri::AppHandle>,
        api_server_endpoint: Option<ApiServerEndpoint>,
        api_server_agent_token: Option<AgentServerApiToken>,
    ) -> Result<AgentServerConnection, AgentServerPublicError> {
        self.ensure_started(app, api_server_endpoint, api_server_agent_token)
            .await
    }

    pub async fn snapshot(&self) -> AgentServerLifecycleSnapshot {
        self.core.snapshot().await
    }

    pub(crate) async fn control_connection(
        &self,
    ) -> Result<AgentServerControlConnection, AgentServerPublicError> {
        let control_token = self
            .credentials
            .as_ref()
            .map_err(|category| AgentServerPublicError::for_category(*category))?
            .control_token
            .clone();
        let snapshot = self.core.snapshot().await;
        let AgentServerLifecycleSnapshot::Ready { connection } = snapshot else {
            return Err(server_exited_error());
        };
        AgentServerControlConnection::from_ready_connection(&connection, control_token)
            .ok_or_else(server_exited_error)
    }

    pub(crate) async fn plugin_runtime_client(
        &self,
    ) -> Result<crate::plugins::host::agent_connection::AgentPluginClient, AgentServerPublicError>
    {
        let runtime_token = self
            .credentials
            .as_ref()
            .map_err(|category| AgentServerPublicError::for_category(*category))?
            .runtime_token
            .secret()
            .to_string();
        let snapshot = self.core.snapshot().await;
        let AgentServerLifecycleSnapshot::Ready { connection } = snapshot else {
            return Err(server_exited_error());
        };
        crate::plugins::host::agent_connection::AgentPluginClient::new(
            &connection.agent_server_url,
            runtime_token,
        )
        .map_err(|_| server_exited_error())
    }

    pub(crate) async fn skill_runtime_client(
        &self,
    ) -> Result<crate::skills::agent_connection::AgentSkillClient, AgentServerPublicError> {
        let runtime_token = self
            .credentials
            .as_ref()
            .map_err(|category| AgentServerPublicError::for_category(*category))?
            .runtime_token
            .secret()
            .to_owned();
        let AgentServerLifecycleSnapshot::Ready { connection } = self.core.snapshot().await else {
            return Err(server_exited_error());
        };
        crate::skills::agent_connection::AgentSkillClient::new(
            &connection.agent_server_url,
            runtime_token,
        )
        .map_err(|_| server_exited_error())
    }

    pub(crate) async fn shutdown_for_exit(&self) -> Result<(), AgentServerInternalError> {
        self.core.shutdown_for_exit().await
    }
}

struct LifecycleCore {
    allocator: Box<dyn PortAllocator>,
    launcher: Box<dyn AgentServerLauncher>,
    readiness: Box<dyn AgentServerReadinessPort>,
    runtime_reconciler: Box<dyn AgentRuntimeReconcilePort>,
    state: Mutex<LifecycleInner>,
    poll_interval: Duration,
    readiness_timeout: Duration,
    exit_monitor_interval: Duration,
    shutdown_timeout: Duration,
}

struct LifecycleInner {
    snapshot: AgentServerLifecycleSnapshot,
    generation: u64,
    owned: Option<OwnedChild>,
    inflight: Option<watch::Sender<Option<Completion>>>,
    event_sink: Option<LifecycleEventSink>,
    exiting: bool,
}

impl LifecycleCore {
    fn production() -> Arc<Self> {
        let runtime_reconciler: Box<dyn AgentRuntimeReconcilePort> =
            match AgentRuntimeReconcileClient::new() {
                Ok(client) => Box::new(client),
                Err(error) => Box::new(UnavailableAgentRuntimeReconcilePort::new(error)),
            };
        Self::new(
            Box::new(LoopbackPortAllocator),
            Box::new(DevelopmentAgentServerLauncher),
            Box::new(LangGraphReadinessPort),
            runtime_reconciler,
            LifecycleTiming {
                poll_interval: POLL_INTERVAL,
                readiness_timeout: READINESS_TIMEOUT,
                exit_monitor_interval: EXIT_MONITOR_INTERVAL,
                shutdown_timeout: SHUTDOWN_TIMEOUT,
            },
        )
    }

    fn new(
        allocator: Box<dyn PortAllocator>,
        launcher: Box<dyn AgentServerLauncher>,
        readiness: Box<dyn AgentServerReadinessPort>,
        runtime_reconciler: Box<dyn AgentRuntimeReconcilePort>,
        timing: LifecycleTiming,
    ) -> Arc<Self> {
        Arc::new(Self {
            allocator,
            launcher,
            readiness,
            runtime_reconciler,
            state: Mutex::new(LifecycleInner {
                snapshot: AgentServerLifecycleSnapshot::Stopped,
                generation: 0,
                owned: None,
                inflight: None,
                event_sink: None,
                exiting: false,
            }),
            poll_interval: timing.poll_interval,
            readiness_timeout: timing.readiness_timeout,
            exit_monitor_interval: timing.exit_monitor_interval,
            shutdown_timeout: timing.shutdown_timeout,
        })
    }

    async fn set_event_sink(&self, app: Option<&tauri::AppHandle>) {
        #[cfg(not(test))]
        if let Some(app) = app {
            use tauri::Emitter;

            let app = app.clone();
            let mut state = self.state.lock().await;
            if !state.exiting {
                state.event_sink = Some(Arc::new(move |snapshot| {
                    let _ = app.emit(super::commands::AGENT_SERVER_LIFECYCLE_EVENT, snapshot);
                }));
            }
        }
        #[cfg(test)]
        let _ = app;
    }

    async fn snapshot(&self) -> AgentServerLifecycleSnapshot {
        self.state.lock().await.snapshot.clone()
    }

    #[cfg(test)]
    async fn start(self: &Arc<Self>) -> Result<AgentServerConnection, AgentServerPublicError> {
        self.start_with_context(AgentServerStartContext::for_test(None))
            .await
    }

    #[cfg(test)]
    async fn start_with_api_server_endpoint(
        self: &Arc<Self>,
        api_server_endpoint: Option<ApiServerEndpoint>,
    ) -> Result<AgentServerConnection, AgentServerPublicError> {
        self.start_with_context(AgentServerStartContext::for_test(api_server_endpoint))
            .await
    }

    async fn start_with_context(
        self: &Arc<Self>,
        context: AgentServerStartContext,
    ) -> Result<AgentServerConnection, AgentServerPublicError> {
        enum StartRole {
            Ready(AgentServerConnection),
            Follower(watch::Receiver<Option<Completion>>),
            Leader(u64, AgentServerStartContext),
            Exiting,
        }

        let (role, transition) = {
            let mut state = self.state.lock().await;
            if state.exiting {
                (StartRole::Exiting, None)
            } else if let Some(completion) = state.inflight.as_ref() {
                (StartRole::Follower(completion.subscribe()), None)
            } else {
                match &state.snapshot {
                    AgentServerLifecycleSnapshot::Ready { connection } => {
                        (StartRole::Ready(connection.clone()), None)
                    }
                    AgentServerLifecycleSnapshot::Stopped
                    | AgentServerLifecycleSnapshot::Failed { .. } => {
                        state.generation = state.generation.wrapping_add(1);
                        let generation = state.generation;
                        let (completion, _) = watch::channel(None);
                        state.inflight = Some(completion);
                        state.snapshot = AgentServerLifecycleSnapshot::Starting;
                        (
                            StartRole::Leader(generation, context),
                            state
                                .event_sink
                                .clone()
                                .map(|sink| (sink, AgentServerLifecycleSnapshot::Starting)),
                        )
                    }
                    AgentServerLifecycleSnapshot::Starting
                    | AgentServerLifecycleSnapshot::WaitingForReadiness => {
                        state.snapshot = AgentServerLifecycleSnapshot::Failed {
                            error: server_exited_error(),
                        };
                        (StartRole::Exiting, None)
                    }
                }
            }
        };

        if let Some((sink, snapshot)) = transition {
            sink(snapshot);
        }

        match role {
            StartRole::Ready(connection) => Ok(connection),
            StartRole::Follower(mut completion) => wait_for_completion(&mut completion).await,
            StartRole::Leader(generation, context) => self.run_leader(generation, context).await,
            StartRole::Exiting => Err(server_exited_error()),
        }
    }

    async fn run_leader(
        self: &Arc<Self>,
        generation: u64,
        context: AgentServerStartContext,
    ) -> Result<AgentServerConnection, AgentServerPublicError> {
        if let Err(error) = self.launcher.preflight().await {
            let public = error.to_public_error();
            self.finish_generation(
                generation,
                AgentServerLifecycleSnapshot::Failed {
                    error: public.clone(),
                },
                None,
                Err(public.clone()),
            )
            .await;
            return Err(public);
        }

        let deadline = Instant::now() + self.readiness_timeout;
        for attempt in 0..2 {
            let preferred = (attempt == 0).then_some(PREFERRED_AGENT_SERVER_PORT);
            let reservation = match self.allocator.reserve(preferred) {
                Ok(reservation) => reservation,
                Err(error) => {
                    let public = AgentServerInternalError::PortAllocation(error).to_public_error();
                    self.finish_generation(
                        generation,
                        AgentServerLifecycleSnapshot::Failed {
                            error: public.clone(),
                        },
                        None,
                        Err(public.clone()),
                    )
                    .await;
                    return Err(public);
                }
            };
            let address = reservation.release();
            let launch_config = context.launch_config(address.port());
            let child = match self.launcher.spawn(address, launch_config.clone()).await {
                Ok(child) => child,
                Err(error) => {
                    let public = error.to_public_error();
                    self.finish_generation(
                        generation,
                        AgentServerLifecycleSnapshot::Failed {
                            error: public.clone(),
                        },
                        None,
                        Err(public.clone()),
                    )
                    .await;
                    return Err(public);
                }
            };
            let pid = child.pid();
            let owned = Arc::new(Mutex::new(child));

            if !self.install_waiting_child(generation, owned.clone()).await {
                let _ = shutdown_child(owned, self.shutdown_timeout).await;
                return Err(server_exited_error());
            }

            loop {
                if Instant::now() >= deadline {
                    let _ = shutdown_child(owned.clone(), self.shutdown_timeout).await;
                    let public = readiness_timeout_error();
                    self.finish_generation(
                        generation,
                        AgentServerLifecycleSnapshot::Failed {
                            error: public.clone(),
                        },
                        None,
                        Err(public.clone()),
                    )
                    .await;
                    return Err(public);
                }

                let exited = owned.lock().await.has_exited().await.unwrap_or(true);
                if exited {
                    let _ = shutdown_child(owned.clone(), self.shutdown_timeout).await;
                    let public = server_exited_error();
                    self.finish_generation(
                        generation,
                        AgentServerLifecycleSnapshot::Failed {
                            error: public.clone(),
                        },
                        None,
                        Err(public.clone()),
                    )
                    .await;
                    return Err(public);
                }

                match self.readiness.probe(address).await {
                    ReadinessObservation::Ready => {
                        let connection = AgentServerConnection::loopback_with_ui_access_token(
                            address.port(),
                            launch_config.ui_token.clone(),
                        );
                        if let Err(error) = self
                            .runtime_reconciler
                            .reconcile(&connection, launch_config.runtime_token.clone())
                            .await
                        {
                            eprintln!(
                                "[agent-server][startup] runtime reconcile request failed: {:?}",
                                error
                            );
                            let _ = shutdown_child(owned.clone(), self.shutdown_timeout).await;
                            let public = runtime_reconciliation_error();
                            self.finish_generation(
                                generation,
                                AgentServerLifecycleSnapshot::Failed {
                                    error: public.clone(),
                                },
                                None,
                                Err(public.clone()),
                            )
                            .await;
                            return Err(public);
                        }
                        if let Some(manager) = &context.skill_manager {
                            let skill_result =
                                crate::skills::agent_connection::AgentSkillClient::new(
                                    &connection.agent_server_url,
                                    launch_config.runtime_token.secret().to_owned(),
                                );
                            let skill_result = match skill_result {
                                Ok(client) => {
                                    let mut outcome =
                                        Err(crate::skills::types::SkillPublicError::new(
                                            "revisionConflict",
                                        ));
                                    let mut stable = false;
                                    for _ in 0..3 {
                                        let snapshot = match manager.host_snapshot() {
                                            Ok(value) => value,
                                            Err(error) => {
                                                outcome = Err(error);
                                                break;
                                            }
                                        };
                                        outcome = client.publish(&snapshot).await.map(|_| ());
                                        if outcome.is_err() {
                                            break;
                                        }
                                        match manager.host_snapshot() {
                                            Ok(current)
                                                if current.revision == snapshot.revision =>
                                            {
                                                stable = true;
                                                break;
                                            }
                                            Ok(_) => continue,
                                            Err(error) => {
                                                outcome = Err(error);
                                                break;
                                            }
                                        }
                                    }
                                    if stable || outcome.is_err() {
                                        outcome
                                    } else {
                                        Err(crate::skills::types::SkillPublicError::new(
                                            "revisionConflict",
                                        ))
                                    }
                                }
                                Err(error) => Err(error),
                            };
                            if let Err(error) = skill_result {
                                eprintln!(
                                    "[agent-server][startup] skill reconcile failed: {}",
                                    error.category
                                );
                                let _ = shutdown_child(owned.clone(), self.shutdown_timeout).await;
                                let public = runtime_reconciliation_error();
                                self.finish_generation(
                                    generation,
                                    AgentServerLifecycleSnapshot::Failed {
                                        error: public.clone(),
                                    },
                                    None,
                                    Err(public.clone()),
                                )
                                .await;
                                return Err(public);
                            }
                        }
                        if !self
                            .finish_generation(
                                generation,
                                AgentServerLifecycleSnapshot::Ready {
                                    connection: connection.clone(),
                                },
                                Some(owned.clone()),
                                Ok(connection.clone()),
                            )
                            .await
                        {
                            let _ = shutdown_child(owned, self.shutdown_timeout).await;
                            return Err(server_exited_error());
                        }
                        println!(
                            "[agent-server][lifecycle] started pid={} url={}",
                            pid, connection.agent_server_url
                        );
                        self.spawn_exit_monitor(generation, owned);
                        return Ok(connection);
                    }
                    ReadinessObservation::UnexpectedResponder if attempt == 0 => {
                        let _ = shutdown_child(owned, self.shutdown_timeout).await;
                        if Instant::now() >= deadline {
                            let public = readiness_timeout_error();
                            self.finish_generation(
                                generation,
                                AgentServerLifecycleSnapshot::Failed {
                                    error: public.clone(),
                                },
                                None,
                                Err(public.clone()),
                            )
                            .await;
                            return Err(public);
                        }
                        break;
                    }
                    ReadinessObservation::UnexpectedResponder => {
                        let _ = shutdown_child(owned, self.shutdown_timeout).await;
                        let public = port_allocation_error();
                        self.finish_generation(
                            generation,
                            AgentServerLifecycleSnapshot::Failed {
                                error: public.clone(),
                            },
                            None,
                            Err(public.clone()),
                        )
                        .await;
                        return Err(public);
                    }
                    ReadinessObservation::NotReady => {
                        tokio::time::sleep(self.poll_interval).await;
                    }
                }
            }
        }

        let public = port_allocation_error();
        self.finish_generation(
            generation,
            AgentServerLifecycleSnapshot::Failed {
                error: public.clone(),
            },
            None,
            Err(public.clone()),
        )
        .await;
        Err(public)
    }

    async fn install_waiting_child(&self, generation: u64, owned: OwnedChild) -> bool {
        let sink = {
            let mut state = self.state.lock().await;
            if state.exiting || state.generation != generation {
                return false;
            }
            state.owned = Some(owned);
            state.snapshot = AgentServerLifecycleSnapshot::WaitingForReadiness;
            state.event_sink.clone()
        };
        if let Some(sink) = sink {
            sink(AgentServerLifecycleSnapshot::WaitingForReadiness);
        }
        true
    }

    async fn finish_generation(
        &self,
        generation: u64,
        snapshot: AgentServerLifecycleSnapshot,
        owned: Option<OwnedChild>,
        result: Completion,
    ) -> bool {
        let (sink, completion) = {
            let mut state = self.state.lock().await;
            if state.exiting || state.generation != generation {
                return false;
            }
            state.snapshot = snapshot.clone();
            state.owned = owned;
            (state.event_sink.clone(), state.inflight.take())
        };
        if let Some(sink) = sink {
            sink(snapshot);
        }
        if let Some(completion) = completion {
            let _ = completion.send(Some(result));
        }
        true
    }

    fn spawn_exit_monitor(self: &Arc<Self>, generation: u64, owned: OwnedChild) {
        let lifecycle = Arc::clone(self);
        let interval = self.exit_monitor_interval;
        tokio::spawn(async move {
            loop {
                tokio::time::sleep(interval).await;
                let exited = owned.lock().await.has_exited().await.unwrap_or(true);
                if !exited {
                    continue;
                }
                let pid = owned.lock().await.pid();
                let _ = owned.lock().await.force_shutdown().await;
                let (sink, should_emit) = {
                    let mut state = lifecycle.state.lock().await;
                    if state.exiting
                        || state.generation != generation
                        || !matches!(state.snapshot, AgentServerLifecycleSnapshot::Ready { .. })
                    {
                        (None, false)
                    } else {
                        state.owned = None;
                        state.snapshot = AgentServerLifecycleSnapshot::Failed {
                            error: server_exited_error(),
                        };
                        (state.event_sink.clone(), true)
                    }
                };
                if should_emit {
                    println!(
                        "[agent-server][lifecycle] exited pid={} category=serverExited",
                        pid
                    );
                    if let Some(sink) = sink {
                        sink(AgentServerLifecycleSnapshot::Failed {
                            error: server_exited_error(),
                        });
                    }
                }
                break;
            }
        });
    }

    async fn shutdown_for_exit(&self) -> Result<(), AgentServerInternalError> {
        let (owned, completion) = {
            let mut state = self.state.lock().await;
            state.exiting = true;
            state.generation = state.generation.wrapping_add(1);
            state.event_sink = None;
            state.snapshot = AgentServerLifecycleSnapshot::Stopped;
            (state.owned.take(), state.inflight.take())
        };
        if let Some(completion) = completion {
            let _ = completion.send(Some(Err(server_exited_error())));
        }
        if let Some(owned) = owned {
            shutdown_child(owned, self.shutdown_timeout).await?;
        }
        Ok(())
    }
}

async fn wait_for_completion(
    completion: &mut watch::Receiver<Option<Completion>>,
) -> Result<AgentServerConnection, AgentServerPublicError> {
    loop {
        if let Some(result) = completion.borrow().clone() {
            return result;
        }
        if completion.changed().await.is_err() {
            return Err(server_exited_error());
        }
    }
}

async fn shutdown_child(
    child: OwnedChild,
    timeout: Duration,
) -> Result<(), AgentServerInternalError> {
    let graceful_result = {
        let mut child = child.lock().await;
        child.request_graceful_shutdown().await
    };
    let deadline = Instant::now() + timeout;
    loop {
        let exited = match child.lock().await.has_exited().await {
            Ok(exited) => exited,
            Err(error) => {
                child.lock().await.force_shutdown().await?;
                return Err(error);
            }
        };
        if exited {
            child.lock().await.force_shutdown().await?;
            return graceful_result;
        }
        if Instant::now() >= deadline {
            child.lock().await.force_shutdown().await?;
            return Err(graceful_result.err().unwrap_or_else(|| {
                AgentServerInternalError::Shutdown(std::io::Error::new(
                    std::io::ErrorKind::TimedOut,
                    "Agent Server graceful shutdown timed out",
                ))
            }));
        }
        tokio::time::sleep(Duration::from_millis(25)).await;
    }
}

fn readiness_timeout_error() -> AgentServerPublicError {
    AgentServerPublicError::for_category(AgentServerErrorCategory::ReadinessTimeout)
}

fn runtime_reconciliation_error() -> AgentServerPublicError {
    AgentServerPublicError::for_category(AgentServerErrorCategory::RuntimeReconciliationFailed)
}

fn server_exited_error() -> AgentServerPublicError {
    AgentServerPublicError::for_category(AgentServerErrorCategory::ServerExited)
}

fn port_allocation_error() -> AgentServerPublicError {
    AgentServerPublicError::for_category(AgentServerErrorCategory::PortAllocationFailed)
}

#[cfg(test)]
mod tests {
    use std::{
        collections::VecDeque,
        sync::{Arc, Mutex as StdMutex},
        time::Duration,
    };

    use tokio::{sync::Mutex, task::yield_now};

    use super::super::{
        client::{AgentRuntimeReconcileError, AgentRuntimeReconcilePort},
        types::{AgentRuntimeAccessToken, AgentServerCredentials},
    };
    use super::{shutdown_child, AgentServerLifecycleState, LifecycleCore, LifecycleTiming};
    use crate::agent_server::{
        AgentServerConnection, AgentServerErrorCategory, AgentServerLifecycleSnapshot,
        ApiServerEndpoint, ReadinessObservation,
    };

    use super::super::types::AgentServerLaunchConfig;
    use super::super::AgentServerFuture;
    use super::{
        AgentServerChild, AgentServerInternalError, AgentServerLauncher, AgentServerReadinessPort,
    };
    use crate::loopback_port::{LoopbackPortAllocator, PortAllocator, ReservedPort};

    #[derive(Clone, Default)]
    struct FakeAllocator {
        calls: Arc<StdMutex<Vec<Option<u16>>>>,
    }

    impl PortAllocator for FakeAllocator {
        fn reserve(&self, preferred: Option<u16>) -> std::io::Result<ReservedPort> {
            self.calls
                .lock()
                .expect("allocator calls lock")
                .push(preferred);
            LoopbackPortAllocator.reserve(preferred)
        }
    }

    #[derive(Clone)]
    struct FakeChild {
        pid: u32,
        state: Arc<Mutex<FakeChildState>>,
    }

    #[derive(Default)]
    struct FakeChildState {
        exited: bool,
        graceful_stops: usize,
        forced_stops: usize,
        graceful_failure: bool,
        graceful_does_not_exit: bool,
    }

    impl Default for FakeChild {
        fn default() -> Self {
            Self {
                pid: 4100,
                state: Arc::new(Mutex::new(FakeChildState::default())),
            }
        }
    }

    impl AgentServerChild for FakeChild {
        fn pid(&self) -> u32 {
            self.pid
        }

        fn has_exited(&mut self) -> AgentServerFuture<'_, Result<bool, AgentServerInternalError>> {
            let state = self.state.clone();
            Box::pin(async move { Ok(state.lock().await.exited) })
        }

        fn request_graceful_shutdown(
            &mut self,
        ) -> AgentServerFuture<'_, Result<(), AgentServerInternalError>> {
            let state = self.state.clone();
            Box::pin(async move {
                let mut state = state.lock().await;
                state.graceful_stops += 1;
                if state.graceful_failure {
                    return Err(AgentServerInternalError::Shutdown(std::io::Error::other(
                        "graceful signal unavailable",
                    )));
                }
                if state.graceful_does_not_exit {
                    return Ok(());
                }
                state.exited = true;
                Ok(())
            })
        }

        fn force_shutdown(
            &mut self,
        ) -> AgentServerFuture<'_, Result<(), AgentServerInternalError>> {
            let state = self.state.clone();
            Box::pin(async move {
                let mut state = state.lock().await;
                state.forced_stops += 1;
                state.exited = true;
                Ok(())
            })
        }
    }

    #[tokio::test]
    async fn failed_graceful_signal_is_reported_after_tree_cleanup() {
        let child = FakeChild::default();
        let state = child.state.clone();
        state.lock().await.graceful_failure = true;
        let owned: super::OwnedChild = Arc::new(Mutex::new(Box::new(child)));

        let error = shutdown_child(owned, Duration::from_millis(10))
            .await
            .expect_err("graceful failure must be reported");

        assert!(matches!(error, AgentServerInternalError::Shutdown(_)));
        let state = state.lock().await;
        assert_eq!(state.graceful_stops, 1);
        assert_eq!(state.forced_stops, 1);
    }

    #[tokio::test]
    async fn graceful_timeout_is_reported_after_tree_cleanup() {
        let child = FakeChild::default();
        let state = child.state.clone();
        state.lock().await.graceful_does_not_exit = true;
        let owned: super::OwnedChild = Arc::new(Mutex::new(Box::new(child)));

        let error = shutdown_child(owned, Duration::from_millis(1))
            .await
            .expect_err("graceful timeout must be reported");

        assert!(matches!(error, AgentServerInternalError::Shutdown(_)));
        let state = state.lock().await;
        assert_eq!(state.graceful_stops, 1);
        assert_eq!(state.forced_stops, 1);
    }

    #[derive(Clone, Default)]
    struct FakeLauncher {
        children: Arc<StdMutex<VecDeque<FakeChild>>>,
        spawn_count: Arc<StdMutex<usize>>,
        spawn_endpoints: Arc<StdMutex<Vec<Option<ApiServerEndpoint>>>>,
    }

    impl FakeLauncher {
        fn with_children(children: impl IntoIterator<Item = FakeChild>) -> Self {
            Self {
                children: Arc::new(StdMutex::new(children.into_iter().collect())),
                spawn_count: Arc::default(),
                spawn_endpoints: Arc::default(),
            }
        }
    }

    impl AgentServerLauncher for FakeLauncher {
        fn preflight(&self) -> AgentServerFuture<'_, Result<(), AgentServerInternalError>> {
            Box::pin(async { Ok(()) })
        }

        fn spawn(
            &self,
            _address: std::net::SocketAddr,
            config: AgentServerLaunchConfig,
        ) -> AgentServerFuture<'_, Result<Box<dyn AgentServerChild>, AgentServerInternalError>>
        {
            let children = self.children.clone();
            let spawn_count = self.spawn_count.clone();
            let spawn_endpoints = self.spawn_endpoints.clone();
            Box::pin(async move {
                *spawn_count.lock().expect("spawn count lock") += 1;
                spawn_endpoints
                    .lock()
                    .expect("spawn endpoints lock")
                    .push(config.api_server_endpoint);
                let child = children
                    .lock()
                    .expect("children lock")
                    .pop_front()
                    .unwrap_or_default();
                Ok(Box::new(child) as Box<dyn AgentServerChild>)
            })
        }
    }

    #[derive(Clone)]
    struct FakeReadiness {
        answers: Arc<Mutex<VecDeque<ReadinessObservation>>>,
        fallback: ReadinessObservation,
    }

    impl FakeReadiness {
        fn new(
            answers: impl IntoIterator<Item = ReadinessObservation>,
            fallback: ReadinessObservation,
        ) -> Self {
            Self {
                answers: Arc::new(Mutex::new(answers.into_iter().collect())),
                fallback,
            }
        }
    }

    impl AgentServerReadinessPort for FakeReadiness {
        fn probe(
            &self,
            _address: std::net::SocketAddr,
        ) -> AgentServerFuture<'_, ReadinessObservation> {
            let answers = self.answers.clone();
            let fallback = self.fallback;
            Box::pin(async move { answers.lock().await.pop_front().unwrap_or(fallback) })
        }
    }

    #[derive(Clone)]
    struct FakeRuntimeReconciler {
        result: Result<(), AgentRuntimeReconcileError>,
        calls: Arc<StdMutex<usize>>,
    }

    impl FakeRuntimeReconciler {
        fn ready() -> Self {
            Self {
                result: Ok(()),
                calls: Arc::default(),
            }
        }
    }

    impl AgentRuntimeReconcilePort for FakeRuntimeReconciler {
        fn reconcile(
            &self,
            _connection: &AgentServerConnection,
            _runtime_token: AgentRuntimeAccessToken,
        ) -> AgentServerFuture<'_, Result<(), AgentRuntimeReconcileError>> {
            let calls = self.calls.clone();
            let result = self.result;
            Box::pin(async move {
                *calls.lock().expect("reconcile calls lock") += 1;
                result
            })
        }
    }

    #[derive(Clone)]
    struct BlockingReadiness {
        entered: Arc<tokio::sync::Notify>,
        release: Arc<tokio::sync::Notify>,
        answer: ReadinessObservation,
        calls: Arc<StdMutex<usize>>,
    }

    impl AgentServerReadinessPort for BlockingReadiness {
        fn probe(
            &self,
            _address: std::net::SocketAddr,
        ) -> AgentServerFuture<'_, ReadinessObservation> {
            let entered = self.entered.clone();
            let release = self.release.clone();
            let answer = self.answer;
            let calls = self.calls.clone();
            Box::pin(async move {
                let first_call = {
                    let mut calls = calls.lock().expect("readiness calls lock");
                    let first = *calls == 0;
                    *calls += 1;
                    first
                };
                if first_call {
                    entered.notify_one();
                    release.notified().await;
                }
                answer
            })
        }
    }

    fn fixture(
        allocator: FakeAllocator,
        launcher: FakeLauncher,
        readiness: impl AgentServerReadinessPort,
        readiness_timeout: Duration,
        exit_monitor_interval: Duration,
        shutdown_timeout: Duration,
    ) -> Arc<LifecycleCore> {
        fixture_with_reconciler(
            allocator,
            launcher,
            readiness,
            Box::new(FakeRuntimeReconciler::ready()),
            readiness_timeout,
            exit_monitor_interval,
            shutdown_timeout,
        )
    }

    fn fixture_with_reconciler(
        allocator: FakeAllocator,
        launcher: FakeLauncher,
        readiness: impl AgentServerReadinessPort,
        runtime_reconciler: Box<dyn AgentRuntimeReconcilePort>,
        readiness_timeout: Duration,
        exit_monitor_interval: Duration,
        shutdown_timeout: Duration,
    ) -> Arc<LifecycleCore> {
        LifecycleCore::new(
            Box::new(allocator),
            Box::new(launcher),
            Box::new(readiness),
            runtime_reconciler,
            LifecycleTiming {
                poll_interval: Duration::from_millis(1),
                readiness_timeout,
                exit_monitor_interval,
                shutdown_timeout,
            },
        )
    }

    #[tokio::test]
    async fn runtime_reconcile_must_succeed_before_ready_is_published() {
        let child = FakeChild::default();
        let child_state = child.state.clone();
        let reconciler = FakeRuntimeReconciler {
            result: Err(AgentRuntimeReconcileError::AuthorizationDenied),
            calls: Arc::default(),
        };
        let calls = reconciler.calls.clone();
        let core = fixture_with_reconciler(
            FakeAllocator::default(),
            FakeLauncher::with_children([child]),
            FakeReadiness::new([ReadinessObservation::Ready], ReadinessObservation::Ready),
            Box::new(reconciler),
            Duration::from_secs(1),
            Duration::from_secs(1),
            Duration::from_millis(10),
        );

        let error = core.start().await.expect_err("reconcile failure");

        assert_eq!(
            error.category,
            AgentServerErrorCategory::RuntimeReconciliationFailed
        );
        assert_eq!(*calls.lock().expect("reconcile calls lock"), 1);
        assert!(child_state.lock().await.exited);
        assert!(matches!(
            core.snapshot().await,
            AgentServerLifecycleSnapshot::Failed { .. }
        ));
    }

    #[tokio::test]
    async fn one_owned_process_moves_stopped_starting_waiting_ready() {
        let allocator = FakeAllocator::default();
        let launcher = FakeLauncher::with_children([FakeChild::default()]);
        let core = fixture(
            allocator,
            launcher,
            FakeReadiness::new(
                [ReadinessObservation::NotReady, ReadinessObservation::Ready],
                ReadinessObservation::NotReady,
            ),
            Duration::from_millis(100),
            Duration::from_millis(100),
            Duration::from_millis(10),
        );
        let events = Arc::new(StdMutex::new(Vec::new()));
        let captured = events.clone();
        core.state.lock().await.event_sink = Some(Arc::new(move |snapshot| {
            captured.lock().expect("events lock").push(snapshot);
        }));

        let connection = core.start().await.expect("ready");

        assert_eq!(
            connection,
            AgentServerConnection::loopback(connection_port(&connection))
        );
        let phases: Vec<_> = events
            .lock()
            .expect("events lock")
            .iter()
            .map(snapshot_phase)
            .collect();
        assert_eq!(phases, ["starting", "waitingForReadiness", "ready"]);
    }

    #[tokio::test]
    async fn a_validated_api_endpoint_is_forwarded_only_to_the_agent_launcher() {
        let launcher = FakeLauncher::with_children([FakeChild::default()]);
        let core = fixture(
            FakeAllocator::default(),
            launcher.clone(),
            FakeReadiness::new([ReadinessObservation::Ready], ReadinessObservation::Ready),
            Duration::from_secs(1),
            Duration::from_secs(1),
            Duration::from_millis(10),
        );
        let endpoint =
            ApiServerEndpoint::parse("http://127.0.0.1:8124").expect("validated loopback endpoint");

        core.start_with_api_server_endpoint(Some(endpoint.clone()))
            .await
            .expect("agent ready");

        assert_eq!(
            *launcher
                .spawn_endpoints
                .lock()
                .expect("spawn endpoints lock"),
            vec![Some(endpoint)]
        );
    }

    #[tokio::test]
    async fn concurrent_starts_share_one_inflight_spawn_and_success() {
        let allocator = FakeAllocator::default();
        let launcher = FakeLauncher::with_children([FakeChild::default()]);
        let entered = Arc::new(tokio::sync::Notify::new());
        let release = Arc::new(tokio::sync::Notify::new());
        let core = fixture(
            allocator,
            launcher.clone(),
            BlockingReadiness {
                entered: entered.clone(),
                release: release.clone(),
                answer: ReadinessObservation::Ready,
                calls: Arc::default(),
            },
            Duration::from_secs(1),
            Duration::from_secs(1),
            Duration::from_millis(10),
        );

        let first = {
            let core = core.clone();
            tokio::spawn(async move { core.start().await })
        };
        entered.notified().await;
        let second = {
            let core = core.clone();
            tokio::spawn(async move { core.start().await })
        };
        yield_now().await;
        release.notify_one();

        let first = first.await.expect("first task").expect("first ready");
        let second = second.await.expect("second task").expect("second ready");
        assert_eq!(first, second);
        assert_eq!(*launcher.spawn_count.lock().expect("spawn count lock"), 1);
    }

    #[tokio::test]
    async fn concurrent_failed_starts_share_the_same_failure() {
        let allocator = FakeAllocator::default();
        let launcher = FakeLauncher::with_children([FakeChild::default()]);
        let entered = Arc::new(tokio::sync::Notify::new());
        let release = Arc::new(tokio::sync::Notify::new());
        let core = fixture(
            allocator,
            launcher.clone(),
            BlockingReadiness {
                entered: entered.clone(),
                release: release.clone(),
                answer: ReadinessObservation::NotReady,
                calls: Arc::default(),
            },
            Duration::from_millis(20),
            Duration::from_secs(1),
            Duration::from_millis(10),
        );

        let first = {
            let core = core.clone();
            tokio::spawn(async move { core.start().await })
        };
        entered.notified().await;
        let second = {
            let core = core.clone();
            tokio::spawn(async move { core.start().await })
        };
        release.notify_one();
        let first = first.await.expect("first task").expect_err("timeout");
        let second = second.await.expect("second task").expect_err("timeout");
        assert_eq!(first, second);
        assert_eq!(first.category, AgentServerErrorCategory::ReadinessTimeout);
        assert_eq!(*launcher.spawn_count.lock().expect("spawn count lock"), 1);
    }

    #[tokio::test]
    async fn unexpected_responder_reaps_and_retries_once_on_an_ephemeral_port() {
        let allocator = FakeAllocator::default();
        let allocator_calls = allocator.calls.clone();
        let launcher = FakeLauncher::with_children([FakeChild::default(), FakeChild::default()]);
        let core = fixture(
            allocator,
            launcher.clone(),
            FakeReadiness::new(
                [
                    ReadinessObservation::UnexpectedResponder,
                    ReadinessObservation::Ready,
                ],
                ReadinessObservation::Ready,
            ),
            Duration::from_secs(1),
            Duration::from_secs(1),
            Duration::from_millis(10),
        );

        let connection = core.start().await.expect("retry ready");
        assert_eq!(connection.assistant_id, "agent");
        assert_eq!(
            *allocator_calls.lock().expect("allocator calls lock"),
            vec![Some(2024), None]
        );
        assert_eq!(*launcher.spawn_count.lock().expect("spawn count lock"), 2);
    }

    #[tokio::test]
    async fn explicit_retry_restarts_a_failed_lifecycle_and_reaches_ready() {
        let launcher = FakeLauncher::with_children([
            FakeChild::default(),
            FakeChild::default(),
            FakeChild::default(),
        ]);
        let lifecycle = AgentServerLifecycleState {
            core: fixture(
                FakeAllocator::default(),
                launcher.clone(),
                FakeReadiness::new(
                    [
                        ReadinessObservation::UnexpectedResponder,
                        ReadinessObservation::UnexpectedResponder,
                        ReadinessObservation::Ready,
                    ],
                    ReadinessObservation::Ready,
                ),
                Duration::from_secs(1),
                Duration::from_secs(1),
                Duration::from_millis(10),
            ),
            credentials: Ok(AgentServerCredentials::generate().expect("credentials")),
        };

        let first = lifecycle
            .retry(None, None, None)
            .await
            .expect_err("first start fails");
        assert_eq!(
            first.category,
            AgentServerErrorCategory::PortAllocationFailed
        );
        assert!(matches!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Failed { .. }
        ));

        let connection = lifecycle
            .retry(None, None, None)
            .await
            .expect("retry ready");
        assert_eq!(connection.assistant_id, "agent");
        assert!(matches!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Ready { .. }
        ));
        assert_eq!(*launcher.spawn_count.lock().expect("spawn count lock"), 3);
    }

    #[tokio::test]
    async fn ready_child_exit_publishes_server_exited_without_restarting() {
        let child = FakeChild::default();
        let child_state = child.state.clone();
        let launcher = FakeLauncher::with_children([child]);
        let core = fixture(
            FakeAllocator::default(),
            launcher,
            FakeReadiness::new([ReadinessObservation::Ready], ReadinessObservation::Ready),
            Duration::from_secs(1),
            Duration::from_millis(1),
            Duration::from_millis(10),
        );
        core.start().await.expect("ready");
        child_state.lock().await.exited = true;

        tokio::time::timeout(Duration::from_millis(100), async {
            loop {
                if matches!(
                    core.snapshot().await,
                    AgentServerLifecycleSnapshot::Failed { error }
                        if error.category == AgentServerErrorCategory::ServerExited
                ) {
                    break;
                }
                yield_now().await;
            }
        })
        .await
        .expect("exit monitor");
    }

    #[tokio::test]
    async fn exit_cleanup_unblocks_an_inflight_start_and_reaps_its_child() {
        let child = FakeChild::default();
        let child_state = child.state.clone();
        let entered = Arc::new(tokio::sync::Notify::new());
        let release = Arc::new(tokio::sync::Notify::new());
        let core = fixture(
            FakeAllocator::default(),
            FakeLauncher::with_children([child]),
            BlockingReadiness {
                entered: entered.clone(),
                release: release.clone(),
                answer: ReadinessObservation::Ready,
                calls: Arc::default(),
            },
            Duration::from_secs(1),
            Duration::from_secs(1),
            Duration::from_millis(10),
        );
        let start = {
            let core = core.clone();
            tokio::spawn(async move { core.start().await })
        };
        entered.notified().await;
        core.shutdown_for_exit().await.expect("exit cleanup");
        release.notify_one();
        let error = start
            .await
            .expect("start task")
            .expect_err("cancelled start");
        assert_eq!(error.category, AgentServerErrorCategory::ServerExited);
        assert!(child_state.lock().await.exited);
    }

    fn snapshot_phase(snapshot: &AgentServerLifecycleSnapshot) -> &'static str {
        match snapshot {
            AgentServerLifecycleSnapshot::Stopped => "stopped",
            AgentServerLifecycleSnapshot::Starting => "starting",
            AgentServerLifecycleSnapshot::WaitingForReadiness => "waitingForReadiness",
            AgentServerLifecycleSnapshot::Ready { .. } => "ready",
            AgentServerLifecycleSnapshot::Failed { .. } => "failed",
        }
    }

    fn connection_port(connection: &AgentServerConnection) -> u16 {
        connection
            .agent_server_url
            .rsplit_once(':')
            .expect("connection port")
            .1
            .parse()
            .expect("numeric connection port")
    }

    #[tokio::test]
    async fn a_new_lifecycle_is_stopped_without_starting_a_process() {
        let lifecycle = AgentServerLifecycleState::new();
        assert_eq!(
            lifecycle.snapshot().await,
            AgentServerLifecycleSnapshot::Stopped
        );
    }
}
