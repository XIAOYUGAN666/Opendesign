//! Shared owned-process transport. Execution observations are local, not a wire schema.

use super::{
    process::{attach_process_tree, connector_command},
    types::PluginError,
};
use crate::process_tree::ProcessTreeGuard;
use std::{
    path::Path,
    sync::{Arc, Mutex},
    time::Duration,
};
use tokio::{
    io::{AsyncBufRead, AsyncBufReadExt, AsyncReadExt, AsyncWriteExt, BufReader},
    process::{Child, ChildStdin, ChildStdout},
    task::JoinHandle,
};

pub const STATUS_FRAME_LIMIT: usize = 16 * 1024;
const STARTUP_LIMIT: usize = 64 * 1024;
const STATUS_FRESHNESS: Duration = Duration::from_secs(5);

/// Transport probes carry no engineering request and never replay an action.
pub fn transport_probe_delay(attempt: u32, jitter_permille: i16) -> Duration {
    let base = 5_u64.saturating_mul(1_u64 << attempt.min(3)).min(30);
    jittered(base, jitter_permille)
}

fn jittered(seconds: u64, jitter_permille: i16) -> Duration {
    let factor = (1000 + jitter_permille.clamp(-200, 200)) as u64;
    Duration::from_millis(seconds * factor)
}

#[derive(Default)]
pub struct RecoveryBudget {
    crashes: std::collections::VecDeque<Duration>,
}

impl RecoveryBudget {
    /// Elapsed monotonic lifetime, independent of wall clock. Permission to rebuild still
    /// requires current resource admission and exact identity; this only bounds attempts.
    pub fn crash_delay(&mut self, elapsed: Duration, jitter_permille: i16) -> Option<Duration> {
        if self.crashes.back().is_some_and(|last| elapsed < *last) {
            return None;
        }
        while self
            .crashes
            .front()
            .is_some_and(|first| elapsed.saturating_sub(*first) >= Duration::from_secs(600))
        {
            self.crashes.pop_front();
        }
        let seconds = *[1, 2, 4, 8, 30].get(self.crashes.len())?;
        self.crashes.push_back(elapsed);
        Some(jittered(seconds, jitter_permille))
    }
}

/// Volatile retry policy owned by the existing Host lifecycle. A deadline is
/// only permission to try admission again, never permission to replay a tool or
/// dispose of an unknown resource. No state survives the Host process.
#[derive(Default)]
pub(crate) struct ConnectorStartRetry {
    context: String,
    budget: RecoveryBudget,
    transport_attempt: u32,
    retry_at: Option<Duration>,
    blocked: bool,
    exhausted: bool,
    error: Option<PluginError>,
    crashed_generation: Option<u64>,
    waiting_for_software: bool,
    unsupported_software: bool,
}

impl ConnectorStartRetry {
    pub fn check(&mut self, context: &str, now: Duration) -> Result<(), PluginError> {
        if self.context != context {
            // Direct, mutation-guarded preparation can observe a crash before
            // the background caller first binds its configuration identity.
            // That first binding must preserve the already charged deadline.
            if !self.context.is_empty() {
                self.transport_attempt = 0;
                self.retry_at = None;
                if !(self.exhausted && self.blocked) {
                    self.blocked = false;
                    self.error = None;
                }
            }
            self.context = context.to_owned();
            // Configuration changes do not replenish the crash budget.
        }
        self.check_deadline(now)
    }

    fn check_deadline(&mut self, now: Duration) -> Result<(), PluginError> {
        if self.blocked || (self.error.is_some() && self.retry_at.is_some_and(|at| now < at)) {
            return Err(self.error.unwrap_or(PluginError::PluginBusy));
        }
        self.waiting_for_software = false;
        Ok(())
    }

    pub fn observe_crash(&mut self, generation: u64, now: Duration, jitter: i16) {
        if self.crashed_generation != Some(generation) {
            self.crashed_generation = Some(generation);
            self.failed(PluginError::ConnectorExited, now, jitter);
        }
    }

    pub fn observed_crash_generation(&self) -> Option<u64> {
        self.crashed_generation
    }

    pub fn admit_crash(
        &mut self,
        generation: u64,
        now: Duration,
        jitter: i16,
    ) -> Result<(), PluginError> {
        self.observe_crash(generation, now, jitter);
        self.check_deadline(now)
    }

    pub fn failed(&mut self, error: PluginError, now: Duration, jitter: i16) {
        if self.waiting_for_software && error == PluginError::InvalidContract {
            return;
        }
        self.error = Some(error);
        match error {
            PluginError::ConnectorStartFailed | PluginError::ConnectorExited => {
                self.retry_at = self
                    .budget
                    .crash_delay(now, jitter)
                    .map(|delay| now + delay);
                self.blocked = self.retry_at.is_none();
                self.exhausted = self.blocked;
            }
            // Admission contention is neither a crash nor an unsafe-resource
            // recovery signal. Retry the same normal gate, without new grants.
            PluginError::PluginBusy
            | PluginError::AgentUnavailable
            | PluginError::PortInUse
            | PluginError::RevisionConflict => {
                self.retry_at = Some(now + transport_probe_delay(self.transport_attempt, jitter));
                self.transport_attempt = self.transport_attempt.saturating_add(1);
            }
            _ => {
                self.blocked = true;
                self.retry_at = None;
            }
        }
    }

    pub fn ready(&mut self, now: Duration) {
        self.transport_attempt = 0;
        self.retry_at = Some(now + Duration::from_secs(10));
        self.error = None;
        self.blocked = false;
        self.waiting_for_software = false;
        // Successful starts do not erase crashes in the rolling window.
    }

    #[cfg(test)]
    pub fn error(&self) -> Option<PluginError> {
        if self.waiting_for_software {
            None
        } else {
            self.error
        }
    }

    #[cfg(test)]
    pub fn software_pending(&self) -> bool {
        self.waiting_for_software
    }

    #[cfg(test)]
    pub fn unsupported_software(&self) -> bool {
        self.waiting_for_software && self.unsupported_software
    }

    pub fn software_unavailable(&mut self, now: Duration, jitter: i16, unsupported: bool) {
        self.waiting_for_software = true;
        self.unsupported_software = unsupported;
        self.blocked = self.exhausted && self.blocked;
        self.retry_at = Some(now + transport_probe_delay(self.transport_attempt, jitter));
        self.transport_attempt = self.transport_attempt.saturating_add(1);
        // Public error remains the existing software-unavailable projection;
        // this internal refusal must not turn into a permanent contract block.
        self.error = Some(PluginError::InvalidContract);
    }
}

pub(crate) fn retry_jitter() -> i16 {
    // UUID v4 already uses the OS random source. This jitter is not a secret.
    let value = u16::from_le_bytes(
        uuid::Uuid::new_v4().as_bytes()[..2]
            .try_into()
            .unwrap_or([0; 2]),
    );
    (u32::from(value) * 401 / 65536) as i16 - 200
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ExecutionState {
    Idle,
    Running,
    Unknown,
    Draining,
    Unverifiable,
}

/// Safe in-memory observation, deliberately neither Serialize nor a Connector wire DTO.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ConnectorExecutionViewV1 {
    pub generation: u64,
    pub sequence: u64,
    pub state: ExecutionState,
}

