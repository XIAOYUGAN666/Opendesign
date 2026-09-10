use std::{
    future::Future,
    pin::Pin,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    time::Duration,
};

use reqwest::{redirect::Policy, Client, StatusCode};
use tokio::sync::{Mutex, Notify};

use crate::agent_server::AgentMigrationToken;

const MIGRATION_ROUTE: &str = "/application/migrations/thread-project-bindings";
const REQUEST_TIMEOUT: Duration = Duration::from_secs(5);
const CONNECT_TIMEOUT: Duration = Duration::from_secs(2);
const DEFAULT_MAX_ATTEMPTS: usize = 2;
const DEFAULT_RETRY_DELAY: Duration = Duration::from_millis(100);

type TriggerFuture =
    Pin<Box<dyn Future<Output = Result<(), MigrationTriggerErrorCategory>> + Send>>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum MigrationTriggerErrorCategory {
    RequestTimeout,
    AgentUnavailable,
    Unauthorized,
    ContractViolation,
    Cancelled,
}

impl MigrationTriggerErrorCategory {
    fn retryable(self) -> bool {
        matches!(self, Self::RequestTimeout | Self::AgentUnavailable)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum MigrationTriggerOutcome {
    NotReady,
    InFlight,
    Triggered,
    Failed(MigrationTriggerErrorCategory),
    Cancelled,
}

trait MigrationTrigger: Send + Sync + 'static {
    fn trigger(&self, agent_server_url: String, token: AgentMigrationToken) -> TriggerFuture;
}

struct HttpMigrationTrigger {
    client: Client,
}

impl HttpMigrationTrigger {
    fn new() -> Result<Self, MigrationTriggerErrorCategory> {
        Client::builder()
            .redirect(Policy::none())
            .connect_timeout(CONNECT_TIMEOUT)
            .timeout(REQUEST_TIMEOUT)
            .build()
            .map(|client| Self { client })
            .map_err(|_| MigrationTriggerErrorCategory::ContractViolation)
    }
}

impl MigrationTrigger for HttpMigrationTrigger {
    fn trigger(&self, agent_server_url: String, token: AgentMigrationToken) -> TriggerFuture {
        let client = self.client.clone();
        Box::pin(async move {
            let response = client
                .post(format!("{agent_server_url}{MIGRATION_ROUTE}"))
                .bearer_auth(token.secret())
                .send()
                .await
                .map_err(|error| {
                    if error.is_timeout() {
                        MigrationTriggerErrorCategory::RequestTimeout
                    } else {
                        MigrationTriggerErrorCategory::AgentUnavailable
                    }
                })?;
            match response.status() {
                status if status.is_success() => Ok(()),
                StatusCode::UNAUTHORIZED | StatusCode::FORBIDDEN => {
                    Err(MigrationTriggerErrorCategory::Unauthorized)
                }
                StatusCode::REQUEST_TIMEOUT
                | StatusCode::TOO_MANY_REQUESTS
                | StatusCode::BAD_GATEWAY
                | StatusCode::SERVICE_UNAVAILABLE
                | StatusCode::GATEWAY_TIMEOUT
                | StatusCode::INTERNAL_SERVER_ERROR => {
                    Err(MigrationTriggerErrorCategory::AgentUnavailable)
                }
                _ => Err(MigrationTriggerErrorCategory::ContractViolation),
            }
        })
    }
}

#[derive(Clone)]
pub(crate) struct ProjectMigrationStartup {
    trigger: Arc<dyn MigrationTrigger>,
    state: Arc<Mutex<TriggerState>>,
    cancelled: Arc<AtomicBool>,
    cancellation: Arc<Notify>,
    idle: Arc<Notify>,
    max_attempts: usize,
    retry_delay: Duration,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum TriggerState {
    Idle,
    InFlight,
    Triggered,
    Failed(MigrationTriggerErrorCategory),
}

impl ProjectMigrationStartup {
    pub(crate) fn new() -> Result<Self, MigrationTriggerErrorCategory> {
        Ok(Self::with_trigger(
            Arc::new(HttpMigrationTrigger::new()?),
            DEFAULT_MAX_ATTEMPTS,
            DEFAULT_RETRY_DELAY,
        ))
    }

    fn with_trigger(
        trigger: Arc<dyn MigrationTrigger>,
        max_attempts: usize,
        retry_delay: Duration,
    ) -> Self {
        Self {
            trigger,
            state: Arc::new(Mutex::new(TriggerState::Idle)),
            cancelled: Arc::new(AtomicBool::new(false)),
            cancellation: Arc::new(Notify::new()),
            idle: Arc::new(Notify::new()),
            max_attempts: max_attempts.max(1),
            retry_delay,
        }
    }

