//! Shared owned-process transport. Execution observations are local, not a wire schema.

use super::{
    process::{attach_process_tree, provider_command},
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
    process::{Child, ChildStdout},
    task::JoinHandle,
};

pub const STATUS_FRAME_LIMIT: usize = 16 * 1024;
const STARTUP_LIMIT: usize = 64 * 1024;
const STATUS_FRESHNESS: Duration = Duration::from_secs(5);

/// Production maintenance admission is owned by Agent; no local count can replace it.
pub(crate) fn require_resource_maintenance() -> Result<(), PluginError> {
    Err(PluginError::UnsupportedOperation)
}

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

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ExecutionState {
    Idle,
    Running,
    Unknown,
    Draining,
    Unverifiable,
}

/// Safe in-memory observation, deliberately neither Serialize nor a Provider wire DTO.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ProviderExecutionViewV1 {
    pub generation: u64,
    pub sequence: u64,
    pub state: ExecutionState,
}

/// Package owner decodes its authoritative signed lifecycle contract into this local projection.
pub trait ProviderStatusDecoder: Send + Sync + 'static {
    fn decode(&self, frame: &[u8]) -> Result<ProviderExecutionViewV1, PluginError>;
}

pub async fn read_bounded_frame<R: AsyncBufRead + Unpin>(
    reader: &mut R,
    limit: usize,
) -> Result<Vec<u8>, PluginError> {
    if limit == 0 || limit > STARTUP_LIMIT {
        return Err(PluginError::InvalidContract);
    }
    let mut frame = Vec::new();
    let length = reader
        .take((limit + 1) as u64)
        .read_until(b'\n', &mut frame)
        .await
        .map_err(|_| PluginError::ProviderExited)?;
    if length == 0 || length > limit || frame.last() != Some(&b'\n') {
        return Err(PluginError::ProviderExited);
    }
    Ok(frame)
}

pub struct StatusObservation {
    view: ProviderExecutionViewV1,
    observed_at: Option<std::time::Instant>,
    failed: bool,
}

impl StatusObservation {
    pub fn new(generation: u64) -> Self {
        Self {
            view: ProviderExecutionViewV1 {
                generation,
                sequence: 0,
                state: ExecutionState::Unknown,
            },
            observed_at: None,
            failed: false,
        }
    }
    pub fn accept(&mut self, value: ProviderExecutionViewV1) -> Result<(), PluginError> {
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
        self.failed = true;
        self.view.state = ExecutionState::Unverifiable;
    }
    pub fn view(&self, freshness: Duration) -> ProviderExecutionViewV1 {
        let mut view = self.view;
        if self
            .observed_at
            .is_some_and(|time| time.elapsed() >= freshness)
        {
            view.state = ExecutionState::Unverifiable;
        }
        view
    }
}

/// One reader continues from the buffered ready frame; each status frame has its own limit.
pub async fn consume_provider_status<R: AsyncBufRead + Unpin>(
    mut reader: R,
    observation: Arc<Mutex<StatusObservation>>,
    decoder: Option<Arc<dyn ProviderStatusDecoder>>,
) {
    let _guard = StatusReaderGuard(observation.clone());
    loop {
        let frame = tokio::time::timeout(
            STATUS_FRESHNESS,
            read_bounded_frame(&mut reader, STATUS_FRAME_LIMIT),
        )
        .await;
        let value = match (frame, decoder.as_ref()) {
            (Ok(Ok(frame)), Some(decoder)) => decoder.decode(&frame),
            _ => Err(PluginError::InvalidContract),
        };
        let Ok(mut state) = observation.lock() else {
            return;
        };
        match value {
            Ok(value) if state.accept(value).is_ok() => {}
            _ => {
                state.invalidate();
                return;
            }
        }
    }
}

struct StatusReaderGuard(Arc<Mutex<StatusObservation>>);

impl Drop for StatusReaderGuard {
    fn drop(&mut self) {
        if let Ok(mut state) = self.0.lock() {
            state.invalidate();
        }
    }
}

pub(crate) struct ManagedProviderProcess {
    child: Child,
    _tree: ProcessTreeGuard,
    stdout: Option<BufReader<ChildStdout>>,
    observation: Arc<Mutex<StatusObservation>>,
    reader_task: Option<JoinHandle<()>>,
}