/// Package owner decodes its authoritative signed lifecycle contract into this local projection.
pub trait ConnectorStatusDecoder: Send + Sync + 'static {
    fn decode(&self, frame: &[u8]) -> Result<ConnectorExecutionViewV1, PluginError>;
}

/// The verified installed package supplies the wire schema; the owned pipe supplies identity.
pub struct SchemaBoundStatusDecoder {
    schema: serde_json::Value,
    connector: String,
}

impl SchemaBoundStatusDecoder {
    pub fn new(schema: serde_json::Value, connector: String) -> Self {
        Self { schema, connector }
    }
}

impl ConnectorStatusDecoder for SchemaBoundStatusDecoder {
    fn decode(&self, frame: &[u8]) -> Result<ConnectorExecutionViewV1, PluginError> {
        if frame.len() > STATUS_FRAME_LIMIT {
            return Err(PluginError::InvalidContract);
        }
        let value: serde_json::Value =
            serde_json::from_slice(frame).map_err(|_| PluginError::InvalidContract)?;
        super::manifest::validate_configuration(&self.schema, &value)?;
        if value["kind"] != "status"
            || value["schemaVersion"].as_u64() != Some(1)
            || value["connectorInstanceId"].as_str() != Some(self.connector.as_str())
            || value.as_object().map(|object| object.len()) != Some(7)
        {
            return Err(PluginError::InvalidContract);
        }
        let revision = |field: &str| {
            value[field]
                .as_u64()
                .filter(|value| (1..=super::types::MAX_REVISION).contains(value))
                .ok_or(PluginError::InvalidContract)
        };
        let in_flight = value["inFlight"]
            .as_u64()
            .ok_or(PluginError::InvalidContract)?;
        let state = match value["state"].as_str() {
            Some("idle") if in_flight == 0 => ExecutionState::Idle,
            Some("running") => ExecutionState::Running,
            Some("unknown") => ExecutionState::Unknown,
            Some("draining") => ExecutionState::Draining,
            Some("unverifiable") => ExecutionState::Unverifiable,
            _ => return Err(PluginError::InvalidContract),
        };
        Ok(ConnectorExecutionViewV1 {
            generation: revision("generation")?,
            sequence: revision("sequence")?,
            state,
        })
    }
}

pub async fn read_bounded_frame<R: AsyncBufRead + Unpin>(
    reader: &mut R,
    limit: usize,
) -> Result<Vec<u8>, PluginError> {
    read_status_frame(reader, limit)
        .await?
        .ok_or(PluginError::ConnectorExited)
}

async fn read_status_frame<R: AsyncBufRead + Unpin>(
    reader: &mut R,
    limit: usize,
) -> Result<Option<Vec<u8>>, PluginError> {
    read_status_transport(reader, limit)
        .await
        .map_err(|_| PluginError::ConnectorExited)
}

enum StatusReadFailure {
    Io,
    InvalidFrame,
}

async fn read_status_transport<R: AsyncBufRead + Unpin>(
    reader: &mut R,
    limit: usize,
) -> Result<Option<Vec<u8>>, StatusReadFailure> {
    if limit == 0 || limit > STARTUP_LIMIT {
        return Err(StatusReadFailure::InvalidFrame);
    }
    let mut frame = Vec::new();
    let length = reader
        .take((limit + 1) as u64)
        .read_until(b'\n', &mut frame)
        .await
        .map_err(|_| StatusReadFailure::Io)?;
    if length == 0 {
        return Ok(None);
    }
    if length > limit || frame.last() != Some(&b'\n') {
        return Err(StatusReadFailure::InvalidFrame);
    }
    Ok(Some(frame))
}

pub struct StatusObservation {
    view: ConnectorExecutionViewV1,
    observed_at: Option<std::time::Instant>,
    failed: bool,
    shutdown: Option<ShutdownWatch>,
    transport_eof: bool,
    connection_events: Option<Arc<Mutex<super::connector_events::ConnectorEventDispatcher>>>,
}

struct ShutdownWatch {
    generation: u64,
    starting_sequence: u64,
    unsafe_seen: bool,
    complete_eof: bool,
}

impl StatusObservation {
    pub fn new(generation: u64) -> Self {
        Self {
            view: ConnectorExecutionViewV1 {
                generation,
                sequence: 0,
                state: ExecutionState::Unknown,
            },
            observed_at: None,
            failed: false,
            shutdown: None,
            transport_eof: false,
            connection_events: None,
        }
    }
    pub fn bind_connection_events(
        &mut self,
        events: Arc<Mutex<super::connector_events::ConnectorEventDispatcher>>,
    ) {
        self.connection_events = Some(events);
    }
    pub fn accept(&mut self, value: ConnectorExecutionViewV1) -> Result<(), PluginError> {
        if let Some(shutdown) = &mut self.shutdown {
            shutdown.unsafe_seen |= value.state != ExecutionState::Idle;
        }
        if self.failed
            || value.generation != self.view.generation
            || Some(value.sequence) != self.view.sequence.checked_add(1)
        {
            self.invalidate();
            return Err(PluginError::InvalidContract);
        }
        self.view = value;
        self.observed_at = Some(std::time::Instant::now());
        Ok(())
    }
    pub fn invalidate(&mut self) {
        if let Some(shutdown) = &mut self.shutdown {
            shutdown.unsafe_seen = true;
        }
        self.failed = true;
        self.view.state = ExecutionState::Unverifiable;
    }
    pub fn view(&self, freshness: Duration) -> ConnectorExecutionViewV1 {
        let mut view = self.view;
        if self
            .observed_at
            .is_some_and(|time| time.elapsed() >= freshness)
        {
            view.state = ExecutionState::Unverifiable;
        }
        view
    }

    pub fn snapshot(&self) -> (ConnectorExecutionViewV1, u64) {
        (
            self.view(STATUS_FRESHNESS),
            self.observed_at.map_or(5000, |observed| {
                observed.elapsed().as_millis().min(5000) as u64
            }),
        )
    }

    fn begin_shutdown(&mut self) -> Result<(), PluginError> {
        let (view, age) = self.snapshot();
        if self.failed
            || view.state != ExecutionState::Idle
            || age >= 5000
            || self.shutdown.is_some()
        {
            return Err(PluginError::ResultUnknown);
        }
        self.shutdown = Some(ShutdownWatch {
            generation: view.generation,
            starting_sequence: view.sequence,
            unsafe_seen: false,
            complete_eof: false,
        });
        Ok(())
    }
    fn complete_eof(&mut self) {
        self.transport_eof = true;
        if let Some(watch) = &mut self.shutdown {
            watch.complete_eof = true;
            if !watch.unsafe_seen {
                return;
            }
        }
        self.invalidate();
    }
    fn reader_finished_safely(&self) -> bool {
        self.shutdown
            .as_ref()
            .is_some_and(|watch| watch.complete_eof && !watch.unsafe_seen)
            && !self.failed
    }
    fn transport_closed(&self) -> bool {
        self.transport_eof
    }
    fn terminal_proof(&self) -> Result<ConnectorExecutionViewV1, PluginError> {
        let (view, age) = self.snapshot();
        let watch = self.shutdown.as_ref().ok_or(PluginError::ResultUnknown)?;
        if !self.reader_finished_safely()
            || view.state != ExecutionState::Idle
            || age >= 5000
            || view.generation != watch.generation
            || view.sequence < watch.starting_sequence
        {
            return Err(PluginError::ResultUnknown);
        }
        Ok(ConnectorExecutionViewV1 {
            sequence: view
                .sequence
                .checked_add(1)
                .ok_or(PluginError::ResultUnknown)?,
            ..view
        })
    }
}

