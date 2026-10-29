//! Shared single-flight software connection coordination for managed connectors.

use std::{
    sync::Arc,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};
use tokio::{
    io::AsyncWrite,
    sync::{watch, Mutex},
};
use uuid::Uuid;

use super::{
    connector_control::{
        ConnectionBindingV1, ConnectionCauseV1, ConnectionOutcomeV1, ConnectionReasonV1,
        ConnectorControlCommandV1, ConnectorEventV1,
    },
    connector_transport::ConnectorTransport,
    software_connection::{ConnectionCompletion, SoftwareConnectionController},
    types::{PluginError, SoftwareConnectionViewV1},
};

type ResultView = Result<SoftwareConnectionViewV1, PluginError>;
type Flight = watch::Receiver<Option<ResultView>>;

struct State {
    controller: SoftwareConnectionController,
    flight: Option<Flight>,
    peer_revision: u64,
    native_peer: Option<super::connector_control::ConnectorBootstrapNativePeerV3>,
}

pub struct ConnectionCoordinator<W> {
    binding: ConnectionBindingV1,
    transport: Arc<ConnectorTransport<W>>,
    epoch: Instant,
    state: Mutex<State>,
}

impl<W: AsyncWrite + Unpin + Send + 'static> ConnectionCoordinator<W> {
    pub fn new(binding: ConnectionBindingV1, transport: Arc<ConnectorTransport<W>>) -> Self {
        Self {
            state: Mutex::new(State {
                controller: SoftwareConnectionController::new(binding.clone()),
                flight: None,
                peer_revision: 0,
                native_peer: None,
            }),
            binding,
            transport,
            epoch: Instant::now(),
        }
    }

    pub async fn view(&self) -> SoftwareConnectionViewV1 {
        self.state
            .lock()
            .await
            .controller
            .view(self.epoch.elapsed())
    }

    pub async fn wake(&self) {
        self.state
            .lock()
            .await
            .controller
            .wake(self.epoch.elapsed());
    }

    pub async fn connector_exited(&self) {
        self.state
            .lock()
            .await
            .controller
            .connector_exited(self.epoch.elapsed());
    }

    /// One scheduler belongs to the connector lifetime; it does not depend on the UI or Agent.
    pub async fn run(self: Arc<Self>, mut shutdown: watch::Receiver<bool>) {
        let mut interval = tokio::time::interval(Duration::from_secs(1));
        interval.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Skip);
        let Ok(mut changes) = self.transport.subscribe_changes() else {
            return;
        };
        let mut first = true;
        loop {
            tokio::select! {
                changed = changes.changed() => {
                    if changed.is_err() { self.connector_exited().await; break; }
                    let event = changes.borrow_and_update().clone();
                    if let Some(ConnectorEventV1::SoftwareConnectionChanged { outcome, reason, software_instance_id, .. }) = event {
                        self.state.lock().await.controller.observe_change(outcome, reason, software_instance_id.as_deref(), self.epoch.elapsed());
                    }
                }
                changed = shutdown.changed() => {
                    if changed.is_err() || *shutdown.borrow() { break; }
                }
                _ = interval.tick() => {
                    if *shutdown.borrow() { break; }
                    let due = {
                        let state = self.state.lock().await;
                        state.controller.due(self.epoch.elapsed())
                    };
                    if due {
                        let cause = if first { ConnectionCauseV1::Startup } else { ConnectionCauseV1::Periodic };
                        first = false;
                        let coordinator = self.clone();
                        tokio::spawn(async move { let _ = coordinator.check(cause).await; });
                    }
                }
            }
        }
    }

    pub async fn update_native_peer(
        &self,
        peer: Option<super::connector_control::ConnectorBootstrapNativePeerV3>,
    ) -> Result<(), PluginError> {
        let mut state = self.state.lock().await;
        if state.native_peer == peer {
            return Ok(());
        }
        let revision = state
            .peer_revision
            .checked_add(1)
            .filter(|value| *value <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        let command = ConnectorControlCommandV1::NativePeerChanged {
            schema_version: 1,
            binding: self.binding.clone(),
            peer_revision: revision,
            peer: peer.clone(),
        };
        self.transport.send_control(&command).await?;
        state.peer_revision = revision;
        state.native_peer = peer;
        Ok(())
    }

    pub async fn check(self: &Arc<Self>, cause: ConnectionCauseV1) -> ResultView {
        let mut state = self.state.lock().await;
        let mut receiver = if let Some(flight) = &state.flight {
            flight.clone()
        } else {
            let operation_id = Uuid::new_v4();
            if !state
                .controller
                .begin(cause, operation_id, self.epoch.elapsed())
            {
                return Ok(state.controller.view(self.epoch.elapsed()));
            }
            let (sender, receiver) = watch::channel(None);
            state.flight = Some(receiver.clone());
            let coordinator = self.clone();
            tokio::spawn(async move {
                let command = ConnectorControlCommandV1::EnsureSoftwareConnection {
                    schema_version: 1,
                    operation_id,
                    cause,
                    binding: coordinator.binding.clone(),
                    deadline_ms: 15_000,
                };
                let response = coordinator
                    .transport
                    .request_connection(command, Duration::from_secs(15))
                    .await;
                let (outcome, reason, instance) = match response {
                    Ok(ConnectorEventV1::ConnectionCheckCompleted {
                        outcome,
                        reason,
                        software_instance_id,
                        ..
                    }) => (outcome, reason, software_instance_id),
                    Ok(_) => (
                        ConnectionOutcomeV1::Unconfirmed,
                        ConnectionReasonV1::Unknown,
                        None,
                    ),
                    Err(PluginError::ResultUnknown) => (
                        ConnectionOutcomeV1::Transient,
                        ConnectionReasonV1::Timeout,
                        None,
                    ),
                    Err(_) => (
                        ConnectionOutcomeV1::Transient,
                        ConnectionReasonV1::TransportUnavailable,
                        None,
                    ),
                };
                let checked_at = SystemTime::now()
                    .duration_since(UNIX_EPOCH)
                    .unwrap_or_default()
                    .as_secs();
                let mut state = coordinator.state.lock().await;
                state.controller.complete_with_reason(ConnectionCompletion {
                    binding: &coordinator.binding,
                    operation_id,
                    outcome,
                    reason,
                    software_instance_id: instance.as_deref(),
                    now: coordinator.epoch.elapsed(),
                    checked_at,
                });
                let result = Ok(state.controller.view(coordinator.epoch.elapsed()));
                state.flight = None;
                sender.send_replace(Some(result));
            });
            receiver
        };
        drop(state);
        loop {
            if let Some(result) = receiver.borrow().clone() {
                return result;
            }
            receiver
                .changed()
                .await
                .map_err(|_| PluginError::ConnectorExited)?;
        }
    }
}
