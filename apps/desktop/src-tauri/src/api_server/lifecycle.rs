use std::{
    ffi::OsStr,
    path::PathBuf,
    sync::Arc,
    time::{Duration, Instant},
};

use tauri::Manager;
use tokio::sync::{watch, Mutex};

use super::{
    launcher::{ApiServerChild, ApiServerLauncher, DevelopmentApiServerLauncher},
    readiness::{
        ApiServerReadinessObservation, ApiServerReadinessPort, LocalApiServerReadinessPort,
    },
    types::{
        AgentInternalApiToken, ApiServerConnection, ApiServerCredentials, ApiServerErrorCategory,
        ApiServerInternalError, ApiServerLaunchConfig, ApiServerLifecycleSnapshot,
        ApiServerPublicError, TauriInternalApiToken,
    },
};
use crate::loopback_port::{LoopbackPortAllocator, PortAllocator};

const POLL_INTERVAL: Duration = Duration::from_millis(100);
const EXIT_MONITOR_INTERVAL: Duration = Duration::from_millis(250);
const READINESS_TIMEOUT: Duration = Duration::from_secs(30);
const SHUTDOWN_TIMEOUT: Duration = Duration::from_secs(2);

type OwnedChild = Arc<Mutex<Box<dyn ApiServerChild>>>;
type Completion = Result<ApiServerConnection, ApiServerPublicError>;

pub struct ApiServerLifecycleState {
    core: Arc<LifecycleCore>,
    credentials: Result<ApiServerCredentials, ApiServerErrorCategory>,
}

impl Default for ApiServerLifecycleState {
    fn default() -> Self {
        Self::new()
    }
}

impl ApiServerLifecycleState {
    pub fn new() -> Self {
        Self {
            core: LifecycleCore::production(),
            credentials: ApiServerCredentials::generate()
                .map_err(|_| ApiServerErrorCategory::DevelopmentEnvironmentUnavailable),
        }
    }

    pub(crate) async fn start_on_app_setup(
        &self,
        app: &tauri::AppHandle,
    ) -> Result<ApiServerConnection, ApiServerPublicError> {
        self.ensure_started(app).await
    }

    pub async fn retry(
        &self,
        app: tauri::AppHandle,
    ) -> Result<ApiServerConnection, ApiServerPublicError> {
        self.ensure_started(&app).await
    }

    pub async fn snapshot(&self) -> ApiServerLifecycleSnapshot {
        self.core.snapshot().await
    }

    pub(crate) async fn shutdown_for_exit(&self) {
        self.core.shutdown_for_exit().await;
    }

    pub(crate) fn internal_access_token(
        &self,
    ) -> Result<TauriInternalApiToken, ApiServerPublicError> {
        self.credentials
            .as_ref()
            .map(ApiServerCredentials::internal_token)
            .map_err(|category| ApiServerPublicError::for_category(*category))
    }

    pub(crate) fn agent_access_token(&self) -> Result<AgentInternalApiToken, ApiServerPublicError> {
        self.credentials
            .as_ref()
            .map(ApiServerCredentials::agent_token)
            .map_err(|category| ApiServerPublicError::for_category(*category))
    }

    async fn ensure_started(
        &self,
        app: &tauri::AppHandle,
    ) -> Result<ApiServerConnection, ApiServerPublicError> {
        let credentials = self
            .credentials
            .as_ref()
            .map_err(|category| ApiServerPublicError::for_category(*category))?;
        let data_dir = app.path().app_local_data_dir().map_err(|_| {
            ApiServerPublicError::for_category(
                ApiServerErrorCategory::DevelopmentEnvironmentUnavailable,
            )
        })?;
        self.core
            .start(credentials.launch_config(resolve_api_server_data_dir(
                data_dir,
                development_test_mode_enabled(),
                std::env::var_os("API_SERVER_TEST_DATA_DIR").map(PathBuf::from),
            )?))
            .await
    }
}

fn development_test_mode_enabled() -> bool {
    cfg!(debug_assertions)
        && std::env::var_os("TAURI_TEST_MODE").as_deref() == Some(OsStr::new("1"))
}