/// One reader continues from the buffered ready frame; each status frame has its own limit.
pub async fn consume_connector_status<R: AsyncBufRead + Unpin>(
    mut reader: R,
    observation: Arc<Mutex<StatusObservation>>,
    decoder: Option<Arc<dyn ConnectorStatusDecoder>>,
) {
    let _guard = StatusReaderGuard(observation.clone());
    loop {
        let frame = tokio::time::timeout(
            STATUS_FRESHNESS,
            read_status_transport(&mut reader, STATUS_FRAME_LIMIT),
        )
        .await;
        let value = match (frame, decoder.as_ref()) {
            (Ok(Ok(Some(frame))), Some(decoder)) => {
                let kind = serde_json::from_slice::<serde_json::Value>(&frame)
                    .ok()
                    .and_then(|value| {
                        value
                            .get("kind")
                            .and_then(|value| value.as_str())
                            .map(str::to_owned)
                    });
                if matches!(
                    kind.as_deref(),
                    Some("connectionCheckCompleted" | "softwareConnectionChanged")
                ) {
                    let events = observation
                        .lock()
                        .ok()
                        .and_then(|state| state.connection_events.clone());
                    let valid = events.is_some_and(|events| {
                        events
                            .lock()
                            .ok()
                            .is_some_and(|mut events| events.dispatch(&frame).is_ok())
                    });
                    if valid {
                        continue;
                    }
                    Err(PluginError::InvalidContract)
                } else {
                    decoder.decode(&frame)
                }
            }
            (Ok(Ok(None)), _) => {
                if let Ok(mut state) = observation.lock() {
                    state.complete_eof();
                }
                return;
            }
            (Ok(Err(StatusReadFailure::Io)), _) => {
                if let Ok(mut state) = observation.lock() {
                    state.invalidate();
                }
                return;
            }
            _ => Err(PluginError::InvalidContract),
        };
        let Ok(mut state) = observation.lock() else {
            return;
        };
        match value {
            Ok(value) if state.accept(value).is_ok() => {}
            _ => {
                state.invalidate();
                // Invalid/stale status remains unsafe, but this same bounded
                // pipe owner still drains to a real EOF for candidate cleanup.
            }
        }
    }
}

struct StatusReaderGuard(Arc<Mutex<StatusObservation>>);

impl Drop for StatusReaderGuard {
    fn drop(&mut self) {
        if let Ok(mut state) = self.0.lock() {
            if !state.reader_finished_safely() {
                state.invalidate();
            }
        }
    }
}

pub(crate) struct ManagedConnectorProcess {
    child: Child,
    _tree: ProcessTreeGuard,
    stdout: Option<BufReader<ChildStdout>>,
    observation: Arc<Mutex<StatusObservation>>,
    reader_task: Option<JoinHandle<()>>,
    connector_control: Option<Arc<super::connector_transport::ConnectorTransport<ChildStdin>>>,
    owner_binding: Option<super::connector_control::ConnectionBindingV1>,
}

impl ManagedConnectorProcess {
    pub fn bind_connection_events(
        &self,
        events: Arc<Mutex<super::connector_events::ConnectorEventDispatcher>>,
    ) -> Result<(), PluginError> {
        self.observation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .bind_connection_events(events);
        Ok(())
    }

    pub fn execution_observation(&self) -> Result<(ConnectorExecutionViewV1, u64), PluginError> {
        self.observation
            .lock()
            .map(|observation| observation.snapshot())
            .map_err(|_| PluginError::StorageUnavailable)
    }
    pub(crate) async fn spawn_owned(
        executable: &Path,
        directory: &Path,
        module: &str,
        generation: u64,
    ) -> Result<Self, PluginError> {
        let mut command = connector_command(executable, directory, module)?;
        let mut child = command
            .spawn()
            .map_err(|_| PluginError::ConnectorStartFailed)?;
        let tree = match attach_process_tree(child.id().ok_or(PluginError::ResultUnknown)?) {
            Ok(tree) => tree,
            Err(error) => {
                child.start_kill().map_err(|_| PluginError::ResultUnknown)?;
                child.wait().await.map_err(|_| PluginError::ResultUnknown)?;
                return Err(error);
            }
        };
        let stdout = child.stdout.take().ok_or(PluginError::ResultUnknown)?;
        Ok(Self {
            child,
            _tree: tree,
            stdout: Some(BufReader::new(stdout)),
            observation: Arc::new(Mutex::new(StatusObservation::new(generation))),
            reader_task: None,
            connector_control: None,
            owner_binding: None,
        })
    }

    pub(crate) async fn spawn_connector_owned(
        installer: &super::installer::Installer,
        installed: &super::installer::InstallationRecordV2,
        binding: super::connector_control::ConnectionBindingV1,
    ) -> Result<Self, PluginError> {
        if !binding.valid()
            || installed.release.startup_envelope_version != 3
            || binding.package_id != installed.release.package_id
            || binding.release_digest != installed.archive_digest
            || binding.connector_instance_id != installed.connector_instance_id
            || binding.generation <= installed.generation
        {
            return Err(PluginError::InvalidContract);
        }
        let current = installer
            .package_records()?
            .into_iter()
            .find(|record| record.connector_instance_id == installed.connector_instance_id)
            .ok_or(PluginError::RevisionConflict)?;
        if current.archive_digest != installed.archive_digest
            || current.release != installed.release
            || current.generation != installed.generation
        {
            return Err(PluginError::RevisionConflict);
        }
        let directory = installer.package_path(&installed.release)?;
        installer.verify_package_directory(&directory, installed)?;
        let mut process = Self::spawn_owned(
            &directory.join(&installed.release.entrypoint),
            &directory,
            &installed.release.module,
            binding.generation,
        )
        .await?;
        process.owner_binding = Some(binding);
        Ok(process)
    }

    pub(crate) fn owner_binding(&self) -> Option<&super::connector_control::ConnectionBindingV1> {
        self.owner_binding.as_ref()
    }

    pub(crate) async fn bootstrap_v3(
        &mut self,
        envelope: &[u8],
        timeout: Duration,
    ) -> Result<Vec<u8>, PluginError> {
        if timeout.is_zero() || self.reader_task.is_some() || self.connector_control.is_some() {
            return Err(PluginError::InvalidContract);
        }
        let decoded = super::connector_control::decode_bootstrap_frame(envelope)?;
        let binding = decoded.binding.clone();
        if self.owner_binding.as_ref() != Some(&binding) {
            return Err(PluginError::AttachmentRejected);
        }
        drop(decoded);
        let mut stdin = self.child.stdin.take().ok_or(PluginError::ResultUnknown)?;
        let deadline = tokio::time::Instant::now() + timeout;
        tokio::time::timeout_at(
            deadline,
            super::connector_transport::write_bootstrap_frame(&mut stdin, envelope),
        )
        .await
        .map_err(|_| PluginError::ResultUnknown)??;
        let events = Arc::new(Mutex::new(
            super::connector_events::ConnectorEventDispatcher::new(binding),
        ));
        self.bind_connection_events(events.clone())?;
        self.connector_control = Some(Arc::new(
            super::connector_transport::ConnectorTransport::new(stdin, events),
        ));
        let stdout = self.stdout.as_mut().ok_or(PluginError::ResultUnknown)?;
        tokio::time::timeout_at(deadline, read_bounded_frame(stdout, STARTUP_LIMIT))
            .await
            .map_err(|_| PluginError::ResultUnknown)?
    }

