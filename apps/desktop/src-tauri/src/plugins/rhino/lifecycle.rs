//! Single-generation Rhino Provider lifecycle policy.
//!
//! This state machine is deliberately independent of a Rhino document, workspace, or process
//! launch mechanism. The manager feeds it verified release/admission evidence and performs the
//! returned actions outside the lock.

use std::{path::PathBuf, sync::Mutex, time::Duration};

use serde::{Deserialize, Serialize};
use zeroize::{Zeroize, Zeroizing};

use crate::plugins::host::{
    runtime::ManagedProviderProcess,
    types::{valid_connector_id, valid_digest, PluginError, MAX_REVISION},
};

use super::{
    bridge_control::BridgeSession,
    state::{InstallationStateV1, ReleaseIdentityV1, SoftwareStateV1},
};

const MAX_STARTUP_BYTES: usize = 65_536;
const PROVIDER_READY_TIMEOUT: Duration = Duration::from_secs(30);
const PROVIDER_STOP_TIMEOUT: Duration = Duration::from_secs(5);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LifecyclePhase {
    WaitingForRhino,
    ActivationPending,
    RepairRequired,
    Connecting,
    StartingProvider,
    DiscoveringTools,
    Ready,
    ProviderExited,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct LifecycleAdmission {
    pub software: SoftwareStateV1,
    pub installation: InstallationStateV1,
    pub agent_credential_available: bool,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AuthenticatedBridge {
    /// SHA-256 of the signed outer release archive used to authenticate this Bridge.
    pub release_digest: String,
    pub generation: u64,
    pub port: u16,
    pub capability_digest: String,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LifecycleAction {
    StartProvider { generation: u64 },
    RepublishSnapshot { generation: u64 },
    RevokeAndStopProvider { generation: u64 },
    NoActiveProvider,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ProviderRecovery {
    RestartOnce,
    AwaitExplicitRetry,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ProviderFailure {
    pub recovery: ProviderRecovery,
    pub revoke_agent_attachment: bool,
    pub result_unknown: bool,
    pub replay_request: bool,
}

struct LifecycleState {
    phase: LifecyclePhase,
    release: Option<ReleaseIdentityV1>,
    admission: LifecycleAdmission,
    last_generation: u64,
    active_generation: Option<u64>,
    crash_count: u8,
    manually_stopped: bool,
}

/// Owns the admission transitions for the one Rhino Bridge/Provider/Agent generation.
///
/// Methods only hold this standard mutex for a synchronous state transition; callers must carry
/// the resulting action out to async process and Agent operations after the guard has been dropped.
pub struct RhinoLifecycle {
    state: Mutex<LifecycleState>,
}

impl RhinoLifecycle {
    pub fn new(release: Option<ReleaseIdentityV1>, admission: LifecycleAdmission) -> Self {
        let phase = phase_for(admission.installation);
        Self {
            state: Mutex::new(LifecycleState {
                phase,
                release,
                admission,
                last_generation: 0,
                active_generation: None,
                crash_count: 0,
                manually_stopped: false,
            }),
        }
    }

    pub fn phase(&self) -> LifecyclePhase {
        self.state
            .lock()
            .map(|state| state.phase)
            .unwrap_or(LifecyclePhase::RepairRequired)
    }

    /// Returns whether the user has explicitly stopped reconnect attempts.
    ///
    /// The Host listener uses this as a persistent gate. A one-shot notification can wake a
    /// listener that is already waiting, but it cannot prevent that listener from immediately
    /// starting another connection attempt after the notification has been consumed.
    pub fn manually_stopped(&self) -> bool {
        self.state
            .lock()
            .map(|state| state.manually_stopped)
            .unwrap_or(true)
    }

    pub fn begin_connect(&self) -> Result<LifecyclePhase, PluginError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        validate_admission(state.admission, state.release.as_ref())?;
        if state.phase == LifecyclePhase::ProviderExited
            || state.manually_stopped
            || state.active_generation.is_some()
        {
            return Err(PluginError::ProviderExited);
        }
        state.phase = LifecyclePhase::Connecting;
        Ok(state.phase)
    }

    /// Bridge leases advance independently of committed MCP resource generations.
    /// The single control-pipe listener authenticates the returned candidate.
    pub fn next_bridge_generation(&self, resource_candidate: u64) -> Result<u64, PluginError> {
        let state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let next = state
            .last_generation
            .checked_add(1)
            .map(|next| next.max(resource_candidate))
            .filter(|next| *next > 0 && *next <= crate::plugins::host::types::MAX_REVISION)
            .ok_or(PluginError::InvalidContract)?;
        Ok(next)
    }

    /// Records a Bridge session only after the Windows control-pipe authenticator has validated
    /// its process, registration, signed release, and ready frame.
    pub fn authenticate_bridge(
        &self,
        bridge: AuthenticatedBridge,
    ) -> Result<LifecycleAction, PluginError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        validate_admission(state.admission, state.release.as_ref())?;
        let release = state
            .release
            .as_ref()
            .ok_or(PluginError::AttachmentRejected)?;
        if state.phase != LifecyclePhase::Connecting
            || state.active_generation.is_some()
            || bridge.generation == 0
            || bridge.generation <= state.last_generation
            || bridge.port < 1024
            || bridge.release_digest != release.sha256
            || !valid_digest(&bridge.capability_digest)
        {
            return Err(PluginError::AttachmentRejected);
        }
        state.last_generation = bridge.generation;
        state.active_generation = Some(bridge.generation);
        state.phase = LifecyclePhase::StartingProvider;
        Ok(LifecycleAction::StartProvider {
            generation: bridge.generation,
        })
    }

    pub fn provider_ready(&self, generation: u64) -> Result<LifecyclePhase, PluginError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if state.active_generation != Some(generation)
            || state.phase != LifecyclePhase::StartingProvider
        {
            return Err(PluginError::AttachmentRejected);
        }
        state.phase = LifecyclePhase::DiscoveringTools;
        Ok(state.phase)
    }

    pub(crate) fn accepts_provider_commit(&self, generation: u64) -> Result<bool, PluginError> {
        let state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        Ok(state.active_generation == Some(generation)
            && state.phase == LifecyclePhase::DiscoveringTools)
    }

    /// A synchronous commit fence for the existing authenticated native lease.
    /// The callback must not await or re-enter this lifecycle owner.
    pub fn with_authenticated_bridge<T>(
        &self,
        generation: u64,
        commit: impl FnOnce() -> Result<T, PluginError>,
    ) -> Result<T, PluginError> {
        let state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if state.active_generation != Some(generation)
            || !matches!(
                state.phase,
                LifecyclePhase::StartingProvider
                    | LifecyclePhase::DiscoveringTools
                    | LifecyclePhase::Ready
            )
        {
            return Err(PluginError::AttachmentRejected);
        }
        commit()
    }

    pub fn authenticated_bridge_generation(&self) -> Result<Option<u64>, PluginError> {
        let state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        Ok(state.active_generation.filter(|_| {
            matches!(
                state.phase,
                LifecyclePhase::StartingProvider
                    | LifecyclePhase::DiscoveringTools
                    | LifecyclePhase::Ready
            )
        }))
    }

    pub fn agent_discovered(&self, generation: u64) -> Result<LifecyclePhase, PluginError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if state.active_generation != Some(generation)
            || !matches!(
                state.phase,
                LifecyclePhase::DiscoveringTools | LifecyclePhase::Ready
            )
        {
            return Err(PluginError::AttachmentRejected);
        }
        state.phase = LifecyclePhase::Ready;
        Ok(state.phase)
    }

    /// The Bridge and Provider remain healthy while Agent attachment is unavailable. Keep the
    /// generation alive so a later Agent snapshot can rediscover it without reconnecting Rhino.
    pub fn agent_detached(&self, generation: u64) -> Result<LifecyclePhase, PluginError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if state.active_generation != Some(generation)
            || !matches!(
                state.phase,
                LifecyclePhase::DiscoveringTools | LifecyclePhase::Ready
            )
        {
            return Err(PluginError::AttachmentRejected);
        }
        state.phase = LifecyclePhase::DiscoveringTools;
        Ok(state.phase)
    }

    /// An Agent process restart does not invalidate a healthy Bridge or Provider generation.
    pub fn agent_restarted(&self) -> Result<LifecycleAction, PluginError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if !state.admission.agent_credential_available {
            return Err(PluginError::AgentUnavailable);
        }
        let generation = state
            .active_generation
            .ok_or(PluginError::AttachmentRejected)?;
        if !matches!(
            state.phase,
            LifecyclePhase::Ready | LifecyclePhase::DiscoveringTools
        ) {
            return Err(PluginError::AttachmentRejected);
        }
        state.phase = LifecyclePhase::DiscoveringTools;
        Ok(LifecycleAction::RepublishSnapshot { generation })
    }

    pub fn update_admission(
        &self,
        admission: LifecycleAdmission,
    ) -> Result<LifecycleAction, PluginError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        state.admission = admission;
        if admission.software != SoftwareStateV1::Compatible
            || matches!(
                admission.installation,
                InstallationStateV1::NotInstalled | InstallationStateV1::RepairRequired
            )
        {
            let action = state
                .active_generation
                .take()
                .map_or(LifecycleAction::NoActiveProvider, |generation| {
                    LifecycleAction::RevokeAndStopProvider { generation }
                });
            state.phase = phase_for(admission.installation);
            return Ok(action);
        }
        if state.active_generation.is_none() && state.phase != LifecyclePhase::ProviderExited {
            state.phase = phase_for(admission.installation);
        }
        Ok(LifecycleAction::NoActiveProvider)
    }

    /// A loss after dispatch is indeterminate, never an automatic retry signal. Clearing the
    /// generation forces the Rhino Bridge to reconnect and receive fresh, independently generated
    /// tokens before the one permitted recovery start.
    pub fn provider_failed(
        &self,
        generation: u64,
        request_may_have_been_dispatched: bool,
    ) -> Result<ProviderFailure, PluginError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if state.active_generation != Some(generation) {
            return Err(PluginError::AttachmentRejected);
        }
        state.active_generation = None;
        let recovery = if state.crash_count == 0 {
            state.crash_count = 1;
            state.phase = LifecyclePhase::Connecting;
            ProviderRecovery::RestartOnce
        } else {
            state.phase = LifecyclePhase::ProviderExited;
            ProviderRecovery::AwaitExplicitRetry
        };
        Ok(ProviderFailure {
            recovery,
            revoke_agent_attachment: true,
            result_unknown: request_may_have_been_dispatched,
            replay_request: false,
        })
    }

    pub fn bridge_disconnected(&self, generation: u64) -> Result<LifecycleAction, PluginError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if state.active_generation != Some(generation) {
            return Err(PluginError::AttachmentRejected);
        }
        state.active_generation = None;
        if state.phase != LifecyclePhase::ProviderExited {
            state.phase = phase_for(state.admission.installation);
        }
        Ok(LifecycleAction::RevokeAndStopProvider { generation })
    }

    pub fn retry_plugin(&self) -> Result<LifecyclePhase, PluginError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if state.phase != LifecyclePhase::ProviderExited && !state.manually_stopped {
            return Err(PluginError::InvalidContract);
        }
        validate_admission(state.admission, state.release.as_ref())?;
        state.crash_count = 0;
        state.manually_stopped = false;
        state.phase = LifecyclePhase::Connecting;
        Ok(state.phase)
    }

    pub fn stop_by_user(&self) -> Result<LifecycleAction, PluginError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let action = state
            .active_generation
            .take()
            .map_or(LifecycleAction::NoActiveProvider, |generation| {
                LifecycleAction::RevokeAndStopProvider { generation }
            });
        state.manually_stopped = true;
        state.phase = LifecyclePhase::WaitingForRhino;
        Ok(action)
    }

    /// Update/uninstall invalidates the current generation before the package transaction moves
    /// on. The caller must publish removal and stop the process before returning to the UI.
    pub fn replace_release(
        &self,
        release: Option<ReleaseIdentityV1>,
        installation: InstallationStateV1,
    ) -> Result<LifecycleAction, PluginError> {
        if release.as_ref().is_some_and(|value| {
            value.package_id != "rhino"
                || !valid_digest(&value.sha256)
                || !value.version.pre.is_empty()
                || !value.version.build.is_empty()
        }) {
            return Err(PluginError::InvalidContract);
        }
        let mut state = self
            .state
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let release_changed = state.release != release;
        let installation_changed = state.admission.installation != installation;
        if !release_changed && !installation_changed {
            return Ok(LifecycleAction::NoActiveProvider);
        }
        let reactivation_pending = installation == InstallationStateV1::ActivationPending
            && state.admission.installation == InstallationStateV1::Installed;
        let invalidates_active = release_changed
            || reactivation_pending
            || matches!(
                installation,
                InstallationStateV1::NotInstalled | InstallationStateV1::RepairRequired
            );
        let action = if invalidates_active {
            state
                .active_generation
                .take()
                .map_or(LifecycleAction::NoActiveProvider, |generation| {
                    LifecycleAction::RevokeAndStopProvider { generation }
                })
        } else {
            LifecycleAction::NoActiveProvider
        };
        if release_changed || installation == InstallationStateV1::ActivationPending {
            state.manually_stopped = false;
        }
        state.release = release;
        state.admission.installation = installation;
        if release_changed {
            state.crash_count = 0;
        }
        if state.active_generation.is_none() {
            state.phase = phase_for(installation);
        }
        Ok(action)
    }
}