fn resolve_api_server_data_dir(
    default_data_dir: PathBuf,
    test_mode_enabled: bool,
    test_data_dir: Option<PathBuf>,
) -> Result<PathBuf, ApiServerPublicError> {
    if !test_mode_enabled {
        return Ok(default_data_dir);
    }

    match test_data_dir.filter(|path| path.is_absolute()) {
        Some(path) => Ok(path),
        None => Err(ApiServerPublicError::for_category(
            ApiServerErrorCategory::DevelopmentEnvironmentUnavailable,
        )),
    }
}

struct LifecycleCore {
    allocator: Box<dyn PortAllocator>,
    launcher: Box<dyn ApiServerLauncher>,
    readiness: Box<dyn ApiServerReadinessPort>,
    state: Mutex<LifecycleInner>,
    poll_interval: Duration,
    readiness_timeout: Duration,
    exit_monitor_interval: Duration,
    shutdown_timeout: Duration,
}

struct LifecycleInner {
    snapshot: ApiServerLifecycleSnapshot,
    generation: u64,
    owned: Option<OwnedChild>,
    inflight: Option<watch::Sender<Option<Completion>>>,
    exiting: bool,
}

impl LifecycleCore {
    fn production() -> Arc<Self> {
        Self::new(
            Box::new(LoopbackPortAllocator),
            Box::new(DevelopmentApiServerLauncher),
            Box::new(LocalApiServerReadinessPort),
            POLL_INTERVAL,
            READINESS_TIMEOUT,
            EXIT_MONITOR_INTERVAL,
            SHUTDOWN_TIMEOUT,
        )
    }

    fn new(
        allocator: Box<dyn PortAllocator>,
        launcher: Box<dyn ApiServerLauncher>,
        readiness: Box<dyn ApiServerReadinessPort>,
        poll_interval: Duration,
        readiness_timeout: Duration,
        exit_monitor_interval: Duration,
        shutdown_timeout: Duration,
    ) -> Arc<Self> {
        Arc::new(Self {
            allocator,
            launcher,
            readiness,
            state: Mutex::new(LifecycleInner {
                snapshot: ApiServerLifecycleSnapshot::Stopped,
                generation: 0,
                owned: None,
                inflight: None,
                exiting: false,
            }),
            poll_interval,
            readiness_timeout,
            exit_monitor_interval,
            shutdown_timeout,
        })
    }

    async fn snapshot(&self) -> ApiServerLifecycleSnapshot {
        self.state.lock().await.snapshot.clone()
    }

    async fn start(
        self: &Arc<Self>,
        config: ApiServerLaunchConfig,
    ) -> Result<ApiServerConnection, ApiServerPublicError> {
        enum StartRole {
            Ready(ApiServerConnection),
            Follower(watch::Receiver<Option<Completion>>),
            Leader(u64),
            Exiting,
        }

        let role = {
            let mut state = self.state.lock().await;
            if state.exiting {
                StartRole::Exiting
            } else if let Some(completion) = state.inflight.as_ref() {
                StartRole::Follower(completion.subscribe())
            } else if let ApiServerLifecycleSnapshot::Ready { connection } = &state.snapshot {
                StartRole::Ready(connection.clone())
            } else {
                state.generation = state.generation.wrapping_add(1);
                let generation = state.generation;
                let (completion, _) = watch::channel(None);
                state.inflight = Some(completion);
                state.snapshot = ApiServerLifecycleSnapshot::Starting;
                StartRole::Leader(generation)
            }
        };

        match role {
            StartRole::Ready(connection) => Ok(connection),
            StartRole::Follower(mut completion) => wait_for_completion(&mut completion).await,
            StartRole::Leader(generation) => self.run_leader(generation, config).await,
            StartRole::Exiting => Err(server_exited_error()),
        }
    }