    pub(crate) fn connector_control(
        &self,
    ) -> Option<Arc<super::connector_transport::ConnectorTransport<ChildStdin>>> {
        self.connector_control.clone()
    }

    pub(crate) async fn bootstrap(
        &mut self,
        envelope: &[u8],
        timeout: Duration,
    ) -> Result<Vec<u8>, PluginError> {
        if envelope.is_empty()
            || envelope.len() > STARTUP_LIMIT
            || timeout.is_zero()
            || self.reader_task.is_some()
        {
            return Err(PluginError::InvalidContract);
        }
        let mut stdin = self.child.stdin.take().ok_or(PluginError::ResultUnknown)?;
        let deadline = tokio::time::Instant::now() + timeout;
        tokio::time::timeout_at(deadline, async {
            stdin.write_all(envelope).await?;
            stdin.shutdown().await
        })
        .await
        .map_err(|_| PluginError::ResultUnknown)?
        .map_err(|_| PluginError::ResultUnknown)?;
        drop(stdin);
        let stdout = self.stdout.as_mut().ok_or(PluginError::ResultUnknown)?;
        let ready = tokio::time::timeout_at(deadline, read_bounded_frame(stdout, STARTUP_LIMIT))
            .await
            .map_err(|_| PluginError::ResultUnknown)?
            .map_err(|_| PluginError::ResultUnknown)?;
        Ok(ready)
    }

    pub fn observe(&mut self, decoder: Option<Arc<dyn ConnectorStatusDecoder>>) {
        let Some(reader) = self.stdout.take() else {
            return;
        };
        let observation = self.observation.clone();
        self.reader_task = Some(tokio::spawn(consume_connector_status(
            reader,
            observation,
            decoder,
        )));
    }
    pub fn is_running(&mut self) -> Result<bool, PluginError> {
        self.child
            .try_wait()
            .map(|value| value.is_none())
            .map_err(|_| PluginError::ConnectorExited)
    }
    pub fn mark_unverifiable(&self) {
        if let Ok(mut state) = self.observation.lock() {
            state.invalidate();
        }
    }
    pub async fn stop(mut self, timeout: Duration) -> Result<(), PluginError> {
        self.cleanup_prepared(timeout).await
    }