    pub(crate) async fn trigger_when_ready(
        &self,
        api_ready: bool,
        agent_server_url: Option<String>,
        migration_token: Option<AgentMigrationToken>,
    ) -> MigrationTriggerOutcome {
        self.trigger_ready(api_ready, agent_server_url, migration_token, false)
            .await
    }

    pub(crate) async fn retry_when_ready(
        &self,
        api_ready: bool,
        agent_server_url: Option<String>,
        migration_token: Option<AgentMigrationToken>,
    ) -> MigrationTriggerOutcome {
        {
            let mut state = self.state.lock().await;
            if matches!(*state, TriggerState::Failed(_)) {
                *state = TriggerState::Idle;
            }
        }
        self.trigger_ready(api_ready, agent_server_url, migration_token, true)
            .await
    }

    async fn trigger_ready(
        &self,
        api_ready: bool,
        agent_server_url: Option<String>,
        migration_token: Option<AgentMigrationToken>,
        _explicit_retry: bool,
    ) -> MigrationTriggerOutcome {
        let (agent_server_url, migration_token) =
            match (api_ready, agent_server_url, migration_token) {
                (true, Some(url), Some(token)) => (url, token),
                _ => return MigrationTriggerOutcome::NotReady,
            };
        if self.cancelled.load(Ordering::Acquire) {
            return MigrationTriggerOutcome::Cancelled;
        }

        {
            let mut state = self.state.lock().await;
            match *state {
                TriggerState::Idle => *state = TriggerState::InFlight,
                TriggerState::InFlight => return MigrationTriggerOutcome::InFlight,
                TriggerState::Triggered => return MigrationTriggerOutcome::Triggered,
                TriggerState::Failed(error) => return MigrationTriggerOutcome::Failed(error),
            }
        }

        let result = self
            .trigger_with_retries(agent_server_url, migration_token)
            .await;
        let outcome = match result {
            Ok(()) => MigrationTriggerOutcome::Triggered,
            Err(MigrationTriggerErrorCategory::Cancelled) => MigrationTriggerOutcome::Cancelled,
            Err(error) => MigrationTriggerOutcome::Failed(error),
        };
        {
            let mut state = self.state.lock().await;
            *state = match outcome {
                MigrationTriggerOutcome::Triggered => TriggerState::Triggered,
                MigrationTriggerOutcome::Cancelled => TriggerState::Idle,
                MigrationTriggerOutcome::Failed(error) => TriggerState::Failed(error),
                MigrationTriggerOutcome::NotReady | MigrationTriggerOutcome::InFlight => {
                    TriggerState::Idle
                }
            };
        }
        self.idle.notify_waiters();
        outcome
    }

    async fn trigger_with_retries(
        &self,
        agent_server_url: String,
        migration_token: AgentMigrationToken,
    ) -> Result<(), MigrationTriggerErrorCategory> {
        let mut last_error = MigrationTriggerErrorCategory::AgentUnavailable;
        for attempt in 0..self.max_attempts {
            if self.cancelled.load(Ordering::Acquire) {
                return Err(MigrationTriggerErrorCategory::Cancelled);
            }
            let attempt_result = tokio::select! {
                result = self.trigger.trigger(agent_server_url.clone(), migration_token.clone()) => result,
                _ = self.cancellation.notified() => Err(MigrationTriggerErrorCategory::Cancelled),
            };
            match attempt_result {
                Ok(()) => return Ok(()),
                Err(MigrationTriggerErrorCategory::Cancelled) => {
                    return Err(MigrationTriggerErrorCategory::Cancelled)
                }
                Err(error) if error.retryable() && attempt + 1 < self.max_attempts => {
                    last_error = error;
                    tokio::select! {
                        _ = tokio::time::sleep(self.retry_delay) => {}
                        _ = self.cancellation.notified() => {
                            return Err(MigrationTriggerErrorCategory::Cancelled)
                        }
                    }
                }
                Err(error) => return Err(error),
            }
        }
        Err(last_error)
    }

    pub(crate) async fn cancel_for_exit(&self) {
        self.cancelled.store(true, Ordering::Release);
        self.cancellation.notify_waiters();
        loop {
            let is_idle = {
                let state = self.state.lock().await;
                !matches!(*state, TriggerState::InFlight)
            };
            if is_idle {
                return;
            }
            self.idle.notified().await;
        }
    }
}

#[cfg(test)]
mod tests {
    use std::{
        collections::VecDeque,
        sync::{
            atomic::{AtomicUsize, Ordering},
            Mutex as StdMutex,
        },
    };

    use super::*;

    #[derive(Clone)]
    struct FakeTrigger {
        results: Arc<StdMutex<VecDeque<Result<(), MigrationTriggerErrorCategory>>>>,
        calls: Arc<AtomicUsize>,
        entered: Arc<Notify>,
        release: Arc<Notify>,
        block: bool,
    }