    async fn run_leader(
        self: &Arc<Self>,
        generation: u64,
        config: ApiServerLaunchConfig,
    ) -> Result<ApiServerConnection, ApiServerPublicError> {
        if let Err(error) = self.launcher.preflight().await {
            return self
                .finish_failure(generation, error.to_public_error())
                .await;
        }
        let reservation = match self.allocator.reserve(None) {
            Ok(reservation) => reservation,
            Err(error) => {
                return self
                    .finish_failure(
                        generation,
                        ApiServerInternalError::PortAllocation(error).to_public_error(),
                    )
                    .await;
            }
        };
        let address = reservation.release();
        let child = match self.launcher.spawn(address, config.clone()).await {
            Ok(child) => child,
            Err(error) => {
                return self
                    .finish_failure(generation, error.to_public_error())
                    .await
            }
        };
        let owned = Arc::new(Mutex::new(child));
        {
            let mut state = self.state.lock().await;
            if state.generation != generation || state.exiting {
                drop(state);
                shutdown_child(owned, self.shutdown_timeout).await;
                return Err(server_exited_error());
            }
            state.snapshot = ApiServerLifecycleSnapshot::WaitingForReadiness;
        }

        let deadline = Instant::now() + self.readiness_timeout;
        loop {
            if Instant::now() >= deadline {
                shutdown_child(owned, self.shutdown_timeout).await;
                return self
                    .finish_failure(generation, readiness_timeout_error())
                    .await;
            }
            if owned.lock().await.has_exited().await.unwrap_or(true) {
                shutdown_child(owned, self.shutdown_timeout).await;
                return self.finish_failure(generation, server_exited_error()).await;
            }
            match self.readiness.probe(address).await {
                ApiServerReadinessObservation::Ready => {
                    let connection = ApiServerConnection::loopback(address, config.public_token);
                    if !self
                        .finish_generation(
                            generation,
                            ApiServerLifecycleSnapshot::Ready {
                                connection: connection.clone(),
                            },
                            Some(owned.clone()),
                            Ok(connection.clone()),
                        )
                        .await
                    {
                        shutdown_child(owned, self.shutdown_timeout).await;
                        return Err(server_exited_error());
                    }
                    self.spawn_exit_monitor(generation, owned);
                    return Ok(connection);
                }
                ApiServerReadinessObservation::UnexpectedResponder => {
                    shutdown_child(owned, self.shutdown_timeout).await;
                    return self.finish_failure(generation, server_exited_error()).await;
                }
                ApiServerReadinessObservation::NotReady => {
                    tokio::time::sleep(self.poll_interval).await;
                }
            }
        }
    }

    async fn finish_failure(
        &self,
        generation: u64,
        error: ApiServerPublicError,
    ) -> Result<ApiServerConnection, ApiServerPublicError> {
        self.finish_generation(
            generation,
            ApiServerLifecycleSnapshot::Failed {
                error: error.clone(),
            },
            None,
            Err(error.clone()),
        )
        .await;
        Err(error)
    }

    async fn finish_generation(
        &self,
        generation: u64,
        snapshot: ApiServerLifecycleSnapshot,
        owned: Option<OwnedChild>,
        completion: Completion,
    ) -> bool {
        let sender = {
            let mut state = self.state.lock().await;
            if state.generation != generation || state.exiting {
                return false;
            }
            state.snapshot = snapshot;
            state.owned = owned;
            state.inflight.take()
        };
        if let Some(sender) = sender {
            let _ = sender.send(Some(completion));
        }
        true
    }

    fn spawn_exit_monitor(self: &Arc<Self>, generation: u64, owned: OwnedChild) {
        let core = self.clone();
        tokio::spawn(async move {
            loop {
                tokio::time::sleep(core.exit_monitor_interval).await;
                if !owned.lock().await.has_exited().await.unwrap_or(true) {
                    continue;
                }
                let mut state = core.state.lock().await;
                if state.generation == generation && !state.exiting {
                    state.owned = None;
                    state.snapshot = ApiServerLifecycleSnapshot::Failed {
                        error: server_exited_error(),
                    };
                }
                return;
            }
        });
    }