    pub(crate) async fn cleanup_prepared(&mut self, timeout: Duration) -> Result<(), PluginError> {
        if self.reader_task.is_none() && self.stdout.is_some() {
            self.observe(None);
        }
        let deadline = tokio::time::Instant::now() + timeout;
        if self.is_running().map_err(|_| PluginError::ResultUnknown)? {
            self.child
                .start_kill()
                .map_err(|_| PluginError::ResultUnknown)?;
        }
        tokio::time::timeout_at(deadline, self.child.wait())
            .await
            .map_err(|_| PluginError::ResultUnknown)?
            .map_err(|_| PluginError::ResultUnknown)?;
        while self
            ._tree
            .has_active_processes()
            .map_err(|_| PluginError::ResultUnknown)?
        {
            if tokio::time::Instant::now() >= deadline {
                return Err(PluginError::ResultUnknown);
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
        if let Some(mut reader) = self.reader_task.take() {
            match tokio::time::timeout_at(deadline, &mut reader).await {
                Ok(Ok(())) => {}
                Err(_) => {
                    self.reader_task = Some(reader);
                    return Err(PluginError::ResultUnknown);
                }
                Ok(Err(_)) => return Err(PluginError::ResultUnknown),
            }
        }
        if !self
            .observation
            .lock()
            .map_err(|_| PluginError::ResultUnknown)?
            .transport_closed()
        {
            return Err(PluginError::ResultUnknown);
        }
        Ok(())
    }

    pub(crate) async fn stop_protected(
        &mut self,
        timeout: Duration,
    ) -> Result<ConnectorExecutionViewV1, PluginError> {
        self.observation
            .lock()
            .map_err(|_| PluginError::ResultUnknown)?
            .begin_shutdown()?;
        let result = async {
            let deadline = tokio::time::Instant::now() + timeout;
            if self.is_running().map_err(|_| PluginError::ResultUnknown)? {
                self.child
                    .start_kill()
                    .map_err(|_| PluginError::ResultUnknown)?;
            }
            tokio::time::timeout_at(deadline, self.child.wait())
                .await
                .map_err(|_| PluginError::ResultUnknown)?
                .map_err(|_| PluginError::ResultUnknown)?;
            while self
                ._tree
                .has_active_processes()
                .map_err(|_| PluginError::ResultUnknown)?
            {
                if tokio::time::Instant::now() >= deadline {
                    return Err(PluginError::ResultUnknown);
                }
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
            let mut reader = self.reader_task.take().ok_or(PluginError::ResultUnknown)?;
            match tokio::time::timeout_at(deadline, &mut reader).await {
                Ok(Ok(())) => {}
                _ => {
                    self.reader_task = Some(reader);
                    return Err(PluginError::ResultUnknown);
                }
            }
            let proof = self
                .observation
                .lock()
                .map_err(|_| PluginError::ResultUnknown)?
                .terminal_proof();
            proof
        }
        .await;
        if result.is_err() {
            self.mark_unverifiable();
        }
        result
    }
}

impl Drop for ManagedConnectorProcess {
    fn drop(&mut self) {
        if let Some(task) = self.reader_task.take() {
            task.abort();
        }
    }
}

#[cfg(test)]
pub(crate) mod shutdown_tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};

    struct FixtureDecoder;
    impl ConnectorStatusDecoder for FixtureDecoder {
        fn decode(&self, frame: &[u8]) -> Result<ConnectorExecutionViewV1, PluginError> {
            let text = std::str::from_utf8(frame).map_err(|_| PluginError::InvalidContract)?;
            let (sequence, state) = text
                .trim()
                .split_once(':')
                .ok_or(PluginError::InvalidContract)?;
            let state = match state {
                "i" => ExecutionState::Idle,
                "r" => ExecutionState::Running,
                "u" => ExecutionState::Unknown,
                _ => return Err(PluginError::InvalidContract),
            };
            Ok(ConnectorExecutionViewV1 {
                generation: 1,
                sequence: sequence.parse().map_err(|_| PluginError::InvalidContract)?,
                state,
            })
        }
    }
    fn watched_idle() -> Arc<Mutex<StatusObservation>> {
        let mut state = StatusObservation::new(1);
        state
            .accept(ConnectorExecutionViewV1 {
                generation: 1,
                sequence: 1,
                state: ExecutionState::Idle,
            })
            .unwrap();
        state.begin_shutdown().unwrap();
        Arc::new(Mutex::new(state))
    }
    #[tokio::test]
    async fn connection_completion_does_not_interrupt_execution_status_stream() {
        use super::super::connector_control::ConnectionBindingV1;
        use super::super::connector_events::ConnectorEventDispatcher;
        let binding = ConnectionBindingV1 {
            package_id: "fixture".into(),
            release_digest: format!("sha256:{}", "a".repeat(64)),
            connector_instance_id: format!("ci_{}", "b".repeat(32)),
            generation: 1,
            configuration_revision: 1,
            secret_revision: 0,
        };
        let id = uuid::Uuid::new_v4();
        let mut events = ConnectorEventDispatcher::new(binding.clone());
        let completion = events.register(id).unwrap();
        let events = Arc::new(Mutex::new(events));
        let state = watched_idle();
        state.lock().unwrap().bind_connection_events(events);
        let event = serde_json::json!({"kind":"connectionCheckCompleted","schemaVersion":1,"operationId":id,"binding":binding,"sequence":1,"outcome":"confirmed","reason":"none","softwareInstanceId":"si_fixture"});
        let input = format!("2:i\n{}\n3:i\n", event);
        consume_connector_status(
            BufReader::new(input.as_bytes()),
            state.clone(),
            Some(Arc::new(FixtureDecoder)),
        )
        .await;
        assert!(completion.await.is_ok());
        assert_eq!(state.lock().unwrap().terminal_proof().unwrap().sequence, 4);
    }
    #[tokio::test]
    async fn shutdown_stream_complete_eof_preserves_only_authorized_idle() {
        let state = watched_idle();
        consume_connector_status(
            BufReader::new(&b"2:i\n"[..]),
            state.clone(),
            Some(Arc::new(FixtureDecoder)),
        )
        .await;
        let proof = state.lock().unwrap().terminal_proof().unwrap();
        assert_eq!(
            (proof.generation, proof.sequence, proof.state),
            (1, 3, ExecutionState::Idle)
        );
        let ordinary = Arc::new(Mutex::new(StatusObservation::new(1)));
        consume_connector_status(
            BufReader::new(&b"1:i\n"[..]),
            ordinary.clone(),
            Some(Arc::new(FixtureDecoder)),
        )
        .await;
        assert_eq!(
            ordinary.lock().unwrap().snapshot().0.state,
            ExecutionState::Unverifiable
        );
    }
    #[tokio::test]
    async fn shutdown_stream_any_running_unknown_or_malformed_frame_is_monotonically_unsafe() {
        for input in [
            &b"2:r\n3:i\n"[..],
            &b"2:u\n3:i\n"[..],
            &b"2:invalid\n"[..],
            &b"2:i"[..],
        ] {
            let state = watched_idle();
            consume_connector_status(
                BufReader::new(input),
                state.clone(),
                Some(Arc::new(FixtureDecoder)),
            )
            .await;
            assert!(state.lock().unwrap().terminal_proof().is_err());
        }
        let input = vec![b'x'; STATUS_FRAME_LIMIT + 1];
        let state = watched_idle();
        consume_connector_status(
            BufReader::new(input.as_slice()),
            state.clone(),
            Some(Arc::new(FixtureDecoder)),
        )
        .await;
        assert!(state.lock().unwrap().terminal_proof().is_err());
    }
    #[tokio::test]
    async fn shutdown_stream_stale_idle_or_cancelled_reader_never_proves_terminal_safety() {
        let state = watched_idle();
        consume_connector_status(
            BufReader::new(&b""[..]),
            state.clone(),
            Some(Arc::new(FixtureDecoder)),
        )
        .await;
        state.lock().unwrap().observed_at = Some(std::time::Instant::now() - STATUS_FRESHNESS);
        assert!(state.lock().unwrap().terminal_proof().is_err());
        let (_writer, reader) = tokio::io::duplex(64);
        let state = watched_idle();
        let task = tokio::spawn(consume_connector_status(
            BufReader::new(reader),
            state.clone(),
            Some(Arc::new(FixtureDecoder)),
        ));
        tokio::task::yield_now().await;
        task.abort();
        let _ = task.await;
        assert!(state.lock().unwrap().terminal_proof().is_err());
    }

    #[test]
    #[ignore = "fixed owned native component child; launched only by native shutdown tests"]
    fn native_idle_child() {
        use std::io::Write;
        println!("component-ready");
        std::io::stdout().flush().unwrap();
        for _ in 0..2400 {
            println!("component-idle");
            std::io::stdout().flush().unwrap();
            std::thread::sleep(Duration::from_millis(250));
        }
    }
    #[test]
    #[ignore = "fixed bounded native descendant; launched only by candidate cleanup tests"]
    fn native_bounded_descendant() {
        if let Some(root) = std::env::var_os("NATIVE_FIXTURE_HEARTBEAT") {
            let root = std::path::PathBuf::from(root);
            for sequence in 0..1200 {
                if root.join("exit-descendant").exists() {
                    return;
                }
                std::fs::write(root.join("heartbeat"), sequence.to_string()).unwrap();
                std::thread::sleep(Duration::from_millis(50));
            }
        } else {
            std::thread::sleep(Duration::from_secs(2));
        }
    }
    #[test]
    #[ignore = "fixed silent native component; launched only by bootstrap ownership tests"]
    fn native_silent_child() {
        use std::io::Write;
        println!("component-ready");
        std::io::stdout().flush().unwrap();
        std::thread::sleep(Duration::from_secs(600));
    }

    #[test]
    #[ignore = "fixed owned native component descendant; launched only by native shutdown tests"]
    fn native_idle_child_with_descendant() {
        use std::io::Write;
        #[cfg(windows)]
        {
            use std::{os::windows::ffi::OsStrExt, ptr::null};
            use windows_sys::Win32::{
                Foundation::CloseHandle,
                System::Threading::{CreateProcessW, PROCESS_INFORMATION, STARTUPINFOW},
            };
            let executable = std::env::current_exe().unwrap();
            let path: Vec<u16> = executable
                .as_os_str()
                .encode_wide()
                .chain(Some(0))
                .collect();
            let text = format!("\"{}\" --ignored --exact plugins::host::runtime::shutdown_tests::native_bounded_descendant --nocapture", executable.display());
            let mut command: Vec<u16> = text.encode_utf16().chain(Some(0)).collect();
            let mut startup: STARTUPINFOW = unsafe { std::mem::zeroed() };
            startup.cb = std::mem::size_of::<STARTUPINFOW>() as u32;
            let mut process: PROCESS_INFORMATION = unsafe { std::mem::zeroed() };
            // Fixed child executable/test arguments, automatic membership in the parent's
            // owned Job, and explicitly no inherited stdout handle to confuse EOF proof.
            unsafe {
                assert_ne!(
                    CreateProcessW(
                        path.as_ptr(),
                        command.as_mut_ptr(),
                        null(),
                        null(),
                        0,
                        0x0800_0000,
                        null(),
                        null(),
                        &startup,
                        &mut process
                    ),
                    0
                );
                CloseHandle(process.hThread);
                CloseHandle(process.hProcess);
            }
        }
        #[cfg(not(windows))]
        {
            let mut command = std::process::Command::new(std::env::current_exe().unwrap());
            command
                .args([
                    "--ignored",
                    "--exact",
                    "plugins::host::runtime::shutdown_tests::native_bounded_descendant",
                    "--nocapture",
                ])
                .stdout(std::process::Stdio::null())
                .stderr(std::process::Stdio::null());
            #[cfg(windows)]
            {
                use std::os::windows::process::CommandExt;
                command.creation_flags(0x0800_0000);
            }
            let _child = command.spawn().unwrap();
        }
        println!("component-ready");
        std::io::stdout().flush().unwrap();
        for _ in 0..2400 {
            if std::env::var_os("NATIVE_FIXTURE_HEARTBEAT")
                .is_some_and(|root| std::path::PathBuf::from(root).join("exit-parent").exists())
            {
                return;
            }
            println!("component-idle");
            std::io::stdout().flush().unwrap();
            std::thread::sleep(Duration::from_millis(250));
        }
    }

    pub(crate) async fn owned_native_fixture(
        generation: u64,
        descendant: bool,
    ) -> ManagedConnectorProcess {
        owned_native_fixture_state(generation, descendant, ExecutionState::Idle).await
    }

    pub(crate) async fn owned_native_fixture_state(
        generation: u64,
        descendant: bool,
        execution_state: ExecutionState,
    ) -> ManagedConnectorProcess {
        owned_native_fixture_source(generation, descendant, execution_state, true, false).await
    }

    pub(crate) async fn owned_native_fixture_source(
        generation: u64,
        descendant: bool,
        execution_state: ExecutionState,
        observed: bool,
        silent: bool,
    ) -> ManagedConnectorProcess {
        owned_native_fixture_with_heartbeat(
            generation,
            descendant,
            execution_state,
            observed,
            silent,
            None,
        )
        .await
    }

    pub(crate) async fn owned_native_heartbeat_fixture(
        generation: u64,
        root: &std::path::Path,
    ) -> ManagedConnectorProcess {
        owned_native_fixture_with_heartbeat(
            generation,
            true,
            ExecutionState::Idle,
            true,
            false,
            Some(root),
        )
        .await
    }

    async fn owned_native_fixture_with_heartbeat(
        generation: u64,
        descendant: bool,
        execution_state: ExecutionState,
        observed: bool,
        silent: bool,
        heartbeat: Option<&std::path::Path>,
    ) -> ManagedConnectorProcess {
        let executable = std::env::current_exe().unwrap();
        let mut command = tokio::process::Command::new(executable);
        let function = if silent {
            "plugins::host::runtime::shutdown_tests::native_silent_child"
        } else if descendant {
            "plugins::host::runtime::shutdown_tests::native_idle_child_with_descendant"
        } else {
            "plugins::host::runtime::shutdown_tests::native_idle_child"
        };
        command
            .args(["--ignored", "--exact", function, "--nocapture"])
            .env_clear()
            .stdin(std::process::Stdio::piped())
            .stdout(std::process::Stdio::piped())
            .stderr(std::process::Stdio::null())
            .kill_on_drop(true);
        if let Some(root) = heartbeat {
            command.env("NATIVE_FIXTURE_HEARTBEAT", root);
        }
        for name in ["SystemRoot", "WINDIR", "TEMP", "TMP"] {
            if let Some(value) = std::env::var_os(name) {
                command.env(name, value);
            }
        }
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            command
                .as_std_mut()
                .creation_flags(0x0000_0004 | 0x0800_0000);
        }
        let mut child = command.spawn().unwrap();
        let tree = attach_process_tree(child.id().unwrap()).unwrap();
        let mut stdout = BufReader::new(child.stdout.take().unwrap());
        loop {
            let line = tokio::time::timeout(
                Duration::from_secs(5),
                read_bounded_frame(&mut stdout, STATUS_FRAME_LIMIT),
            )
            .await
            .unwrap()
            .unwrap();
            if line.ends_with(b"component-ready\n") || line.ends_with(b"component-ready\r\n") {
                break;
            }
        }
        let mut state = StatusObservation::new(generation);
        // Controlled native lifecycle component observation, deliberately not a signed
        // Connector decoder or engineering-ready result.
        state
            .accept(ConnectorExecutionViewV1 {
                generation,
                sequence: 1,
                state: execution_state,
            })
            .unwrap();
        let mut process = ManagedConnectorProcess {
            child,
            _tree: tree,
            stdout: Some(stdout),
            observation: Arc::new(Mutex::new(state)),
            reader_task: None,
            connector_control: None,
            owner_binding: None,
        };
        struct NativeFixtureDecoder {
            generation: u64,
            sequence: AtomicU64,
            state: ExecutionState,
        }
        impl ConnectorStatusDecoder for NativeFixtureDecoder {
            fn decode(&self, _: &[u8]) -> Result<ConnectorExecutionViewV1, PluginError> {
                Ok(ConnectorExecutionViewV1 {
                    generation: self.generation,
                    sequence: self.sequence.fetch_add(1, Ordering::SeqCst) + 1,
                    state: self.state,
                })
            }
        }
        if observed {
            process.observe(Some(Arc::new(NativeFixtureDecoder {
                generation,
                sequence: AtomicU64::new(1),
                state: execution_state,
            })));
        }
        process
    }
    #[tokio::test]
    async fn native_shutdown_parent_wait_and_empty_job_prove_safe_terminal_component() {
        let mut process = owned_native_fixture(1, false).await;
        let proof = process.stop_protected(Duration::from_secs(3)).await;
        assert!(!process.is_running().unwrap());
        assert!(!process._tree.has_active_processes().unwrap());
        assert_eq!(proof.unwrap().state, ExecutionState::Idle);
    }
    #[tokio::test]
    async fn native_shutdown_live_descendant_is_unknown_and_owner_is_retained() {
        let mut process = owned_native_fixture(1, true).await;
        assert_eq!(
            process
                .stop_protected(Duration::from_millis(300))
                .await
                .unwrap_err(),
            PluginError::ResultUnknown
        );
        assert!(process._tree.has_active_processes().unwrap());
        assert!(
            process
                .observation
                .lock()
                .unwrap()
                .terminal_proof()
                .is_err()
                || process._tree.has_active_processes().unwrap()
        );
        // Scope cleanup destroys only the test-owned Job after this unknown assertion.
    }