    impl FakeTrigger {
        fn new(
            results: impl IntoIterator<Item = Result<(), MigrationTriggerErrorCategory>>,
        ) -> Self {
            Self {
                results: Arc::new(StdMutex::new(results.into_iter().collect())),
                calls: Arc::new(AtomicUsize::new(0)),
                entered: Arc::new(Notify::new()),
                release: Arc::new(Notify::new()),
                block: false,
            }
        }
    }

    impl MigrationTrigger for FakeTrigger {
        fn trigger(&self, _url: String, _token: AgentMigrationToken) -> TriggerFuture {
            self.calls.fetch_add(1, Ordering::SeqCst);
            let results = self.results.clone();
            let entered = self.entered.clone();
            let release = self.release.clone();
            let block = self.block;
            Box::pin(async move {
                if block {
                    entered.notify_one();
                    release.notified().await;
                }
                results
                    .lock()
                    .expect("fake trigger results lock")
                    .pop_front()
                    .unwrap_or(Ok(()))
            })
        }
    }

    fn ready_args() -> (bool, Option<String>, Option<AgentMigrationToken>) {
        (
            true,
            Some("http://127.0.0.1:8123".to_string()),
            Some(AgentMigrationToken::from_secret("migration-token")),
        )
    }

    #[tokio::test]
    async fn waits_for_both_services_before_triggering() {
        let trigger = Arc::new(FakeTrigger::new([Ok(())]));
        let startup = ProjectMigrationStartup::with_trigger(trigger.clone(), 2, Duration::ZERO);

        assert_eq!(
            startup
                .trigger_when_ready(
                    false,
                    Some("http://127.0.0.1:8123".to_string()),
                    ready_args().2.clone()
                )
                .await,
            MigrationTriggerOutcome::NotReady
        );
        assert_eq!(
            startup
                .trigger_when_ready(true, None, ready_args().2.clone())
                .await,
            MigrationTriggerOutcome::NotReady
        );
        assert_eq!(trigger.calls.load(Ordering::SeqCst), 0);

        let (api_ready, url, token) = ready_args();
        assert_eq!(
            startup.trigger_when_ready(api_ready, url, token).await,
            MigrationTriggerOutcome::Triggered
        );
        assert_eq!(trigger.calls.load(Ordering::SeqCst), 1);
    }

    #[tokio::test]
    async fn concurrent_readiness_has_one_in_flight_trigger() {
        let mut trigger = FakeTrigger::new([Ok(())]);
        trigger.block = true;
        let trigger = Arc::new(trigger);
        let startup = ProjectMigrationStartup::with_trigger(trigger.clone(), 2, Duration::ZERO);
        let (api_ready, url, token) = ready_args();
        let first = {
            let startup = startup.clone();
            tokio::spawn(async move { startup.trigger_when_ready(api_ready, url, token).await })
        };
        trigger.entered.notified().await;
        let second = startup
            .trigger_when_ready(
                true,
                Some("http://127.0.0.1:8123".to_string()),
                ready_args().2,
            )
            .await;
        assert_eq!(second, MigrationTriggerOutcome::InFlight);
        trigger.release.notify_one();
        assert_eq!(
            first.await.expect("first trigger"),
            MigrationTriggerOutcome::Triggered
        );
        assert_eq!(trigger.calls.load(Ordering::SeqCst), 1);
    }

    #[tokio::test]
    async fn transient_failure_has_bounded_retry() {
        let trigger = Arc::new(FakeTrigger::new([
            Err(MigrationTriggerErrorCategory::AgentUnavailable),
            Ok(()),
        ]));
        let startup = ProjectMigrationStartup::with_trigger(trigger.clone(), 2, Duration::ZERO);
        let (api_ready, url, token) = ready_args();
        assert_eq!(
            startup.trigger_when_ready(api_ready, url, token).await,
            MigrationTriggerOutcome::Triggered
        );
        assert_eq!(trigger.calls.load(Ordering::SeqCst), 2);
    }

    #[tokio::test]
    async fn cancellation_does_not_report_agent_server_unavailable() {
        let mut trigger = FakeTrigger::new([Ok(())]);
        trigger.block = true;
        let trigger = Arc::new(trigger);
        let startup = ProjectMigrationStartup::with_trigger(trigger.clone(), 2, Duration::ZERO);
        let (api_ready, url, token) = ready_args();
        let task = {
            let startup = startup.clone();
            tokio::spawn(async move { startup.trigger_when_ready(api_ready, url, token).await })
        };
        trigger.entered.notified().await;
        startup.cancel_for_exit().await;
        assert_eq!(
            task.await.expect("cancelled trigger"),
            MigrationTriggerOutcome::Cancelled
        );
    }
}