    async fn shutdown_for_exit(&self) {
        let (owned, completion) = {
            let mut state = self.state.lock().await;
            state.exiting = true;
            state.generation = state.generation.wrapping_add(1);
            state.snapshot = ApiServerLifecycleSnapshot::Stopped;
            (state.owned.take(), state.inflight.take())
        };
        if let Some(sender) = completion {
            let _ = sender.send(Some(Err(server_exited_error())));
        }
        if let Some(owned) = owned {
            shutdown_child(owned, self.shutdown_timeout).await;
        }
    }
}

async fn wait_for_completion(
    completion: &mut watch::Receiver<Option<Completion>>,
) -> Result<ApiServerConnection, ApiServerPublicError> {
    loop {
        if let Some(result) = completion.borrow().clone() {
            return result;
        }
        if completion.changed().await.is_err() {
            return Err(server_exited_error());
        }
    }
}

async fn shutdown_child(child: OwnedChild, timeout: Duration) {
    let _ = tokio::time::timeout(timeout, async move {
        let _ = child.lock().await.force_shutdown().await;
    })
    .await;
}

fn readiness_timeout_error() -> ApiServerPublicError {
    ApiServerPublicError::for_category(ApiServerErrorCategory::ReadinessTimeout)
}

fn server_exited_error() -> ApiServerPublicError {
    ApiServerPublicError::for_category(ApiServerErrorCategory::ServerExited)
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use super::{resolve_api_server_data_dir, ApiServerCredentials, LifecycleCore};
    use crate::workspace::{LocalWorkspaceIntentClient, WorkspaceIntentClient};

    #[tokio::test]
    #[ignore = "requires API_SERVER_LIVE_SMOKE=1, uv, and the operator-managed PostgreSQL"]
    async fn real_api_server_lifecycle_creates_a_safe_workspace_intent() {
        assert_eq!(
            std::env::var("API_SERVER_LIVE_SMOKE").as_deref(),
            Ok("1"),
            "set API_SERVER_LIVE_SMOKE=1 before running this ignored smoke"
        );

        let app_data = tempfile::tempdir().expect("create temporary app data directory");
        let workspace = tempfile::tempdir().expect("create temporary workspace directory");
        let selected_path = workspace.path().join("linked-workspace");
        std::fs::create_dir(&selected_path).expect("create linked workspace directory");

        let core = LifecycleCore::production();
        let credentials = ApiServerCredentials::generate().expect("generate child credentials");
        let launch_config = credentials.launch_config(app_data.path().join("api-server-data"));
        let result = async {
            let connection = core
                .start(launch_config)
                .await
                .map_err(|error| format!("API Server startup category: {:?}", error.category))?;
            let client = LocalWorkspaceIntentClient::new()
                .map_err(|error| format!("workspace client category: {:?}", error.category))?;
            let intent = client
                .create_intent(
                    connection.endpoint(),
                    credentials.internal_token(),
                    selected_path.clone(),
                )
                .await
                .map_err(|error| format!("workspace intent category: {:?}", error.category))?;
            let serialized = serde_json::to_string(&intent)
                .map_err(|_| "workspace intent serialization failed".to_string())?;
            if serialized.contains(selected_path.to_string_lossy().as_ref()) {
                return Err("safe workspace intent leaked the selected path".to_string());
            }
            Ok::<(), String>(())
        }
        .await;

        core.shutdown_for_exit().await;
        result.expect("real API Server lifecycle smoke");
    }

    #[test]
    fn test_mode_uses_only_an_absolute_temporary_api_data_directory() {
        let default_data_dir = PathBuf::from("default-api-data");
        let temporary_data_dir = std::env::temp_dir().join("api-server-phase4-test");

        assert_eq!(
            resolve_api_server_data_dir(
                default_data_dir.clone(),
                false,
                Some(temporary_data_dir.clone())
            )
            .expect("normal mode uses the app data directory"),
            default_data_dir
        );
        assert_eq!(
            resolve_api_server_data_dir(
                PathBuf::from("default-api-data"),
                true,
                Some(temporary_data_dir.clone())
            )
            .expect("test mode accepts an absolute temporary directory"),
            temporary_data_dir
        );
        assert!(resolve_api_server_data_dir(
            PathBuf::from("default-api-data"),
            true,
            Some(PathBuf::from("relative-api-data"))
        )
        .is_err());
    }
}