    #[tokio::test]
    async fn candidate_cleanup_requires_actual_job_empty_and_retains_mutable_owner_until_recheck() {
        let mut candidate = owned_native_fixture_state(2, true, ExecutionState::Unknown).await;
        let first = candidate.cleanup_prepared(Duration::from_millis(200)).await;
        let descendant_active = candidate._tree.has_active_processes().unwrap();
        let deadline = tokio::time::Instant::now() + Duration::from_secs(10);
        while candidate._tree.has_active_processes().unwrap()
            && tokio::time::Instant::now() < deadline
        {
            tokio::time::sleep(Duration::from_millis(50)).await;
        }
        let second = candidate.cleanup_prepared(Duration::from_secs(1)).await;
        assert!(
            matches!(first, Err(PluginError::ResultUnknown)),
            "{first:?}"
        );
        assert!(
            descendant_active,
            "parent wait cannot acknowledge the owned descendant"
        );
        assert!(
            second.is_ok(),
            "same owned candidate can settle after the actual descendant exits: {second:?}"
        );
        assert!(!candidate._tree.has_active_processes().unwrap());
    }

    #[tokio::test]
    async fn candidate_cleanup_cannot_ack_cancelled_reader_without_complete_eof() {
        let mut candidate = owned_native_fixture_state(2, false, ExecutionState::Unknown).await;
        candidate.reader_task.as_ref().unwrap().abort();
        let result = candidate.cleanup_prepared(Duration::from_secs(1)).await;
        assert!(
            matches!(result, Err(PluginError::ResultUnknown)),
            "{result:?}"
        );
        assert!(!candidate.observation.lock().unwrap().transport_closed());
    }