fn validate_admission(
    admission: LifecycleAdmission,
    release: Option<&ReleaseIdentityV1>,
) -> Result<(), PluginError> {
    let installable = matches!(
        admission.installation,
        InstallationStateV1::Installed | InstallationStateV1::ActivationPending
    );
    if admission.software != SoftwareStateV1::Compatible
        || !installable
        || !admission.agent_credential_available
        || release.is_none()
    {
        return Err(
            if admission.software != SoftwareStateV1::Compatible
                || !installable
                || release.is_none()
            {
                PluginError::AttachmentRejected
            } else {
                PluginError::AgentUnavailable
            },
        );
    }
    Ok(())
}

fn phase_for(installation: InstallationStateV1) -> LifecyclePhase {
    match installation {
        InstallationStateV1::ActivationPending => LifecyclePhase::ActivationPending,
        InstallationStateV1::RepairRequired => LifecyclePhase::RepairRequired,
        InstallationStateV1::NotInstalled | InstallationStateV1::Installed => {
            LifecyclePhase::WaitingForRhino
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn user_stop_stays_stopped_until_explicit_retry() {
        let lifecycle = RhinoLifecycle::new(
            Some(ReleaseIdentityV1 {
                package_id: "rhino".into(),
                version: semver::Version::new(0, 1, 0),
                sha256: format!("sha256:{}", "a".repeat(64)),
            }),
            LifecycleAdmission {
                software: SoftwareStateV1::Compatible,
                installation: InstallationStateV1::Installed,
                agent_credential_available: true,
            },
        );

        assert!(!lifecycle.manually_stopped());
        lifecycle.stop_by_user().expect("stop lifecycle");
        assert!(lifecycle.manually_stopped());
        lifecycle.retry_plugin().expect("retry lifecycle");
        assert!(!lifecycle.manually_stopped());
    }
}

/// Fixed launch contract for the independently managed Rhino Provider.
#[derive(Clone)]
pub struct ProviderLaunchV1 {
    pub executable: PathBuf,
    pub working_directory: PathBuf,
    pub contract_root: PathBuf,
    pub connector_instance_id: String,
    pub release_version: String,
    pub provider_build_id: String,
    pub generation: u64,
    pub provider_port: u16,
}

#[derive(Clone, Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ProviderReadyV1 {
    pub schema_version: u32,
    pub kind: String,
    pub package_id: String,
    pub connector_instance_id: String,
    pub generation: u64,
    pub provider_build_id: String,
    pub port: u16,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct StartupEnvelope<'a> {
    schema_version: u32,
    package_id: &'static str,
    release_version: &'a str,
    provider_build_id: &'a str,
    connector_instance_id: &'a str,
    generation: u64,
    mcp: McpEndpoint<'a>,
    bridge: BridgeEndpoint<'a>,
    contract_root: String,
    request_timeout_ms: u32,
}

#[derive(Serialize)]
struct McpEndpoint<'a> {
    host: &'static str,
    port: u16,
    path: &'static str,
    #[serde(rename = "bearerToken")]
    bearer_token: &'a str,
}