impl ManagedProviderProcess {
    pub async fn start(
        executable: &Path,
        directory: &Path,
        module: &str,
        envelope: &[u8],
        generation: u64,
        timeout: Duration,
    ) -> Result<(Self, Vec<u8>), PluginError> {
        if envelope.is_empty() || envelope.len() > STARTUP_LIMIT || timeout.is_zero() {
            return Err(PluginError::InvalidContract);
        }
        let mut command = provider_command(executable, directory, module)?;
        let mut child = command
            .spawn()
            .map_err(|_| PluginError::ProviderStartFailed)?;
        let tree = attach_process_tree(child.id().ok_or(PluginError::ProviderStartFailed)?)?;
        let mut stdin = child.stdin.take().ok_or(PluginError::ProviderStartFailed)?;
        let deadline = tokio::time::Instant::now() + timeout;
        tokio::time::timeout_at(deadline, async {
            stdin.write_all(envelope).await?;
            stdin.shutdown().await
        })
        .await
        .map_err(|_| PluginError::ProviderStartFailed)?
        .map_err(|_| PluginError::ProviderStartFailed)?;
        drop(stdin);
        let stdout = child
            .stdout
            .take()
            .ok_or(PluginError::ProviderStartFailed)?;
        let mut stdout = BufReader::new(stdout);
        let ready =
            tokio::time::timeout_at(deadline, read_bounded_frame(&mut stdout, STARTUP_LIMIT))
                .await
                .map_err(|_| PluginError::ProviderStartFailed)?
                .map_err(|_| PluginError::ProviderStartFailed)?;
        let process = Self {
            child,
            _tree: tree,
            stdout: Some(stdout),
            observation: Arc::new(Mutex::new(StatusObservation::new(generation))),
            reader_task: None,
        };
        Ok((process, ready))
    }

    pub fn observe(&mut self, decoder: Option<Arc<dyn ProviderStatusDecoder>>) {
        let Some(reader) = self.stdout.take() else {
            return;
        };
        let observation = self.observation.clone();
        self.reader_task = Some(tokio::spawn(consume_provider_status(
            reader,
            observation,
            decoder,
        )));
    }
    pub fn is_running(&mut self) -> Result<bool, PluginError> {
        self.child
            .try_wait()
            .map(|value| value.is_none())
            .map_err(|_| PluginError::ProviderExited)
    }
    pub fn mark_unverifiable(&self) {
        if let Ok(mut state) = self.observation.lock() {
            state.invalidate();
        }
    }
    pub async fn stop(mut self, timeout: Duration) -> Result<(), PluginError> {
        if !self.is_running()? {
            return Ok(());
        }
        self.child
            .start_kill()
            .map_err(|_| PluginError::ProviderExited)?;
        tokio::time::timeout(timeout, self.child.wait())
            .await
            .map_err(|_| PluginError::ProviderExited)?
            .map_err(|_| PluginError::ProviderExited)?;
        Ok(())
    }
}

impl Drop for ManagedProviderProcess {
    fn drop(&mut self) {
        if let Some(task) = self.reader_task.take() {
            task.abort();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn third_internal_fixture_uses_shared_owned_process_and_issued_typed_schemas() {
        let source = Path::new(env!("CARGO_MANIFEST_DIR"))
            .ancestors()
            .nth(4)
            .unwrap()
            .join("opendesign-plugins/tests/fixtures/fixture-engineering/provider");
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
        let envelope = serde_json::json!({
            "schemaVersion":2,"mode":"execution","connectorInstanceId":connector,
            "generation":1,"bind":{"host":"127.0.0.1","port":port,"path":"/mcp"},
            "bearerToken":"internal-fixture-only-bearer-0123456789abcdef",
            "providerBuildId":identity["providerBuildId"],
            "data":{"stateDirectory":state.to_str().unwrap()},
            "software":{"safeIdentity":"si_fixture","build":"synthetic-1"}
        });
        let schema: serde_json::Value = serde_json::from_slice(
            &std::fs::read(staged.join("startup-envelope.schema.json")).unwrap(),
        )
        .unwrap();
        super::super::manifest::validate_configuration(&schema, &envelope).unwrap();
        let mut bytes = zeroize::Zeroizing::new(serde_json::to_vec(&envelope).unwrap());
        let (mut process, ready) = ManagedProviderProcess::start(
            &staged.join("runtime/python/python.exe"),
            &staged,
            "fixture_engineering.managed_bootstrap",
            &bytes,
            1,
            Duration::from_secs(30),
        )
        .await
        .unwrap();
        use zeroize::Zeroize;
        bytes.zeroize();
        let ready: serde_json::Value = serde_json::from_slice(&ready).unwrap();
        let schema: serde_json::Value =
            serde_json::from_slice(&std::fs::read(staged.join("lifecycle.schema.json")).unwrap())
                .unwrap();
        super::super::manifest::validate_configuration(&schema, &ready).unwrap();
        assert_eq!(
            ready,
            serde_json::json!({
                "schemaVersion":2,"kind":"ready","mode":"execution",
                "connectorInstanceId":connector,"generation":1,
                "providerBuildId":identity["providerBuildId"],"port":port,
            })
        );
        assert!(process.is_running().unwrap());
        process.observe(None);
        assert_eq!(
            process
                .observation
                .lock()
                .unwrap()
                .view(STATUS_FRESHNESS)
                .state,
            ExecutionState::Unknown
        );
        assert_eq!(std::fs::read_dir(&state).unwrap().count(), 0);
        process.stop(Duration::from_secs(5)).await.unwrap();
    }
}