    #[tokio::test]
    async fn invalid_status_keeps_bounded_reader_until_real_eof_without_restoring_idle() {
        let state = watched_idle();
        consume_connector_status(
            BufReader::new(&b"invalid\n2:i\n"[..]),
            state.clone(),
            Some(Arc::new(FixtureDecoder)),
        )
        .await;
        let state = state.lock().unwrap();
        assert!(
            state.transport_closed(),
            "invalid status must not discard the real EOF transport evidence"
        );
        assert_eq!(
            state.view(STATUS_FRESHNESS).state,
            ExecutionState::Unverifiable
        );
        assert!(
            state.terminal_proof().is_err(),
            "complete pipe EOF never repairs an unsafe execution history"
        );
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn issued_decoder() -> SchemaBoundStatusDecoder {
        let schema = serde_json::from_slice(
            &std::fs::read(std::env::var_os("HOST_LIFECYCLE_SCHEMA").unwrap()).unwrap(),
        )
        .unwrap();
        SchemaBoundStatusDecoder::new(schema, format!("ci_{}", "a".repeat(32)))
    }

    #[test]
    #[ignore = "requires independently exported Connector schema at HOST_LIFECYCLE_SCHEMA"]
    fn signed_owner_schema_status_projection_preserves_unknown_and_rejects_bad_frames() {
        let connector = format!("ci_{}", "a".repeat(32));
        let decoder = issued_decoder();
        let valid = serde_json::json!({"schemaVersion":1,"kind":"status","connectorInstanceId":connector,
            "generation":1,"sequence":1,"state":"idle","inFlight":0});
        let decode =
            |value: &serde_json::Value| decoder.decode(&serde_json::to_vec(value).unwrap());
        assert_eq!(decode(&valid).unwrap().state, ExecutionState::Idle);
        let mut unknown = valid.clone();
        unknown["state"] = serde_json::json!("unknown");
        assert_eq!(decode(&unknown).unwrap().state, ExecutionState::Unknown);
        for (field, value) in [
            ("schemaVersion", serde_json::json!(2)),
            ("kind", serde_json::json!("ready")),
            (
                "connectorInstanceId",
                serde_json::json!(format!("ci_{}", "b".repeat(32))),
            ),
            ("generation", serde_json::json!(0)),
            ("sequence", serde_json::json!(9007199254740992_u64)),
            ("inFlight", serde_json::json!(1)),
            ("state", serde_json::json!("surprise")),
            ("extra", serde_json::json!(true)),
        ] {
            let mut bad = valid.clone();
            bad[field] = value;
            assert!(decode(&bad).is_err(), "accepted invalid {field}");
        }
        let mut missing = valid.clone();
        missing.as_object_mut().unwrap().remove("kind");
        assert!(decode(&missing).is_err());
    }

    #[tokio::test]
    #[ignore = "requires independently exported Connector schema at HOST_LIFECYCLE_SCHEMA"]
    async fn signed_owner_status_identity_gaps_staleness_and_eof_remain_unsafe() {
        let decoder = Arc::new(issued_decoder());
        let frame = |generation, sequence| {
            serde_json::to_vec(&serde_json::json!({
            "schemaVersion":1,"kind":"status","connectorInstanceId":format!("ci_{}", "a".repeat(32)),
            "generation":generation,"sequence":sequence,"state":"idle","inFlight":0
        })).unwrap()
        };
        for (generation, sequence) in [(2, 2), (1, 3), (1, 1)] {
            let mut state = StatusObservation::new(1);
            state.accept(decoder.decode(&frame(1, 1)).unwrap()).unwrap();
            assert!(state
                .accept(decoder.decode(&frame(generation, sequence)).unwrap())
                .is_err());
            assert!(state.accept(decoder.decode(&frame(1, 2)).unwrap()).is_err());
            assert_eq!(state.snapshot().0.state, ExecutionState::Unverifiable);
        }
        let mut stale = StatusObservation::new(1);
        stale.accept(decoder.decode(&frame(1, 1)).unwrap()).unwrap();
        stale.observed_at = Some(std::time::Instant::now() - Duration::from_secs(6));
        assert_eq!(stale.snapshot().0.state, ExecutionState::Unverifiable);
        let observation = Arc::new(Mutex::new(StatusObservation::new(1)));
        observation
            .lock()
            .unwrap()
            .accept(decoder.decode(&frame(1, 1)).unwrap())
            .unwrap();
        consume_connector_status(BufReader::new(&b""[..]), observation.clone(), Some(decoder))
            .await;
        assert_eq!(
            observation.lock().unwrap().snapshot().0.state,
            ExecutionState::Unverifiable
        );
    }

    #[tokio::test]
    async fn third_internal_fixture_uses_shared_owned_process_and_issued_typed_schemas() {
        let source = Path::new(env!("CARGO_MANIFEST_DIR"))
            .ancestors()
            .nth(4)
            .unwrap()
            .join("opendesign-plugins/tests/fixtures/fixture-engineering/connector");
        let root = tempfile::tempdir().unwrap();
        let build = root.path().join("build");
        let output = tokio::process::Command::new(source.join(".venv/Scripts/python.exe"))
            .args(["-B", "-m", "scripts.build_fixture", "--output"])
            .arg(&build)
            .current_dir(&source)
            .kill_on_drop(true)
            .output()
            .await
            .unwrap();
        assert!(output.status.success(), "independent fixture build failed");
        let staged = build.join("artifact");
        let identity: serde_json::Value =
            serde_json::from_slice(&std::fs::read(staged.join("fixture-build.json")).unwrap())
                .unwrap();
        let reservation = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
        let port = reservation.local_addr().unwrap().port();
        drop(reservation);
        let connector = format!("ci_{}", "a".repeat(32));
        let state = root.path().join("state");
        std::fs::create_dir(&state).unwrap();
        let binding = super::super::connector_control::ConnectionBindingV1 {
            package_id: "fixture-engineering".into(),
            release_digest: format!("sha256:{}", "b".repeat(64)),
            connector_instance_id: connector.clone(),
            generation: 1,
            configuration_revision: 1,
            secret_revision: 0,
        };
        let envelope = serde_json::json!({
            "schemaVersion":3,"mode":"runtime","binding":binding,
            "bind":{"host":"127.0.0.1","port":port,"path":"/mcp"},
            "bearerToken":"internal-fixture-only-bearer-0123456789abcdef",
            "connectorBuildId":identity["connectorBuildId"],"configuration":{},"secrets":[],
            "dataDirectory":state.to_str().unwrap(),"nativePeer":null
        });
        let schema: serde_json::Value = serde_json::from_slice(
            &std::fs::read(staged.join("startup-envelope.schema.json")).unwrap(),
        )
        .unwrap();
        super::super::manifest::validate_configuration(&schema, &envelope).unwrap();
        let mut bytes = zeroize::Zeroizing::new(serde_json::to_vec(&envelope).unwrap());
        let mut process = ManagedConnectorProcess::spawn_owned(
            &staged.join("runtime/python/python.exe"),
            &staged,
            "fixture_engineering.managed_bootstrap",
            1,
        )
        .await
        .unwrap();
        process.owner_binding = Some(binding.clone());
        let ready = process
            .bootstrap_v3(&bytes, Duration::from_secs(30))
            .await
            .unwrap();
        use zeroize::Zeroize;
        bytes.zeroize();
        let ready: serde_json::Value = serde_json::from_slice(&ready).unwrap();
        let schema: serde_json::Value = serde_json::from_slice(
            &std::fs::read(staged.join("execution-status.schema.json")).unwrap(),
        )
        .unwrap();
        super::super::manifest::validate_configuration(&schema, &ready).unwrap();
        assert_eq!(
            ready,
            serde_json::json!({
                "schemaVersion":3,"kind":"ready","binding":binding,
                "connectorBuildId":identity["connectorBuildId"],"port":port,
            })
        );
        assert!(process.is_running().unwrap());
        let control = process.connector_control().unwrap();
        process.observe(Some(Arc::new(SchemaBoundStatusDecoder::new(
            schema, connector,
        ))));
        let operation_id = uuid::Uuid::new_v4();
        let command =
            super::super::connector_control::ConnectorControlCommandV1::EnsureSoftwareConnection {
                schema_version: 1,
                operation_id,
                cause: super::super::connector_control::ConnectionCauseV1::Manual,
                binding,
                deadline_ms: 10000,
            };
        let result = control
            .request_connection(command, Duration::from_secs(10))
            .await
            .unwrap();
        assert!(matches!(
            result,
            super::super::connector_control::ConnectorEventV1::ConnectionCheckCompleted {
                outcome: super::super::connector_control::ConnectionOutcomeV1::Confirmed,
                ..
            }
        ));
        assert_eq!(std::fs::read_dir(&state).unwrap().count(), 0);
        process.stop(Duration::from_secs(5)).await.unwrap();
    }
}
#[cfg(test)]
mod retry_tests {
    use super::*;