#[derive(Serialize)]
struct BridgeEndpoint<'a> {
    host: &'static str,
    port: u16,
    token: &'a str,
}

pub struct ProviderProcess {
    runtime: ManagedProviderProcess,
    pub ready: ProviderReadyV1,
}

impl ProviderProcess {
    pub async fn start<P>(
        launch: &ProviderLaunchV1,
        bridge: &BridgeSession<P>,
    ) -> Result<Self, PluginError> {
        validate_provider_launch(launch, bridge)?;
        let mut envelope = Zeroizing::new(
            serde_json::to_vec(&StartupEnvelope {
                schema_version: 1,
                package_id: "rhino",
                release_version: &launch.release_version,
                provider_build_id: &launch.provider_build_id,
                connector_instance_id: &launch.connector_instance_id,
                generation: launch.generation,
                mcp: McpEndpoint {
                    host: "127.0.0.1",
                    port: launch.provider_port,
                    path: "/mcp",
                    bearer_token: bridge.provider_token(),
                },
                bridge: BridgeEndpoint {
                    host: "127.0.0.1",
                    port: bridge.port(),
                    token: bridge.bridge_token(),
                },
                contract_root: launch
                    .contract_root
                    .to_str()
                    .ok_or(PluginError::InvalidContract)?
                    .to_owned(),
                request_timeout_ms: 30_000,
            })
            .map_err(|_| PluginError::InvalidContract)?,
        );
        if envelope.len() > MAX_STARTUP_BYTES {
            envelope.zeroize();
            return Err(PluginError::InvalidContract);
        }
        let started = ManagedProviderProcess::start(
            &launch.executable,
            &launch.working_directory,
            "rhino_mcp.managed_bootstrap",
            &envelope,
            launch.generation,
            PROVIDER_READY_TIMEOUT,
        )
        .await;
        envelope.zeroize();
        let (mut runtime, line) = started?;
        let ready: ProviderReadyV1 =
            serde_json::from_slice(&line).map_err(|_| PluginError::ProviderStartFailed)?;
        if ready.schema_version != 1
            || ready.kind != "ready"
            || ready.package_id != "rhino"
            || ready.connector_instance_id != launch.connector_instance_id
            || ready.generation != launch.generation
            || ready.provider_build_id != launch.provider_build_id
            || ready.port != launch.provider_port
            || !runtime.is_running()?
        {
            return Err(PluginError::ProviderStartFailed);
        }
        runtime.observe(None);
        Ok(Self { runtime, ready })
    }

    pub async fn is_running(&mut self) -> Result<bool, PluginError> {
        self.runtime.is_running()
    }

    pub async fn stop(self) -> Result<(), PluginError> {
        self.runtime.stop(PROVIDER_STOP_TIMEOUT).await
    }
}

fn validate_provider_launch<P>(
    launch: &ProviderLaunchV1,
    bridge: &BridgeSession<P>,
) -> Result<(), PluginError> {
    let version = semver::Version::parse(&launch.release_version)
        .map_err(|_| PluginError::InvalidContract)?;
    if !launch.executable.is_absolute()
        || !launch.working_directory.is_absolute()
        || !launch.contract_root.is_absolute()
        || !valid_connector_id(&launch.connector_instance_id)
        || launch.generation == 0
        || launch.generation > MAX_REVISION
        || launch.generation != bridge.generation()
        || launch.provider_port < 1024
        || launch.provider_port == bridge.port()
        || !valid_digest(&launch.provider_build_id)
        || !version.pre.is_empty()
        || !version.build.is_empty()
    {
        return Err(PluginError::InvalidContract);
    }
    Ok(())
}