    #[test]
    fn initial_context_binding_preserves_direct_entrypoint_crash_deadline() {
        let mut retry = ConnectorStartRetry::default();
        assert_eq!(
            retry.admit_crash(1, Duration::ZERO, 0),
            Err(PluginError::ConnectorExited)
        );
        assert_eq!(
            retry.check("first bound configuration", Duration::from_millis(250)),
            Err(PluginError::ConnectorExited)
        );
        assert!(retry
            .check("first bound configuration", Duration::from_secs(1))
            .is_ok());
    }

    #[test]
    fn late_crash_admission_charges_once_and_failed_replacement_spends_next_attempt() {
        let mut retry = ConnectorStartRetry::default();
        retry.check("a", Duration::ZERO).unwrap();
        let before = retry.observed_crash_generation();
        assert_eq!(
            retry.admit_crash(1, Duration::ZERO, 0),
            Err(PluginError::ConnectorExited)
        );
        assert_ne!(retry.observed_crash_generation(), before);
        assert_eq!(
            retry.admit_crash(1, Duration::from_millis(999), 0),
            Err(PluginError::ConnectorExited)
        );
        retry.admit_crash(1, Duration::from_secs(1), 0).unwrap();
        // A replacement bootstrap exits after admission. No new owned parent
        // generation was observed, so this separate failure consumes attempt 2.
        let before = retry.observed_crash_generation();
        retry.failed(PluginError::ConnectorExited, Duration::from_secs(1), 0);
        assert_eq!(retry.observed_crash_generation(), before);
        assert!(retry.check("a", Duration::from_millis(2999)).is_err());
        assert!(retry.check("a", Duration::from_secs(3)).is_ok());
    }

    #[test]
    fn crash_rebuilds_are_capped_across_success_and_configuration_changes() {
        let mut retry = ConnectorStartRetry::default();
        let mut now = Duration::ZERO;
        for (generation, delay) in [(1, 1), (2, 2), (3, 4), (4, 8), (5, 30)] {
            assert!(retry.check("a", now).is_ok());
            retry.observe_crash(generation, now, 0);
            assert_eq!(retry.check("a", now), Err(PluginError::ConnectorExited));
            // Reobserving the same dead handle must not spend another attempt.
            retry.observe_crash(generation, now, 0);
            assert!(retry
                .check(
                    "a",
                    now + Duration::from_secs(delay) - Duration::from_millis(1)
                )
                .is_err());
            now += Duration::from_secs(delay);
            assert!(retry.check("a", now).is_ok());
            retry.ready(now);
            now += Duration::from_secs(10);
        }
        retry.observe_crash(6, now, 0);
        assert_eq!(
            retry.check("a", now + Duration::from_secs(1000)),
            Err(PluginError::ConnectorExited)
        );
        assert_eq!(
            retry.check("changed configuration", now + Duration::from_secs(1000)),
            Err(PluginError::ConnectorExited)
        );
        // An explicitly admitted successful recovery can reuse its healthy
        // resource; it does not buy another automatic crash rebuild.
        retry.ready(now);
        assert!(retry.check("changed configuration", now).is_ok());
        retry.observe_crash(7, now, 0);
        assert_eq!(
            retry.check("changed configuration", now),
            Err(PluginError::ConnectorExited)
        );
        // Only explicit retry/new Host lifetime creates a fresh budget.
        assert!(ConnectorStartRetry::default().check("a", now).is_ok());
    }

    #[test]
    fn admission_backoff_has_jitter_and_never_retries_unknown_or_trust_failures() {
        let mut retry = ConnectorStartRetry::default();
        let mut now = Duration::ZERO;
        retry.check("a", now).unwrap();
        for delay in [4, 8, 16, 24, 24] {
            retry.failed(PluginError::PluginBusy, now, -200);
            assert_eq!(retry.check("a", now), Err(PluginError::PluginBusy));
            now += Duration::from_secs(delay);
            assert!(retry.check("a", now).is_ok());
        }
        for error in [
            PluginError::ResultUnknown,
            PluginError::Tampered,
            PluginError::MissingSecret,
        ] {
            retry.failed(error, now, 200);
            assert_eq!(
                retry.check("a", now + Duration::from_secs(10000)),
                Err(error)
            );
            assert!(retry.check("new revision", now).is_ok());
            retry.check("a", now).unwrap();
        }
    }

    #[test]
    fn software_probes_resume_after_deadline_without_exposing_a_contract_failure() {
        let mut retry = ConnectorStartRetry::default();
        retry.check("a", Duration::ZERO).unwrap();
        retry.software_unavailable(Duration::ZERO, 200, false);
        retry.failed(PluginError::InvalidContract, Duration::ZERO, 0);
        assert_eq!(retry.error(), None);
        assert!(retry.software_pending());
        assert!(!retry.unsupported_software());
        assert!(retry.check("a", Duration::from_millis(5999)).is_err());
        assert!(retry.check("a", Duration::from_secs(6)).is_ok());
        retry.ready(Duration::from_secs(6));
        assert!(!retry.software_pending());
        assert_eq!(retry.error(), None);
        retry.software_unavailable(Duration::from_secs(6), 0, true);
        assert!(retry.unsupported_software());
        assert_eq!(retry.error(), None);
    }
}
