use std::{
    collections::{BTreeMap, BTreeSet, VecDeque},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, AtomicU64, Ordering},
        Arc, Mutex as StdMutex, RwLock,
    },
    time::{SystemTime, UNIX_EPOCH},
};

use schemars::JsonSchema;
use semver::Version;
use serde::{Deserialize, Serialize};
use tokio::sync::Mutex;
use zeroize::Zeroize;
use zeroize::Zeroizing;

use super::operation::OperationRegistry;
use super::presentation::{presentation_for, PluginPresentationV1};
use super::{
    dlubal_rfem::{self, secrets::SecretValue},
    host::{
        agent_connection::{AgentPluginClient, LeaseRenewal},
        catalog::CatalogV1,
        download,
        installer::{InstallOperationContext, Installer},
        trust::PublisherTrust,
        types::{Compatibility, PluginError, SoftwareIdentityV1},
    },
    rhino::{
        bridge_control::BridgeAdmissionState,
        lifecycle::{
            AuthenticatedBridge, LifecycleAction, LifecycleAdmission, LifecyclePhase,
            ProviderLaunchV1, ProviderProcess, ProviderRecovery, RhinoLifecycle,
        },
        state::{AttachmentStateV1, ConnectionStateV1, ReleaseIdentityV1, SoftwareStateV1},
    },
};

#[cfg(windows)]
use super::rhino::bridge_control::create_control_pipe_server;

const BUNDLED_CATALOG: &[u8] = include_bytes!("../../resources/plugins/catalog.v1.json");

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginViewV1 {
    pub schema_version: u32,
    pub package_id: String,
    pub display_name: String,
    pub presentation: PluginPresentationV1,
    #[schemars(with = "Option<String>")]
    pub plugin_version: Option<Version>,
    pub connector_instance_id: Option<String>,
    pub generation: Option<u64>,
    pub revision: u64,
    pub operation_id: Option<String>,
    pub error: Option<PluginError>,
    pub detail: PluginDetailV1,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum PluginSoftwareStateV1 {
    NotDetected,
    Compatible,
    Unsupported,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum PluginInstallationStateV1 {
    NotInstalled,
    ActivationPending,
    Installed,
    RepairRequired,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum PluginProcessStateV1 {
    Stopped,
    Starting,
    Running,
    Stopping,
    Failed,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum PluginAttachmentStateV1 {
    Detached,
    Discovering,
    Attached,
    Error,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct DetectedSoftwareV1 {
    pub identities: Vec<SoftwareIdentityV1>,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(
    tag = "kind",
    rename_all = "camelCase",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum PluginDetailV1 {
    DlubalRfem {
        software_state: PluginSoftwareStateV1,
        installation_state: PluginInstallationStateV1,
        process_state: PluginProcessStateV1,
        attachment_state: PluginAttachmentStateV1,
        credential_configured: bool,
        secret_revision: Option<u64>,
        detected_software: Option<DetectedSoftwareV1>,
    },
    Rhino {
        software_state: PluginSoftwareStateV1,
        installation_state: PluginInstallationStateV1,
        connection_state: super::rhino::state::ConnectionStateV1,
        provider_state: PluginProcessStateV1,
        attachment_state: PluginAttachmentStateV1,
        #[schemars(with = "Option<String>")]
        native_package_version: Option<Version>,
        activation_required: bool,
        ready: bool,
    },
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginOperationV1 {
    pub schema_version: u32,
    pub operation_id: String,
    pub state: String,
    pub error: Option<PluginError>,
}

pub use super::operation::{
    PluginOperationKindV2, PluginOperationStageV2, PluginOperationStateV2, PluginOperationV2,
    PluginOperationV3, PluginPackageIdV2,
};

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginLifecycleHintV1 {
    pub package_id: String,
    pub connector_instance_id: Option<String>,
    pub generation: Option<u64>,
    pub revision: u64,
    pub operation_id: Option<String>,
}

impl From<&PluginViewV1> for PluginLifecycleHintV1 {
    fn from(plugin: &PluginViewV1) -> Self {
        Self {
            package_id: plugin.package_id.clone(),
            connector_instance_id: plugin.connector_instance_id.clone(),
            generation: plugin.generation,
            revision: plugin.revision,
            operation_id: plugin.operation_id.clone(),
        }
    }
}

pub struct PluginManager {
    root: PathBuf,
    installer: Arc<Installer>,
    catalog: CatalogV1,
    market: Arc<super::host::marketplace::SharedMarketplace>,
    #[cfg(all(feature = "plugin-acceptance", debug_assertions))]
    acceptance: Option<Arc<super::acceptance::AcceptanceSource>>,
    trust: PublisherTrust,
    packages: PackageRegistry,
    mutation: Mutex<()>,
    snapshot_publish: Arc<Mutex<()>>,
    request_results: StdMutex<MutationRequestCache>,
    operations: OperationRegistry,
    operation_tasks: StdMutex<BTreeMap<String, tauri::async_runtime::JoinHandle<()>>>,
    runtime: StdMutex<BTreeMap<String, RuntimeState>>,
    owned_managed: StdMutex<BTreeMap<String, Arc<OwnedManagedResource>>>,
    cold_observations: StdMutex<BTreeMap<String, Arc<Mutex<ColdResourceObservation>>>>,
    failed_preparations: StdMutex<BTreeMap<String, Arc<Mutex<FailedPreparation>>>>,
    package_maintenance: StdMutex<BTreeMap<String, ResourceMaintenance>>,
    native_update_observation: StdMutex<Option<NativeUpdateObservation>>,
    unconfirmed_maintenance: StdMutex<BTreeMap<uuid::Uuid, MaintenanceAttempt>>,
    agent: tokio::sync::RwLock<Option<Arc<AgentPluginClient>>>,
    host_generation: String,
    agent_revision: AtomicU64,
    published_revision: AtomicU64,
    published_connectors: StdMutex<Vec<(String, u64)>>,
    // One in-process control request whose commit ACK may have been lost.
    // Never reconstruct its observations or reuse it as an engineering grant.
    pending_snapshot: StdMutex<Option<super::host::agent_contract_generated::HostSnapshotV2>>,
    skill_manager: StdMutex<std::sync::Weak<crate::skills::manager::SkillManager>>,
    reconciliation_started: AtomicBool,
    rhino_listener_started: AtomicBool,
    native_reconcile_attempt: StdMutex<Option<NativeReconcileAttempt>>,
    rhino_retry: tokio::sync::Notify,
    rhino_stop: tokio::sync::Notify,
    rhino_session_active: AtomicBool,
    #[cfg(test)]
    quiesce_attempts: AtomicU64,
    #[cfg(test)]
    final_install_clock: AtomicU64,
    rhino_session_changed: tokio::sync::Notify,
    rhino_force_stop: AtomicBool,
    rhino_listener: Mutex<Option<tauri::async_runtime::JoinHandle<()>>>,
    rhino_lifecycle: RhinoLifecycle,
    closed: AtomicBool,
    event_sink: RwLock<Option<LifecycleEventSink>>,
    operation_event_sink: RwLock<Option<OperationEventSink>>,
}

pub(crate) struct InstalledPluginSkill {
    pub package_id: String,
    pub package_version: String,
    pub skill: super::host::installer::InstalledSkillFiles,
}

type LifecycleEventSink = Arc<dyn Fn(PluginLifecycleHintV1) + Send + Sync>;
pub type OperationEventSink = Arc<dyn Fn(PluginOperationV3) + Send + Sync>;

const NATIVE_ADMISSION_RETRY_INTERVAL: std::time::Duration = std::time::Duration::from_secs(2);

struct NativeReconcileAttempt {
    key: (String, String, String),
    retry_at: Option<std::time::Instant>,
}

#[derive(Clone)]
struct ResourceMaintenance {
    agent: Arc<AgentPluginClient>,
    request: super::host::agent_contract_generated::MaintenanceRequestV1,
    decision: super::host::agent_contract_generated::MaintenanceDecisionV1,
    cold_observation: Option<Arc<Mutex<ColdResourceObservation>>>,
    verification_owner: Option<Arc<OwnedManagedResource>>,
    verification_completion:
        Arc<StdMutex<Option<super::host::agent_contract_generated::MaintenanceCompletionV1>>>,
}

// Only a private, data-only probe owns this handle. It never supplies a callable
// connector or a credential grant, and no fact survives the Host process.
struct ColdResourceObservation {
    native_lease_generation: Option<u64>,
    publication: Arc<Mutex<()>>,
    resource: serde_json::Value,
    generation: u64,
    candidate: Option<super::host::runtime::ManagedProviderProcess>,
    terminal: Option<super::host::runtime::ProviderExecutionViewV1>,
    maintenance_operation: Option<uuid::Uuid>,
    pending_completion: Option<ColdMaintenanceCompletion>,
}

#[derive(Clone)]
struct NativeUpdateObservation {
    operation_id: String,
    previous: super::host::installer::InstallationRecordV2,
    closed: bool,
}

#[derive(Clone)]
struct ColdMaintenanceCompletion {
    agent: Arc<AgentPluginClient>,
    request: super::host::agent_contract_generated::MaintenanceRequestV1,
    completion: super::host::agent_contract_generated::MaintenanceCompletionV1,
}

impl ColdMaintenanceCompletion {
    fn matches(
        &self,
        agent: &Arc<AgentPluginClient>,
        completion: &super::host::agent_contract_generated::MaintenanceCompletionV1,
    ) -> Result<bool, PluginError> {
        Ok(Arc::ptr_eq(&self.agent, agent)
            && super::host::agent_contract_validation::encode_private_control(&self.completion)?
                == super::host::agent_contract_validation::encode_private_control(completion)?)
    }
}

#[derive(Clone)]
struct MaintenanceAttempt {
    agent: Arc<AgentPluginClient>,
    request: super::host::agent_contract_generated::MaintenanceRequestV1,
    store_revision: u64,
    connector_instance_id: String,
    generation: u64,
}

struct FailedPreparation {
    maintenance: ResourceMaintenance,
    candidate: Option<super::host::runtime::ManagedProviderProcess>,
    original_generation: u64,
    spawn_attempted: bool,
}

struct OwnedManagedResource {
    process: Mutex<Option<super::host::runtime::ManagedProviderProcess>>,
    descriptor: super::host::agent_contract_generated::ConnectorDescriptorV2,
    verified: StdMutex<Option<VerifiedConnection>>,
    diagnostic_status: StdMutex<Option<super::host::types::PluginConnectionStateV1>>,
    attached_revision: AtomicU64,
    connection_publication_revision: AtomicU64,
    terminal: StdMutex<Option<TerminalResource>>,
    retired: StdMutex<Vec<TerminalResource>>,
    native_lease_generation: Option<u64>,
}

// An ephemeral private bootstrap value, constructed only from the authenticated lease.
// It is never a configuration field, descriptor, public DTO or persistent secret owner.
struct NativeProviderContext {
    execution_credential_exported: AtomicBool,
    previous_session_state: super::rhino::bridge_control::PreviousSessionStateV2,
    generation: u64,
    port: u16,
    token: Zeroizing<String>,
    provider_build_id: String,
    contract_digest: String,
}

impl NativeProviderContext {
    fn from_session<P>(
        record: &super::host::installer::InstallationRecordV2,
        session: &super::rhino::bridge_control::BridgeSession<P>,
    ) -> Result<Self, PluginError> {
        let native = record
            .release
            .native
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        if record.release.provider_build_id != session.provider_build_id()
            || native.contract_digest != session.contract_digest()
            || native.capability_digest.as_deref() != Some(session.capability_digest())
        {
            return Err(PluginError::AttachmentRejected);
        }
        Ok(Self {
            execution_credential_exported: AtomicBool::new(false),
            previous_session_state: session.previous_session_state(),
            generation: session.generation(),
            port: session.port(),
            token: Zeroizing::new(session.bridge_token().to_owned()),
            provider_build_id: session.provider_build_id().to_owned(),
            contract_digest: session.contract_digest().to_owned(),
        })
    }

    fn private_value(&self) -> serde_json::Value {
        serde_json::json!({"host":"127.0.0.1","port":self.port,"token":self.token.as_str(),
            "generation":self.generation,"providerBuildId":self.provider_build_id,
            "contractDigest":self.contract_digest})
    }
}

#[derive(Clone)]
struct TerminalResource {
    descriptor: super::host::agent_contract_generated::ConnectorDescriptorV2,
    view: super::host::runtime::ProviderExecutionViewV1,
    operation_id: uuid::Uuid,
}

struct VerifiedConnection {
    generation: u64,
    configuration_revision: u64,
    resource_revision: u64,
    secret_revision: u64,
}

impl VerifiedConnection {
    fn matches_descriptor(&self, descriptor: &serde_json::Value) -> bool {
        descriptor["generation"].as_u64() == Some(self.generation)
            && descriptor["configurationRevision"].as_u64() == Some(self.configuration_revision)
            && descriptor["resourceRevision"].as_u64() == Some(self.resource_revision)
            && descriptor["secretRevision"].as_u64() == Some(self.secret_revision)
    }
}

fn clear_bootstrap_strings(value: &mut serde_json::Value) {
    match value {
        serde_json::Value::String(value) => value.zeroize(),
        serde_json::Value::Array(values) => values.iter_mut().for_each(clear_bootstrap_strings),
        serde_json::Value::Object(values) => values.values_mut().for_each(clear_bootstrap_strings),
        _ => {}
    }
}

impl ResourceMaintenance {
    fn verification_receipt(
        &self,
        observed: &str,
    ) -> Result<super::host::agent_contract_generated::MaintenanceCompletionV1, PluginError> {
        let completion = self.completion(observed)?;
        let mut pending = self
            .verification_completion
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if let Some(original) = pending.as_ref() {
            if serde_json::to_value(original).map_err(|_| PluginError::InvalidContract)?
                != serde_json::to_value(&completion).map_err(|_| PluginError::InvalidContract)?
            {
                return Err(PluginError::RevisionConflict);
            }
        } else {
            *pending = Some(completion.clone());
        }
        Ok(completion)
    }
    fn completion(
        &self,
        observed: &str,
    ) -> Result<super::host::agent_contract_generated::MaintenanceCompletionV1, PluginError> {
        let mut value =
            serde_json::to_value(&self.request).map_err(|_| PluginError::InvalidContract)?;
        value["observed"] = serde_json::json!(observed);
        super::host::agent_contract_validation::decode_private_control(
            &serde_json::to_vec(&value).map_err(|_| PluginError::InvalidContract)?,
        )
    }
    async fn finish(&self, observed: &str) -> Result<(), PluginError> {
        self.finish_checked(observed).await.map(|_| ())
    }
    async fn finish_checked(
        &self,
        observed: &str,
    ) -> Result<super::host::agent_contract_generated::MaintenanceDecisionV1, PluginError> {
        let request =
            serde_json::to_value(&self.request).map_err(|_| PluginError::InvalidContract)?;
        let completion = if request["action"] == "verify" {
            self.verification_receipt(observed)?
        } else {
            self.completion(observed)?
        };
        let publication = if let Some(owner) = &self.cold_observation {
            Some(owner.lock().await.publication.clone())
        } else {
            None
        };
        // The same existing writer covers observation sampling through replace
        // ACK and exact completion settlement. No retired observation can be
        // submitted after that completion has removed its Agent authority.
        let _publication = if let Some(publication) = &publication {
            Some(publication.lock().await)
        } else {
            None
        };
        if let Some(owner) = &self.cold_observation {
            let mut owner = owner.lock().await;
            match &owner.pending_completion {
                Some(pending) if !pending.matches(&self.agent, &completion)? => {
                    return Err(PluginError::PluginBusy);
                }
                Some(_) => {}
                None => {
                    let request = serde_json::to_value(&self.request)
                        .map_err(|_| PluginError::InvalidContract)?;
                    if owner.resource != request["resource"] {
                        return Err(PluginError::PluginBusy);
                    }
                    if let Some(operation) = owner.maintenance_operation {
                        if Some(operation.to_string())
                            != request["operationId"].as_str().map(str::to_owned)
                        {
                            return Err(PluginError::PluginBusy);
                        }
                        // Retain the exact receipt before transport. A failed ACK
                        // must never replay a credential mutation or change outcome.
                        owner.pending_completion = Some(ColdMaintenanceCompletion {
                            agent: self.agent.clone(),
                            request: self.request.clone(),
                            completion: completion.clone(),
                        });
                    }
                    // With no pending operation, only the original Agent may
                    // confirm its exact receipt. Do not recreate a grant or
                    // retain a new completion for an already settled operation.
                }
            }
        }
        let decision = self.agent.complete_maintenance(&completion).await?;
        super::host::secrets::checked_maintenance(&self.request, &decision)?;
        if let Some(owner) = &self.cold_observation {
            let mut owner = owner.lock().await;
            if owner
                .pending_completion
                .as_ref()
                .is_some_and(|pending| pending.matches(&self.agent, &completion).unwrap_or(false))
            {
                owner.pending_completion = None;
                owner.maintenance_operation = None;
            }
        }
        Ok(decision)
    }
}

const REQUEST_RESULT_LIMIT: usize = 256;

#[cfg(test)]
static PROVIDER_STOP_ATTEMPTS: AtomicU64 = AtomicU64::new(0);

#[derive(Clone, Debug, PartialEq, Eq)]
struct MutationRequestFingerprint {
    action: &'static str,
    package_id: String,
    expected_revision: u64,
    software_identity: Option<String>,
}

#[derive(Clone)]
enum MutationRequestResult {
    Install(Result<PluginOperationV3, PluginError>),
    Retry(Box<Result<PluginViewV1, PluginError>>),
}

#[derive(Default)]
struct MutationRequestCache {
    order: VecDeque<uuid::Uuid>,
    entries: BTreeMap<uuid::Uuid, (MutationRequestFingerprint, MutationRequestResult)>,
}

impl MutationRequestCache {
    fn lookup(
        &self,
        request_id: uuid::Uuid,
        fingerprint: &MutationRequestFingerprint,
    ) -> Result<Option<MutationRequestResult>, PluginError> {
        match self.entries.get(&request_id) {
            Some((existing, result)) if existing == fingerprint => Ok(Some(result.clone())),
            Some(_) => Err(PluginError::RevisionConflict),
            None => Ok(None),
        }
    }

    fn remember(
        &mut self,
        request_id: uuid::Uuid,
        fingerprint: MutationRequestFingerprint,
        result: MutationRequestResult,
    ) {
        if !self.entries.contains_key(&request_id) {
            while self.order.len() >= REQUEST_RESULT_LIMIT {
                if let Some(expired) = self.order.pop_front() {
                    self.entries.remove(&expired);
                }
            }
            self.order.push_back(request_id);
        }
        self.entries.insert(request_id, (fingerprint, result));
    }
}

#[derive(Clone, Copy)]
enum PackageRef<'a> {
    DlubalRfem(&'a Arc<dlubal_rfem::Package>),
    Rhino(&'a Arc<super::rhino::Package>),
}

impl PackageRef<'_> {
    fn id(self) -> &'static str {
        match self {
            Self::DlubalRfem(_) => dlubal_rfem::Package::ID,
            Self::Rhino(_) => super::rhino::Package::ID,
        }
    }

    fn display_name(self) -> &'static str {
        match self {
            Self::DlubalRfem(_) => dlubal_rfem::Package::DISPLAY_NAME,
            Self::Rhino(_) => super::rhino::Package::DISPLAY_NAME,
        }
    }

    fn detect(self) -> Result<Vec<SoftwareIdentityV1>, PluginError> {
        match self {
            Self::DlubalRfem(package) => package.detect(),
            Self::Rhino(package) => package.detect(),
        }
    }

    fn compatible_identity(self, identity: &str) -> Result<SoftwareIdentityV1, PluginError> {
        match self {
            Self::DlubalRfem(package) => package.compatible_identity(identity),
            Self::Rhino(package) => package.compatible_identity(identity),
        }
    }

    fn compatible_install_identity(
        self,
        selected_identity: Option<&str>,
    ) -> Result<SoftwareIdentityV1, PluginError> {
        match self {
            Self::DlubalRfem(package) => {
                package.compatible_identity(selected_identity.ok_or(PluginError::InvalidContract)?)
            }
            Self::Rhino(package) => {
                if selected_identity.is_some() {
                    return Err(PluginError::UnsupportedOperation);
                }
                let mut compatible = package
                    .detect()?
                    .into_iter()
                    .filter(|identity| identity.compatibility == Compatibility::Compatible);
                let selected = compatible.next().ok_or(PluginError::AttachmentRejected)?;
                if compatible.next().is_some() {
                    return Err(PluginError::UnsupportedOperation);
                }
                Ok(selected)
            }
        }
    }

    fn supports_build(self, build: &str) -> bool {
        match self {
            Self::DlubalRfem(package) => package.supports_build(build),
            Self::Rhino(_) => super::rhino::Package::supports_build(build),
        }
    }

    fn validate_release(
        self,
        release: &super::host::types::ReleaseManifestV1,
    ) -> Result<(), PluginError> {
        match self {
            Self::DlubalRfem(_) => dlubal_rfem::Package::validate_release(release),
            Self::Rhino(_) => super::rhino::Package::validate_release(release),
        }
    }

    fn validate_signed_release(
        self,
        signed: &super::host::catalog::SignedReleaseV1,
    ) -> Result<(), PluginError> {
        match self {
            Self::DlubalRfem(_) => dlubal_rfem::Package::validate_signed_release(signed),
            Self::Rhino(_) => super::rhino::Package::validate_signed_release(signed),
        }
    }

    fn delete_secret(self, connector: &str, expected_revision: u64) -> Result<u64, PluginError> {
        match self {
            Self::DlubalRfem(package) => package.delete_secret(connector, expected_revision),
            Self::Rhino(_) => {
                let _ = (connector, expected_revision);
                Err(PluginError::UnsupportedOperation)
            }
        }
    }

    fn read_secret_for_start(self, connector: &str) -> Result<SecretValue, PluginError> {
        match self {
            Self::DlubalRfem(package) => package.read_secret_for_start(connector),
            Self::Rhino(_) => {
                let _ = connector;
                Err(PluginError::InvalidContract)
            }
        }
    }

    fn owned_secret_reference(
        self,
        connector: &str,
        field_id: &str,
    ) -> Result<Option<super::host::secrets::CredentialReference>, PluginError> {
        match self {
            Self::DlubalRfem(package) => package.owned_secret_reference(connector, field_id),
            Self::Rhino(_) => Ok(None),
        }
    }

    fn retain_owned_secret_reference(self, connector: &str) -> Result<(), PluginError> {
        match self {
            Self::DlubalRfem(package) => package.retain_secret_reference(connector),
            Self::Rhino(_) => Ok(()),
        }
    }

    fn native_install_handler(self) -> NativeInstallHandler {
        match self {
            Self::DlubalRfem(_) => NativeInstallHandler::None,
            Self::Rhino(package) => NativeInstallHandler::Rhino(Arc::clone(package)),
        }
    }

    async fn start_provider(
        self,
        launch: super::dlubal_rfem::lifecycle::ProviderLaunch,
        secret: &SecretValue,
    ) -> Result<dlubal_rfem::lifecycle::ProviderReadyV1, PluginError> {
        match self {
            Self::DlubalRfem(package) => package.start_provider(launch, secret).await,
            Self::Rhino(_) => {
                let mut launch = launch;
                launch.bearer_token.zeroize();
                let _ = secret;
                Err(PluginError::ProviderStartFailed)
            }
        }
    }

    async fn stop_provider(self, connector: &str) -> Result<(), PluginError> {
        #[cfg(test)]
        PROVIDER_STOP_ATTEMPTS.fetch_add(1, Ordering::SeqCst);
        match self {
            Self::DlubalRfem(package) => package.stop_provider(connector).await,
            Self::Rhino(_) => {
                let _ = connector;
                Ok(())
            }
        }
    }

    async fn provider_is_running(self, connector: &str) -> Result<bool, PluginError> {
        match self {
            Self::DlubalRfem(package) => package.provider_is_running(connector).await,
            Self::Rhino(_) => {
                let _ = connector;
                Ok(false)
            }
        }
    }

    async fn shutdown(self) {
        match self {
            Self::DlubalRfem(package) => package.shutdown().await,
            Self::Rhino(_) => {}
        }
    }
}

#[derive(Clone)]
enum NativeInstallHandler {
    None,
    Rhino(Arc<super::rhino::Package>),
}

impl NativeInstallHandler {
    fn install(
        &self,
        record: &super::host::installer::InstallationRecordV1,
        directory: &Path,
    ) -> Result<(), PluginError> {
        match self {
            Self::None => Ok(()),
            Self::Rhino(package) => package.install_native(record, directory),
        }
    }

    fn finish(
        &self,
        record: &super::host::installer::InstallationRecordV1,
    ) -> Result<(), PluginError> {
        match self {
            Self::None => Ok(()),
            Self::Rhino(package) => package.finish_native_install(record),
        }
    }

    fn uninstall(
        &self,
        record: &super::host::installer::InstallationRecordV1,
    ) -> Result<(), PluginError> {
        match self {
            Self::None => Ok(()),
            Self::Rhino(package) => package.uninstall_native(record),
        }
    }
}

struct PackageRegistry {
    dlubal_rfem: Arc<dlubal_rfem::Package>,
    rhino: Arc<super::rhino::Package>,
}

impl PackageRegistry {
    fn open(installer: Arc<Installer>, root: &Path) -> Result<Self, PluginError> {
        Ok(Self {
            dlubal_rfem: Arc::new(dlubal_rfem::Package::open(installer.clone(), root)?),
            rhino: Arc::new(super::rhino::Package::open(installer, root)?),
        })
    }

    fn resolve(&self, package_id: &str) -> Result<PackageRef<'_>, PluginError> {
        match package_id {
            dlubal_rfem::Package::ID => Ok(PackageRef::DlubalRfem(&self.dlubal_rfem)),
            super::rhino::Package::ID => Ok(PackageRef::Rhino(&self.rhino)),
            _ => Err(PluginError::InvalidContract),
        }
    }

    fn package_ids(&self) -> impl Iterator<Item = &'static str> {
        [dlubal_rfem::Package::ID, super::rhino::Package::ID].into_iter()
    }

    async fn shutdown(&self) {
        for package_id in self.package_ids() {
            if let Ok(package) = self.resolve(package_id) {
                package.shutdown().await;
            }
        }
    }
}

#[derive(Clone, Default)]
struct RuntimeState {
    process_state: String,
    attachment_state: String,
    generation: u64,
    #[cfg_attr(
        not(test),
        expect(
            dead_code,
            reason = "Legacy transport retained until verified provider migration"
        )
    )]
    port: u16,
    #[cfg_attr(
        not(test),
        expect(
            dead_code,
            reason = "Legacy transport retained until verified provider migration"
        )
    )]
    bearer_token: Zeroizing<String>,
}

fn reject_busy_runtime(package_id: &str, package_running: bool) -> bool {
    package_running && package_id != super::rhino::Package::ID
}

struct RhinoSessionActivityGuard<'a> {
    active: &'a AtomicBool,
    changed: &'a tokio::sync::Notify,
}

impl<'a> RhinoSessionActivityGuard<'a> {
    fn enter(active: &'a AtomicBool, changed: &'a tokio::sync::Notify) -> Self {
        active.store(true, Ordering::Release);
        Self { active, changed }
    }
}

impl Drop for RhinoSessionActivityGuard<'_> {
    fn drop(&mut self) {
        self.active.store(false, Ordering::Release);
        self.changed.notify_one();
    }
}

fn software_state(identities: &[SoftwareIdentityV1]) -> PluginSoftwareStateV1 {
    if identities
        .iter()
        .any(|identity| identity.compatibility == Compatibility::Compatible)
    {
        PluginSoftwareStateV1::Compatible
    } else if identities.is_empty() {
        PluginSoftwareStateV1::NotDetected
    } else {
        PluginSoftwareStateV1::Unsupported
    }
}

fn process_state(value: &str) -> PluginProcessStateV1 {
    match value {
        "" | "stopped" => PluginProcessStateV1::Stopped,
        "starting" => PluginProcessStateV1::Starting,
        "running" => PluginProcessStateV1::Running,
        "stopping" => PluginProcessStateV1::Stopping,
        _ => PluginProcessStateV1::Failed,
    }
}

fn attachment_state(value: &str) -> PluginAttachmentStateV1 {
    match value {
        "discovering" => PluginAttachmentStateV1::Discovering,
        "attached" => PluginAttachmentStateV1::Attached,
        "error" => PluginAttachmentStateV1::Error,
        _ => PluginAttachmentStateV1::Detached,
    }
}

fn now_ms() -> Result<u64, PluginError> {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_millis() as u64)
        .map_err(|_| PluginError::InvalidContract)
}

fn plugin_software_state(value: super::rhino::state::SoftwareStateV1) -> PluginSoftwareStateV1 {
    match value {
        super::rhino::state::SoftwareStateV1::NotDetected => PluginSoftwareStateV1::NotDetected,
        super::rhino::state::SoftwareStateV1::Compatible => PluginSoftwareStateV1::Compatible,
        super::rhino::state::SoftwareStateV1::Unsupported => PluginSoftwareStateV1::Unsupported,
    }
}

fn plugin_installation_state(
    value: super::rhino::state::InstallationStateV1,
) -> PluginInstallationStateV1 {
    match value {
        super::rhino::state::InstallationStateV1::NotInstalled => {
            PluginInstallationStateV1::NotInstalled
        }
        super::rhino::state::InstallationStateV1::ActivationPending => {
            PluginInstallationStateV1::ActivationPending
        }
        super::rhino::state::InstallationStateV1::Installed => PluginInstallationStateV1::Installed,
        super::rhino::state::InstallationStateV1::RepairRequired => {
            PluginInstallationStateV1::RepairRequired
        }
    }
}

fn plugin_attachment_state(
    value: super::rhino::state::AttachmentStateV1,
) -> PluginAttachmentStateV1 {
    match value {
        super::rhino::state::AttachmentStateV1::Detached => PluginAttachmentStateV1::Detached,
        super::rhino::state::AttachmentStateV1::Discovering => PluginAttachmentStateV1::Discovering,
        super::rhino::state::AttachmentStateV1::Attached => PluginAttachmentStateV1::Attached,
        super::rhino::state::AttachmentStateV1::Error => PluginAttachmentStateV1::Error,
    }
}

fn recover_pending_rhino_install(
    installer: &Installer,
    package: &super::rhino::Package,
    catalog: &CatalogV1,
    trust: &PublisherTrust,
    journal: &super::rhino::state::NativeInstallJournalV1,
) -> Result<super::host::installer::InstallationRecordV1, PluginError> {
    let records = installer.records()?;
    let previous_record = records
        .installations
        .iter()
        .find(|record| record.release.package_id == super::rhino::Package::ID);
    let previous_identity = previous_record.map(|record| super::rhino::state::ReleaseIdentityV1 {
        package_id: record.release.package_id.clone(),
        version: record.release.plugin_version.clone(),
        sha256: record.archive_digest.clone(),
    });
    if previous_identity != journal.previous_release {
        return Err(PluginError::Tampered);
    }
    let candidate = installer
        .find_recoverable_installation(
            &journal.target_release.package_id,
            &journal.target_release.version,
            &journal.target_release.sha256,
        )?
        .ok_or(PluginError::InvalidContract)?;
    let native = candidate
        .release
        .native
        .as_ref()
        .ok_or(PluginError::InvalidContract)?;
    if native.package_id != journal.expected_native.package_id
        || native.version != journal.expected_native.version
        || native.sha256 != journal.expected_native.sha256
    {
        return Err(PluginError::Tampered);
    }
    let software = package.compatible_identity(&candidate.software_identity)?;
    let signed = catalog.select(
        super::rhino::Package::ID,
        &journal.target_release.version.to_string(),
        &software.exact_build,
    )?;
    super::rhino::Package::validate_signed_release(signed)?;
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| PluginError::InvalidContract)?
        .as_secs();
    let previous = previous_record.map(|record| {
        (
            record.release.release_sequence,
            record.archive_digest.as_str(),
        )
    });
    let verified = trust.verify(signed, now, previous)?;
    if verified.manifest() != &candidate.release
        || verified.archive_digest() != candidate.archive_digest
        || candidate.archive_digest != journal.target_release.sha256
    {
        return Err(PluginError::UntrustedRelease);
    }
    installer.commit_recovered_installation(&candidate, records.revision)
}

impl PluginManager {
    /// Connection evidence belongs to the resource, not to mutable desired settings.
    /// Callers separately sample process liveness before publishing readiness.
    fn managed_connection_verified(
        &self,
        record: &super::host::installer::InstallationRecordV2,
        owned: &OwnedManagedResource,
    ) -> Result<bool, PluginError> {
        let descriptor =
            serde_json::to_value(&owned.descriptor).map_err(|_| PluginError::InvalidContract)?;
        if !record.software_identity.as_ref().is_some_and(|software| {
            software.compatibility == Compatibility::Compatible
                && descriptor["softwareIdentity"].as_str() == Some(software.safe_identity.as_str())
        }) {
            return Ok(false);
        }
        if record.release.native.is_some() {
            let live = self.rhino_lifecycle.authenticated_bridge_generation()?;
            return Ok(live.is_some() && owned.native_lease_generation == live);
        }
        let configuration = self.installer.configuration(&record.release.package_id)?;
        let manifest =
            super::host::manifest::parse_plugin_manifest(record.trusted_plugin_root.as_bytes())?;
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        let schema: serde_json::Value = serde_json::from_slice(&self.installer.package_file(
            record,
            &native.configuration_schema_path,
            65536,
        )?)
        .map_err(|_| PluginError::InvalidContract)?;
        let rules =
            super::host::manifest::derive_configuration_rules(&schema, &native.secret_slots)?;
        if rules.required_secret_fields.is_empty() {
            return Ok(true);
        }
        let proof = owned
            .verified
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        Ok(proof.as_ref().is_some_and(|proof| {
            proof.matches_descriptor(&descriptor)
                && configuration.credential_bundle_revision().ok() == Some(proof.secret_revision)
                && rules.required_secret_fields.iter().all(|field| {
                    configuration.slots.iter().any(|slot| {
                        slot.field_id == *field
                            && slot.pending_revision.is_none()
                            && slot.observed_presence == Some(true)
                    })
                })
        }))
    }

    pub(crate) fn bind_skills(
        &self,
        manager: &Arc<crate::skills::manager::SkillManager>,
    ) -> Result<(), PluginError> {
        *self
            .skill_manager
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)? = Arc::downgrade(manager);
        Ok(())
    }

    pub(crate) fn installed_skills(&self) -> Result<Vec<InstalledPluginSkill>, PluginError> {
        // Bootstrap cannot advertise plugins before their authoritative inventory is accepted.
        if self.published_revision.load(Ordering::Acquire) == 0 {
            return Ok(Vec::new());
        }
        let revision = self.installer.records()?.revision;
        let mut skills = Vec::new();
        for record in self.installer.package_records()? {
            if !record.enabled {
                continue;
            }
            for skill in self.installer.package_skill_files(&record, &*self.market)? {
                skills.push(InstalledPluginSkill {
                    package_id: record.release.package_id.clone(),
                    package_version: record.release.plugin_version.to_string(),
                    skill,
                });
            }
        }
        if self.installer.records()?.revision != revision {
            return Err(PluginError::RevisionConflict);
        }
        Ok(skills)
    }
    pub fn open(root: &Path) -> Result<Arc<Self>, PluginError> {
        let market =
            super::host::marketplace::MarketplaceClient::open(root, PublisherTrust::production())?;
        Self::open_with_market(root, market)
    }

    /// Protected Host composition accepts only the marketplace owner's verified client.
    pub fn open_with_market(
        root: &Path,
        market: super::host::marketplace::MarketplaceClient,
    ) -> Result<Arc<Self>, PluginError> {
        Self::open_with_market_factory(root, market, PackageRegistry::open)
    }

    fn open_with_market_factory(
        root: &Path,
        market: super::host::marketplace::MarketplaceClient,
        packages: impl FnOnce(Arc<Installer>, &Path) -> Result<PackageRegistry, PluginError>,
    ) -> Result<Arc<Self>, PluginError> {
        if !root.is_absolute() {
            return Err(PluginError::StorageUnavailable);
        }
        let installer = Arc::new(Installer::open(root)?);
        let catalog = CatalogV1::decode(BUNDLED_CATALOG)?;
        let packages = packages(installer.clone(), root)?;
        installer.recover()?;
        let mut rhino_record = installer
            .records()?
            .installations
            .into_iter()
            .find(|record| record.release.package_id == super::rhino::Package::ID);
        let pending_rhino_journal = packages.rhino.pending_install_journal().ok().flatten();
        let rhino_package_record = installer
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == super::rhino::Package::ID);
        let pending_rhino_removal = installer
            .retained_package_uninstall(super::rhino::Package::ID, market.trust())?
            .is_some_and(|journal| !journal.maintenance_acknowledged());
        let mut rhino_execution_error = None;
        if let Some(record) = &rhino_package_record {
            installer.verify_package_history(record, market.trust())?;
            if record.native_activation == super::host::installer::NativeActivationStateV2::Active {
                // A new Host lifetime owns no authenticated control session yet.
                installer.observe_native_loading(record, false)?;
            }
            rhino_execution_error = installer
                .verify_package_record(record, market.trust())
                .err();
            rhino_record = Installer::observed_native_record(record);
            if pending_rhino_journal.is_some() && rhino_record.is_none() {
                // External apply may have occurred before its actual-software record settled.
                // Preserve both journals and demand observed repair, never replay Yak here.
                installer.record_native_state(
                    &record.connector_instance_id,
                    super::host::installer::NativeActivationStateV2::Repair,
                    PluginError::OperationInterrupted,
                )?;
                packages.rhino.mark_repair_required()?;
            }
        }
        let rhino_recovery = match rhino_execution_error {
            Some(error) => Err(error),
            None if pending_rhino_removal => {
                // The removal journal owns the missing native package. Install
                // recovery cannot reinterpret an applied uninstall as damage.
                if let Some(record) = &rhino_record {
                    packages.rhino.observe_native_loaded(record, false)?;
                }
                Ok(super::rhino::state::NativeRecoveryAction::Consistent)
            }
            None => packages.rhino.recover(rhino_record.as_ref()),
        };
        Self::sync_native_recovery(&installer, rhino_package_record.as_ref(), &rhino_recovery)?;
        let mut recovered_rhino_install_target = None;
        match rhino_recovery {
            Ok(super::rhino::state::NativeRecoveryAction::MarkCommitted) => {
                recovered_rhino_install_target = pending_rhino_journal
                    .as_ref()
                    .map(|journal| journal.target_release.clone());
            }
            Ok(super::rhino::state::NativeRecoveryAction::CommitTarget) => {
                let recovered = pending_rhino_journal
                    .as_ref()
                    .ok_or(PluginError::InvalidContract)
                    .and_then(|journal| {
                        recover_pending_rhino_install(
                            &installer,
                            &packages.rhino,
                            &catalog,
                            &PublisherTrust::production(),
                            journal,
                        )
                    });
                match recovered {
                    Ok(record) => match packages.rhino.recover(Some(&record)) {
                        Ok(
                            super::rhino::state::NativeRecoveryAction::MarkCommitted
                            | super::rhino::state::NativeRecoveryAction::Consistent,
                        ) => {
                            recovered_rhino_install_target = pending_rhino_journal
                                .as_ref()
                                .map(|journal| journal.target_release.clone());
                        }
                        _ => packages.rhino.mark_repair_required()?,
                    },
                    Err(_) => packages.rhino.mark_repair_required()?,
                }
            }
            Ok(_) => {}
            Err(_) => packages.rhino.mark_repair_required()?,
        }
        let recovered_rhino = installer
            .records()?
            .installations
            .into_iter()
            .find(|record| record.release.package_id == super::rhino::Package::ID);
        let rhino_state = packages.rhino.state()?;
        if rhino_state.installation_state
            == super::rhino::state::InstallationStateV1::RepairRequired
        {
            Self::sync_native_recovery(
                &installer,
                rhino_package_record.as_ref(),
                &Ok(super::rhino::state::NativeRecoveryAction::RepairRequired),
            )?;
        }
        let rhino_release =
            recovered_rhino
                .as_ref()
                .map(|record| super::rhino::state::ReleaseIdentityV1 {
                    package_id: record.release.package_id.clone(),
                    version: record.release.plugin_version.clone(),
                    sha256: record.archive_digest.clone(),
                });
        let rhino_lifecycle = RhinoLifecycle::new(
            rhino_release,
            LifecycleAdmission {
                software: rhino_state.software_state,
                installation: rhino_state.installation_state,
                agent_credential_available: false,
            },
        );
        let operations = OperationRegistry::open(root)?;
        let manager = Arc::new(Self {
            // Keep the shell-visible app-data path for child process arguments. On packaged
            // Windows applications canonicalization may expose a protected WpSystem backing
            // path that exists to the host but cannot be used by CreateProcess or Python.
            // Installer owns component-checked managed paths for containment and integrity checks.
            root: root.to_path_buf(),
            installer,
            catalog,
            market: Arc::new(super::host::marketplace::SharedMarketplace::new(market)),
            #[cfg(all(feature = "plugin-acceptance", debug_assertions))]
            acceptance: None,
            trust: PublisherTrust::production(),
            packages,
            mutation: Mutex::new(()),
            snapshot_publish: Arc::new(Mutex::new(())),
            request_results: StdMutex::new(MutationRequestCache::default()),
            operations,
            operation_tasks: StdMutex::new(BTreeMap::new()),
            runtime: StdMutex::new(BTreeMap::new()),
            owned_managed: StdMutex::new(BTreeMap::new()),
            cold_observations: StdMutex::new(BTreeMap::new()),
            failed_preparations: StdMutex::new(BTreeMap::new()),
            package_maintenance: StdMutex::new(BTreeMap::new()),
            native_update_observation: StdMutex::new(None),
            unconfirmed_maintenance: StdMutex::new(BTreeMap::new()),
            agent: tokio::sync::RwLock::new(None),
            host_generation: uuid::Uuid::new_v4().hyphenated().to_string(),
            agent_revision: AtomicU64::new(1),
            published_revision: AtomicU64::new(0),
            published_connectors: StdMutex::new(Vec::new()),
            pending_snapshot: StdMutex::new(None),
            skill_manager: StdMutex::new(std::sync::Weak::new()),
            reconciliation_started: AtomicBool::new(false),
            rhino_listener_started: AtomicBool::new(false),
            native_reconcile_attempt: StdMutex::new(None),
            rhino_retry: tokio::sync::Notify::new(),
            rhino_stop: tokio::sync::Notify::new(),
            rhino_session_active: AtomicBool::new(false),
            rhino_session_changed: tokio::sync::Notify::new(),
            rhino_force_stop: AtomicBool::new(false),
            #[cfg(test)]
            quiesce_attempts: AtomicU64::new(0),
            #[cfg(test)]
            final_install_clock: AtomicU64::new(0),
            rhino_listener: Mutex::new(None),
            rhino_lifecycle,
            closed: AtomicBool::new(false),
            event_sink: RwLock::new(None),
            operation_event_sink: RwLock::new(None),
        });
        manager.recover_operations()?;
        if let Some(target) = recovered_rhino_install_target.as_ref() {
            manager.reconcile_failed_rhino_install(target)?;
        }
        Ok(manager)
    }

    pub fn list_legacy(&self) -> Result<Vec<PluginViewV1>, PluginError> {
        self.packages
            .package_ids()
            .map(|package_id| self.get_legacy(package_id))
            .collect()
    }

    #[cfg(test)]
    fn manifest(
        &self,
        package_id: &str,
    ) -> Result<super::host::manifest::VerifiedPluginManifest, PluginError> {
        Self::manifest_from(&self.installer, &self.market, package_id)
    }

    fn verify_shared_package(
        installer: &Installer,
        market: &super::host::marketplace::SharedMarketplace,
        record: &super::host::installer::InstallationRecordV2,
    ) -> Result<(), PluginError> {
        Self::verify_shared_package_scan(installer, market, record, || {
            installer.verify_package_directory(&installer.package_path(&record.release)?, record)
        })
    }

    fn verify_shared_package_scan(
        installer: &Installer,
        market: &super::host::marketplace::SharedMarketplace,
        record: &super::host::installer::InstallationRecordV2,
        scan: impl FnOnce() -> Result<(), PluginError>,
    ) -> Result<(), PluginError> {
        installer.verify_package_history(record, market)?;
        super::host::trust::ReleaseAuthority::verify_installed(
            market,
            &record.original_receipt,
            &record.acceptance,
        )?;
        scan()?;
        // Directory verification performs bounded file IO and hashing without
        // monopolizing the live authority owner. Fresh trust, never a cloned
        // pre-scan snapshot, decides whether the result remains executable.
        market
            .trust()?
            .verify_installed(&record.original_receipt, &record.acceptance)?;
        Ok(())
    }

    fn manifest_from(
        installer: &Installer,
        market: &super::host::marketplace::SharedMarketplace,
        package_id: &str,
    ) -> Result<super::host::manifest::VerifiedPluginManifest, PluginError> {
        if !super::host::types::valid_domain_id(package_id) {
            return Err(PluginError::InvalidContract);
        }
        if let Some(record) = installer
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == package_id)
        {
            Self::verify_shared_package(installer, market, &record)?;
            return super::host::manifest::parse_plugin_manifest(
                record.trusted_plugin_root.as_bytes(),
            );
        }
        let snapshot = market.cached().ok_or_else(|| {
            market
                .cache_error()
                .unwrap_or(PluginError::CatalogUnavailable)
        })?;
        let bytes = snapshot
            .plugin_root_bytes(package_id)
            .ok_or(PluginError::InvalidContract)?;
        super::host::manifest::parse_plugin_manifest(bytes)
    }

    pub async fn refresh_marketplace(
        &self,
    ) -> Result<Vec<super::host::types::PluginViewV2>, PluginError> {
        #[cfg(all(feature = "plugin-acceptance", debug_assertions))]
        if let Some(source) = self.acceptance.as_ref() {
            let source = source.clone();
            let market = self.market.clone();
            let result = tokio::task::spawn_blocking(move || source.refresh(&market))
                .await
                .map_err(|_| PluginError::StorageUnavailable)?;
            self.enforce_current_hard_trust(true).await?;
            result?;
            return self.list();
        }
        let result = tokio::time::timeout(
            std::time::Duration::from_secs(60),
            self.market.refresh_with_authority(
                &super::host::marketplace::OfficialSourceV1::approved(),
                || self.enforce_current_hard_trust(false),
            ),
        )
        .await
        .map_err(|_| PluginError::DownloadFailed)
        .and_then(|result| result);
        // Authentication may retain revocations even when the tree or cache
        // write fails. Recheck that same owner on every completion path.
        self.enforce_current_hard_trust(true).await?;
        result?;
        self.list()
    }

    pub fn list(&self) -> Result<Vec<super::host::types::PluginViewV2>, PluginError> {
        let mut ids: std::collections::BTreeSet<String> = self
            .installer
            .package_records()?
            .into_iter()
            .map(|r| r.release.package_id)
            .collect();
        if let Some(snapshot) = self.market.cached() {
            ids.extend(snapshot.releases().map(|r| r.release.package_id.clone()));
        } else if ids.is_empty() {
            return Err(self
                .market
                .cache_error()
                .unwrap_or(PluginError::CatalogUnavailable));
        }
        ids.into_iter().map(|id| self.get(&id)).collect()
    }

    pub fn get(&self, package_id: &str) -> Result<super::host::types::PluginViewV2, PluginError> {
        use super::host::types::{
            PluginConnectionSettingsV1, PluginConnectionStateV1, PluginViewV2,
        };
        let records = self.installer.records()?;
        let record = records
            .installations
            .iter()
            .find(|r| r.release.package_id == package_id);
        let package_record = self
            .installer
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == package_id);
        let (manifest, rules) = Self::projection_inputs_from(
            &self.installer,
            &self.market,
            package_id,
            package_record.as_ref(),
        )?;
        let presentation = super::presentation::presentation_for_manifest(&manifest);
        let configuration = self.configuration_with_installed_inputs(
            package_id,
            &manifest,
            rules,
            self.installer.configuration(package_id)?,
            package_record.as_ref(),
        )?;
        // Existing native packages retain their installation owner. Generic V2 acceptance
        // and enabled persistence are integrated by T12/T13, never inferred from a market entry.
        let installation_state = if let Some(package) = &package_record {
            match package.native_activation {
                super::host::installer::NativeActivationStateV2::Repair => {
                    PluginInstallationStateV1::RepairRequired
                }
                super::host::installer::NativeActivationStateV2::PendingSoftware
                | super::host::installer::NativeActivationStateV2::PendingStart => {
                    PluginInstallationStateV1::ActivationPending
                }
                _ => PluginInstallationStateV1::Installed,
            }
        } else {
            match self.packages.resolve(package_id) {
                Ok(_) if record.is_some() => {
                    let record = record.ok_or(PluginError::InvalidContract)?;
                    let receipt = self
                        .catalog
                        .releases
                        .iter()
                        .find(|r| {
                            r.release == record.release && r.archive.sha256 == record.archive_digest
                        })
                        .ok_or(PluginError::UntrustedRelease)?;
                    let now = now_ms()? / 1000;
                    self.market.trust()?.verify(receipt, now, None)?;
                    self.installer.verify_directory(
                        &self.installer.package_path(&record.release)?,
                        &record.release,
                    )?;
                    match self.get_legacy(package_id)?.detail {
                        PluginDetailV1::DlubalRfem {
                            installation_state, ..
                        }
                        | PluginDetailV1::Rhino {
                            installation_state, ..
                        } => installation_state,
                    }
                }
                _ => PluginInstallationStateV1::NotInstalled,
            }
        };
        let enabled = package_record.as_ref().is_some_and(|record| record.enabled);
        let mut state = if configuration
            .secret_slots
            .iter()
            .any(|slot| slot.required_for_engineering && !slot.configured)
        {
            PluginConnectionStateV1::MissingSecret
        } else if configuration
            .secret_slots
            .iter()
            .any(|slot| slot.configured)
        {
            PluginConnectionStateV1::StoredUnverified
        } else if package_record.as_ref().is_some_and(|record| {
            record.release.package_id == super::rhino::Package::ID
                && record.release.native.is_some()
                && self
                    .packages
                    .rhino
                    .state()
                    .is_ok_and(|state| state.software_state == SoftwareStateV1::NotDetected)
        }) {
            PluginConnectionStateV1::SoftwareUnavailable
        } else if package_record.as_ref().is_some_and(|record| {
            record.native_activation
                == super::host::installer::NativeActivationStateV2::PendingSoftware
        }) {
            if package_record
                .as_ref()
                .and_then(|record| record.native_error)
                == Some(PluginError::UnsupportedRhinoVersion)
            {
                PluginConnectionStateV1::UnsupportedSoftwareVersion
            } else {
                PluginConnectionStateV1::SoftwareUnavailable
            }
        } else {
            PluginConnectionStateV1::Unverified
        };
        let mut mcp_ready = false;
        let mut engineering_ready = false;
        if let Some(record) = &package_record {
            let owned = self
                .owned_managed
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .get(&record.connector_instance_id)
                .cloned();
            if let Some(owned) = owned {
                if let Ok(mut process) = owned.process.try_lock() {
                    let alive = process
                        .as_mut()
                        .is_some_and(|process| process.is_running().unwrap_or(false));
                    let desired = self.installer.configuration(package_id)?;
                    let descriptor = serde_json::to_value(&owned.descriptor)
                        .map_err(|_| PluginError::InvalidContract)?;
                    let publication = self.published_revision.load(Ordering::Acquire);
                    // A control ACK describes the accepted publication, not a
                    // Store revision or an engineering authentication result.
                    mcp_ready = enabled
                        && alive
                        && publication > 0
                        && owned.attached_revision.load(Ordering::Acquire) == publication
                        && owned.descriptor.generation.get() == record.generation
                        && Self::same_release_resource(
                            &descriptor,
                            &self.installed_resource(record)?,
                        )
                        && record.software_identity.as_ref().is_some_and(|software| {
                            descriptor["softwareIdentity"].as_str()
                                == Some(software.safe_identity.as_str())
                        })
                        && Self::can_reuse_managed_configuration(
                            &descriptor,
                            &desired,
                            owned.native_lease_generation,
                            owned.native_lease_generation,
                            None,
                        )?;
                    engineering_ready = mcp_ready
                        && owned
                            .connection_publication_revision
                            .load(Ordering::Acquire)
                            == publication
                        && self.managed_connection_verified(record, &owned)?;
                    if engineering_ready {
                        state = PluginConnectionStateV1::Connected;
                    } else if mcp_ready && state == PluginConnectionStateV1::StoredUnverified {
                        // A known typed refusal remains useful even when its
                        // maintenance completion is still pending. Success is
                        // projected only through the verified attachment path.
                        if let Some(diagnostic) = *owned
                            .diagnostic_status
                            .lock()
                            .map_err(|_| PluginError::StorageUnavailable)?
                        {
                            if diagnostic != PluginConnectionStateV1::Connected {
                                state = diagnostic;
                            }
                        }
                    }
                }
            }
        }
        let view = PluginViewV2 {
            schema_version: 2,
            operation_id: self
                .operations
                .latest_for_package(package_id)?
                .map(|operation| operation.operation_id),
            package_id: manifest.identity.package_id,
            display_name: presentation.name.clone(),
            description: presentation.description.clone(),
            plugin_version: presentation.version.clone(),
            presentation,
            revision: records.revision,
            enabled,
            installation_state,
            mcp_ready,
            engineering_ready,
            connection_settings: PluginConnectionSettingsV1 {
                state,
                secret_slots: configuration.secret_slots,
            },
            error: package_record
                .as_ref()
                .and_then(|r| r.native_error)
                .or_else(|| (record.is_some()).then_some(PluginError::UnsupportedOperation)),
        };
        if let Some(record) = package_record.as_ref() {
            Self::verify_projection_authority(&self.installer, &self.market, package_id, record)?;
        }
        Ok(view)
    }

    // Read-only UI metadata is not permission to launch or attach a Provider.
    // Full validation remains explicit in mutation/preparation/publication paths.
    fn verify_projection_authority(
        installer: &Installer,
        market: &super::host::marketplace::SharedMarketplace,
        package_id: &str,
        record: &super::host::installer::InstallationRecordV2,
    ) -> Result<(), PluginError> {
        if !super::host::types::valid_domain_id(package_id)
            || record.release.package_id != package_id
        {
            return Err(PluginError::ArtifactMismatch);
        }
        installer.verify_package_history(record, market)?;
        super::host::trust::ReleaseAuthority::verify_installed(
            market,
            &record.original_receipt,
            &record.acceptance,
        )?;
        Ok(())
    }

    fn projection_inputs_from(
        installer: &Installer,
        market: &super::host::marketplace::SharedMarketplace,
        package_id: &str,
        installed: Option<&super::host::installer::InstallationRecordV2>,
    ) -> Result<
        (
            super::host::manifest::VerifiedPluginManifest,
            super::host::manifest::ConfigurationRules,
        ),
        PluginError,
    > {
        if let Some(record) = installed {
            Self::verify_projection_authority(installer, market, package_id, record)?;
            let root = installer.package_file(record, "plugin.json", 65536)?;
            if root != record.trusted_plugin_root.as_bytes() {
                return Err(PluginError::ArtifactMismatch);
            }
            let manifest = super::host::manifest::parse_plugin_manifest(&root)?;
            manifest.verify_receipt(&record.release)?;
            let rules = Self::configuration_rules_for_verified_manifest(
                installer,
                market,
                package_id,
                &manifest,
                Some(record),
            )?;
            let preview = installer.package_file(record, "tool-preview.json", 1024 * 1024)?;
            if super::host::trust::sha256(&preview) != record.release.tool_catalog_digest {
                return Err(PluginError::ArtifactMismatch);
            }
            Self::verify_projection_authority(installer, market, package_id, record)?;
            Ok((manifest, rules))
        } else {
            if !super::host::types::valid_domain_id(package_id) {
                return Err(PluginError::InvalidContract);
            }
            let snapshot = market.cached().ok_or_else(|| {
                market
                    .cache_error()
                    .unwrap_or(PluginError::CatalogUnavailable)
            })?;
            let root = snapshot
                .plugin_root_bytes(package_id)
                .ok_or(PluginError::InvalidContract)?;
            let manifest = super::host::manifest::parse_plugin_manifest(root)?;
            let native = manifest
                .native
                .as_ref()
                .ok_or(PluginError::UnsupportedOperation)?;
            let bytes = snapshot
                .portable_file_bytes(package_id, &native.configuration_schema_path)
                .ok_or(PluginError::ArtifactMismatch)?;
            let schema = serde_json::from_slice(bytes).map_err(|_| PluginError::InvalidContract)?;
            let rules =
                super::host::manifest::derive_configuration_rules(&schema, &native.secret_slots)?;
            Ok((manifest, rules))
        }
    }

    fn configuration_inputs_from(
        installer: &Installer,
        market: &super::host::marketplace::SharedMarketplace,
        package_id: &str,
    ) -> Result<
        (
            super::host::manifest::VerifiedPluginManifest,
            super::host::manifest::ConfigurationRules,
        ),
        PluginError,
    > {
        let installed = installer
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == package_id);
        let manifest = if let Some(record) = &installed {
            Self::verify_shared_package(installer, market, record)?;
            super::host::manifest::parse_plugin_manifest(record.trusted_plugin_root.as_bytes())?
        } else {
            Self::manifest_from(installer, market, package_id)?
        };
        let rules = Self::configuration_rules_for_verified_manifest(
            installer,
            market,
            package_id,
            &manifest,
            installed.as_ref(),
        )?;
        Ok((manifest, rules))
    }

    fn configuration_rules_for_verified_manifest(
        installer: &Installer,
        market: &super::host::marketplace::SharedMarketplace,
        package_id: &str,
        manifest: &super::host::manifest::VerifiedPluginManifest,
        installed: Option<&super::host::installer::InstallationRecordV2>,
    ) -> Result<super::host::manifest::ConfigurationRules, PluginError> {
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::UnsupportedOperation)?;
        let bytes = if let Some(record) = installed {
            installer.package_file(record, &native.configuration_schema_path, 65536)?
        } else {
            market
                .cached()
                .ok_or(PluginError::CatalogUnavailable)?
                .portable_file_bytes(package_id, &native.configuration_schema_path)
                .ok_or(PluginError::ArtifactMismatch)?
                .to_vec()
        };
        let schema = serde_json::from_slice(&bytes).map_err(|_| PluginError::InvalidContract)?;
        let rules =
            super::host::manifest::derive_configuration_rules(&schema, &native.secret_slots)?;
        Ok(rules)
    }

    pub fn get_configuration(
        &self,
        package_id: &str,
    ) -> Result<super::host::types::PluginConfigurationV1, PluginError> {
        let installed = self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.release.package_id == package_id);
        let (manifest, rules) = Self::projection_inputs_from(
            &self.installer,
            &self.market,
            package_id,
            installed.as_ref(),
        )?;
        let view = self.configuration_with_installed_inputs(
            package_id,
            &manifest,
            rules,
            self.installer.configuration(package_id)?,
            installed.as_ref(),
        )?;
        if let Some(record) = installed.as_ref() {
            Self::verify_projection_authority(&self.installer, &self.market, package_id, record)?;
        }
        Ok(view)
    }

    fn configuration_with_verified_inputs(
        &self,
        package_id: &str,
        manifest: &super::host::manifest::VerifiedPluginManifest,
        rules: super::host::manifest::ConfigurationRules,
        stored: super::host::configuration::ConfigurationRecord,
    ) -> Result<super::host::types::PluginConfigurationV1, PluginError> {
        let installed = self
            .installer
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == package_id);
        self.configuration_with_installed_inputs(
            package_id,
            manifest,
            rules,
            stored,
            installed.as_ref(),
        )
    }

    fn configuration_with_installed_inputs(
        &self,
        package_id: &str,
        manifest: &super::host::manifest::VerifiedPluginManifest,
        rules: super::host::manifest::ConfigurationRules,
        stored: super::host::configuration::ConfigurationRecord,
        installed: Option<&super::host::installer::InstallationRecordV2>,
    ) -> Result<super::host::types::PluginConfigurationV1, PluginError> {
        use super::host::types::PluginConfigurationV1;
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::UnsupportedOperation)?;
        let slots = native
            .secret_slots
            .iter()
            .map(|slot| {
                let owned = match (installed, self.packages.resolve(package_id)) {
                    (Some(record), Ok(package)) => package
                        .owned_secret_reference(&record.connector_instance_id, &slot.field_id)?
                        .map(|reference| (reference, record.secret_revision)),
                    _ => None,
                };
                super::host::secrets::SecretStore::new(
                    self.installer.clone(),
                    self.packages.dlubal_rfem.native_secret_store(),
                )
                .status_with_owned_reference(
                    package_id,
                    &slot.field_id,
                    &slot.component_id,
                    rules.required_secret_fields.contains(&slot.field_id),
                    owned,
                )
            })
            .collect::<Result<Vec<_>, PluginError>>()?;
        if stored.revision > 0 {
            super::host::manifest::validate_configuration(&rules.ordinary_schema, &stored.values)?;
        }
        Ok(PluginConfigurationV1 {
            schema_version: 1,
            package_id: package_id.into(),
            revision: stored.revision,
            effective_resource_revision: stored.effective_resource_revision,
            pending_apply: stored.revision != stored.effective_resource_revision,
            configuration_schema: rules.configuration_schema,
            ordinary_schema: rules.ordinary_schema,
            values: stored.values,
            secret_slots: slots,
        })
    }

    fn sync_native_recovery(
        installer: &Installer,
        record: Option<&super::host::installer::InstallationRecordV2>,
        result: &Result<super::rhino::state::NativeRecoveryAction, PluginError>,
    ) -> Result<(), PluginError> {
        let Some(record) = record else {
            return Ok(());
        };
        let error = match result {
            Ok(super::rhino::state::NativeRecoveryAction::RepairRequired) => Some(
                installer
                    .package_records()?
                    .into_iter()
                    .find(|r| r.connector_instance_id == record.connector_instance_id)
                    .and_then(|r| r.native_error)
                    .unwrap_or(PluginError::OperationInterrupted),
            ),
            Err(error) => Some(*error),
            _ => None,
        };
        if let Some(error) = error {
            installer.record_native_state(
                &record.connector_instance_id,
                super::host::installer::NativeActivationStateV2::Repair,
                error,
            )?;
        }
        Ok(())
    }

    async fn validate_intent(
        &self,
        package_id: &str,
        revision: u64,
        request_id: uuid::Uuid,
    ) -> Result<super::host::manifest::VerifiedPluginManifest, PluginError> {
        let installer = self.installer.clone();
        let market = self.market.clone();
        let package = package_id.to_owned();
        self.validate_intent_scan(package_id, revision, request_id, move || {
            Self::manifest_from(&installer, &market, &package)
        })
        .await
    }

    async fn validate_intent_scan<T: Send + 'static>(
        &self,
        package_id: &str,
        revision: u64,
        request_id: uuid::Uuid,
        scan: impl FnOnce() -> Result<T, PluginError> + Send + 'static,
    ) -> Result<T, PluginError> {
        if self.native_update_in_progress(package_id)? {
            return Err(PluginError::PluginBusy);
        }
        self.validate_mutation_identity(package_id, revision, request_id)?;
        let result = tokio::task::spawn_blocking(scan)
            .await
            .map_err(|_| PluginError::StorageUnavailable)??;
        self.validate_mutation_identity(package_id, revision, request_id)?;
        Ok(result)
    }

    fn validate_mutation_identity(
        &self,
        package_id: &str,
        revision: u64,
        request_id: uuid::Uuid,
    ) -> Result<(), PluginError> {
        if !super::host::types::valid_domain_id(package_id)
            || revision == 0
            || revision > super::host::types::MAX_REVISION
            || request_id.is_nil()
        {
            return Err(PluginError::InvalidContract);
        }
        if self.installer.records()?.revision != revision {
            return Err(PluginError::RevisionConflict);
        }
        Ok(())
    }

    /// Authentic generic admission, directly reusable by the T12 transaction owner.
    /// It does not download, execute, or manufacture an installation acceptance fact.
    pub fn prepare_generic_install(
        &self,
        request: &super::commands::InstallPluginRequestV3,
        now: u64,
    ) -> Result<super::host::trust::VerifiedRelease, PluginError> {
        if self.native_update_in_progress(&request.package_id)? {
            return Err(PluginError::PluginBusy);
        }
        self.validate_mutation_identity(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )?;
        if self.operations.active_for_package(&request.package_id)? {
            return Err(PluginError::PluginBusy);
        }
        let records = self.installer.records()?;
        let previous = records
            .installations
            .iter()
            .find(|r| r.release.package_id == request.package_id);
        let package_records = self.installer.package_records()?;
        let previous_package = package_records
            .iter()
            .find(|r| r.release.package_id == request.package_id);
        if let Some(record) = previous_package {
            self.installer
                .verify_package_history(record, &*self.market)?;
            if self
                .runtime
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&record.connector_instance_id)
            {
                return Err(PluginError::PluginBusy);
            }
        }
        if let Some(record) = previous {
            if self
                .runtime
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&record.connector_instance_id)
            {
                return Err(PluginError::PluginBusy);
            }
        }
        let snapshot = self
            .market
            .cached()
            .ok_or(PluginError::CatalogUnavailable)?;
        let manifest = super::host::manifest::parse_plugin_manifest(
            snapshot
                .plugin_root_bytes(&request.package_id)
                .ok_or(PluginError::ArtifactMismatch)?,
        )?;
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::UnsupportedOperation)?;
        let routine = super::host::routines::resolve_routine(&native.routine)?;
        if routine == super::host::routines::NativeRoutineAdapter::YakBridge
            && native.native.is_none()
        {
            return Err(PluginError::UnsupportedOperation);
        }
        let receipt = snapshot
            .releases()
            .find(|r| r.release.package_id == request.package_id)
            .ok_or(PluginError::CatalogUnavailable)?;
        let verified = self.market.authorize_install(receipt, now)?;
        self.market.trust()?.verify(
            receipt,
            now,
            previous_package
                .map(|record| {
                    (
                        record.release.release_sequence,
                        record.archive_digest.as_str(),
                    )
                })
                .or_else(|| {
                    previous.map(|record| {
                        (
                            record.release.release_sequence,
                            record.archive_digest.as_str(),
                        )
                    })
                }),
        )?;
        manifest.verify_receipt(verified.manifest())?;
        Ok(verified)
    }

    pub async fn install_generic(
        self: &Arc<Self>,
        request: &super::commands::InstallPluginRequestV3,
        now: u64,
    ) -> Result<PluginOperationV3, PluginError> {
        let _guard = self.mutation.lock().await;
        if let Some(operation) = self.operations.find_request(
            &request.package_id,
            &request.request_id.to_string(),
            request.expected_revision,
            None,
        )? {
            if !matches!(
                operation.kind,
                PluginOperationKindV2::Install | PluginOperationKindV2::Update
            ) {
                return Err(PluginError::RevisionConflict);
            }
            let retained_update = self
                .package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&operation.operation_id)
                || self
                    .unconfirmed_maintenance
                    .lock()
                    .map_err(|_| PluginError::StorageUnavailable)?
                    .contains_key(
                        &uuid::Uuid::parse_str(&operation.operation_id)
                            .map_err(|_| PluginError::InvalidContract)?,
                    );
            if operation.kind == PluginOperationKindV2::Update
                && matches!(
                    operation.state,
                    PluginOperationStateV2::Failed | PluginOperationStateV2::Cancelled
                )
                && retained_update
            {
                drop(_guard);
                self.repair_package_update(&operation.operation_id).await?;
                return self.operations.get(&operation.operation_id);
            }
            return Ok(operation);
        }
        let verified = self.prepare_generic_install(request, now)?;
        if self
            .installer
            .package_records()?
            .iter()
            .any(|record| record.release.package_id == request.package_id)
        {
            // A short preflight rejects busy users without queuing. It is not the
            // final asset grant, which is reacquired after verified staging.
            let retained = self
                .package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .get(&request.request_id.to_string())
                .cloned();
            let maintenance = if let Some(retained) = retained {
                let original = serde_json::to_value(&retained.request)
                    .map_err(|_| PluginError::InvalidContract)?;
                let agent = self
                    .agent
                    .read()
                    .await
                    .clone()
                    .ok_or(PluginError::AgentUnavailable)?;
                if original["action"] != "update"
                    || original["resource"]["identity"]["packageId"] != request.package_id
                    || !Arc::ptr_eq(&retained.agent, &agent)
                {
                    return Err(PluginError::RevisionConflict);
                }
                retained
            } else {
                if self
                    .package_maintenance
                    .lock()
                    .map_err(|_| PluginError::StorageUnavailable)?
                    .len()
                    >= 32
                {
                    return Err(PluginError::PluginBusy);
                }
                let grant = self
                    .acquire_resource_maintenance(&request.package_id, request.request_id, "update")
                    .await?;
                self.package_maintenance
                    .lock()
                    .map_err(|_| PluginError::StorageUnavailable)?
                    .insert(request.request_id.to_string(), grant.clone());
                grant
            };
            maintenance.finish("compensated").await?;
            self.package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .remove(&request.request_id.to_string());
        }
        let trusted_root = self
            .market
            .cached()
            .ok_or(PluginError::CatalogUnavailable)?
            .plugin_root_bytes(&request.package_id)
            .ok_or(PluginError::ArtifactMismatch)?
            .to_vec();
        let operation = self.create_generic_install(request, &verified)?;
        let manager = Arc::clone(self);
        let request = super::commands::InstallPluginRequestV3 {
            package_id: request.package_id.clone(),
            expected_revision: request.expected_revision,
            request_id: request.request_id,
        };
        let operation_id = operation.operation_id.clone();
        let task = tauri::async_runtime::spawn(async move {
            let result = manager
                .run_generic_install(&operation_id, &request, &verified, &trusted_root)
                .await;
            let _ = manager.finish_generic_install(&operation_id, result);
        });
        self.operation_tasks
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .insert(operation.operation_id.clone(), task);
        Ok(operation)
    }

    async fn repair_package_update(
        self: &Arc<Self>,
        operation_id: &str,
    ) -> Result<(), PluginError> {
        let mut guard = self.mutation.lock().await;
        let entry = self.operations.entry(operation_id)?;
        let retained = self
            .package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(operation_id)
            .cloned();
        let grant = if let Some(retained) = retained {
            retained
        } else {
            let current = self
                .installer
                .package_records()?
                .into_iter()
                .find(|record| record.release.package_id == entry.operation.package_id)
                .ok_or(PluginError::ResultUnknown)?;
            if current.release.native.is_some()
                && current.archive_digest == entry.target.archive_digest
            {
                self.begin_native_update_observation(operation_id).await?;
                let previous = self
                    .native_update_observation_record(&entry.operation.package_id)?
                    .ok_or(PluginError::ResultUnknown)?;
                if previous.generation > 0 {
                    // The listener owns authentication. Do not hold its mutation
                    // lock while awaiting fresh observation, and never start an
                    // execution Provider to investigate the historical owner.
                    drop(guard);
                    self.wait_for_native_update_observation(&previous).await?;
                    guard = self.mutation.lock().await;
                    // Recheck the same signed transaction after the wait.
                    self.begin_native_update_observation(operation_id).await?;
                }
            }
            if self
                .package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .len()
                >= 32
            {
                return Err(PluginError::PluginBusy);
            }
            let grant = self
                .acquire_resource_maintenance(
                    &entry.operation.package_id,
                    uuid::Uuid::parse_str(operation_id)
                        .map_err(|_| PluginError::InvalidContract)?,
                    "update",
                )
                .await?;
            self.package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .insert(operation_id.to_owned(), grant.clone());
            grant
        };
        let current_agent = self
            .agent
            .read()
            .await
            .clone()
            .ok_or(PluginError::AgentUnavailable)?;
        let request =
            serde_json::to_value(&grant.request).map_err(|_| PluginError::InvalidContract)?;
        if !Arc::ptr_eq(&current_agent, &grant.agent)
            || request["action"] != "update"
            || request["operationId"] != operation_id
            || request["resource"]["identity"]["packageId"] != entry.operation.package_id
        {
            return Err(PluginError::RevisionConflict);
        }
        let record = self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.release.package_id == entry.operation.package_id)
            .ok_or(PluginError::ResultUnknown)?;
        let original_revision = entry
            .target
            .expected_revision
            .ok_or(PluginError::InvalidContract)?;
        let target_matches = record.archive_digest == entry.target.archive_digest
            && record.release.plugin_version == entry.target.plugin_version
            && record.release.release_sequence == entry.target.release_sequence;
        let installer = self.installer.clone();
        let market = self.market.clone();
        let checked = record.clone();
        let id = uuid::Uuid::parse_str(operation_id).map_err(|_| PluginError::InvalidContract)?;
        // Full immutable-asset/history scans must not block the async lifecycle
        // owner. A partially copied destination is never safe compensation.
        let previous = tokio::task::spawn_blocking(move || {
            Self::verify_shared_package(&installer, &market, &checked)?;
            if target_matches && checked.release.native.is_some() {
                installer
                    .previous_package_for_committed_update(
                        &checked.release.package_id,
                        id,
                        original_revision,
                        &checked.archive_digest,
                        &*market,
                    )
                    .map(Some)
            } else {
                Ok(None)
            }
        })
        .await
        .map_err(|_| PluginError::StorageUnavailable)??;
        let revision = self.installer.records()?.revision;
        let committed = if let Some(previous) = previous {
            if request["resource"] != self.installed_resource(&previous)? {
                return Err(PluginError::RevisionConflict);
            }
            true
        } else {
            target_matches && original_revision.checked_add(1) == Some(revision)
        };
        let unchanged = revision == original_revision
            && Self::same_release_resource(
                &self.installed_resource(&record)?,
                &request["resource"],
            );
        if !committed && !unchanged {
            return Err(PluginError::ResultUnknown);
        }
        if committed && record.release.native.is_some() {
            self.quiesce_rhino_session(&record.connector_instance_id)
                .await?;
            if let Some(observation) = self
                .native_update_observation
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .as_mut()
            {
                if observation.operation_id != operation_id {
                    return Err(PluginError::RevisionConflict);
                }
                observation.closed = true;
            }
        }
        if !committed || record.release.native.is_none() {
            self.publish_snapshot().await?;
            grant
                .finish(if committed {
                    "completed"
                } else {
                    "compensated"
                })
                .await?;
            self.package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .remove(operation_id);
        }
        if committed {
            self.update_operation(operation_id, true, |operation| {
                operation.state = PluginOperationStateV2::Running;
                operation.stage = PluginOperationStageV2::Reconciling;
                operation.error = None;
            })?;
            drop(guard);
            let result = self
                .activate_generic_native(operation_id, &entry.operation.package_id)
                .await;
            self.finish_generic_install(operation_id, result)?;
        }
        Ok(())
    }

    async fn begin_native_update_observation(&self, operation_id: &str) -> Result<(), PluginError> {
        let entry = self.operations.entry(operation_id)?;
        if entry.operation.kind != PluginOperationKindV2::Update
            || entry.operation.state != PluginOperationStateV2::Failed
            || self.agent.read().await.is_none()
        {
            return Err(PluginError::PluginBusy);
        }
        let installer = self.installer.clone();
        let market = self.market.clone();
        let id = uuid::Uuid::parse_str(operation_id).map_err(|_| PluginError::InvalidContract)?;
        let revision = entry
            .target
            .expected_revision
            .ok_or(PluginError::InvalidContract)?;
        let previous = tokio::task::spawn_blocking(move || {
            installer.previous_package_for_committed_update(
                &entry.operation.package_id,
                id,
                revision,
                &entry.target.archive_digest,
                &*market,
            )
        })
        .await
        .map_err(|_| PluginError::StorageUnavailable)??;
        if previous.release.native.is_none()
            || self
                .owned_managed
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&previous.connector_instance_id)
            || self
                .failed_preparations
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&previous.connector_instance_id)
            || self
                .runtime
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&previous.connector_instance_id)
        {
            return Err(PluginError::PluginBusy);
        }
        let mut observation = self
            .native_update_observation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if observation
            .as_ref()
            .is_some_and(|existing| existing.operation_id != operation_id)
        {
            return Err(PluginError::PluginBusy);
        }
        if observation.is_none() {
            *observation = Some(NativeUpdateObservation {
                operation_id: operation_id.to_owned(),
                previous,
                closed: false,
            });
        }
        self.rhino_retry.notify_one();
        Ok(())
    }

    fn native_update_observation_record(
        &self,
        package_id: &str,
    ) -> Result<Option<super::host::installer::InstallationRecordV2>, PluginError> {
        Ok(self
            .native_update_observation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .as_ref()
            .filter(|observation| {
                !observation.closed && observation.previous.release.package_id == package_id
            })
            .map(|observation| observation.previous.clone()))
    }

    fn native_update_in_progress(&self, package_id: &str) -> Result<bool, PluginError> {
        if self
            .native_update_observation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .as_ref()
            .is_some_and(|observation| observation.previous.release.package_id == package_id)
        {
            return Ok(true);
        }
        let Some(operation) = self.operations.latest_for_package(package_id)? else {
            return Ok(false);
        };
        if operation.kind != PluginOperationKindV2::Update
            || !matches!(
                operation.state,
                PluginOperationStateV2::Running | PluginOperationStateV2::Failed
            )
        {
            return Ok(false);
        }
        let entry = self.operations.entry(&operation.operation_id)?;
        Ok(self.installer.package_records()?.iter().any(|record| {
            record.release.package_id == package_id
                && record.release.native.is_some()
                && record.archive_digest == entry.target.archive_digest
                && record.release.plugin_version == entry.target.plugin_version
                && record.release.release_sequence == entry.target.release_sequence
        }))
    }

    async fn wait_for_native_update_observation(
        &self,
        previous: &super::host::installer::InstallationRecordV2,
    ) -> Result<(), PluginError> {
        let resource = self.installed_resource(previous)?;
        tokio::time::timeout(std::time::Duration::from_secs(30), async {
            loop {
                let owner = self
                    .cold_observations
                    .lock()
                    .map_err(|_| PluginError::StorageUnavailable)?
                    .get(&previous.connector_instance_id)
                    .cloned();
                if let Some(owner) = owner {
                    let owner = owner.lock().await;
                    if owner.resource == resource
                        && owner.generation == previous.generation
                        && owner.candidate.is_none()
                        && owner.maintenance_operation.is_none()
                        && owner.pending_completion.is_none()
                        && owner.native_lease_generation.is_some()
                        && owner.native_lease_generation
                            == self.rhino_lifecycle.authenticated_bridge_generation()?
                        && owner.terminal.is_some_and(|terminal| {
                            terminal.sequence > 0
                                && terminal.state == super::host::runtime::ExecutionState::Idle
                        })
                    {
                        return Ok(());
                    }
                }
                tokio::time::sleep(std::time::Duration::from_millis(50)).await;
            }
        })
        .await
        .map_err(|_| PluginError::PluginBusy)?
    }

    fn create_generic_install(
        &self,
        request: &super::commands::InstallPluginRequestV3,
        verified: &super::host::trust::VerifiedRelease,
    ) -> Result<PluginOperationV3, PluginError> {
        let operation = PluginOperationV3 {
            schema_version: 3,
            operation_id: uuid::Uuid::new_v4().to_string(),
            package_id: request.package_id.clone(),
            kind: if self
                .installer
                .package_records()?
                .iter()
                .any(|r| r.release.package_id == request.package_id)
                || self
                    .installer
                    .records()?
                    .installations
                    .iter()
                    .any(|r| r.release.package_id == request.package_id)
            {
                PluginOperationKindV2::Update
            } else {
                PluginOperationKindV2::Install
            },
            state: PluginOperationStateV2::Queued,
            stage: PluginOperationStageV2::Queued,
            revision: 1,
            bytes_completed: None,
            bytes_total: Some(verified.archive_length()),
            cancel_requested: false,
            can_cancel: true,
            started_at_ms: now_ms()?,
            updated_at_ms: now_ms()?,
            error: None,
        };
        let operation = self.operations.create(
            operation,
            super::operation::OperationTarget {
                release_sequence: verified.manifest().release_sequence,
                plugin_version: verified.manifest().plugin_version.clone(),
                archive_digest: verified.archive_digest().into(),
                request_id: Some(request.request_id.to_string()),
                expected_revision: Some(request.expected_revision),
                software_identity: None,
            },
            Arc::new(AtomicBool::new(false)),
        )?;
        self.emit_operation(&operation);
        Ok(operation)
    }

    async fn run_generic_install(
        self: &Arc<Self>,
        operation_id: &str,
        request: &super::commands::InstallPluginRequestV3,
        verified: &super::host::trust::VerifiedRelease,
        trusted_root: &[u8],
    ) -> Result<(), PluginError> {
        let entry = self.operations.entry(operation_id)?;
        if entry.cancelled.load(Ordering::Acquire) {
            return Err(PluginError::OperationCancelled);
        }
        self.market
            .authorize_install(&verified.signed, now_ms()? / 1000)?;
        self.update_operation(operation_id, true, |operation| {
            operation.state = PluginOperationStateV2::Running;
            operation.stage = PluginOperationStageV2::Downloading;
        })?;
        let downloads = self.root.join("downloads");
        std::fs::create_dir_all(&downloads).map_err(|_| PluginError::StorageUnavailable)?;
        let manager = Arc::clone(self);
        let key = operation_id.to_owned();
        let progress = Arc::new(move |completed: u64, total: u64| {
            let _ = manager.update_operation(&key, false, |operation| {
                operation.bytes_completed = Some(completed.min(total));
                operation.bytes_total = Some(total);
            });
        });
        #[cfg(all(feature = "plugin-acceptance", debug_assertions))]
        let fixture_bytes = if let Some(source) = self.acceptance.as_ref() {
            let source = source.clone();
            let verified = verified.clone();
            let cancelled = entry.cancelled.clone();
            let progress = progress.clone();
            Some(
                tokio::task::spawn_blocking(move || {
                    source.read_verified(&verified, &cancelled, Some(progress.as_ref()))
                })
                .await
                .map_err(|_| PluginError::StorageUnavailable)??,
            )
        } else {
            None
        };
        #[cfg(not(all(feature = "plugin-acceptance", debug_assertions)))]
        let fixture_bytes: Option<Vec<u8>> = None;
        let bytes = if let Some(bytes) = fixture_bytes {
            bytes
        } else {
            let archive = download::download_for_operation(
                verified,
                &downloads,
                operation_id,
                &entry.cancelled,
                Some(progress.as_ref()),
            )
            .await?;
            std::fs::read(archive.path()).map_err(|_| PluginError::StorageUnavailable)?
        };
        self.commit_generic_package(
            operation_id,
            request,
            verified,
            trusted_root,
            now_ms()? / 1000,
            bytes,
        )
        .await?;
        self.activate_generic_native(operation_id, &request.package_id)
            .await
    }

    fn final_install_time(&self) -> Result<u64, PluginError> {
        #[cfg(test)]
        {
            let fixed = self.final_install_clock.load(Ordering::Acquire);
            if fixed != 0 {
                return Ok(fixed);
            }
        }
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map(|duration| duration.as_secs())
            .map_err(|_| PluginError::InvalidContract)
    }

    /// Same worker core for downloaded bytes and deterministic signed-artifact fixtures.
    async fn commit_generic_package(
        self: &Arc<Self>,
        operation_id: &str,
        request: &super::commands::InstallPluginRequestV3,
        verified: &super::host::trust::VerifiedRelease,
        trusted_root: &[u8],
        accepted_at: u64,
        bytes: Vec<u8>,
    ) -> Result<(), PluginError> {
        let entry = self.operations.entry(operation_id)?;
        if entry.operation.package_id != request.package_id
            || verified.manifest().package_id != request.package_id
            || entry.target.release_sequence != verified.manifest().release_sequence
            || entry.target.plugin_version != verified.manifest().plugin_version
            || entry.target.archive_digest != verified.archive_digest()
            || entry.target.expected_revision != Some(request.expected_revision)
            || entry.target.request_id.as_deref() != Some(request.request_id.to_string().as_str())
        {
            return Err(PluginError::ArtifactMismatch);
        }
        if entry.cancelled.load(Ordering::Acquire) {
            return Err(PluginError::OperationCancelled);
        }
        self.market
            .authorize_install(&verified.signed, accepted_at)?;
        if !self.market.cached().is_some_and(|snapshot| {
            snapshot.plugin_root_bytes(&request.package_id) == Some(trusted_root)
        }) {
            return Err(PluginError::ArtifactMismatch);
        }
        let previous_package = self
            .installer
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == request.package_id);
        if let Some(record) = &previous_package {
            self.installer
                .verify_package_history(record, &*self.market)?;
        }
        let expected_previous = previous_package.clone();
        let target_has_native = verified.manifest().native.is_some();
        let previous_legacy = self
            .installer
            .records()?
            .installations
            .into_iter()
            .find(|r| r.release.package_id == request.package_id);
        let connector = previous_package
            .as_ref()
            .map(|r| r.connector_instance_id.clone())
            .or_else(|| previous_legacy.map(|r| r.connector_instance_id))
            .unwrap_or_else(|| format!("ci_{}", uuid::Uuid::new_v4().simple()));
        let final_receipt = verified.signed.clone();
        let final_root = trusted_root.to_vec();
        let installer = Arc::clone(&self.installer);
        let verified = verified.clone();
        let trusted_root = trusted_root.to_vec();
        let operation_uuid =
            uuid::Uuid::parse_str(operation_id).map_err(|_| PluginError::InvalidContract)?;
        let expected_revision = request.expected_revision;
        let manager = Arc::clone(self);
        let key = operation_id.to_owned();
        let cancelled = entry.cancelled.clone();
        let prepared = tokio::task::spawn_blocking(move || {
            installer.stage_package(
                &verified,
                &bytes,
                &super::host::installer::PackageInstallOperationContext {
                    cancelled: &cancelled,
                    operation_id: operation_uuid,
                    connector_id: &connector,
                    expected_revision,
                    accepted_at,
                    trusted_plugin_root: &trusted_root,
                    report_stage: |stage| {
                        let _ = manager.update_operation(&key, true, |operation| {
                            operation.state = PluginOperationStateV2::Running;
                            operation.stage = match stage {
                                super::host::installer::InstallProgressStage::Extracting => {
                                    PluginOperationStageV2::Extracting
                                }
                                super::host::installer::InstallProgressStage::Verifying => {
                                    PluginOperationStageV2::Verifying
                                }
                                super::host::installer::InstallProgressStage::Publishing => {
                                    PluginOperationStageV2::Publishing
                                }
                                super::host::installer::InstallProgressStage::Activating => {
                                    PluginOperationStageV2::Activating
                                }
                            };
                            operation.can_cancel = matches!(
                                stage,
                                super::host::installer::InstallProgressStage::Extracting
                                    | super::host::installer::InstallProgressStage::Verifying
                            );
                        });
                    },
                },
            )
        })
        .await
        .map_err(|_| PluginError::StorageUnavailable)??;
        let _guard = self.mutation.lock().await;
        let maintenance = if let Some(previous) = previous_package {
            if self
                .package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .len()
                >= 32
            {
                let installer = self.installer.clone();
                tokio::task::spawn_blocking(move || installer.discard_prepared_package(prepared))
                    .await
                    .map_err(|_| PluginError::StorageUnavailable)??;
                return Err(PluginError::PluginBusy);
            }
            let granted = self
                .acquire_resource_maintenance(&request.package_id, operation_uuid, "update")
                .await;
            let grant = match granted {
                Ok(grant) => grant,
                Err(error) => {
                    let installer = self.installer.clone();
                    tokio::task::spawn_blocking(move || {
                        installer.discard_prepared_package(prepared)
                    })
                    .await
                    .map_err(|_| PluginError::StorageUnavailable)??;
                    return Err(error);
                }
            };
            self.package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .insert(operation_id.to_owned(), grant.clone());
            let owned = self
                .owned_managed
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .get(&previous.connector_instance_id)
                .cloned();
            let settled = async {
                self.validate_mutation_identity(
                    &request.package_id,
                    request.expected_revision,
                    request.request_id,
                )?;
                if let Some(owned) = owned {
                    self.stop_owned_under_grant(&owned, &grant).await?;
                    self.publish_snapshot().await?;
                }
                if previous.release.native.is_some() {
                    // The old native lease must close under this exact grant
                    // before the new package can replace its installation fact.
                    self.quiesce_rhino_session(&previous.connector_instance_id)
                        .await?;
                }
                Ok::<_, PluginError>(())
            }
            .await;
            if let Err(error) = settled {
                let installer = self.installer.clone();
                tokio::task::spawn_blocking(move || installer.discard_prepared_package(prepared))
                    .await
                    .map_err(|_| PluginError::StorageUnavailable)??;
                return Err(error);
            }
            Some(grant)
        } else {
            None
        };
        let installer = self.installer.clone();
        let manager = self.clone();
        let key = operation_id.to_owned();
        let cancelled = entry.cancelled.clone();
        let (publication, safely_unpublished) = tokio::task::spawn_blocking(move || {
            let outcome = installer.commit_staged_package_with_publication(
                prepared,
                &cancelled,
                |stage| {
                    let _ = manager.update_operation(&key, true, |operation| {
                        operation.state = PluginOperationStateV2::Running;
                        operation.stage = match stage {
                            super::host::installer::InstallProgressStage::Publishing => {
                                PluginOperationStageV2::Publishing
                            }
                            super::host::installer::InstallProgressStage::Activating => {
                                PluginOperationStageV2::Activating
                            }
                            super::host::installer::InstallProgressStage::Extracting => {
                                PluginOperationStageV2::Extracting
                            }
                            super::host::installer::InstallProgressStage::Verifying => {
                                PluginOperationStageV2::Verifying
                            }
                        };
                        operation.can_cancel = false;
                    });
                },
                |save| {
                    manager.market.with_install_authority(
                        &final_receipt,
                        &final_root,
                        || manager.final_install_time(),
                        save,
                    )
                },
            )?;
            Ok::<_, PluginError>(match outcome {
                super::host::installer::PackageCommitOutcome::Committed(record) => {
                    (Ok(*record), false)
                }
                super::host::installer::PackageCommitOutcome::SafelyUnpublished(error) => {
                    (Err(error), true)
                }
            })
        })
        .await
        .map_err(|_| PluginError::StorageUnavailable)??;
        if let Err(error) = publication {
            if safely_unpublished && self.installer.records()?.revision == request.expected_revision
            {
                if let (Some(grant), Some(previous)) =
                    (maintenance.as_ref(), expected_previous.as_ref())
                {
                    let current = self
                        .installer
                        .package_records()?
                        .into_iter()
                        .find(|record| {
                            record.connector_instance_id == previous.connector_instance_id
                        })
                        .ok_or(PluginError::ResultUnknown)?;
                    if serde_json::to_value(&current).map_err(|_| PluginError::InvalidContract)?
                        == serde_json::to_value(previous)
                            .map_err(|_| PluginError::InvalidContract)?
                    {
                        // Exact original Store and private asset cleanup are proven,
                        // and the aborted journal is durable.
                        // Any stopped owner already has its exact terminal observation
                        // published under this grant. Never restart or replay it here.
                        grant.finish("compensated").await?;
                        self.package_maintenance
                            .lock()
                            .map_err(|_| PluginError::StorageUnavailable)?
                            .remove(operation_id);
                    }
                }
            }
            return Err(error);
        }
        if let Some(maintenance) = maintenance {
            // A committed asset is not a completed update until its actual owner ACKs.
            // Unknown publication/ACK retains the same grant and journal for repair.
            if !target_has_native {
                self.publish_snapshot().await?;
                maintenance.finish("completed").await?;
                self.package_maintenance
                    .lock()
                    .map_err(|_| PluginError::StorageUnavailable)?
                    .remove(operation_id);
            }
        }
        self.update_operation(operation_id, true, |operation| {
            operation.stage = PluginOperationStageV2::Reconciling;
            operation.can_cancel = false;
        })?;
        self.get(&request.package_id)?;
        Ok(())
    }

    async fn activate_generic_native(
        self: &Arc<Self>,
        operation_id: &str,
        package_id: &str,
    ) -> Result<(), PluginError> {
        self.reconcile_native(package_id, Some(operation_id), None)
            .await
    }

    async fn retained_update_for_native_activation(
        &self,
        operation_id: Option<&str>,
        record: &super::host::installer::InstallationRecordV2,
    ) -> Result<Option<(String, ResourceMaintenance)>, PluginError> {
        let Some(operation_id) = operation_id else {
            if self
                .package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .values()
                .any(|grant| {
                    serde_json::to_value(&grant.request).is_ok_and(|request| {
                        request["action"] == "update"
                            && request["resource"]["identity"]["packageId"]
                                == record.release.package_id
                    })
                })
            {
                return Err(PluginError::PluginBusy);
            }
            return Ok(None);
        };
        let entry = self.operations.entry(operation_id)?;
        if entry.operation.kind != PluginOperationKindV2::Update {
            return Ok(None);
        }
        let grant = self
            .package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(operation_id)
            .cloned()
            .ok_or(PluginError::PluginBusy)?;
        let agent = self
            .agent
            .read()
            .await
            .clone()
            .ok_or(PluginError::AgentUnavailable)?;
        let request = super::host::secrets::checked_maintenance(&grant.request, &grant.decision)?;
        if !Arc::ptr_eq(&agent, &grant.agent)
            || request["action"] != "update"
            || request["operationId"] != operation_id
            || request["resource"]["identity"] != self.installed_resource(record)?["identity"]
            || entry.operation.package_id != record.release.package_id
            || entry.target.archive_digest != record.archive_digest
            || entry.target.plugin_version != record.release.plugin_version
            || entry.target.release_sequence != record.release.release_sequence
        {
            return Err(PluginError::RevisionConflict);
        }
        Ok(Some((operation_id.to_owned(), grant)))
    }

    async fn finish_native_update(
        &self,
        operation_id: &str,
        grant: &ResourceMaintenance,
        record: &super::host::installer::InstallationRecordV2,
    ) -> Result<(), PluginError> {
        if record.native_activation == super::host::installer::NativeActivationStateV2::Repair {
            // Package presence cannot settle an unresolved native apply.
            // Retain the exact grant and journal for read-back, without replay.
            return Err(record.native_error.unwrap_or(PluginError::ResultUnknown));
        }
        self.publish_native_observation().await?;
        grant.finish("completed").await?;
        self.package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .remove(operation_id);
        {
            let mut observation = self
                .native_update_observation
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?;
            if observation
                .as_ref()
                .is_some_and(|observation| observation.operation_id == operation_id)
            {
                *observation = None;
            }
        }
        // Rearm only after the update owner ACK. The normal listener still
        // checks actual software readiness and the desired enabled flag.
        self.rhino_lifecycle.replace_release(
            Some(ReleaseIdentityV1 {
                package_id: record.release.package_id.clone(),
                version: record.release.plugin_version.clone(),
                sha256: record.archive_digest.clone(),
            }),
            self.packages.rhino.state()?.installation_state,
        )?;
        self.rhino_retry.notify_one();
        Ok(())
    }

    /// One route for post-install, the existing Rhino listener, and explicit retry.
    async fn reconcile_native(
        &self,
        package_id: &str,
        operation_id: Option<&str>,
        expected_revision: Option<u64>,
    ) -> Result<(), PluginError> {
        use super::host::installer::NativeActivationStateV2;
        let _guard = self.mutation.lock().await;
        if operation_id.is_none() && self.native_update_in_progress(package_id)? {
            return Err(PluginError::PluginBusy);
        }
        if self.pending_package_removal(package_id)? {
            return Err(PluginError::PluginBusy);
        }
        if self.native_update_observation_record(package_id)?.is_some() {
            return Err(PluginError::PluginBusy);
        }
        if let Some(expected) = expected_revision {
            if self.installer.records()?.revision != expected {
                return Err(PluginError::RevisionConflict);
            }
        }
        let cancelled = if let Some(operation_id) = operation_id {
            let entry = self.operations.entry(operation_id)?;
            if entry.operation.package_id != package_id {
                return Err(PluginError::InvalidContract);
            }
            entry.cancelled.clone()
        } else {
            if self.operations.active_for_package(package_id)? {
                return Err(PluginError::PluginBusy);
            }
            Arc::new(AtomicBool::new(false))
        };
        let installed = self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.release.package_id == package_id)
            .ok_or(PluginError::InvalidContract)?;
        if installed.release.native.is_none() {
            return Ok(());
        }
        let update = self
            .retained_update_for_native_activation(operation_id, &installed)
            .await?;
        if self.settle_retained_native_activation(&installed).await? {
            return Ok(());
        }
        if cancelled.load(Ordering::Acquire) {
            return Err(PluginError::PluginBusy);
        }
        if matches!(
            installed.native_activation,
            NativeActivationStateV2::PendingStart | NativeActivationStateV2::Active
        ) {
            if let Some((id, grant)) = &update {
                self.finish_native_update(id, grant, &installed).await?;
            }
            return Ok(());
        }
        let identities = match self.packages.rhino.detect() {
            Ok(identities) => identities,
            Err(error) => {
                self.installer.record_native_state(
                    &installed.connector_instance_id,
                    NativeActivationStateV2::PendingSoftware,
                    error,
                )?;
                // Initial package installation may wait for software, but an
                // admitted update still owes settlement on its original grant.
                return if update.is_some() { Err(error) } else { Ok(()) };
            }
        };
        let Some(software) = self.observe_native_install_condition(&installed, identities)? else {
            if let Some((id, grant)) = &update {
                self.finish_native_update(id, grant, &installed).await?;
            }
            return Ok(());
        };
        let installer = self.installer.clone();
        let market = self.market.clone();
        let checked = installed.clone();
        let rules = tokio::task::spawn_blocking(move || {
            Self::verify_shared_package(&installer, &market, &checked)?;
            let manifest = super::host::manifest::parse_plugin_manifest(
                checked.trusted_plugin_root.as_bytes(),
            )?;
            let native = manifest
                .native
                .as_ref()
                .ok_or(PluginError::UnsupportedOperation)?;
            if super::host::routines::resolve_routine(&native.routine)?
                != super::host::routines::NativeRoutineAdapter::YakBridge
            {
                return Err(PluginError::UnsupportedOperation);
            }
            Self::configuration_rules_for_verified_manifest(
                &installer,
                &market,
                &checked.release.package_id,
                &manifest,
                Some(&checked),
            )
        })
        .await
        .map_err(|_| PluginError::StorageUnavailable)??;
        let desired = self.installer.configuration(package_id)?;
        if desired.revision == 0 {
            let defaults = rules
                .ordinary_schema
                .get("properties")
                .and_then(serde_json::Value::as_object)
                .map(|properties| {
                    properties
                        .iter()
                        .filter_map(|(name, property)| {
                            property
                                .get("default")
                                .map(|value| (name.clone(), value.clone()))
                        })
                        .collect::<serde_json::Map<String, serde_json::Value>>()
                })
                .unwrap_or_default();
            let values = serde_json::Value::Object(defaults);
            super::host::manifest::validate_configuration(&rules.ordinary_schema, &values)?;
            self.installer.save_configuration(
                package_id,
                self.installer.records()?.revision,
                0,
                &rules.ordinary_schema,
                values,
            )?;
        }
        let (maintenance_id, maintenance) = if let Some((id, grant)) = &update {
            (
                uuid::Uuid::parse_str(id).map_err(|_| PluginError::InvalidContract)?,
                grant.clone(),
            )
        } else {
            let id = uuid::Uuid::new_v4();
            let grant = self
                .acquire_resource_maintenance(package_id, id, "activate")
                .await?;
            self.package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .insert(id.to_string(), grant.clone());
            (id, grant)
        };
        let installer = self.installer.clone();
        let native = self.packages.rhino.clone();
        let market = self.market.clone();
        let result = tokio::task::spawn_blocking(move || {
            installer.activate_package(
                &installed.connector_instance_id,
                software,
                &*market,
                &cancelled,
                |record, directory| native.reconcile_native_install(record, directory),
            )
        })
        .await
        .map_err(|_| PluginError::StorageUnavailable)?;
        match result {
            Ok(record) => {
                // Native installation and asset verification may outlast the
                // Agent's execution-observation deadline. Sample the existing
                // owners after that work; Host liveness cannot refresh old idle.
                if let Some((id, grant)) = &update {
                    self.finish_native_update(id, grant, &record).await?;
                } else {
                    self.settle_retained_native_activation(&record).await?;
                }
                Ok(())
            }
            Err(error) => {
                if update.is_some() {
                    // Keep the exact update grant and native journal. A failed
                    // native apply is not a completed or compensatable update.
                    return Err(error);
                }
                self.publish_native_observation().await?;
                maintenance.finish("repairRequired").await?;
                self.package_maintenance
                    .lock()
                    .map_err(|_| PluginError::StorageUnavailable)?
                    .remove(&maintenance_id.to_string());
                Err(error)
            }
        }
    }

    async fn settle_retained_native_activation(
        &self,
        record: &super::host::installer::InstallationRecordV2,
    ) -> Result<bool, PluginError> {
        use super::host::installer::NativeActivationStateV2;
        let retained = self
            .package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .iter()
            .filter_map(|(key, grant)| {
                let request = serde_json::to_value(&grant.request).ok()?;
                (request["action"] == "activate"
                    && request["resource"]["identity"]["packageId"] == record.release.package_id)
                    .then(|| (key.clone(), grant.clone(), request))
            })
            .collect::<Vec<_>>();
        if retained.len() > 1 {
            return Err(PluginError::ResultUnknown);
        }
        let Some((key, grant, request)) = retained.into_iter().next() else {
            return Ok(false);
        };
        let agent = self
            .agent
            .read()
            .await
            .clone()
            .ok_or(PluginError::AgentUnavailable)?;
        if !Arc::ptr_eq(&agent, &grant.agent)
            || request["resource"] != self.installed_resource(record)?
        {
            return Err(PluginError::RevisionConflict);
        }
        let observed = match record.native_activation {
            NativeActivationStateV2::PendingStart | NativeActivationStateV2::Active => {
                "pendingActivation"
            }
            NativeActivationStateV2::Repair => "repairRequired",
            _ => return Err(PluginError::ResultUnknown),
        };
        // Retrying a known publication/completion uses the same retained grant,
        // not another native action, even when the native phase is already ready.
        self.publish_native_observation().await?;
        grant.finish(observed).await?;
        self.package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .remove(&key);
        Ok(true)
    }

    fn observe_native_install_condition(
        &self,
        installed: &super::host::installer::InstallationRecordV2,
        identities: Vec<SoftwareIdentityV1>,
    ) -> Result<Option<SoftwareIdentityV1>, PluginError> {
        let observed_product = identities
            .iter()
            .any(|software| software.product == installed.release.software.product);
        let compatible = identities.into_iter().find(|software| {
            software.compatibility == Compatibility::Compatible
                && software.product == installed.release.software.product
                && software.architecture == installed.release.platform.architecture
                && installed
                    .release
                    .software
                    .supported_builds
                    .contains(&software.exact_build)
        });
        if compatible.is_none()
            && installed.native_activation
                == super::host::installer::NativeActivationStateV2::PendingSoftware
        {
            self.installer.record_native_state(
                &installed.connector_instance_id,
                super::host::installer::NativeActivationStateV2::PendingSoftware,
                observed_product.then_some(PluginError::UnsupportedRhinoVersion),
            )?;
        }
        Ok(compatible)
    }

    fn finish_generic_install(
        &self,
        operation_id: &str,
        result: Result<(), PluginError>,
    ) -> Result<PluginOperationV3, PluginError> {
        self.update_operation(operation_id, true, |operation| {
            operation.can_cancel = false;
            match result {
                Ok(()) => {
                    operation.state = PluginOperationStateV2::Succeeded;
                    operation.stage = PluginOperationStageV2::Completed;
                    operation.error = None;
                }
                Err(error) => {
                    operation.state = if error == PluginError::OperationCancelled {
                        PluginOperationStateV2::Cancelled
                    } else {
                        PluginOperationStateV2::Failed
                    };
                    operation.error = Some(error);
                }
            }
        })
    }

    pub async fn set_configuration(
        &self,
        request: super::commands::SetPluginConfigurationRequestV1,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        let _guard = self.mutation.lock().await;
        self.validate_intent(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )
        .await?;
        self.save_configuration(
            &request.package_id,
            request.expected_revision,
            request.values,
        )?;
        self.publish_snapshot().await?;
        self.get(&request.package_id)
    }

    pub fn save_configuration(
        &self,
        package_id: &str,
        expected_revision: u64,
        values: serde_json::Value,
    ) -> Result<super::host::types::PluginConfigurationV1, PluginError> {
        let (manifest, rules) =
            Self::configuration_inputs_from(&self.installer, &self.market, package_id)?;
        let configuration = self.installer.configuration(package_id)?;
        super::host::manifest::validate_configuration(&rules.ordinary_schema, &values)?;
        let saved = self.installer.save_configuration(
            package_id,
            expected_revision,
            configuration.revision,
            &rules.ordinary_schema,
            values,
        )?;
        self.configuration_with_verified_inputs(package_id, &manifest, rules, saved)
    }

    fn compatible_resource_software<'a>(
        release: &super::host::types::ReleaseManifestV1,
        detected: &'a [SoftwareIdentityV1],
    ) -> Option<&'a SoftwareIdentityV1> {
        detected.iter().find(|identity| {
            identity.compatibility == Compatibility::Compatible
                && identity.product == release.software.product
                && identity.architecture == release.platform.architecture
                && release
                    .software
                    .supported_builds
                    .contains(&identity.exact_build)
        })
    }

    /// Generic entrypoints stay closed until a trusted native bootstrap and resource
    /// admission are both available. Signed preview and desired configuration remain readable.
    pub async fn ensure_provider(
        &self,
        package_id: &str,
        configuration: &super::host::types::PluginConfigurationV1,
    ) -> Result<super::host::agent_contract_generated::ConnectorDescriptorV2, PluginError> {
        self.ensure_provider_with_native(package_id, configuration, None)
            .await
    }

    async fn ensure_provider_with_native(
        &self,
        package_id: &str,
        configuration: &super::host::types::PluginConfigurationV1,
        native_context: Option<&NativeProviderContext>,
    ) -> Result<super::host::agent_contract_generated::ConnectorDescriptorV2, PluginError> {
        if native_context.is_some_and(|context| {
            context.previous_session_state
                != super::rhino::bridge_control::PreviousSessionStateV2::Quiescent
        }) {
            // A new installation or an old Provider's idle frame cannot overrule
            // the native executor's explicit unknown background-work evidence.
            return Err(PluginError::PluginBusy);
        }
        // A native session must remain responsive to quiesce while a mutator owns
        // this lock and waits for its session guard. Retry before acquiring any
        // maintenance grant or candidate, rather than queue behind that mutator.
        let _guard = if native_context.is_some() {
            self.mutation
                .try_lock()
                .map_err(|_| PluginError::PluginBusy)?
        } else {
            self.mutation.lock().await
        };
        let expected_store_revision = self.installer.records()?.revision;
        self.ensure_provider_under_mutation(
            package_id,
            configuration,
            native_context,
            None,
            expected_store_revision,
            &_guard,
        )
        .await
        .map(|(descriptor, _)| descriptor)
    }

    // The caller owns the same mutation guard throughout prepare and verify.
    // Installer lifecycle observations have their own writer, so every Store
    // transition still uses the caller's exact causal revision, never a reread.
    async fn ensure_provider_under_mutation(
        &self,
        package_id: &str,
        configuration: &super::host::types::PluginConfigurationV1,
        native_context: Option<&NativeProviderContext>,
        software_context: Option<&super::host::types::SoftwareIdentityV1>,
        mut expected_store_revision: u64,
        _mutation_guard: &tokio::sync::MutexGuard<'_, ()>,
    ) -> Result<
        (
            super::host::agent_contract_generated::ConnectorDescriptorV2,
            u64,
        ),
        PluginError,
    > {
        #[cfg(test)]
        let preparation_started = std::time::Instant::now();
        if self.installer.records()?.revision != expected_store_revision {
            return Err(PluginError::RevisionConflict);
        }
        if self.pending_package_removal(package_id)? {
            return Err(PluginError::PluginBusy);
        }
        if self.native_update_in_progress(package_id)? {
            return Err(PluginError::PluginBusy);
        }
        let installed = self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.release.package_id == package_id)
            .ok_or(PluginError::InvalidContract)?;
        self.check_preparation_capacity(&installed.connector_instance_id)?;
        let installer = self.installer.clone();
        let market = self.market.clone();
        let checked_installation = installed.clone();
        let (directory, startup_schema, lifecycle_schema, rules) =
            tokio::task::spawn_blocking(move || {
                Self::verify_shared_package(&installer, &market, &checked_installation)?;
                let manifest = super::host::manifest::parse_plugin_manifest(
                    checked_installation.trusted_plugin_root.as_bytes(),
                )?;
                let rules = Self::configuration_rules_for_verified_manifest(
                    &installer,
                    &market,
                    &checked_installation.release.package_id,
                    &manifest,
                    Some(&checked_installation),
                )?;
                Ok::<_, PluginError>((
                    installer.package_path(&checked_installation.release)?,
                    installer
                        .package_schema(&checked_installation, "startup-envelope.schema.json")?,
                    installer.package_schema(&checked_installation, "lifecycle.schema.json")?,
                    rules,
                ))
            })
            .await
            .map_err(|_| PluginError::StorageUnavailable)??;
        let current = self.installer.configuration(package_id)?;
        if !installed.enabled {
            return Err(PluginError::AttachmentRejected);
        }
        let manifest =
            super::host::manifest::parse_plugin_manifest(installed.trusted_plugin_root.as_bytes())?;
        let routine = super::host::routines::resolve_routine(
            &manifest
                .native
                .as_ref()
                .ok_or(PluginError::InvalidContract)?
                .routine,
        )?;
        match (routine, native_context) {
            (super::host::routines::NativeRoutineAdapter::YakBridge, Some(context))
                if context.previous_session_state
                    == super::rhino::bridge_control::PreviousSessionStateV2::Quiescent
                    && self.rhino_lifecycle.authenticated_bridge_generation()?
                        == Some(context.generation)
                    && context.provider_build_id == installed.release.provider_build_id
                    && installed.release.native.as_ref().is_some_and(|native| {
                        native.contract_digest == context.contract_digest
                    }) => {}
            (super::host::routines::NativeRoutineAdapter::ManagedProvider, None) => {}
            _ => return Err(PluginError::AttachmentRejected),
        }
        if configuration.package_id != package_id
            || configuration.schema_version != 1
            || configuration.revision != current.revision
            || configuration.effective_resource_revision != current.effective_resource_revision
            || configuration.values != current.values
        {
            return Err(PluginError::RevisionConflict);
        }
        let existing = self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(&installed.connector_instance_id)
            .cloned();
        if let Some(existing) = existing.as_ref() {
            let descriptor = serde_json::to_value(&existing.descriptor)
                .map_err(|_| PluginError::InvalidContract)?;
            if Self::same_release_resource(&descriptor, &self.installed_resource(&installed)?)
                && Self::can_reuse_managed_configuration(
                    &descriptor,
                    &current,
                    existing.native_lease_generation,
                    native_context.map(|context| context.generation),
                    software_context,
                )?
            {
                let mut process = existing.process.lock().await;
                if process
                    .as_mut()
                    .is_some_and(|process| process.is_running().unwrap_or(false))
                {
                    if self.installer.records()?.revision != expected_store_revision {
                        return Err(PluginError::RevisionConflict);
                    }
                    return Ok((existing.descriptor.clone(), expected_store_revision));
                }
                return Err(PluginError::ProviderExited);
            }
        }
        let software = software_context
            .cloned()
            .or_else(|| installed.software_identity.clone())
            .or_else(|| {
                self.packages
                    .resolve(package_id)
                    .ok()
                    .and_then(|package| package.detect().ok())
                    .and_then(|software| {
                        software.into_iter().find(|software| {
                            software.compatibility == Compatibility::Compatible
                                && software.product == installed.release.software.product
                                && installed
                                    .release
                                    .software
                                    .supported_builds
                                    .contains(&software.exact_build)
                        })
                    })
            })
            .ok_or(PluginError::InvalidContract)?;
        if software.compatibility != Compatibility::Compatible
            || software.product != installed.release.software.product
            || software.architecture != installed.release.platform.architecture
            || !installed
                .release
                .software
                .supported_builds
                .contains(&software.exact_build)
        {
            return Err(PluginError::InvalidContract);
        }
        let mut desired = current;
        if desired.revision == 0 {
            let defaults = rules
                .ordinary_schema
                .get("properties")
                .and_then(serde_json::Value::as_object)
                .map(|properties| {
                    properties
                        .iter()
                        .filter_map(|(name, property)| {
                            property
                                .get("default")
                                .map(|value| (name.clone(), value.clone()))
                        })
                        .collect::<serde_json::Map<String, serde_json::Value>>()
                })
                .unwrap_or_default();
            let values = serde_json::Value::Object(defaults);
            super::host::manifest::validate_configuration(&rules.ordinary_schema, &values)?;
            desired = self.installer.save_configuration(
                package_id,
                expected_store_revision,
                0,
                &rules.ordinary_schema,
                values,
            )?;
            expected_store_revision = expected_store_revision
                .checked_add(1)
                .filter(|revision| *revision <= super::host::types::MAX_REVISION)
                .ok_or(PluginError::RevisionConflict)?;
        }
        #[cfg(test)]
        eprintln!(
            "control resource preflight elapsedMs={}",
            preparation_started.elapsed().as_millis()
        );
        if let Some(context) = native_context {
            self.observe_native_cold_resource(&installed, context)
                .await?;
        }
        let maintenance = self
            .acquire_resource_maintenance(package_id, uuid::Uuid::new_v4(), "configure")
            .await?;
        let preparation =
            self.reserve_preparation(&installed.connector_instance_id, maintenance.clone())?;
        let mut preparation = preparation.lock().await;
        let result = async {
        let store_revision = expected_store_revision;
        let secret_store = super::host::secrets::SecretStore::new(self.installer.clone(),
            self.packages.dlubal_rfem.native_secret_store());
        let secrets = if existing.is_some() {
            secret_store.read_for_prepared_target(package_id, store_revision, &desired,
                &maintenance.request, &maintenance.decision)?
        } else {
            secret_store.read_for_start(package_id,
                (store_revision, desired.revision, desired.credential_bundle_revision()?),
                &maintenance.request, &maintenance.decision)?
        };
        let generation = installed.generation.checked_add(1).filter(|generation| *generation <= super::host::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        let reservation = std::net::TcpListener::bind("127.0.0.1:0").map_err(|_| PluginError::PortInUse)?;
        let port = reservation.local_addr().map_err(|_| PluginError::PortInUse)?.port();
        let bearer = super::host::process::generation_bearer()?;
        let checked_data = self.installer.prepare_resource_data_directory(&installed.connector_instance_id)?;
        let data = self.root.join("runtime-state").join(&installed.connector_instance_id);
        if data.canonicalize().map_err(|_| PluginError::InvalidContract)? != checked_data {
            return Err(PluginError::InvalidContract);
        }
        let mut envelope = serde_json::json!({"schemaVersion":installed.release.startup_envelope_version,
            "mode":"execution","connectorInstanceId":installed.connector_instance_id,"generation":generation,
            "bind":{"host":"127.0.0.1","port":port,"path":"/mcp"},"bearerToken":bearer.as_str(),
            "providerBuildId":installed.release.provider_build_id,"data":{"stateDirectory":data.to_str().ok_or(PluginError::InvalidContract)?},
            "software":{"safeIdentity":software.safe_identity,"build":software.exact_build}});
        if let Some(context) = native_context {
            envelope["nativeContext"] = context.private_value();
        }
        if startup_schema["properties"].get("configuration").is_some() {
            let mut private_configuration = desired.values.clone();
            for (field, value) in &secrets { private_configuration[field] = serde_json::json!(value.expose_str()); }
            envelope["configuration"] = private_configuration;
        } else if !secrets.is_empty() || desired.values != serde_json::json!({}) {
            clear_bootstrap_strings(&mut envelope);
            return Err(PluginError::InvalidContract);
        }
        let validation = super::host::manifest::validate_configuration(&startup_schema, &envelope);
        let bytes = serde_json::to_vec(&envelope).map(Zeroizing::new).map_err(|_| PluginError::InvalidContract);
        clear_bootstrap_strings(&mut envelope);
        validation?;
        let bytes = bytes?;
        drop(secrets);
        drop(reservation);
        // A Provider may hold an exclusive lifetime lock on this connector's
        // execution journal. Hand over that same directory only after Agent
        // maintenance admission and the exact old owner's terminal proof; do
        // not start a competing generation or evade the lock with fresh state.
        if self.installer.records()?.revision != store_revision {
            return Err(PluginError::RevisionConflict);
        }
        if let Some(context) = native_context {
            self.rhino_lifecycle.with_authenticated_bridge(context.generation, || Ok(()))?;
        }
        if let Some(existing) = existing.as_ref() {
            self.handover_prepared_resource(existing, &maintenance).await?;
        }
        preparation.spawn_attempted = true;
        let spawned = super::host::runtime::ManagedProviderProcess::spawn_owned(
            &directory.join(&installed.release.entrypoint), &directory, &installed.release.module, generation).await;
        if matches!(spawned, Err(PluginError::ProviderStartFailed)) { preparation.spawn_attempted = false; }
        preparation.candidate = Some(spawned?);
        if let Some(context) = native_context {
            // Any partial stdin write can expose this lease's execution token.
            // Failed preflight/spawn alone never transfers that credential.
            context.execution_credential_exported.store(true, Ordering::Release);
        }
        let ready = preparation.candidate.as_mut().ok_or(PluginError::ResultUnknown)?
            .bootstrap(&bytes, std::time::Duration::from_secs(30)).await?;
        drop(bytes);
        let ready: serde_json::Value = serde_json::from_slice(&ready).map_err(|_| PluginError::InvalidContract)?;
        super::host::manifest::validate_configuration(&lifecycle_schema, &ready)?;
        if ready != serde_json::json!({"schemaVersion":installed.release.startup_envelope_version,
            "kind":"ready","mode":"execution","connectorInstanceId":installed.connector_instance_id,
            "generation":generation,"providerBuildId":installed.release.provider_build_id,"port":port})
        { return Err(PluginError::AttachmentRejected); }
        let mut descriptor = self.installed_resource(&installed)?;
        descriptor["configurationRevision"] = serde_json::json!(desired.revision);
        descriptor["resourceRevision"] = serde_json::json!(desired.revision);
        descriptor["connectorInstanceId"] = serde_json::json!(installed.connector_instance_id);
        descriptor["generation"] = serde_json::json!(generation);
        descriptor["url"] = serde_json::json!(format!("http://127.0.0.1:{port}/mcp"));
        descriptor["bearerToken"] = serde_json::json!(bearer.as_str());
        descriptor["softwareIdentity"] = serde_json::json!(software.safe_identity);
        descriptor["connectionState"] = serde_json::json!(if native_context.is_some() {
            "connected"
        } else {
            "unverified"
        });
        descriptor["ordinaryConfiguration"] = desired.values.clone();
        let descriptor = super::host::agent_contract_validation::decode_private_control(
            &serde_json::to_vec(&descriptor).map_err(|_| PluginError::InvalidContract)?)?;
        self.finalize_prepared_resource_with_native(&maintenance, (store_revision, &desired),
            (descriptor, &software), &mut preparation.candidate,
            Some(Arc::new(super::host::runtime::SchemaBoundStatusDecoder::new(
                lifecycle_schema, installed.connector_instance_id.clone()))),
            native_context.map(|context| context.generation)).await
            .and_then(|descriptor| {
                let committed_revision = store_revision.checked_add(1)
                    .filter(|revision| *revision <= super::host::types::MAX_REVISION)
                    .ok_or(PluginError::RevisionConflict)?;
                Ok((descriptor, committed_revision))
            })
        }.await;
        if let Err(error) = &result {
            drop(preparation);
            self.compensate_preparation_failure(&installed.connector_instance_id, error)
                .await?;
        } else {
            drop(preparation);
            self.failed_preparations
                .lock()
                .map_err(|_| PluginError::ResultUnknown)?
                .remove(&installed.connector_instance_id);
        }
        result
    }

    fn can_reuse_managed_configuration(
        descriptor: &serde_json::Value,
        current: &super::host::configuration::ConfigurationRecord,
        native_lease_generation: Option<u64>,
        target_native_lease_generation: Option<u64>,
        software_context: Option<&super::host::types::SoftwareIdentityV1>,
    ) -> Result<bool, PluginError> {
        Ok(
            descriptor["configurationRevision"].as_u64() == Some(current.revision)
                && descriptor["resourceRevision"].as_u64()
                    == Some(current.effective_resource_revision)
                && descriptor["secretRevision"].as_u64()
                    == Some(current.credential_bundle_revision()?)
                && descriptor
                    .get("ordinaryConfiguration")
                    .cloned()
                    .unwrap_or_else(|| serde_json::json!({}))
                    == current.values
                && native_lease_generation == target_native_lease_generation
                && software_context.is_none_or(|software| {
                    descriptor["softwareIdentity"].as_str() == Some(software.safe_identity.as_str())
                }),
        )
    }

    fn check_preparation_capacity(&self, connector: &str) -> Result<(), PluginError> {
        let owners = self
            .failed_preparations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if owners.contains_key(connector) {
            return Err(PluginError::ResultUnknown);
        }
        if owners.len() >= 64 {
            return Err(PluginError::PluginBusy);
        }
        Ok(())
    }

    fn reserve_preparation(
        &self,
        connector: &str,
        maintenance: ResourceMaintenance,
    ) -> Result<Arc<Mutex<FailedPreparation>>, PluginError> {
        let original_generation = self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.connector_instance_id == connector)
            .ok_or(PluginError::InvalidContract)?
            .generation;
        let mut owners = self
            .failed_preparations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if owners.contains_key(connector) || owners.len() >= 64 {
            return Err(PluginError::PluginBusy);
        }
        let owner = Arc::new(Mutex::new(FailedPreparation {
            maintenance,
            candidate: None,
            original_generation,
            spawn_attempted: false,
        }));
        owners.insert(connector.to_owned(), owner.clone());
        Ok(owner)
    }

    async fn settle_failed_preparation(
        &self,
        connector: &str,
        timeout: std::time::Duration,
    ) -> Result<(), PluginError> {
        let owner = self
            .failed_preparations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(connector)
            .cloned()
            .ok_or(PluginError::ResultUnknown)?;
        let mut owner = owner.lock().await;
        let record = self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.connector_instance_id == connector)
            .ok_or(PluginError::ResultUnknown)?;
        let committed = record.generation > owner.original_generation;
        if committed {
            let actual = self
                .owned_managed
                .lock()
                .map_err(|_| PluginError::ResultUnknown)?
                .get(connector)
                .cloned()
                .ok_or(PluginError::ResultUnknown)?;
            if actual.descriptor.generation.get() != record.generation || owner.candidate.is_some()
            {
                return Err(PluginError::ResultUnknown);
            }
        } else if let Some(candidate) = owner.candidate.as_mut() {
            candidate.cleanup_prepared(timeout).await?;
            drop(owner.candidate.take());
            owner.spawn_attempted = false;
        } else if owner.spawn_attempted {
            return Err(PluginError::ResultUnknown);
        }
        self.publish_snapshot().await?;
        owner
            .maintenance
            .finish(if committed {
                "completed"
            } else {
                "compensated"
            })
            .await?;
        drop(owner);
        self.failed_preparations
            .lock()
            .map_err(|_| PluginError::ResultUnknown)?
            .remove(connector);
        Ok(())
    }

    async fn compensate_preparation_failure(
        &self,
        connector: &str,
        error: &PluginError,
    ) -> Result<(), PluginError> {
        if matches!(
            error,
            PluginError::MissingSecret
                | PluginError::InvalidContract
                | PluginError::RevisionConflict
                | PluginError::PortInUse
                | PluginError::SecretStoreUnavailable
                | PluginError::StorageUnavailable
                | PluginError::ProviderStartFailed
                | PluginError::AttachmentRejected
        ) {
            self.settle_failed_preparation(connector, std::time::Duration::from_secs(5))
                .await?;
        }
        Ok(())
    }

    #[cfg(test)]
    async fn finalize_prepared_resource(
        &self,
        maintenance: &ResourceMaintenance,
        expected: (u64, &super::host::configuration::ConfigurationRecord),
        target: (
            super::host::agent_contract_generated::ConnectorDescriptorV2,
            &super::host::types::SoftwareIdentityV1,
        ),
        candidate: &mut Option<super::host::runtime::ManagedProviderProcess>,
        decoder: Option<Arc<dyn super::host::runtime::ProviderStatusDecoder>>,
    ) -> Result<super::host::agent_contract_generated::ConnectorDescriptorV2, PluginError> {
        self.finalize_prepared_resource_with_native(
            maintenance,
            expected,
            target,
            candidate,
            decoder,
            None,
        )
        .await
    }

    async fn finalize_prepared_resource_with_native(
        &self,
        maintenance: &ResourceMaintenance,
        expected: (u64, &super::host::configuration::ConfigurationRecord),
        target: (
            super::host::agent_contract_generated::ConnectorDescriptorV2,
            &super::host::types::SoftwareIdentityV1,
        ),
        candidate: &mut Option<super::host::runtime::ManagedProviderProcess>,
        decoder: Option<Arc<dyn super::host::runtime::ProviderStatusDecoder>>,
        native_lease_generation: Option<u64>,
    ) -> Result<super::host::agent_contract_generated::ConnectorDescriptorV2, PluginError> {
        if candidate.is_none() {
            return Err(PluginError::ResultUnknown);
        }
        if let Some(generation) = native_lease_generation {
            self.rhino_lifecycle
                .with_authenticated_bridge(generation, || Ok(()))?;
        }
        let completion = maintenance.completion("completed")?;
        // Ordinary save has its own synchronous Installer CAS. Recheck before
        // changing the original live resource; commit repeats this same check.
        self.installer.validate_prepared_resource(
            &maintenance.request,
            &maintenance.decision,
            &completion,
            expected,
            (&target.0, target.1),
        )?;
        self.check_replacement_publication_budget()?;
        let connector = target.0.connector_instance_id.to_string();
        let old = self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(&connector)
            .cloned();
        let mut retired = Vec::new();
        if let Some(old) = old {
            retired = old
                .retired
                .lock()
                .map_err(|_| PluginError::ResultUnknown)?
                .clone();
            let original =
                serde_json::to_value(&old.descriptor).map_err(|_| PluginError::InvalidContract)?;
            let granted = serde_json::to_value(&maintenance.request)
                .map_err(|_| PluginError::InvalidContract)?;
            if Self::same_release_resource(&original, &granted["resource"]) {
                self.stop_owned_under_grant(&old, maintenance).await?;
            }
            // A release update already stopped R1 under its own update grant.
            // A new R2 configure grant must not be used to stop a different release.
            retired.push(Self::retained_stopped_terminal(&old).await?);
        }
        let commit = || {
            self.installer.commit_prepared_resource(
                &maintenance.request,
                &maintenance.decision,
                &completion,
                expected,
                (&target.0, target.1),
            )?;
            let mut process = candidate.take().ok_or(PluginError::ResultUnknown)?;
            process.observe(decoder);
            let owned = Arc::new(OwnedManagedResource {
                process: Mutex::new(Some(process)),
                descriptor: target.0,
                verified: StdMutex::new(None),
                diagnostic_status: StdMutex::new(None),
                attached_revision: AtomicU64::new(0),
                connection_publication_revision: AtomicU64::new(0),
                terminal: StdMutex::new(None),
                retired: StdMutex::new(retired),
                native_lease_generation,
            });
            self.owned_managed
                .lock()
                .map_err(|_| PluginError::ResultUnknown)?
                .insert(connector, owned.clone());
            Ok(owned)
        };
        let owned = if let Some(generation) = native_lease_generation {
            self.rhino_lifecycle
                .with_authenticated_bridge(generation, commit)?
        } else {
            commit()?
        };
        self.publish_snapshot().await?;
        maintenance.finish("completed").await?;
        Ok(owned.descriptor.clone())
    }

    fn check_replacement_publication_budget(&self) -> Result<(), PluginError> {
        let records = self.installer.package_records()?;
        if records.len() > 64 {
            return Err(PluginError::InvalidContract);
        }
        let managed = self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut observations = 1usize; // prospective candidate, including its Unknown observation
        for record in &records {
            if let Some(owned) = managed.get(&record.connector_instance_id) {
                observations = observations
                    .checked_add(
                        1 + owned
                            .retired
                            .lock()
                            .map_err(|_| PluginError::ResultUnknown)?
                            .len(),
                    )
                    .ok_or(PluginError::InvalidContract)?;
            } else if record.generation > 0 {
                observations = observations
                    .checked_add(1)
                    .ok_or(PluginError::InvalidContract)?;
            }
        }
        if observations > 128 {
            return Err(PluginError::InvalidContract);
        }
        Ok(())
    }

    pub async fn reconcile_provider(
        &self,
        package_id: &str,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        let _guard = self.mutation.lock().await;
        let connector = self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.release.package_id == package_id)
            .ok_or(PluginError::InvalidContract)?
            .connector_instance_id;
        let pending = self
            .failed_preparations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .contains_key(&connector);
        if pending {
            self.settle_failed_preparation(&connector, std::time::Duration::from_secs(5))
                .await?;
        }
        self.get(package_id)
    }

    // Reuse the existing Host reconcile cadence. This prepares transport only;
    // it never validates a business key through a vendor API or polls paid APIs.
    async fn reconcile_installed_managed_providers(&self) -> Result<(), PluginError> {
        for record in self.installer.package_records()? {
            if !record.enabled {
                continue;
            }
            let Ok(manifest) =
                super::host::manifest::parse_plugin_manifest(record.trusted_plugin_root.as_bytes())
            else {
                continue;
            };
            let Some(native) = manifest.native.as_ref() else {
                continue;
            };
            if super::host::routines::resolve_routine(&native.routine)
                != Ok(super::host::routines::NativeRoutineAdapter::ManagedProvider)
            {
                continue;
            }
            let Ok(configuration) = self.get_configuration(&record.release.package_id) else {
                continue;
            };
            if configuration
                .secret_slots
                .iter()
                .any(|slot| slot.required_for_engineering && !slot.configured)
            {
                continue;
            }
            // One unavailable installation must not prevent other independent packages.
            let _ = self
                .ensure_provider(&record.release.package_id, &configuration)
                .await;
        }
        Ok(())
    }

    pub fn observe_provider_status(
        &self,
        package_id: &str,
    ) -> Result<super::host::runtime::ProviderExecutionViewV1, PluginError> {
        self.get(package_id)?;
        let installed = self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.release.package_id == package_id);
        let managed = self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let owned = installed
            .as_ref()
            .and_then(|record| managed.get(&record.connector_instance_id))
            .cloned();
        drop(managed);
        if let Some(owned) = owned {
            if let Ok(process) = owned.process.try_lock() {
                if let Some(process) = process.as_ref() {
                    return process.execution_observation().map(|(view, _)| view);
                }
            }
        }
        // No current observation or a contended owner never proves idle.
        Ok(super::host::runtime::ProviderExecutionViewV1 {
            generation: installed.map_or(0, |record| record.generation),
            sequence: 0,
            state: super::host::runtime::ExecutionState::Unknown,
        })
    }

    pub async fn verify_connection(
        &self,
        mut request: super::commands::VerifyPluginConnectionRequestV1,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        let _guard = self.mutation.lock().await;
        {
            let pending = self
                .package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?;
            for maintenance in pending.values() {
                let original = serde_json::to_value(&maintenance.request)
                    .map_err(|_| PluginError::InvalidContract)?;
                if original["action"] == "verify"
                    && original["resource"]["identity"]["packageId"] == request.package_id
                {
                    // A second user intent cannot replace or replay an uncertain read.
                    return Err(PluginError::ResultUnknown);
                }
            }
            if pending.contains_key(&request.request_id.to_string()) {
                return Err(PluginError::RevisionConflict);
            }
            if pending.len() >= 32 {
                return Err(PluginError::PluginBusy);
            }
        }
        self.validate_intent(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )
        .await?;
        if request.package_id != super::dlubal_rfem::Package::ID {
            return Err(PluginError::UnsupportedOperation);
        }
        let configuration = self.installer.configuration(&request.package_id)?;
        let slot = configuration
            .slots
            .iter()
            .find(|slot| slot.field_id == "dlubal-api-key")
            .ok_or(PluginError::MissingSecret)?;
        if slot.pending_revision.is_some() {
            return Err(PluginError::SecretStateUnknown);
        }
        if slot.observed_presence != Some(true) || configuration.credential_bundle_revision()? == 0
        {
            return Err(PluginError::MissingSecret);
        }
        let record = self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.release.package_id == request.package_id)
            .ok_or(PluginError::InvalidContract)?;
        let software = self.packages.dlubal_rfem.detect()?;
        let selected_software = Self::compatible_resource_software(&record.release, &software);
        if selected_software.is_none() {
            // Installation and saved credentials survive unavailable software.
            // Detection is local evidence only: it never authenticates a Key.
            if self.installer.records()?.revision != request.expected_revision {
                return Err(PluginError::RevisionConflict);
            }
            let owned = self
                .owned_managed
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .get(&record.connector_instance_id)
                .cloned();
            if let Some(owned) = owned {
                // Revoke readiness, not ownership or settlement protection.
                // The credentials can still be valid while software is absent.
                *owned
                    .verified
                    .lock()
                    .map_err(|_| PluginError::StorageUnavailable)? = None;
                self.publish_snapshot().await?;
            }
            let mut view = self.get(&request.package_id)?;
            view.connection_settings.state = if software
                .iter()
                .any(|identity| identity.compatibility == Compatibility::UnsupportedBuild)
            {
                super::host::types::PluginConnectionStateV1::UnsupportedSoftwareVersion
            } else {
                super::host::types::PluginConnectionStateV1::SoftwareUnavailable
            };
            return Ok(view);
        }
        let prepare_configuration = self.get_configuration(&request.package_id)?;
        #[cfg(debug_assertions)]
        eprintln!("[plugins][connection-verification] phase=prepareResource");
        let (_, committed_revision) = self
            .ensure_provider_under_mutation(
                &request.package_id,
                &prepare_configuration,
                None,
                selected_software,
                request.expected_revision,
                &_guard,
            )
            .await?;
        #[cfg(debug_assertions)]
        eprintln!("[plugins][connection-verification] phase=resourcePrepared");
        request.expected_revision = committed_revision;
        let configuration = self.installer.configuration(&request.package_id)?;
        let slot = configuration
            .slots
            .iter()
            .find(|slot| slot.field_id == "dlubal-api-key")
            .ok_or(PluginError::MissingSecret)?;
        let record = self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.release.package_id == request.package_id)
            .ok_or(PluginError::InvalidContract)?;
        let owned = self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(&record.connector_instance_id)
            .cloned()
            .ok_or(PluginError::UnsupportedOperation)?;
        let descriptor =
            serde_json::to_value(&owned.descriptor).map_err(|_| PluginError::InvalidContract)?;
        if !record.software_identity.as_ref().is_some_and(|software| {
            software.compatibility == super::host::types::Compatibility::Compatible
                && descriptor["softwareIdentity"].as_str() == Some(software.safe_identity.as_str())
        }) || descriptor["configurationRevision"].as_u64() != Some(configuration.revision)
            || descriptor["resourceRevision"].as_u64()
                != Some(configuration.effective_resource_revision)
            || descriptor["secretRevision"].as_u64()
                != Some(configuration.credential_bundle_revision()?)
        {
            return Err(PluginError::RevisionConflict);
        }
        let mut maintenance = self
            .acquire_resource_maintenance(&request.package_id, request.request_id, "verify")
            .await?;
        #[cfg(debug_assertions)]
        eprintln!("[plugins][connection-verification] phase=verificationAdmitted");
        maintenance.verification_owner = Some(owned.clone());
        // Retain the acknowledged authority before the first fallible/awaiting
        // step. Cancellation, credential uncertainty and transport failure must
        // not discard the exact operation or its managed resource owner.
        self.package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .insert(request.request_id.to_string(), maintenance.clone());
        *owned
            .verified
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)? = None;
        *owned
            .diagnostic_status
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)? = None;
        owned
            .connection_publication_revision
            .store(0, Ordering::Release);
        let store = super::host::secrets::SecretStore::new(
            self.installer.clone(),
            self.packages.dlubal_rfem.native_secret_store(),
        );
        let credentials = store.read_for_start(
            &request.package_id,
            (
                request.expected_revision,
                configuration.revision,
                configuration.credential_bundle_revision()?,
            ),
            &maintenance.request,
            &maintenance.decision,
        );
        if let Err(error) = credentials {
            if matches!(
                error,
                PluginError::ResultUnknown | PluginError::SecretStateUnknown
            ) {
                return Err(error);
            }
            maintenance.finish("compensated").await?;
            self.package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .remove(&request.request_id.to_string());
            return Err(error);
        }
        drop(credentials);
        let alive = owned
            .process
            .lock()
            .await
            .as_mut()
            .ok_or(PluginError::ResultUnknown)?
            .is_running()?;
        if !alive {
            maintenance.finish("compensated").await?;
            self.package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .remove(&request.request_id.to_string());
            return Err(PluginError::ProviderExited);
        }
        let grant =
            serde_json::to_value(&maintenance.request).map_err(|_| PluginError::InvalidContract)?;
        let diagnostic = super::host::agent_contract_validation::decode_private_control(
            &serde_json::to_vec(&serde_json::json!({"operationId":request.request_id,
                "expectedGeneration":descriptor["generation"],"expectedRevision":grant["expectedRevision"],
                "expectedSecretRevision":descriptor["secretRevision"],"expectedResourceRevision":descriptor["resourceRevision"],
                "kind":"applicationInfo"})).map_err(|_| PluginError::InvalidContract)?)?;
        let response = maintenance
            .agent
            .verify_read_only(&record.connector_instance_id, &diagnostic)
            .await
            .map_err(|_| PluginError::ResultUnknown)?;
        let response = serde_json::to_value(response).map_err(|_| PluginError::ResultUnknown)?;
        let status: super::host::types::PluginConnectionStateV1 =
            serde_json::from_value(response["status"].clone())
                .map_err(|_| PluginError::ResultUnknown)?;
        *owned
            .diagnostic_status
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)? = Some(status);
        #[cfg(debug_assertions)]
        eprintln!("[plugins][connection-verification] phase=diagnosticReturned, status={status:?}");
        if response["failureCategory"] == "resultUnknown" {
            return Err(PluginError::ResultUnknown);
        }
        if response["status"] == "connected" {
            store.record_verification_with_owner_revision(
                "dlubal-api-key",
                (
                    request.expected_revision,
                    configuration.revision,
                    slot.revision,
                ),
                &maintenance.request,
                &maintenance.decision,
                &maintenance.completion("completed")?,
            )?;
        } else {
            self.installer.mutate_configuration(
                &request.package_id,
                request.expected_revision,
                configuration.revision,
                |configuration, persist| {
                    if configuration.credential_bundle_revision()?
                        != descriptor["secretRevision"]
                            .as_u64()
                            .ok_or(PluginError::InvalidContract)?
                    {
                        return Err(PluginError::RevisionConflict);
                    }
                    for slot in &mut configuration.slots {
                        slot.verified_revision = None;
                        slot.verified_resource_revision = None;
                    }
                    persist(configuration)
                },
            )?;
        }
        // A diagnostic can outlast the Agent's idle observation window.
        // Refresh actual lifecycle evidence with the existing publication writer,
        // then settle this exact operation, without repeating authentication.
        {
            let _publication = self.snapshot_publish.lock().await;
            self.publish_snapshot_locked(None).await?;
            maintenance.finish("completed").await?;
        }
        self.package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .remove(&request.request_id.to_string());
        if response["status"] == "connected" {
            if !owned
                .process
                .lock()
                .await
                .as_mut()
                .ok_or(PluginError::ProviderExited)?
                .is_running()?
            {
                return Err(PluginError::ProviderExited);
            }
            *owned
                .verified
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)? = Some(VerifiedConnection {
                generation: descriptor["generation"]
                    .as_u64()
                    .ok_or(PluginError::InvalidContract)?,
                configuration_revision: configuration.revision,
                resource_revision: configuration.effective_resource_revision,
                secret_revision: configuration.credential_bundle_revision()?,
            });
        }
        self.publish_snapshot().await?;
        let mut view = self.get(&request.package_id)?;
        if response["status"] != "connected" {
            view.connection_settings.state = serde_json::from_value(response["status"].clone())
                .map_err(|_| PluginError::InvalidContract)?;
        }
        Ok(view)
    }

    pub async fn set_enabled(
        &self,
        request: super::commands::SetPluginEnabledRequestV1,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        let _guard = self.mutation.lock().await;
        self.validate_intent(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )
        .await?;
        self.installer.set_package_enabled(
            &request.package_id,
            request.expected_revision,
            request.enabled,
            &*self.market,
        )?;
        self.publish_snapshot().await?;
        self.get(&request.package_id)
    }

    /// Internal generic owner primitive. No generic Stop IPC/DTO is registered by T20.
    pub async fn stop_owned_provider(
        &self,
        package_id: &str,
        expected_store_revision: u64,
        operation_id: uuid::Uuid,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        let _guard = self.mutation.lock().await;
        self.validate_mutation_identity(package_id, expected_store_revision, operation_id)?;
        let installer = self.installer.clone();
        let market = self.market.clone();
        let package = package_id.to_owned();
        tokio::task::spawn_blocking(move || Self::manifest_from(&installer, &market, &package))
            .await
            .map_err(|_| PluginError::StorageUnavailable)??;
        self.validate_mutation_identity(package_id, expected_store_revision, operation_id)?;
        let maintenance = self
            .acquire_resource_maintenance(package_id, operation_id, "configure")
            .await?;
        let record = self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.release.package_id == package_id)
            .ok_or(PluginError::InvalidContract)?;
        let owned = self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(&record.connector_instance_id)
            .cloned();
        let Some(owned) = owned else {
            maintenance.finish("compensated").await?;
            return Err(PluginError::InvalidContract);
        };
        self.stop_owned_under_grant(&owned, &maintenance).await?;
        self.publish_snapshot().await?;
        maintenance.finish("completed").await?;
        self.get(package_id)
    }

    async fn handover_prepared_resource(
        &self,
        owned: &Arc<OwnedManagedResource>,
        maintenance: &ResourceMaintenance,
    ) -> Result<(), PluginError> {
        let original =
            serde_json::to_value(&owned.descriptor).map_err(|_| PluginError::InvalidContract)?;
        let granted =
            serde_json::to_value(&maintenance.request).map_err(|_| PluginError::InvalidContract)?;
        if Self::same_release_resource(&original, &granted["resource"]) {
            self.stop_owned_under_grant(owned, maintenance).await
        } else {
            // An update must already have settled the old release under its
            // own grant. The new release's configure grant cannot stop it.
            Self::retained_stopped_terminal(owned).await.map(|_| ())
        }
    }

    async fn stop_owned_under_grant(
        &self,
        owned: &Arc<OwnedManagedResource>,
        maintenance: &ResourceMaintenance,
    ) -> Result<(), PluginError> {
        let request =
            super::host::secrets::checked_maintenance(&maintenance.request, &maintenance.decision)?;
        let actual =
            serde_json::to_value(&owned.descriptor).map_err(|_| PluginError::InvalidContract)?;
        for (field, value) in request["resource"]
            .as_object()
            .ok_or(PluginError::InvalidContract)?
        {
            if actual.get(field) != Some(value) {
                return Err(PluginError::AttachmentRejected);
            }
        }
        if !matches!(
            request["action"].as_str(),
            Some("configure" | "update" | "uninstall")
        ) {
            return Err(PluginError::InvalidContract);
        }
        let mut process = owned.process.lock().await;
        let Some(process_ref) = process.as_mut() else {
            // A prior failed CAS may have stopped R1 already. Its immutable
            // empty-tree proof remains with this exact owner, never with R2.
            let terminal = owned
                .terminal
                .lock()
                .map_err(|_| PluginError::ResultUnknown)?;
            let terminal = terminal.as_ref().ok_or(PluginError::ResultUnknown)?;
            if terminal.descriptor.generation.get() != owned.descriptor.generation.get()
                || terminal.descriptor.connector_instance_id.to_string()
                    != owned.descriptor.connector_instance_id.to_string()
                || terminal.view.generation != owned.descriptor.generation.get()
                || terminal.view.state != super::host::runtime::ExecutionState::Idle
                || terminal.operation_id.is_nil()
            {
                return Err(PluginError::ResultUnknown);
            }
            return Ok(());
        };
        // The live handle remains in this owner even if an unsafe frame or cleanup timeout
        // appears after Agent admission. No take/drop may kill an unverified resource.
        let proof = process_ref
            .stop_protected(std::time::Duration::from_secs(5))
            .await?;
        if proof.generation != owned.descriptor.generation.get() {
            return Err(PluginError::ResultUnknown);
        }
        *owned
            .terminal
            .lock()
            .map_err(|_| PluginError::ResultUnknown)? = Some(TerminalResource {
            descriptor: owned.descriptor.clone(),
            view: proof,
            operation_id: uuid::Uuid::parse_str(&maintenance.request.operation_id.to_string())
                .map_err(|_| PluginError::ResultUnknown)?,
        });
        *owned
            .verified
            .lock()
            .map_err(|_| PluginError::ResultUnknown)? = None;
        drop(process.take());
        Ok(())
    }

    fn same_release_resource(left: &serde_json::Value, right: &serde_json::Value) -> bool {
        [
            "identity",
            "pluginVersion",
            "artifactVariantId",
            "providerBuildId",
            "toolCatalogDigest",
        ]
        .into_iter()
        .all(|field| {
            left.get(field)
                .is_some_and(|value| !value.is_null() && right.get(field) == Some(value))
        })
    }

    async fn retained_stopped_terminal(
        owned: &OwnedManagedResource,
    ) -> Result<TerminalResource, PluginError> {
        if owned.process.lock().await.is_some() {
            return Err(PluginError::ResultUnknown);
        }
        let terminal = owned
            .terminal
            .lock()
            .map_err(|_| PluginError::ResultUnknown)?
            .clone()
            .ok_or(PluginError::ResultUnknown)?;
        if serde_json::to_value(&terminal.descriptor).map_err(|_| PluginError::InvalidContract)?
            != serde_json::to_value(&owned.descriptor).map_err(|_| PluginError::InvalidContract)?
            || terminal.view.generation != owned.descriptor.generation.get()
            || terminal.view.sequence == 0
            || terminal.view.state != super::host::runtime::ExecutionState::Idle
            || terminal.operation_id.is_nil()
        {
            return Err(PluginError::ResultUnknown);
        }
        Ok(terminal)
    }

    // This is the existing cold observation owner, backed by an authenticated
    // native executor drain rather than a newly started Provider's memory.
    // It is not a completed engineering result or permission to replay work.
    async fn observe_native_cold_resource(
        &self,
        record: &super::host::installer::InstallationRecordV2,
        context: &NativeProviderContext,
    ) -> Result<(), PluginError> {
        if context.previous_session_state
            != super::rhino::bridge_control::PreviousSessionStateV2::Quiescent
        {
            return Err(PluginError::PluginBusy);
        }
        if record.generation == 0
            || self
                .owned_managed
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&record.connector_instance_id)
        {
            return Ok(());
        }
        if self
            .failed_preparations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .contains_key(&record.connector_instance_id)
            || self
                .runtime
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&record.connector_instance_id)
        {
            return Err(PluginError::PluginBusy);
        }
        let resource = self.installed_resource(record)?;
        let owner = {
            let mut observations = self
                .cold_observations
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?;
            observations
                .entry(record.connector_instance_id.clone())
                .or_insert_with(|| {
                    Arc::new(Mutex::new(ColdResourceObservation {
                        native_lease_generation: Some(context.generation),
                        publication: self.snapshot_publish.clone(),
                        resource: resource.clone(),
                        generation: record.generation,
                        candidate: None,
                        terminal: None,
                        maintenance_operation: None,
                        pending_completion: None,
                    }))
                })
                .clone()
        };
        let mut owner = owner.lock().await;
        if owner.candidate.is_some()
            || owner.maintenance_operation.is_some()
            || owner.pending_completion.is_some()
        {
            return Err(PluginError::PluginBusy);
        }
        self.rhino_lifecycle
            .with_authenticated_bridge(context.generation, || {
                if owner.generation != record.generation {
                    return Err(PluginError::RevisionConflict);
                }
                owner.resource = resource;
                let sequence = owner
                    .terminal
                    .map_or(0, |view| view.sequence)
                    .checked_add(1)
                    .filter(|sequence| *sequence <= super::host::types::MAX_REVISION)
                    .ok_or(PluginError::RevisionConflict)?;
                owner.native_lease_generation = Some(context.generation);
                owner.terminal = Some(super::host::runtime::ProviderExecutionViewV1 {
                    generation: record.generation,
                    sequence,
                    state: super::host::runtime::ExecutionState::Idle,
                });
                Ok(())
            })
    }

    async fn observe_cold_resource(&self, package_id: &str) -> Result<(), PluginError> {
        if self.closed.load(Ordering::Acquire) {
            return Err(PluginError::PluginBusy);
        }
        let store_revision = self.installer.records()?.revision;
        let record = self
            .native_update_observation_record(package_id)?
            .or(self
                .installer
                .package_records()?
                .into_iter()
                .find(|record| record.release.package_id == package_id))
            .ok_or(PluginError::InvalidContract)?;
        let connector = &record.connector_instance_id;
        if record.generation == 0
            || self
                .owned_managed
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(connector)
            || self
                .runtime
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(connector)
            || self
                .failed_preparations
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(connector)
        {
            return Ok(());
        }
        let resource = self.installed_resource(&record)?;
        let previous = self
            .cold_observations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(connector)
            .cloned();
        if let Some(previous) = &previous {
            let previous = previous.lock().await;
            if previous.resource == resource
                && previous.generation == record.generation
                && previous.terminal.is_some()
            {
                return Ok(());
            }
            if previous.resource != resource
                && (previous.candidate.is_some() || previous.maintenance_operation.is_some())
            {
                return Err(PluginError::PluginBusy);
            }
        }
        let installer = self.installer.clone();
        let market = self.market.clone();
        let checked = record.clone();
        let prepared = tokio::task::spawn_blocking(move || {
            Self::verify_shared_package(&installer, &market, &checked)?;
            let startup = match installer.package_schema(&checked, "startup-envelope.schema.json") {
                Ok(schema) => schema,
                Err(PluginError::InvalidContract) => return Ok(None),
                Err(error) => return Err(error),
            };
            // An old permissive schema does not opt into a journal-only mode.
            if !startup["properties"]["mode"]["enum"]
                .as_array()
                .is_some_and(|modes| modes.iter().any(|mode| mode == "observation"))
            {
                return Ok(None);
            }
            Ok::<_, PluginError>(Some((
                installer.package_path(&checked.release)?,
                installer
                    .existing_resource_data_directory(&checked.connector_instance_id)
                    .map_err(|_| PluginError::PluginBusy)?,
                startup,
                installer.package_schema(&checked, "lifecycle.schema.json")?,
            )))
        })
        .await
        .map_err(|_| PluginError::StorageUnavailable)??;
        let Some((directory, data, startup, lifecycle)) = prepared else {
            return Ok(());
        };
        // Match normal bootstrap: validate the Installer's canonical path, but
        // send the same checked shell-visible drive path to the typed Provider.
        let bootstrap_data = self.root.join("runtime-state").join(connector);
        if bootstrap_data
            .canonicalize()
            .map_err(|_| PluginError::PluginBusy)?
            != data
        {
            return Err(PluginError::InvalidContract);
        }
        if self.installer.records()?.revision != store_revision
            || self.closed.load(Ordering::Acquire)
        {
            return Err(PluginError::RevisionConflict);
        }
        let owner = {
            let mut owners = self
                .cold_observations
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?;
            if !owners.contains_key(connector) && owners.len() >= 64 {
                return Err(PluginError::PluginBusy);
            }
            owners
                .entry(connector.clone())
                .or_insert_with(|| {
                    Arc::new(Mutex::new(ColdResourceObservation {
                        native_lease_generation: None,
                        publication: self.snapshot_publish.clone(),
                        resource: resource.clone(),
                        generation: record.generation,
                        candidate: None,
                        terminal: None,
                        maintenance_operation: None,
                        pending_completion: None,
                    }))
                })
                .clone()
        };
        let mut owner = owner.lock().await;
        if owner.resource != resource || owner.generation != record.generation {
            if owner.candidate.is_some() || owner.maintenance_operation.is_some() {
                return Err(PluginError::PluginBusy);
            }
            owner.resource = resource.clone();
            owner.generation = record.generation;
            owner.terminal = None;
        }
        let result = async {
            if owner.candidate.is_none() {
                let reservation = std::net::TcpListener::bind("127.0.0.1:0")
                    .map_err(|_| PluginError::PortInUse)?;
                let port = reservation.local_addr().map_err(|_| PluginError::PortInUse)?.port();
                let bearer = super::host::process::generation_bearer()?;
                let mut envelope = serde_json::json!({"schemaVersion":record.release.startup_envelope_version,
                    "mode":"observation", "connectorInstanceId":connector, "generation":record.generation,
                    "bind":{"host":"127.0.0.1","port":port,"path":"/mcp"}, "bearerToken":bearer.as_str(),
                    "providerBuildId":record.release.provider_build_id,
                    "data":{"stateDirectory":bootstrap_data.to_str().ok_or(PluginError::InvalidContract)?}});
                let validation = super::host::manifest::validate_configuration(&startup, &envelope);
                let bytes = serde_json::to_vec(&envelope).map(Zeroizing::new)
                    .map_err(|_| PluginError::InvalidContract);
                clear_bootstrap_strings(&mut envelope);
                validation?;
                let bytes = bytes?;
                drop(reservation);
                owner.candidate = Some(super::host::runtime::ManagedProviderProcess::spawn_owned(
                    &directory.join(&record.release.entrypoint), &directory, &record.release.module, record.generation).await?);
                #[cfg(test)]
                eprintln!("cold observation: owned process spawned");
                let ready = owner.candidate.as_mut().ok_or(PluginError::ResultUnknown)?
                    .bootstrap(&bytes, std::time::Duration::from_secs(30)).await?;
                #[cfg(test)]
                eprintln!("cold observation: ready received");
                let ready: serde_json::Value = serde_json::from_slice(&ready).map_err(|_| PluginError::InvalidContract)?;
                super::host::manifest::validate_configuration(&lifecycle, &ready)?;
                if ready != serde_json::json!({"schemaVersion":record.release.startup_envelope_version,
                    "kind":"ready","mode":"observation","connectorInstanceId":connector,
                    "generation":record.generation,"providerBuildId":record.release.provider_build_id,"port":port})
                {
                    return Err(PluginError::AttachmentRejected);
                }
                owner.candidate.as_mut().ok_or(PluginError::ResultUnknown)?.observe(Some(Arc::new(
                    super::host::runtime::SchemaBoundStatusDecoder::new(lifecycle.clone(), connector.clone()))));
            }
            let deadline = tokio::time::Instant::now() + std::time::Duration::from_secs(5);
            loop {
                let (view, _) = owner.candidate.as_ref().ok_or(PluginError::ResultUnknown)?.execution_observation()?;
                if view.sequence > 0 {
                    #[cfg(test)]
                    eprintln!("cold observation: status {:?}, sequence={}", view.state, view.sequence);
                    if view.generation != record.generation || view.state != super::host::runtime::ExecutionState::Idle {
                        return Err(PluginError::PluginBusy);
                    }
                    break;
                }
                if tokio::time::Instant::now() >= deadline { return Err(PluginError::PluginBusy); }
                tokio::time::sleep(std::time::Duration::from_millis(20)).await;
            }
            let terminal = owner.candidate.as_mut().ok_or(PluginError::ResultUnknown)?
                .stop_protected(std::time::Duration::from_secs(5)).await?;
            #[cfg(test)]
            eprintln!("cold observation: protected terminal proof received");
            owner.candidate = None;
            if self.closed.load(Ordering::Acquire) || self.installer.records()?.revision != store_revision
                || self.installed_resource(&record)? != resource
            {
                return Err(PluginError::RevisionConflict);
            }
            // Recheck current trust after process I/O; the terminal fact is an
            // empty owned tree, not a cached execution eligibility decision.
            self.market.trust()?.verify_installed(&record.original_receipt, &record.acceptance)?;
            owner.terminal = Some(terminal);
            Ok(())
        }.await;
        if result.is_err() {
            #[cfg(test)]
            eprintln!("cold observation failed: {:?}", result.as_ref().err());
            owner.terminal = None;
            // This exact mode cannot dispatch engineering. Cleanup affects only
            // our private observer; failure retains its handle and blocks a retry.
            if let Some(candidate) = owner.candidate.as_mut() {
                if candidate
                    .cleanup_prepared(std::time::Duration::from_secs(5))
                    .await
                    .is_ok()
                {
                    owner.candidate = None;
                }
            }
        }
        result
    }

    async fn retain_cold_maintenance(
        &self,
        request: &super::host::agent_contract_generated::MaintenanceRequestV1,
        connector: &str,
        generation: u64,
    ) -> Result<Option<Arc<Mutex<ColdResourceObservation>>>, PluginError> {
        let request = serde_json::to_value(request).map_err(|_| PluginError::InvalidContract)?;
        let owner = self
            .cold_observations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(connector)
            .cloned();
        if let Some(owner) = owner {
            let mut value = owner.lock().await;
            // ResourceRef omits connector/generation. A same-release reinstall
            // must never borrow a terminal owner from the removed installation.
            if value.resource == request["resource"]
                && value.generation == generation
                && value
                    .terminal
                    .is_some_and(|view| view.generation == generation)
            {
                value.maintenance_operation = Some(
                    uuid::Uuid::parse_str(
                        request["operationId"]
                            .as_str()
                            .ok_or(PluginError::InvalidContract)?,
                    )
                    .map_err(|_| PluginError::InvalidContract)?,
                );
                drop(value);
                return Ok(Some(owner));
            }
        }
        Ok(None)
    }

    async fn acquire_resource_maintenance(
        &self,
        package_id: &str,
        operation_id: uuid::Uuid,
        action: &str,
    ) -> Result<ResourceMaintenance, PluginError> {
        let pending = self
            .unconfirmed_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(&operation_id)
            .cloned();
        if let Some(pending) = pending {
            let original =
                serde_json::to_value(&pending.request).map_err(|_| PluginError::InvalidContract)?;
            let current = self
                .agent
                .read()
                .await
                .clone()
                .ok_or(PluginError::AgentUnavailable)?;
            if original["resource"]["identity"]["packageId"] != package_id
                || original["action"] != action
                || !Arc::ptr_eq(&current, &pending.agent)
                || self.installer.records()?.revision != pending.store_revision
            {
                return Err(PluginError::RevisionConflict);
            }
            let decision = pending.agent.request_maintenance(&pending.request).await?;
            super::host::secrets::checked_maintenance(&pending.request, &decision)?;
            self.unconfirmed_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .remove(&operation_id);
            return Ok(ResourceMaintenance {
                verification_owner: None,
                verification_completion: Arc::new(StdMutex::new(None)),
                cold_observation: if action == "verify" {
                    None
                } else {
                    self.retain_cold_maintenance(
                        &pending.request,
                        &pending.connector_instance_id,
                        pending.generation,
                    )
                    .await?
                },
                agent: pending.agent,
                request: pending.request,
                decision,
            });
        }
        // A private observer cannot substitute for the Agent's maintenance
        // authority. Refuse before reading or launching any cold resource when
        // that authority is absent; publication rechecks the current owner.
        if self.agent.read().await.is_none() {
            return Err(PluginError::AgentUnavailable);
        }
        self.observe_cold_resource(package_id).await?;
        self.publish_snapshot().await?;
        let record = self
            .native_update_observation_record(package_id)?
            .or(self
                .installer
                .package_records()?
                .into_iter()
                .find(|record| record.release.package_id == package_id))
            .ok_or(PluginError::InvalidContract)?;
        let owned = self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(&record.connector_instance_id)
            .cloned();
        let resource = if let Some(owned) = owned {
            let mut resource = serde_json::to_value(&owned.descriptor)
                .map_err(|_| PluginError::InvalidContract)?;
            let reference = self.installed_resource(&record)?;
            if Self::same_release_resource(&resource, &reference) {
                resource
                    .as_object_mut()
                    .ok_or(PluginError::InvalidContract)?
                    .retain(|field, _| reference.get(field).is_some());
                resource
            } else {
                Self::retained_stopped_terminal(&owned).await?;
                reference
            }
        } else {
            self.installed_resource(&record)?
        };
        let request: super::host::agent_contract_generated::MaintenanceRequestV1 = super::host::agent_contract_validation::decode_private_control(
            &serde_json::to_vec(&serde_json::json!({"operationId":operation_id,
                "resource":resource,"expectedRevision":self.published_revision.load(Ordering::Acquire),
                "action":action})).map_err(|_| PluginError::InvalidContract)?)?;
        let agent = self
            .agent
            .read()
            .await
            .clone()
            .ok_or(PluginError::AgentUnavailable)?;
        {
            let mut pending = self
                .unconfirmed_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?;
            if pending.len() >= 64 {
                return Err(PluginError::PluginBusy);
            }
            pending.insert(
                operation_id,
                MaintenanceAttempt {
                    agent: agent.clone(),
                    request: request.clone(),
                    store_revision: self.installer.records()?.revision,
                    connector_instance_id: record.connector_instance_id.clone(),
                    generation: record.generation,
                },
            );
        }
        let decision = agent.request_maintenance(&request).await?;
        if serde_json::to_value(&decision).map_err(|_| PluginError::InvalidContract)?["status"]
            != "granted"
        {
            self.unconfirmed_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .remove(&operation_id);
        }
        super::host::secrets::checked_maintenance(&request, &decision)?;
        self.unconfirmed_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .remove(&operation_id);
        Ok(ResourceMaintenance {
            verification_owner: None,
            verification_completion: Arc::new(StdMutex::new(None)),
            // Verification is admitted only after preparing a live resource.
            // Resource references omit generation, so a retired data-only
            // observer with the same reference cannot own this live operation.
            cold_observation: if action == "verify" {
                None
            } else {
                self.retain_cold_maintenance(
                    &request,
                    &record.connector_instance_id,
                    record.generation,
                )
                .await?
            },
            agent,
            request,
            decision,
        })
    }

    pub async fn set_secret_generic(
        &self,
        mut request: super::commands::SetPluginSecretRequestV1,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        let value = Zeroizing::new(std::mem::take(&mut request.value));
        let _guard = self.mutation.lock().await;
        let manifest = self
            .validate_intent(
                &request.package_id,
                request.expected_revision,
                request.request_id,
            )
            .await?;
        Self::validate_secret_slot(&manifest, &request.field_id)?;
        let credential = SecretValue::new(value.as_bytes().to_vec())?;
        let maintenance = self
            .acquire_resource_maintenance(&request.package_id, request.request_id, "configure")
            .await?;
        let configuration = self.installer.configuration(&request.package_id)?;
        let slot_revision = configuration
            .slots
            .iter()
            .find(|slot| slot.field_id == request.field_id)
            .map_or(0, |slot| slot.revision);
        let result = super::host::secrets::SecretStore::new(
            self.installer.clone(),
            self.packages.dlubal_rfem.native_secret_store(),
        )
        .set_slot_with_owner_revision(
            &request.package_id,
            &request.field_id,
            (
                request.expected_revision,
                configuration.revision,
                slot_revision,
            ),
            &maintenance.request,
            &maintenance.decision,
            credential,
        );
        match result {
            Ok(_) => {
                // SecretStore persists pending and committed slot state exactly once
                // each. Do not adopt an unrelated lifecycle writer's newer revision.
                let mut committed_revision = request
                    .expected_revision
                    .checked_add(2)
                    .filter(|revision| *revision <= super::host::types::MAX_REVISION)
                    .ok_or(PluginError::RevisionConflict)?;
                self.publish_snapshot().await?;
                maintenance.finish("completed").await?;
                let saved = self.get_configuration(&request.package_id)?;
                let installed = self
                    .installer
                    .package_records()?
                    .into_iter()
                    .find(|record| record.release.package_id == request.package_id)
                    .ok_or(PluginError::InvalidContract)?;
                let managed = manifest.native.as_ref().is_some_and(|native| {
                    super::host::routines::resolve_routine(&native.routine)
                        == Ok(super::host::routines::NativeRoutineAdapter::ManagedProvider)
                });
                if installed.enabled
                    && managed
                    && saved
                        .secret_slots
                        .iter()
                        .all(|slot| !slot.required_for_engineering || slot.configured)
                {
                    if let Ok(package) = self.packages.resolve(&request.package_id) {
                        let detected = package.detect()?;
                        if let Some(software) =
                            Self::compatible_resource_software(&installed.release, &detected)
                        {
                            // Close the secret-write grant before acquiring the existing
                            // preparation grant. Keep the mutation guard through both,
                            // so background reconcile cannot invalidate our own ACK.
                            // Preparation never performs business SDK authentication.
                            (_, committed_revision) = self
                                .ensure_provider_under_mutation(
                                    &request.package_id,
                                    &saved,
                                    None,
                                    Some(software),
                                    committed_revision,
                                    &_guard,
                                )
                                .await?;
                        }
                    }
                }
                let view = self.get(&request.package_id)?;
                if view.revision != committed_revision {
                    return Err(PluginError::RevisionConflict);
                }
                Ok(view)
            }
            Err(PluginError::SecretStateUnknown) => Err(PluginError::SecretStateUnknown),
            Err(error) => {
                maintenance.finish("compensated").await?;
                Err(error)
            }
        }
    }

    pub async fn delete_secret_generic(
        &self,
        request: super::commands::DeletePluginSecretRequestV1,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        let _guard = self.mutation.lock().await;
        let manifest = self
            .validate_intent(
                &request.package_id,
                request.expected_revision,
                request.request_id,
            )
            .await?;
        Self::validate_secret_slot(&manifest, &request.field_id)?;
        let maintenance = self
            .acquire_resource_maintenance(&request.package_id, request.request_id, "configure")
            .await?;
        let configuration = self.installer.configuration(&request.package_id)?;
        let slot_revision = configuration
            .slots
            .iter()
            .find(|slot| slot.field_id == request.field_id)
            .map_or(0, |slot| slot.revision);
        let result = super::host::secrets::SecretStore::new(
            self.installer.clone(),
            self.packages.dlubal_rfem.native_secret_store(),
        )
        .delete_slot_with_owner_revision(
            &request.package_id,
            &request.field_id,
            (
                request.expected_revision,
                configuration.revision,
                slot_revision,
            ),
            &maintenance.request,
            &maintenance.decision,
        );
        match result {
            Ok(_) => {
                self.publish_snapshot().await?;
                maintenance.finish("completed").await?;
                self.get(&request.package_id)
            }
            Err(PluginError::SecretStateUnknown) => Err(PluginError::SecretStateUnknown),
            Err(error) => {
                maintenance.finish("compensated").await?;
                Err(error)
            }
        }
    }

    fn validate_secret_slot(
        manifest: &super::host::manifest::VerifiedPluginManifest,
        field_id: &str,
    ) -> Result<(), PluginError> {
        if !manifest.native.as_ref().is_some_and(|native| {
            native
                .secret_slots
                .iter()
                .any(|slot| slot.field_id == field_id)
        }) {
            return Err(PluginError::InvalidContract);
        }
        Ok(())
    }

    pub async fn update_generic(
        self: &Arc<Self>,
        request: super::commands::UpdatePluginRequestV1,
        now: u64,
    ) -> Result<PluginOperationV3, PluginError> {
        if !self
            .installer
            .package_records()?
            .iter()
            .any(|record| record.release.package_id == request.package_id)
        {
            return Err(PluginError::InvalidContract);
        }
        self.install_generic(
            &super::commands::InstallPluginRequestV3 {
                package_id: request.package_id,
                expected_revision: request.expected_revision,
                request_id: request.request_id,
            },
            now,
        )
        .await
    }

    fn pending_package_removal(&self, package_id: &str) -> Result<bool, PluginError> {
        Ok(self
            .installer
            .retained_package_uninstall(package_id, &*self.market)?
            .is_some_and(|journal| {
                journal.phase() != super::host::installer::PackageUninstallPhase::Uninstalled
                    || !journal.maintenance_acknowledged()
            }))
    }

    pub async fn uninstall_generic(
        self: &Arc<Self>,
        request: super::commands::UninstallPluginRequestV2,
    ) -> Result<PluginOperationV3, PluginError> {
        let guard = self.mutation.lock().await;
        self.uninstall_generic_locked(request, &guard).await
    }

    async fn uninstall_generic_locked(
        self: &Arc<Self>,
        request: super::commands::UninstallPluginRequestV2,
        _guard: &tokio::sync::MutexGuard<'_, ()>,
    ) -> Result<PluginOperationV3, PluginError> {
        if let Some(operation) = self.operations.find_request(
            &request.package_id,
            &request.request_id.to_string(),
            request.expected_revision,
            None,
        )? {
            if operation.kind != PluginOperationKindV2::Uninstall {
                return Err(PluginError::RevisionConflict);
            }
            if operation.state != PluginOperationStateV2::Failed {
                return Ok(operation);
            }
            if !self
                .package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&operation.operation_id)
            {
                // Install-transaction recovery, not a persisted execution grant.
                // Only an intact signed package can request CURRENT authority.
                if self
                    .package_maintenance
                    .lock()
                    .map_err(|_| PluginError::StorageUnavailable)?
                    .len()
                    >= 32
                {
                    return Err(PluginError::PluginBusy);
                }
                let entry = self.operations.entry(&operation.operation_id)?;
                let installer = self.installer.clone();
                let market = self.market.clone();
                let package_id = request.package_id.clone();
                let operation_id = request.request_id;
                let revision = request.expected_revision;
                let digest = entry.target.archive_digest;
                tokio::task::spawn_blocking(move || {
                    installer.inspect_intact_uninstall_retry(
                        &package_id,
                        operation_id,
                        revision,
                        &digest,
                        &*market,
                    )
                })
                .await
                .map_err(|_| PluginError::StorageUnavailable)??;
                let maintenance = self
                    .acquire_resource_maintenance(
                        &request.package_id,
                        request.request_id,
                        "uninstall",
                    )
                    .await?;
                self.package_maintenance
                    .lock()
                    .map_err(|_| PluginError::StorageUnavailable)?
                    .insert(operation.operation_id.clone(), maintenance);
            }
            self.spawn_package_uninstall(&operation.operation_id)?;
            return self.operations.get(&operation.operation_id);
        }
        let retained = self
            .package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(&request.request_id.to_string())
            .cloned();
        if let Some(retained) = retained {
            // No operation was created: only settle the earlier failed admission.
            // Never reinterpret a compensation retry as a new removal.
            let original = serde_json::to_value(&retained.request)
                .map_err(|_| PluginError::InvalidContract)?;
            let agent = self
                .agent
                .read()
                .await
                .clone()
                .ok_or(PluginError::AgentUnavailable)?;
            if !Arc::ptr_eq(&agent, &retained.agent)
                || original["action"] != "uninstall"
                || original["resource"]["identity"]["packageId"] != request.package_id
            {
                return Err(PluginError::RevisionConflict);
            }
            retained.finish("compensated").await?;
            self.package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .remove(&request.request_id.to_string());
            return Err(PluginError::RevisionConflict);
        }
        if self
            .installer
            .retained_package_uninstall(&request.package_id, &*self.market)?
            .is_some_and(|journal| {
                journal.operation_id() != request.request_id
                    && (journal.phase()
                        != super::host::installer::PackageUninstallPhase::Uninstalled
                        || !journal.maintenance_acknowledged())
            })
        {
            return Err(PluginError::PluginBusy);
        }
        self.validate_intent(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )
        .await?;
        if self.operations.active_for_package(&request.package_id)?
            || self
                .package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .len()
                >= 32
        {
            return Err(PluginError::PluginBusy);
        }
        let maintenance = self
            .acquire_resource_maintenance(&request.package_id, request.request_id, "uninstall")
            .await?;
        self.package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .insert(request.request_id.to_string(), maintenance.clone());
        let prepared = self.installer.prepare_package_uninstall(
            &request.package_id,
            request.expected_revision,
            request.request_id,
            &*self.market,
        );
        let journal = match prepared {
            Ok(journal) => journal,
            Err(error) => {
                maintenance.finish("compensated").await?;
                self.package_maintenance
                    .lock()
                    .map_err(|_| PluginError::StorageUnavailable)?
                    .remove(&request.request_id.to_string());
                return Err(error);
            }
        };
        let created = self.create_package_removal(
            journal.record(),
            PluginOperationKindV2::Uninstall,
            request.expected_revision,
            request.request_id,
        );
        let operation = match created {
            Ok(operation) => operation,
            Err(error) => {
                maintenance.finish("compensated").await?;
                self.package_maintenance
                    .lock()
                    .map_err(|_| PluginError::StorageUnavailable)?
                    .remove(&request.request_id.to_string());
                return Err(error);
            }
        };
        self.package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .insert(operation.operation_id.clone(), maintenance);
        self.emit_operation(&operation);
        self.spawn_package_uninstall(&operation.operation_id)?;
        Ok(operation)
    }

    fn spawn_package_uninstall(self: &Arc<Self>, operation_id: &str) -> Result<(), PluginError> {
        let manager = Arc::clone(self);
        let key = operation_id.to_owned();
        self.update_operation(operation_id, true, |operation| {
            operation.state = PluginOperationStateV2::Running;
            operation.stage = PluginOperationStageV2::Removing;
            operation.error = None;
        })?;
        let task = tauri::async_runtime::spawn(async move {
            let _guard = manager.mutation.lock().await;
            let result = manager.run_package_uninstall(&key).await;
            let _ = manager.finish_generic_install(&key, result);
        });
        self.operation_tasks
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .insert(operation_id.to_owned(), task);
        Ok(())
    }

    async fn run_package_uninstall(&self, operation_id: &str) -> Result<(), PluginError> {
        let entry = self.operations.entry(operation_id)?;
        let maintenance = self
            .package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(operation_id)
            .cloned()
            .ok_or(PluginError::ResultUnknown)?;
        let mut journal = self
            .installer
            .retained_package_uninstall(&entry.operation.package_id, &*self.market)?
            .ok_or(PluginError::ResultUnknown)?;
        if journal.operation_id().to_string() != operation_id
            || entry.target.archive_digest != journal.record().archive_digest
        {
            return Err(PluginError::RevisionConflict);
        }
        let record = journal.record().clone();
        if journal.phase() != super::host::installer::PackageUninstallPhase::Uninstalled {
            // A cached grant is not evidence that its Agent owner is still live.
            // Retry the original request; this neither creates a new operation nor
            // authorizes removal after a Host/Agent attachment has changed.
            let current = self
                .agent
                .read()
                .await
                .clone()
                .ok_or(PluginError::AgentUnavailable)?;
            if !Arc::ptr_eq(&current, &maintenance.agent) {
                return Err(PluginError::RevisionConflict);
            }
            // Trusted uninstall preparation can outlast the original idle
            // sample. Reobserve existing owners before rechecking the SAME
            // grant; renewing Host liveness alone cannot refresh that sample.
            self.publish_snapshot().await?;
            let decision = current.request_maintenance(&maintenance.request).await?;
            super::host::secrets::checked_maintenance(&maintenance.request, &decision)?;
            let original_revision = entry
                .target
                .expected_revision
                .ok_or(PluginError::InvalidContract)?;
            journal = self.installer.reconcile_uninstall_native_observation(
                journal.operation_id(),
                original_revision,
                &*self.market,
            )?;
            self.validate_mutation_identity(
                &entry.operation.package_id,
                journal.expected_store_revision(),
                journal.operation_id(),
            )?;
            let owned = self
                .owned_managed
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .get(&record.connector_instance_id)
                .cloned();
            if let Some(owned) = owned {
                self.stop_owned_under_grant(&owned, &maintenance).await?;
                self.publish_snapshot().await?;
            }
            if record.release.native.is_some() {
                let manifest = super::host::manifest::parse_plugin_manifest(
                    record.trusted_plugin_root.as_bytes(),
                )?;
                if super::host::routines::resolve_routine(
                    &manifest.native.ok_or(PluginError::InvalidContract)?.routine,
                )? != super::host::routines::NativeRoutineAdapter::YakBridge
                {
                    return Err(PluginError::UnsupportedOperation);
                }
                self.quiesce_rhino_session(&record.connector_instance_id)
                    .await?;
                journal = self.installer.reconcile_uninstall_native_observation(
                    journal.operation_id(),
                    original_revision,
                    &*self.market,
                )?;
                self.validate_mutation_identity(
                    &entry.operation.package_id,
                    journal.expected_store_revision(),
                    journal.operation_id(),
                )?;
                let native_record = super::host::installer::InstallationRecordV1 {
                    connector_instance_id: record.connector_instance_id.clone(),
                    release: record.release.clone(),
                    archive_digest: record.archive_digest.clone(),
                    preferred_port: record.preferred_port,
                    generation: record.generation,
                    secret_revision: record.secret_revision,
                    pending_secret_revision: record.pending_secret_revision,
                    verified_secret_revision: record.verified_secret_revision,
                    software_identity: record
                        .software_identity
                        .as_ref()
                        .map(|s| s.safe_identity.clone())
                        .unwrap_or_default(),
                };
                let native = self.packages.rhino.clone();
                tokio::task::spawn_blocking(move || native.uninstall_native(&native_record))
                    .await
                    .map_err(|_| PluginError::StorageUnavailable)??;
            }
            let installer = self.installer.clone();
            let market = self.market.clone();
            let operation = journal.operation_id();
            let revision = journal.expected_store_revision();
            tokio::task::spawn_blocking(move || {
                installer.commit_package_uninstall(operation, revision, &*market)
            })
            .await
            .map_err(|_| PluginError::StorageUnavailable)??;
        }
        self.publish_snapshot().await?;
        let acknowledged = maintenance.finish_checked("completed").await?;
        self.installer.acknowledge_package_uninstall(
            journal.operation_id(),
            &maintenance.request,
            &acknowledged,
            &*self.market,
        )?;
        if record.release.native.is_some() {
            // The signed native routine was quiesced above. Retire its existing
            // admission only after the actual removal ACK, so reinstalling the
            // same release is a new admission rather than a manually stopped one.
            self.rhino_lifecycle
                .replace_release(None, super::rhino::state::InstallationStateV1::NotInstalled)?;
            self.rhino_retry.notify_one();
        }
        self.owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .remove(&record.connector_instance_id);
        self.package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .remove(operation_id);
        Ok(())
    }

    fn create_package_removal(
        &self,
        record: &super::host::installer::InstallationRecordV2,
        kind: PluginOperationKindV2,
        expected_revision: u64,
        request_id: uuid::Uuid,
    ) -> Result<PluginOperationV3, PluginError> {
        self.operations.create(
            PluginOperationV3 {
                schema_version: 3,
                operation_id: request_id.to_string(),
                package_id: record.release.package_id.clone(),
                kind,
                state: PluginOperationStateV2::Queued,
                stage: PluginOperationStageV2::Queued,
                revision: 1,
                bytes_completed: None,
                bytes_total: None,
                cancel_requested: false,
                can_cancel: false,
                started_at_ms: now_ms()?,
                updated_at_ms: now_ms()?,
                error: None,
            },
            super::operation::OperationTarget {
                release_sequence: record.release.release_sequence,
                plugin_version: record.release.plugin_version.clone(),
                archive_digest: record.archive_digest.clone(),
                request_id: Some(request_id.to_string()),
                expected_revision: Some(expected_revision),
                software_identity: None,
            },
            Arc::new(AtomicBool::new(false)),
        )
    }

    pub async fn purge_generic(
        self: &Arc<Self>,
        request: super::commands::PurgePluginRequestV1,
    ) -> Result<PluginOperationV3, PluginError> {
        let _guard = self.mutation.lock().await;
        if let Some(operation) = self.operations.find_request(
            &request.package_id,
            &request.request_id.to_string(),
            request.expected_revision,
            None,
        )? {
            if operation.kind != PluginOperationKindV2::Purge {
                return Err(PluginError::RevisionConflict);
            }
            if operation.state == PluginOperationStateV2::Failed {
                self.spawn_package_purge(&operation.operation_id)?;
            }
            return self.operations.get(&operation.operation_id);
        }
        self.validate_mutation_identity(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )?;
        if self.operations.active_for_package(&request.package_id)? {
            return Err(PluginError::PluginBusy);
        }
        let retained = self
            .installer
            .retained_package_uninstall(&request.package_id, &*self.market)?
            .ok_or(PluginError::InvalidContract)?;
        if !retained.maintenance_acknowledged()
            || self
                .installer
                .package_records()?
                .iter()
                .any(|record| record.release.package_id == request.package_id)
        {
            return Err(PluginError::PluginBusy);
        }
        if self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .contains_key(&retained.record().connector_instance_id)
            || self
                .failed_preparations
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&retained.record().connector_instance_id)
        {
            return Err(PluginError::ResultUnknown);
        }
        // An absent package cannot obtain another installed-resource grant. Its
        // exact uninstall ACK and a fresh authoritative absence publication are required.
        self.publish_snapshot().await?;
        let operation = self.create_package_removal(
            retained.record(),
            PluginOperationKindV2::Purge,
            request.expected_revision,
            request.request_id,
        )?;
        self.emit_operation(&operation);
        self.spawn_package_purge(&operation.operation_id)?;
        Ok(operation)
    }

    fn spawn_package_purge(self: &Arc<Self>, operation_id: &str) -> Result<(), PluginError> {
        self.update_operation(operation_id, true, |operation| {
            operation.state = PluginOperationStateV2::Running;
            operation.stage = PluginOperationStageV2::Purging;
            operation.error = None;
        })?;
        let manager = Arc::clone(self);
        let key = operation_id.to_owned();
        let task = tauri::async_runtime::spawn(async move {
            let _guard = manager.mutation.lock().await;
            let result = manager.run_package_purge(&key).await;
            let _ = manager.finish_generic_install(&key, result);
        });
        self.operation_tasks
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .insert(operation_id.to_owned(), task);
        Ok(())
    }

    async fn run_package_purge(&self, operation_id: &str) -> Result<(), PluginError> {
        let entry = self.operations.entry(operation_id)?;
        let journal = self
            .installer
            .retained_package_uninstall(&entry.operation.package_id, &*self.market)?
            .ok_or(PluginError::InvalidContract)?;
        if entry.target.archive_digest != journal.record().archive_digest
            || self
                .owned_managed
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&journal.record().connector_instance_id)
            || self
                .failed_preparations
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&journal.record().connector_instance_id)
        {
            return Err(PluginError::ResultUnknown);
        }
        self.publish_snapshot().await?;
        let installer = self.installer.clone();
        let market = self.market.clone();
        let native = self.packages.dlubal_rfem.native_secret_store();
        let revision = entry
            .target
            .expected_revision
            .ok_or(PluginError::InvalidContract)?;
        tokio::task::spawn_blocking(move || {
            installer.purge_retained_package(
                journal.operation_id(),
                revision,
                &*market,
                native.as_ref(),
            )
        })
        .await
        .map_err(|_| PluginError::StorageUnavailable)??;
        Ok(())
    }

    pub async fn retry_generic(
        self: &Arc<Self>,
        request: super::commands::RetryPluginRequestV2,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        let guard = self.mutation.lock().await;
        self.validate_mutation_identity(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )?;
        if let Some(operation) = self.operations.latest_for_package(&request.package_id)? {
            if operation.kind == PluginOperationKindV2::Update
                && operation.state == PluginOperationStateV2::Failed
            {
                let entry = self.operations.entry(&operation.operation_id)?;
                if self.installer.package_records()?.iter().any(|record| {
                    record.release.package_id == request.package_id
                        && record.release.native.is_some()
                        && record.archive_digest == entry.target.archive_digest
                        && record.release.plugin_version == entry.target.plugin_version
                        && record.release.release_sequence == entry.target.release_sequence
                }) {
                    drop(guard);
                    self.repair_package_update(&operation.operation_id).await?;
                    return self.get(&request.package_id);
                }
            }
            if operation.kind == PluginOperationKindV2::Install
                && operation.state == PluginOperationStateV2::Failed
                && matches!(
                    operation.stage,
                    PluginOperationStageV2::Activating | PluginOperationStageV2::Reconciling
                )
            {
                let entry = self.operations.entry(&operation.operation_id)?;
                let record = self
                    .installer
                    .package_records()?
                    .into_iter()
                    .find(|record| record.release.package_id == request.package_id)
                    .ok_or(PluginError::ResultUnknown)?;
                if record.archive_digest != entry.target.archive_digest
                    || record.release.plugin_version != entry.target.plugin_version
                    || record.release.release_sequence != entry.target.release_sequence
                {
                    return Err(PluginError::ArtifactMismatch);
                }
                let installer = self.installer.clone();
                let market = self.market.clone();
                self.validate_intent_scan(
                    &request.package_id,
                    request.expected_revision,
                    request.request_id,
                    move || Self::verify_shared_package(&installer, &market, &record),
                )
                .await?;
                self.update_operation(&operation.operation_id, true, |current| {
                    current.state = PluginOperationStateV2::Running;
                    current.stage = PluginOperationStageV2::Reconciling;
                    current.error = None;
                })?;
                drop(guard);
                // The package already committed. Resume its existing native
                // observation/receipt path, never download or install it again.
                let result = async {
                    self.activate_generic_native(&operation.operation_id, &request.package_id)
                        .await?;
                    self.publish_snapshot().await
                }
                .await;
                self.finish_generic_install(&operation.operation_id, result)?;
                result?;
                self.rhino_retry.notify_one();
                return self.get(&request.package_id);
            }
            if operation.kind == PluginOperationKindV2::Uninstall
                && operation.state == PluginOperationStateV2::Failed
                && matches!(
                    operation.error,
                    Some(
                        PluginError::PluginBusy
                            | PluginError::StorageUnavailable
                            | PluginError::UnsafeArchive
                    )
                )
            {
                let entry = self.operations.entry(&operation.operation_id)?;
                let journal = self
                    .installer
                    .retained_package_uninstall(&request.package_id, &*self.market)?
                    .ok_or(PluginError::ResultUnknown)?;
                let original_id = entry
                    .target
                    .request_id
                    .as_deref()
                    .and_then(|id| uuid::Uuid::parse_str(id).ok())
                    .ok_or(PluginError::InvalidContract)?;
                if journal.operation_id() != original_id
                    || operation.operation_id != original_id.to_string()
                    || journal.record().archive_digest != entry.target.archive_digest
                    || journal.record().release.release_sequence != entry.target.release_sequence
                    || journal.record().release.plugin_version != entry.target.plugin_version
                    || journal.maintenance_acknowledged()
                {
                    return Err(PluginError::RevisionConflict);
                }
                self.uninstall_generic_locked(
                    super::commands::UninstallPluginRequestV2 {
                        package_id: request.package_id.clone(),
                        expected_revision: entry
                            .target
                            .expected_revision
                            .ok_or(PluginError::InvalidContract)?,
                        request_id: original_id,
                    },
                    &guard,
                )
                .await?;
                return self.get(&request.package_id);
            }
        }
        if self.pending_package_removal(&request.package_id)? {
            return Err(PluginError::PluginBusy);
        }
        self.validate_intent(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )
        .await?;
        drop(guard);
        if !self.installer.package_records()?.iter().any(|record| {
            record.release.package_id == request.package_id && record.release.native.is_some()
        }) {
            return Err(PluginError::UnsupportedOperation);
        }
        if self.operations.active_for_package(&request.package_id)? {
            return Err(PluginError::PluginBusy);
        }
        self.reconcile_native(&request.package_id, None, Some(request.expected_revision))
            .await?;
        self.rhino_retry.notify_one();
        self.get(&request.package_id)
    }

    pub fn get_legacy(&self, package_id: &str) -> Result<PluginViewV1, PluginError> {
        let package = self.packages.resolve(package_id)?;
        let software = package.detect()?;
        let software_state = software_state(&software);
        let records = self.installer.records()?;
        let record = records
            .installations
            .iter()
            .find(|record| record.release.package_id == package_id);
        let runtime = match record {
            Some(item) => self
                .runtime
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .get(&item.connector_instance_id)
                .cloned()
                .unwrap_or_default(),
            None => RuntimeState::default(),
        };
        let installed = record
            .and_then(|item| self.installer.package_path(&item.release).ok())
            .is_some_and(|path| path.is_dir());
        let detail = match package {
            PackageRef::DlubalRfem(_) => PluginDetailV1::DlubalRfem {
                software_state,
                installation_state: if installed {
                    PluginInstallationStateV1::Installed
                } else {
                    PluginInstallationStateV1::NotInstalled
                },
                process_state: process_state(&runtime.process_state),
                attachment_state: attachment_state(&runtime.attachment_state),
                credential_configured: record.is_some_and(|item| {
                    item.secret_revision > 0 && item.pending_secret_revision.is_none()
                }),
                secret_revision: record.map(|item| item.secret_revision),
                detected_software: (!software.is_empty()).then_some(DetectedSoftwareV1 {
                    identities: software,
                }),
            },
            PackageRef::Rhino(package) => {
                let state = package.state()?;
                let installation_state = if record.is_none() {
                    PluginInstallationStateV1::NotInstalled
                } else if !installed {
                    PluginInstallationStateV1::RepairRequired
                } else {
                    plugin_installation_state(state.installation_state)
                };
                let phase = self.rhino_lifecycle.phase();
                let provider_state = match phase {
                    LifecyclePhase::Connecting | LifecyclePhase::StartingProvider => {
                        PluginProcessStateV1::Starting
                    }
                    LifecyclePhase::DiscoveringTools | LifecyclePhase::Ready => {
                        if runtime.process_state.is_empty() {
                            PluginProcessStateV1::Failed
                        } else {
                            process_state(&runtime.process_state)
                        }
                    }
                    LifecyclePhase::ProviderExited => PluginProcessStateV1::Failed,
                    LifecyclePhase::WaitingForRhino
                    | LifecyclePhase::ActivationPending
                    | LifecyclePhase::RepairRequired => PluginProcessStateV1::Stopped,
                };
                PluginDetailV1::Rhino {
                    software_state: plugin_software_state(state.software_state),
                    installation_state,
                    connection_state: state.connection_state,
                    provider_state,
                    attachment_state: plugin_attachment_state(state.attachment_state),
                    native_package_version: record
                        .and_then(|item| item.release.native.as_ref())
                        .map(|native| native.version.clone()),
                    activation_required: installation_state
                        == PluginInstallationStateV1::ActivationPending,
                    ready: phase == LifecyclePhase::Ready,
                }
            }
        };
        Ok(PluginViewV1 {
            schema_version: 1,
            package_id: package.id().into(),
            display_name: package.display_name().into(),
            presentation: presentation_for(package.id())?,
            plugin_version: record.map(|item| item.release.plugin_version.clone()),
            connector_instance_id: record.map(|item| item.connector_instance_id.clone()),
            generation: (!runtime.process_state.is_empty()).then_some(runtime.generation),
            revision: records.revision,
            operation_id: self
                .operations
                .latest_for_package(package_id)?
                .map(|operation| operation.operation_id),
            error: None,
            detail,
        })
    }

    pub async fn refresh(&self, package_id: &str) -> Result<PluginViewV1, PluginError> {
        let package = self.packages.resolve(package_id)?;
        let _ = package.detect()?;
        if package_id == super::rhino::Package::ID {
            self.rhino_retry.notify_one();
        }
        self.get_legacy(package_id)
    }

    fn cached_mutation_result(
        &self,
        request_id: uuid::Uuid,
        fingerprint: &MutationRequestFingerprint,
    ) -> Result<Option<MutationRequestResult>, PluginError> {
        self.request_results
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .lookup(request_id, fingerprint)
    }

    fn remember_mutation_result(
        &self,
        request_id: uuid::Uuid,
        fingerprint: MutationRequestFingerprint,
        result: MutationRequestResult,
    ) -> Result<(), PluginError> {
        self.request_results
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .remember(request_id, fingerprint, result);
        Ok(())
    }

    pub async fn retry(
        &self,
        package_id: &str,
        expected_revision: u64,
        request_id: uuid::Uuid,
    ) -> Result<PluginViewV1, PluginError> {
        let _guard = self.mutation.lock().await;
        let fingerprint = MutationRequestFingerprint {
            action: "retry",
            package_id: package_id.to_owned(),
            expected_revision,
            software_identity: None,
        };
        if let Some(cached) = self.cached_mutation_result(request_id, &fingerprint)? {
            return match cached {
                MutationRequestResult::Retry(result) => *result,
                MutationRequestResult::Install(_) => Err(PluginError::RevisionConflict),
            };
        }
        let result = self.retry_locked(package_id, expected_revision).await;
        self.remember_mutation_result(
            request_id,
            fingerprint,
            MutationRequestResult::Retry(Box::new(result.clone())),
        )?;
        result
    }

    async fn retry_locked(
        &self,
        package_id: &str,
        expected_revision: u64,
    ) -> Result<PluginViewV1, PluginError> {
        let package = self.packages.resolve(package_id)?;
        if !matches!(package, PackageRef::Rhino(_)) {
            return Err(PluginError::UnsupportedOperation);
        }
        let records = self.installer.records()?;
        if records.revision != expected_revision {
            return Err(PluginError::RevisionConflict);
        }
        if !records
            .installations
            .iter()
            .any(|record| record.release.package_id == package_id)
        {
            return Err(PluginError::AttachmentRejected);
        }
        self.packages.rhino.detect()?;
        let state = self.packages.rhino.state()?;
        let agent_credential_available = self.agent.read().await.is_some();
        self.rhino_lifecycle.update_admission(LifecycleAdmission {
            software: state.software_state,
            installation: state.installation_state,
            agent_credential_available,
        })?;
        self.rhino_lifecycle.retry_plugin()?;
        self.rhino_retry.notify_one();
        self.get_legacy(package_id)
    }

    pub async fn install(
        self: &Arc<Self>,
        package_id: &str,
        software_identity: &str,
        expected_revision: u64,
    ) -> Result<PluginOperationV3, PluginError> {
        self.install_package(
            package_id,
            Some(software_identity),
            expected_revision,
            uuid::Uuid::new_v4(),
        )
        .await
    }

    pub async fn install_package(
        self: &Arc<Self>,
        package_id: &str,
        software_identity: Option<&str>,
        expected_revision: u64,
        request_id: uuid::Uuid,
    ) -> Result<PluginOperationV3, PluginError> {
        let _guard = self.mutation.lock().await;
        let fingerprint = MutationRequestFingerprint {
            action: "install",
            package_id: package_id.to_owned(),
            expected_revision,
            software_identity: software_identity.map(str::to_owned),
        };
        if let Some(cached) = self.cached_mutation_result(request_id, &fingerprint)? {
            return match cached {
                MutationRequestResult::Install(result) => result,
                MutationRequestResult::Retry(_) => Err(PluginError::RevisionConflict),
            };
        }
        if let Some(operation) = self.operations.find_request(
            package_id,
            &request_id.to_string(),
            expected_revision,
            software_identity,
        )? {
            self.remember_mutation_result(
                request_id,
                fingerprint,
                MutationRequestResult::Install(Ok(operation.clone())),
            )?;
            return Ok(operation);
        }
        let result =
            self.prepare_install(package_id, software_identity, expected_revision, request_id);
        if let Ok(operation) = &result {
            self.remember_mutation_result(
                request_id,
                fingerprint,
                MutationRequestResult::Install(Ok(operation.clone())),
            )?;
            self.emit_operation(operation);
            let manager = Arc::clone(self);
            let operation_id = operation.operation_id.clone();
            let package_id = package_id.to_owned();
            let software_identity = software_identity.map(str::to_owned);
            let task = tauri::async_runtime::spawn(async move {
                manager
                    .run_install(
                        operation_id,
                        package_id,
                        software_identity,
                        expected_revision,
                    )
                    .await;
            });
            self.operation_tasks
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .insert(operation.operation_id.clone(), task);
            return Ok(operation.clone());
        }
        self.remember_mutation_result(
            request_id,
            fingerprint,
            MutationRequestResult::Install(result.clone()),
        )?;
        result
    }

    fn prepare_install(
        &self,
        package_id: &str,
        software_identity: Option<&str>,
        expected_revision: u64,
        request_id: uuid::Uuid,
    ) -> Result<PluginOperationV3, PluginError> {
        let package = self.packages.resolve(package_id)?;
        let records = self.installer.records()?;
        if expected_revision != records.revision {
            return Err(PluginError::RevisionConflict);
        }
        if records
            .installations
            .iter()
            .any(|record| record.release.package_id == package_id)
        {
            super::host::runtime::require_resource_maintenance()?;
        }
        let package_running = {
            let runtime = self
                .runtime
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?;
            records.installations.iter().any(|record| {
                record.release.package_id == package_id
                    && runtime.contains_key(&record.connector_instance_id)
            })
        };
        if reject_busy_runtime(package_id, package_running) {
            return Err(PluginError::PluginBusy);
        }
        if self.operations.active_for_package(package_id)? {
            return Err(PluginError::PluginBusy);
        }
        let software = package.compatible_install_identity(software_identity)?;
        let signed = self
            .catalog
            .select_latest(package_id, &software.exact_build)
            .map_err(|_| PluginError::CatalogUnavailable)?;
        package.validate_signed_release(signed)?;
        let previous = records
            .installations
            .iter()
            .find(|record| record.release.package_id == package_id)
            .map(|record| {
                (
                    record.release.release_sequence,
                    record.archive_digest.as_str(),
                )
            });
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| PluginError::InvalidContract)?
            .as_secs();
        let verified = self.trust.verify(signed, now, previous)?;
        let operation_id = uuid::Uuid::new_v4().to_string();
        let cancelled = Arc::new(AtomicBool::new(false));
        let operation = PluginOperationV3 {
            schema_version: 3,
            operation_id,
            package_id: package_id.to_owned(),
            kind: if records
                .installations
                .iter()
                .any(|record| record.release.package_id == package_id)
            {
                PluginOperationKindV2::Update
            } else {
                PluginOperationKindV2::Install
            },
            state: PluginOperationStateV2::Queued,
            stage: PluginOperationStageV2::Queued,
            revision: 1,
            bytes_completed: None,
            bytes_total: Some(verified.archive_length()),
            cancel_requested: false,
            can_cancel: true,
            started_at_ms: now_ms()?,
            updated_at_ms: now_ms()?,
            error: None,
        };
        self.operations.create(
            operation.clone(),
            super::operation::OperationTarget {
                release_sequence: verified.manifest().release_sequence,
                plugin_version: verified.manifest().plugin_version.clone(),
                archive_digest: verified.archive_digest().to_owned(),
                request_id: Some(request_id.to_string()),
                expected_revision: Some(expected_revision),
                software_identity: software_identity.map(str::to_owned),
            },
            cancelled,
        )?;
        Ok(operation)
    }

    async fn run_install(
        self: Arc<Self>,
        operation_id: String,
        package_id: String,
        software_identity: Option<String>,
        expected_revision: u64,
    ) {
        let result = self
            .run_install_inner(
                &operation_id,
                &package_id,
                software_identity,
                expected_revision,
            )
            .await;
        let terminal = match result {
            Ok(()) => self.update_operation(&operation_id, true, |operation| {
                operation.state = PluginOperationStateV2::Succeeded;
                operation.stage = PluginOperationStageV2::Completed;
                operation.can_cancel = false;
                operation.error = None;
            }),
            Err(error) => self.update_operation(&operation_id, true, |operation| {
                operation.state = if error == PluginError::OperationCancelled {
                    PluginOperationStateV2::Cancelled
                } else {
                    PluginOperationStateV2::Failed
                };
                operation.can_cancel = false;
                operation.error = Some(error);
            }),
        };
        if let Ok(operation) = terminal {
            self.emit_operation(&operation);
            if operation.state == PluginOperationStateV2::Succeeded
                && package_id == super::rhino::Package::ID
            {
                self.rhino_retry.notify_one();
            }
        }
    }

    async fn run_install_inner(
        self: &Arc<Self>,
        operation_id: &str,
        package_id: &str,
        software_identity: Option<String>,
        expected_revision: u64,
    ) -> Result<(), PluginError> {
        let entry = self.operations.entry(operation_id)?;
        if entry.cancelled.load(Ordering::Acquire) {
            return Err(PluginError::OperationCancelled);
        }
        self.update_operation(operation_id, true, |operation| {
            operation.state = PluginOperationStateV2::Running;
            operation.stage = PluginOperationStageV2::Validating;
        })?;
        let package = self.packages.resolve(package_id)?;
        let records = self.installer.records()?;
        if records.revision != expected_revision {
            return Err(PluginError::RevisionConflict);
        }
        let software = package.compatible_install_identity(software_identity.as_deref())?;
        let previous = records
            .installations
            .iter()
            .find(|record| record.release.package_id == package_id)
            .map(|record| {
                (
                    record.release.release_sequence,
                    record.archive_digest.as_str(),
                )
            });
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| PluginError::InvalidContract)?
            .as_secs();
        let signed = self
            .catalog
            .select_latest(package_id, &software.exact_build)
            .map_err(|_| PluginError::CatalogUnavailable)?;
        package.validate_signed_release(signed)?;
        let verified = self.trust.verify(signed, now, previous)?;
        if verified.manifest().release_sequence != entry.target.release_sequence
            || verified.manifest().plugin_version != entry.target.plugin_version
            || verified.archive_digest() != entry.target.archive_digest
        {
            return Err(PluginError::ArtifactMismatch);
        }
        self.update_operation(operation_id, true, |operation| {
            operation.stage = PluginOperationStageV2::Downloading;
            operation.bytes_completed = Some(0);
            operation.bytes_total = Some(verified.archive_length());
        })?;
        let downloads = self.root.join("downloads");
        std::fs::create_dir_all(&downloads).map_err(|_| PluginError::StorageUnavailable)?;
        let manager = Arc::clone(self);
        let operation_key = operation_id.to_owned();
        let progress = move |completed: u64, total: u64| {
            let _ = manager.update_operation(&operation_key, false, |operation| {
                operation.bytes_completed = Some(completed.min(total));
                operation.bytes_total = Some(total);
            });
        };
        let archive = download::download_for_operation(
            &verified,
            &downloads,
            operation_id,
            &entry.cancelled,
            Some(&progress),
        )
        .await?;
        let existing_connector = records
            .installations
            .iter()
            .find(|record| record.release.package_id == package_id)
            .map(|record| record.connector_instance_id.clone());
        let connector = existing_connector
            .clone()
            .unwrap_or_else(|| format!("ci_{}", uuid::Uuid::new_v4().simple()));
        if package_id == super::rhino::Package::ID && existing_connector.is_some() {
            super::host::runtime::require_resource_maintenance()?;
            self.quiesce_rhino_session(&connector).await?;
        }
        self.update_operation(operation_id, true, |operation| {
            operation.stage = PluginOperationStageV2::Extracting;
        })?;
        let installer = Arc::clone(&self.installer);
        let verified_for_install = verified.clone();
        let cancelled = entry.cancelled.clone();
        let native_handler = package.native_install_handler();
        let progress_manager = Arc::clone(self);
        let progress_operation_id = operation_id.to_owned();
        let operation_uuid =
            uuid::Uuid::parse_str(operation_id).map_err(|_| PluginError::InvalidContract)?;
        let installed = tokio::task::spawn_blocking(move || {
            installer
                .install_with_activation_progress(
                    archive.path(),
                    &verified_for_install,
                    &connector,
                    &software.safe_identity,
                    InstallOperationContext {
                        cancelled: &cancelled,
                        operation_id: operation_uuid,
                        report_stage: |stage| {
                            let stage = match stage {
                                super::host::installer::InstallProgressStage::Extracting => {
                                    PluginOperationStageV2::Extracting
                                }
                                super::host::installer::InstallProgressStage::Verifying => {
                                    PluginOperationStageV2::Verifying
                                }
                                super::host::installer::InstallProgressStage::Publishing => {
                                    PluginOperationStageV2::Publishing
                                }
                                super::host::installer::InstallProgressStage::Activating => {
                                    PluginOperationStageV2::Activating
                                }
                            };
                            let _ = progress_manager.update_operation(
                                &progress_operation_id,
                                true,
                                |operation| {
                                    operation.stage = stage;
                                    operation.can_cancel = matches!(
                                        stage,
                                        PluginOperationStageV2::Extracting
                                            | PluginOperationStageV2::Verifying
                                    );
                                },
                            );
                        },
                    },
                    |record, directory| native_handler.install(record, directory),
                )
                .map(|installed| (installed, native_handler))
        })
        .await
        .map_err(|_| PluginError::StorageUnavailable)??;
        let _ = installed.1.finish(&installed.0);
        self.update_operation(operation_id, true, |operation| {
            operation.stage = PluginOperationStageV2::Reconciling;
            operation.can_cancel = false;
        })?;
        let _ = self.get_legacy(package_id)?;
        Ok(())
    }

    async fn quiesce_rhino_session(&self, connector: &str) -> Result<(), PluginError> {
        #[cfg(test)]
        self.quiesce_attempts.fetch_add(1, Ordering::SeqCst);
        self.rhino_lifecycle.stop_by_user()?;
        self.rhino_force_stop.store(false, Ordering::Release);
        self.rhino_stop.notify_one();

        let deadline = tokio::time::Instant::now() + std::time::Duration::from_secs(15);
        loop {
            let changed = self.rhino_session_changed.notified();
            let runtime_active = self
                .runtime
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(connector);
            if !runtime_active && !self.rhino_session_active.load(Ordering::Acquire) {
                break;
            }
            tokio::time::timeout_at(deadline, changed)
                .await
                .map_err(|_| PluginError::PluginBusy)?;
        }
        if self.agent.read().await.is_some() {
            self.publish_native_observation().await?;
        }
        Ok(())
    }

    async fn publish_native_observation(&self) -> Result<(), PluginError> {
        let agent = self
            .agent
            .read()
            .await
            .clone()
            .ok_or(PluginError::AgentUnavailable)?;
        for attempt in 0..3 {
            if !self
                .agent
                .read()
                .await
                .as_ref()
                .is_some_and(|current| Arc::ptr_eq(current, &agent))
            {
                return Err(PluginError::AgentUnavailable);
            }
            match self.publish_snapshot().await {
                // An authenticated native loading observation can advance the
                // Store while signed metadata is being prepared. Resample only
                // the publication; never reacquire maintenance or replay Yak.
                Err(PluginError::RevisionConflict) if attempt < 2 => continue,
                result => return result,
            }
        }
        unreachable!("bounded publication loop always returns")
    }

    pub async fn set_secret(
        &self,
        connector: &str,
        expected: u64,
        value: String,
    ) -> Result<PluginViewV1, PluginError> {
        let value = Zeroizing::new(value);
        let _guard = self.mutation.lock().await;
        let records = self.installer.records()?;
        if records.revision != expected {
            return Err(PluginError::RevisionConflict);
        }
        let record = records
            .installations
            .iter()
            .find(|record| record.connector_instance_id == connector)
            .ok_or(PluginError::InvalidContract)?;
        self.packages.resolve(&record.release.package_id)?;
        let _validated = SecretValue::new(value.as_bytes().to_vec())?;
        // Legacy IPC retains its facade until T24, but cannot bypass the absent resource gate.
        Err(PluginError::UnsupportedOperation)
    }

    pub async fn delete_secret(
        &self,
        connector: &str,
        expected: u64,
    ) -> Result<PluginViewV1, PluginError> {
        let _guard = self.mutation.lock().await;
        let records = self.installer.records()?;
        if records.revision != expected {
            return Err(PluginError::RevisionConflict);
        }
        let record = records
            .installations
            .iter()
            .find(|record| record.connector_instance_id == connector)
            .ok_or(PluginError::InvalidContract)?;
        self.packages.resolve(&record.release.package_id)?;
        Err(PluginError::UnsupportedOperation)
    }
    pub async fn start(
        self: &Arc<Self>,
        connector: &str,
        expected: u64,
    ) -> Result<PluginViewV1, PluginError> {
        let _guard = self.mutation.lock().await;
        let records = self.installer.records()?;
        if records.revision != expected {
            return Err(PluginError::RevisionConflict);
        }
        let record = records
            .installations
            .iter()
            .find(|item| item.connector_instance_id == connector)
            .ok_or(PluginError::InvalidContract)?;
        let package_id = record.release.package_id.clone();
        let package = self.packages.resolve(&package_id)?;
        if package_id == super::rhino::Package::ID {
            return Err(PluginError::UnsupportedOperation);
        }
        let current_runtime = self
            .runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(connector)
            .cloned();
        if let Some(runtime) = current_runtime {
            if runtime.process_state != "running" {
                return Err(PluginError::PluginBusy);
            }
            return self.get_legacy(&package_id);
        }
        if record.generation > 0 {
            super::host::runtime::require_resource_maintenance()?;
        }
        let software = package.compatible_identity(&record.software_identity)?;
        if !package.supports_build(&software.exact_build) {
            return Err(PluginError::InvalidContract);
        }
        package.validate_release(&record.release)?;
        let verified_directory = self.installer.package_path(&record.release)?;
        self.installer
            .verify_directory(&verified_directory, &record.release)?;
        let directory = verified_directory;
        if std::net::TcpListener::bind((std::net::Ipv4Addr::LOCALHOST, record.preferred_port))
            .is_err()
        {
            return Err(PluginError::PortInUse);
        }
        let secret = package.read_secret_for_start(connector)?;
        let generation = record
            .generation
            .checked_add(1)
            .filter(|value| *value <= super::host::types::MAX_REVISION)
            .ok_or(PluginError::InvalidContract)?;
        let bearer_token = super::host::process::generation_bearer()?;
        let data = self.root.join("data").join(connector);
        std::fs::create_dir_all(&data).map_err(|_| PluginError::StorageUnavailable)?;
        let ready = package
            .start_provider(
                super::dlubal_rfem::lifecycle::ProviderLaunch {
                    executable: directory.join(Path::new(&record.release.entrypoint)),
                    working_directory: directory,
                    module: record.release.module.clone(),
                    connector_instance_id: connector.into(),
                    generation,
                    port: record.preferred_port,
                    bearer_token: bearer_token.to_string(),
                    credential_revision: record.secret_revision,
                    execution_database: data.join("executions.sqlite3"),
                    software_identity: software.safe_identity,
                    software_build: software.exact_build,
                    provider_build_id: record.release.provider_build_id.clone(),
                },
                &secret,
            )
            .await?;
        self.installer.update_record(connector, |record| {
            record.generation = ready.generation;
            Ok(())
        })?;
        self.runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .insert(
                connector.into(),
                RuntimeState {
                    process_state: "running".into(),
                    attachment_state: "waitingAgent".into(),
                    generation: ready.generation,
                    port: ready.port,
                    bearer_token,
                },
            );
        self.agent_revision.fetch_add(1, Ordering::AcqRel);
        let _ = self.publish_snapshot().await;
        let manager = self.clone();
        let monitored = connector.to_string();
        let monitored_package_id = package_id.clone();
        tauri::async_runtime::spawn(async move {
            manager
                .monitor_published_provider(&monitored, &monitored_package_id)
                .await;
        });
        self.get_legacy(&package_id)
    }

    async fn monitor_published_provider(&self, connector: &str, package_id: &str) {
        loop {
            tokio::time::sleep(std::time::Duration::from_millis(250)).await;
            if self.closed.load(Ordering::Acquire) {
                break;
            }
            let check = match self.packages.resolve(package_id) {
                Ok(package) => package.provider_is_running(connector).await,
                Err(error) => Err(error),
            };
            match check {
                Ok(true) => continue,
                Ok(false) | Err(_) => {
                    if let Ok(mut runtime) = self.runtime.lock() {
                        if let Some(state) = runtime.get_mut(connector) {
                            state.process_state = "unknown".into();
                            state.attachment_state = "error".into();
                        }
                    }
                    self.agent_revision.fetch_add(1, Ordering::AcqRel);
                    let _ = self.publish_snapshot().await;
                    break;
                }
            }
        }
    }

    pub async fn stop(
        &self,
        connector: &str,
        expected: u64,
        force: bool,
    ) -> Result<PluginViewV1, PluginError> {
        let _guard = self.mutation.lock().await;
        let records = self.installer.records()?;
        if expected != records.revision {
            return Err(PluginError::RevisionConflict);
        }
        let record = records
            .installations
            .iter()
            .find(|record| record.connector_instance_id == connector)
            .ok_or(PluginError::InvalidContract)?;
        let package_id = record.release.package_id.clone();
        let package = self.packages.resolve(&package_id)?;
        if package_id == super::rhino::Package::ID {
            let _ = force;
            return Err(PluginError::UnsupportedOperation);
        }
        let _ = force;
        // Drain/in-flight is not authority for retained logical scopes or unknown background writes.
        // T20 supplies exact resource maintenance admission; missing admission never destroys it.
        super::host::runtime::require_resource_maintenance()?;
        package.stop_provider(connector).await?;
        self.runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .remove(connector);
        self.agent_revision.fetch_add(1, Ordering::AcqRel);
        let _ = self.publish_snapshot().await;
        self.get_legacy(&package_id)
    }

    pub async fn configure_agent(
        self: &Arc<Self>,
        client: AgentPluginClient,
        event_sink: LifecycleEventSink,
    ) {
        let client = client.with_registered_packages(self.packages.package_ids());
        {
            // An old publisher must finish before a new Agent can own the
            // accepted revision. Use the same snapshot -> Agent lock order.
            let _snapshot_guard = self.snapshot_publish.lock().await;
            *self.agent.write().await = Some(Arc::new(client));
            self.published_revision.store(0, Ordering::Release);
            if let Ok(mut pending) = self.pending_snapshot.lock() {
                *pending = None;
            }
            if let Ok(mut published) = self.published_connectors.lock() {
                published.clear();
            }
            let _ = self.invalidate_managed_attachments();
        }
        let _ = self.packages.rhino.detect();
        if let Ok(state) = self.packages.rhino.state() {
            let _ = self.rhino_lifecycle.update_admission(LifecycleAdmission {
                software: state.software_state,
                installation: state.installation_state,
                agent_credential_available: true,
            });
        }
        let _ = self.rhino_lifecycle.agent_restarted();
        self.rhino_retry.notify_waiters();
        if let Ok(mut current) = self.event_sink.write() {
            *current = Some(event_sink);
        }
        if !self.reconciliation_started.swap(true, Ordering::AcqRel) {
            let manager = self.clone();
            tauri::async_runtime::spawn(async move {
                while !manager.closed.load(Ordering::Acquire) {
                    let _ = manager.publish_snapshot().await;
                    let _ = manager
                        .await_reconciliation(manager.reconcile_installed_managed_providers())
                        .await;
                    tokio::time::sleep(std::time::Duration::from_secs(10)).await;
                }
            });
        }
        #[cfg(windows)]
        if !self.rhino_listener_started.swap(true, Ordering::AcqRel) {
            let manager = self.clone();
            let listener = tauri::async_runtime::spawn(async move {
                manager.run_rhino_bridge_listener().await;
            });
            *self.rhino_listener.lock().await = Some(listener);
        }
        let _ = self.publish_snapshot().await;
    }

    #[cfg(windows)]
    async fn refresh_rhino_admission(
        &self,
    ) -> Result<Option<super::host::installer::InstallationRecordV1>, PluginError> {
        use super::host::installer::NativeActivationStateV2;
        let update_observation =
            self.native_update_observation_record(super::rhino::Package::ID)?;
        let removing = self.pending_package_removal(super::rhino::Package::ID)?
            || update_observation.is_some();
        let detected = self.packages.rhino.detect()?;
        for record in self.installer.package_records()? {
            if !removing
                && record.release.native.is_some()
                && record.native_activation == NativeActivationStateV2::PendingSoftware
                && !self
                    .operations
                    .active_for_package(&record.release.package_id)?
            {
                if let Some(software) =
                    self.observe_native_install_condition(&record, detected.clone())?
                {
                    let key = (
                        record.release.package_id.clone(),
                        record.archive_digest.clone(),
                        software.safe_identity.clone(),
                    );
                    let due = self
                        .native_reconcile_attempt
                        .lock()
                        .map_err(|_| PluginError::StorageUnavailable)?
                        .as_ref()
                        .is_none_or(|previous| {
                            previous.key != key
                                || previous
                                    .retry_at
                                    .is_some_and(|at| std::time::Instant::now() >= at)
                        });
                    if due {
                        // Scheduling only: this never supplies trust or a maintenance grant.
                        *self
                            .native_reconcile_attempt
                            .lock()
                            .map_err(|_| PluginError::StorageUnavailable)? =
                            Some(NativeReconcileAttempt {
                                key: key.clone(),
                                retry_at: None,
                            });
                        let result = self
                            .reconcile_native(&record.release.package_id, None, None)
                            .await;
                        if matches!(
                            result,
                            Err(PluginError::PluginBusy | PluginError::AgentUnavailable)
                        ) && self.installer.package_records()?.iter().any(|current| {
                            current.release.package_id == key.0
                                && current.archive_digest == key.1
                                && current.native_activation
                                    == NativeActivationStateV2::PendingSoftware
                        }) {
                            // Only a refused, not-yet-applied admission may be retried automatically.
                            // Repair/unknown apply and nontransient failures keep their dedup gate.
                            *self
                                .native_reconcile_attempt
                                .lock()
                                .map_err(|_| PluginError::StorageUnavailable)? =
                                Some(NativeReconcileAttempt {
                                    key,
                                    retry_at: Some(
                                        std::time::Instant::now() + NATIVE_ADMISSION_RETRY_INTERVAL,
                                    ),
                                });
                        }
                        result?;
                    }
                }
            }
        }
        let generic = update_observation.or(self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.release.package_id == super::rhino::Package::ID));
        let record = if let Some(generic) = generic {
            if !removing && generic.native_activation == NativeActivationStateV2::Active {
                // Disk markers cannot prove that this app lifetime has an authenticated peer.
                self.installer.observe_native_loading(&generic, false)?;
            }
            let native = if matches!(
                generic.native_activation,
                NativeActivationStateV2::PendingStart | NativeActivationStateV2::Active
            ) {
                Installer::observed_native_record(&generic)
            } else {
                None
            };
            if let Some(native) = &native {
                self.packages.rhino.observe_native_loaded(native, false)?;
            }
            native
        } else {
            self.installer
                .records()?
                .installations
                .into_iter()
                .find(|record| record.release.package_id == super::rhino::Package::ID)
        };
        let state = self.packages.rhino.state()?;
        let release = record.as_ref().map(|record| ReleaseIdentityV1 {
            package_id: record.release.package_id.clone(),
            version: record.release.plugin_version.clone(),
            sha256: record.archive_digest.clone(),
        });
        let _ = self
            .rhino_lifecycle
            .replace_release(release, state.installation_state)?;
        let agent_credential_available = self.agent.read().await.is_some();
        let _ = self.rhino_lifecycle.update_admission(LifecycleAdmission {
            software: state.software_state,
            installation: state.installation_state,
            agent_credential_available,
        })?;
        Ok(record)
    }

    async fn drain_native_admission(&self, connector: &str, bridge_generation: u64) {
        let owned = self
            .owned_managed
            .lock()
            .ok()
            .and_then(|managed| managed.get(connector).cloned())
            .filter(|owned| owned.native_lease_generation == Some(bridge_generation));
        if let (Some(owned), Some(agent)) = (owned, self.agent.read().await.clone()) {
            let revision = self.published_revision.load(Ordering::Acquire);
            if revision > 0 {
                // Withdraw only new admission; this is not an idle proof and
                // does not release existing logical scopes or unknown writes.
                let _ = agent
                    .drain(connector, owned.descriptor.generation.get(), revision)
                    .await;
            }
        }
    }

    async fn retain_closed_native_observation(
        &self,
        record: &super::host::installer::InstallationRecordV2,
        context: &NativeProviderContext,
    ) -> Result<(), PluginError> {
        // Only the observation-only caller may use this: its fresh execution
        // credential never left this Host, so this lease dispatched no work.
        // Previous unknown, ordinary loss and a replacement Agent remain unknown.
        if context.previous_session_state
            != super::rhino::bridge_control::PreviousSessionStateV2::Quiescent
            || context
                .execution_credential_exported
                .load(Ordering::Acquire)
            || self.closed.load(Ordering::Acquire)
            || !self.rhino_lifecycle.manually_stopped()
            || self
                .rhino_lifecycle
                .authenticated_bridge_generation()?
                .is_some()
            || self
                .owned_managed
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&record.connector_instance_id)
            || self
                .runtime
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&record.connector_instance_id)
            || self
                .failed_preparations
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .contains_key(&record.connector_instance_id)
        {
            return Ok(());
        }
        let owner = self
            .cold_observations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(&record.connector_instance_id)
            .cloned();
        let Some(owner) = owner else {
            return Ok(());
        };
        let current_agent = self.agent.read().await;
        let Some(agent) = current_agent.as_ref() else {
            return Ok(());
        };
        let mut value = owner.lock().await;
        let Some(operation) = value.maintenance_operation else {
            return Ok(());
        };
        let maintenance = self
            .package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(&operation.to_string())
            .cloned();
        let Some(maintenance) = maintenance else {
            return Ok(());
        };
        let request =
            super::host::secrets::checked_maintenance(&maintenance.request, &maintenance.decision)?;
        if !Arc::ptr_eq(agent, &maintenance.agent)
            || !maintenance
                .cold_observation
                .as_ref()
                .is_some_and(|held| Arc::ptr_eq(held, &owner))
            || !matches!(request["action"].as_str(), Some("uninstall" | "update"))
            || request["operationId"] != operation.to_string()
            || request["resource"] != value.resource
            || value.resource["identity"]["packageId"] != record.release.package_id
            || value.native_lease_generation != Some(context.generation)
            || value.generation != record.generation
            || value.candidate.is_some()
            || value.pending_completion.is_some()
            || !value.terminal.is_some_and(|terminal| {
                terminal.generation == record.generation
                    && terminal.sequence > 0
                    && terminal.state == super::host::runtime::ExecutionState::Idle
            })
        {
            return Ok(());
        }
        // Retain the already-proved idle fact as a closed, never-exposed owner.
        // No unknown result, scope, grant, deadline or execution state is reset.
        value.native_lease_generation = None;
        Ok(())
    }

    async fn native_update_controls_close(
        &self,
        record: &super::host::installer::InstallationRecordV2,
    ) -> Result<bool, PluginError> {
        if !self.rhino_lifecycle.manually_stopped() {
            return Ok(false);
        }
        let Some(agent) = self.agent.read().await.clone() else {
            return Ok(false);
        };
        let resource = self.installed_resource(record)?;
        let grants: Vec<_> = self
            .package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .values()
            .cloned()
            .collect();
        for grant in grants {
            let request =
                super::host::secrets::checked_maintenance(&grant.request, &grant.decision)?;
            if Arc::ptr_eq(&agent, &grant.agent)
                && request["action"] == "update"
                && request["resource"] == resource
            {
                return Ok(true);
            }
        }
        Ok(false)
    }

    fn native_peer_record_is_current(
        &self,
        record: &super::host::installer::InstallationRecordV2,
        observation_only: bool,
    ) -> Result<bool, PluginError> {
        let matches = |current: &super::host::installer::InstallationRecordV2| {
            current.connector_instance_id == record.connector_instance_id
                && current.release == record.release
                && current.archive_digest == record.archive_digest
                && current.software_identity.as_ref().is_some_and(|identity| {
                    record.software_identity.as_ref().is_some_and(|expected| {
                        identity.safe_identity == expected.safe_identity
                            && identity.exact_build == expected.exact_build
                    })
                })
                && (current.native_activation
                    == super::host::installer::NativeActivationStateV2::Active
                    || (observation_only && current.native_activation == record.native_activation))
        };
        if let Some(previous) = self.native_update_observation_record(&record.release.package_id)? {
            // The signed predecessor belongs to the retained update window,
            // not to the already committed target installation. Closing that
            // window immediately restores the ordinary current-Store check.
            return Ok(observation_only && matches(&previous));
        }
        Ok(self.installer.package_records()?.iter().any(matches))
    }

    async fn observe_rhino_native_peer<P: tokio::io::AsyncRead + Unpin>(
        &self,
        record: &super::host::installer::InstallationRecordV2,
        mut bridge: super::rhino::bridge_control::BridgeSession<P>,
        activity: RhinoSessionActivityGuard<'_>,
    ) -> Result<(), PluginError> {
        let installer = self.installer.clone();
        let market = self.market.clone();
        let expected = record.clone();
        tokio::task::spawn_blocking(move || {
            Self::verify_shared_package(&installer, &market, &expected)
        })
        .await
        .map_err(|_| PluginError::StorageUnavailable)??;
        let native =
            Installer::observed_native_record(record).ok_or(PluginError::InvalidContract)?;
        let software = record
            .software_identity
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        if !self.packages.rhino.detect()?.iter().any(|identity| {
            identity.safe_identity == software.safe_identity
                && identity.exact_build == software.exact_build
                && identity.compatibility == Compatibility::Compatible
        }) || record
            .release
            .native
            .as_ref()
            .and_then(|native| native.capability_digest.as_deref())
            != Some(bridge.capability_digest())
        {
            return Err(PluginError::AttachmentRejected);
        }
        self.refresh_rhino_admission().await?;
        let removal_observation = self.pending_package_removal(&record.release.package_id)?
            || self
                .native_update_observation_record(&record.release.package_id)?
                .is_some();
        if !removal_observation {
            self.packages.rhino.observe_native_loaded(&native, true)?;
            if let Err(error) = self.installer.observe_native_loading(record, true) {
                self.packages.rhino.observe_native_loaded(&native, false)?;
                return Err(error);
            }
        }
        let admission = async {
            self.rhino_lifecycle.begin_connect()?;
            self.rhino_lifecycle
                .authenticate_bridge(AuthenticatedBridge {
                    release_digest: record.archive_digest.clone(),
                    generation: bridge.generation(),
                    port: bridge.port(),
                    capability_digest: bridge.capability_digest().to_owned(),
                })?;
            NativeProviderContext::from_session(record, &bridge)
        }
        .await;
        let context = match admission {
            Ok(context) => context,
            Err(error) => {
                let _ = self
                    .rhino_lifecycle
                    .bridge_disconnected(bridge.generation());
                let _ = self.packages.rhino.observe_native_loaded(&native, false);
                let _ = self.installer.observe_native_loading(record, false);
                self.emit_lifecycle_hint();
                return Err(error);
            }
        };
        #[cfg(debug_assertions)]
        eprintln!(
            "[plugins][native-peer] generation={}, previousSessionState={:?}",
            context.generation, context.previous_session_state
        );
        self.emit_lifecycle_hint();
        #[cfg(debug_assertions)]
        let mut last_preparation_error = None;
        // Credential exposure is recorded at the actual anonymous-stdin
        // handoff, independently of a refused preparation attempt.
        let mut next_prepare = tokio::time::Instant::now();
        loop {
            if tokio::time::Instant::now() >= next_prepare {
                next_prepare = tokio::time::Instant::now() + std::time::Duration::from_secs(10);
                {
                    let preparation = async {
                        // Native execution evidence belongs to this authenticated
                        // peer, independently of Provider bootstrap success.
                        if record.generation > 0
                            && !self
                                .owned_managed
                                .lock()
                                .map_err(|_| PluginError::StorageUnavailable)?
                                .contains_key(&record.connector_instance_id)
                        {
                            let _mutation = self
                                .mutation
                                .try_lock()
                                .map_err(|_| PluginError::PluginBusy)?;
                            self.observe_native_cold_resource(record, &context).await?;
                            self.publish_snapshot().await?;
                        }
                        if removal_observation {
                            // The authenticated peer may prove old execution idle;
                            // it cannot start a Provider or activate the package.
                            return Err(PluginError::PluginBusy);
                        }
                        let configuration = {
                            let _mutation = self
                                .mutation
                                .try_lock()
                                .map_err(|_| PluginError::PluginBusy)?;
                            if !self.installer.package_records()?.iter().any(|current| {
                                current.connector_instance_id == record.connector_instance_id
                                    && current.enabled
                            }) {
                                return Err(PluginError::AttachmentRejected);
                            }
                            self.get_configuration(&record.release.package_id)?
                        };
                        self.ensure_provider_with_native(
                            &record.release.package_id,
                            &configuration,
                            Some(&context),
                        )
                        .await
                    };
                    tokio::pin!(preparation);
                    let disconnected = tokio::select! {
                        biased;
                        _ = bridge.wait_for_disconnect() => true,
                        _ = self.rhino_stop.notified() => true,
                        result = &mut preparation => {
                            #[cfg(debug_assertions)]
                            {
                                let error = result.as_ref().err().copied();
                                if error != last_preparation_error {
                                    if let Some(error) = error {
                                        eprintln!("[plugins][native-peer] preparationRejected generation={}, category={error}", context.generation);
                                    }
                                    last_preparation_error = error;
                                }
                            }
                            if result.is_ok() {
                                let _ = self.rhino_lifecycle.provider_ready(context.generation);
                                let _ = self.rhino_lifecycle.agent_discovered(context.generation);
                            }
                            false
                        }
                    };
                    if disconnected {
                        // Fence synchronously without waiting for the mutation lock. Let the
                        // existing preparation owner compensate; do not cancel its grant/future.
                        let _ = self.rhino_lifecycle.bridge_disconnected(context.generation);
                        let drain = self.drain_native_admission(
                            &record.connector_instance_id,
                            context.generation,
                        );
                        let _ = tokio::join!(preparation, drain);
                        break;
                    }
                }
            }
            tokio::select! {
                _ = bridge.wait_for_disconnect() => break,
                _ = self.rhino_stop.notified() => break,
                _ = tokio::time::sleep(std::time::Duration::from_millis(500)) => {
                    if self.closed.load(Ordering::Acquire)
                        || !self.packages.rhino.detect().is_ok_and(|identities| identities.iter().any(|identity| identity.safe_identity == software.safe_identity && identity.exact_build == software.exact_build && identity.compatibility == Compatibility::Compatible))
                        || !self.native_peer_record_is_current(record, removal_observation).unwrap_or(false)
                    { break; }
                }
            }
        }
        let _ = self.rhino_lifecycle.bridge_disconnected(context.generation);
        self.drain_native_admission(&record.connector_instance_id, context.generation)
            .await;
        let package_result = self.packages.rhino.observe_native_loaded(&native, false);
        // Provider preparation may have advanced the MCP resource generation while
        // this independent Bridge lease stayed alive. Never clear a replacement release.
        let result = if removal_observation || self.native_update_controls_close(record).await? {
            // Observation-only admission did not mark this transaction active.
            // Do not turn its retained repair/loading projection into a write.
            Ok(())
        } else {
            self.installer.package_records().and_then(|records| {
                if let Some(current) = records.into_iter().find(|current| {
                    current.connector_instance_id == record.connector_instance_id
                        && current.release == record.release
                        && current.archive_digest == record.archive_digest
                        && current
                            .software_identity
                            .as_ref()
                            .map(|identity| (&identity.safe_identity, &identity.exact_build))
                            == record
                                .software_identity
                                .as_ref()
                                .map(|identity| (&identity.safe_identity, &identity.exact_build))
                }) {
                    self.installer.observe_native_loading(&current, false)
                } else {
                    Ok(())
                }
            })
        };
        // The physical peer and listener ownership end before slow publication.
        // Quiescence still publishes/ACKs through its own existing safety path.
        drop(bridge);
        if !context
            .execution_credential_exported
            .load(Ordering::Acquire)
        {
            self.retain_closed_native_observation(record, &context)
                .await?;
        }
        drop(activity);
        let _ = self.publish_snapshot().await;
        self.emit_lifecycle_hint();
        package_result.and(result)
    }

    #[cfg(windows)]
    async fn run_rhino_bridge_listener(self: Arc<Self>) {
        loop {
            if self.closed.load(Ordering::Acquire) {
                return;
            }

            if self.rhino_lifecycle.manually_stopped() {
                tokio::select! {
                    _ = self.rhino_retry.notified() => {},
                    _ = self.rhino_stop.notified() => {},
                    _ = tokio::time::sleep(std::time::Duration::from_millis(500)) => {},
                }
                continue;
            }

            let record = match self.refresh_rhino_admission().await {
                Ok(Some(record)) => record,
                Ok(None) => {
                    tokio::select! {
                        _ = self.rhino_retry.notified() => {},
                        _ = self.rhino_stop.notified() => {},
                        _ = tokio::time::sleep(std::time::Duration::from_millis(500)) => {},
                    }
                    continue;
                }
                Err(_) => {
                    tokio::select! {
                        _ = self.rhino_retry.notified() => {},
                        _ = tokio::time::sleep(std::time::Duration::from_millis(500)) => {},
                    }
                    continue;
                }
            };

            let _session_activity = RhinoSessionActivityGuard::enter(
                &self.rhino_session_active,
                &self.rhino_session_changed,
            );
            let generic = match self.native_update_observation_record(super::rhino::Package::ID) {
                Ok(Some(record)) => Some(record),
                Err(_) => continue,
                Ok(None) => match self.installer.package_records() {
                    Ok(records) => records.into_iter().find(|current| {
                        current.connector_instance_id == record.connector_instance_id
                    }),
                    Err(_) => continue,
                },
            };
            if let Some(generic) = &generic {
                if generic.release != record.release
                    || generic.archive_digest != record.archive_digest
                    || generic
                        .software_identity
                        .as_ref()
                        .map(|software| software.safe_identity.as_str())
                        != Some(record.software_identity.as_str())
                {
                    continue;
                }
            } else if !self.installer.records().is_ok_and(|records| {
                records.installations.iter().any(|current| {
                    current.connector_instance_id == record.connector_instance_id
                        && current.release == record.release
                        && current.archive_digest == record.archive_digest
                })
            }) {
                continue;
            }
            if generic.is_none() && self.rhino_lifecycle.begin_connect().is_err() {
                tokio::select! {
                    _ = self.rhino_retry.notified() => {},
                    _ = self.rhino_stop.notified() => {},
                    _ = tokio::time::sleep(std::time::Duration::from_millis(500)) => {},
                }
                continue;
            }
            let generation = match record
                .generation
                .checked_add(1)
                .ok_or(PluginError::InvalidContract)
                .and_then(|candidate| self.rhino_lifecycle.next_bridge_generation(candidate))
            {
                Ok(generation) => generation,
                Err(_) => continue,
            };
            let mut pipe = match create_control_pipe_server() {
                Ok(pipe) => pipe,
                Err(_) => {
                    let _ = self.packages.rhino.set_connection_state(
                        ConnectionStateV1::Error,
                        AttachmentStateV1::Detached,
                    );
                    tokio::time::sleep(std::time::Duration::from_millis(500)).await;
                    continue;
                }
            };
            let _ = self
                .packages
                .rhino
                .set_connection_state(ConnectionStateV1::Connecting, AttachmentStateV1::Detached);
            let connected = tokio::select! {
                result = pipe.connect() => result.is_ok(),
                _ = self.rhino_stop.notified() => false,
                _ = tokio::time::sleep(std::time::Duration::from_millis(500)) => false,
            };
            if !connected {
                if self.closed.load(Ordering::Acquire) {
                    return;
                }
                let _ = self.packages.rhino.set_connection_state(
                    ConnectionStateV1::WaitingForRhino,
                    AttachmentStateV1::Detached,
                );
                continue;
            }

            let state = match self.packages.rhino.state() {
                Ok(state) => state,
                Err(_) => continue,
            };
            let admission = BridgeAdmissionState {
                software: state.software_state,
                installation: state.installation_state,
            };
            let authenticated = tokio::select! {
                result = self.packages.rhino.authenticate_control_pipe(
                    pipe,
                    &record,
                    generation,
                    admission,
                ) => result,
                _ = self.rhino_stop.notified() => {
                    let _ = self.packages.rhino.set_connection_state(
                        ConnectionStateV1::WaitingForRhino,
                        AttachmentStateV1::Detached,
                    );
                    continue;
                }
            };
            let mut bridge = match authenticated {
                Ok(bridge) => bridge,
                Err(_) => {
                    let _ = self.packages.rhino.set_connection_state(
                        ConnectionStateV1::Error,
                        AttachmentStateV1::Detached,
                    );
                    continue;
                }
            };

            if let Some(generic) = generic {
                // Native peer evidence is independent of Provider ready/Agent admission.
                let _ = self
                    .observe_rhino_native_peer(&generic, bridge, _session_activity)
                    .await;
                continue;
            }

            let current_record = match self.installer.records().and_then(|records| {
                records
                    .installations
                    .into_iter()
                    .find(|item| item.connector_instance_id == record.connector_instance_id)
                    .ok_or(PluginError::RevisionConflict)
            }) {
                Ok(current)
                    if current.archive_digest == record.archive_digest
                        && current.release == record.release =>
                {
                    current
                }
                _ => continue,
            };
            let action = match self
                .rhino_lifecycle
                .authenticate_bridge(AuthenticatedBridge {
                    release_digest: current_record.archive_digest.clone(),
                    generation: bridge.generation(),
                    port: bridge.port(),
                    capability_digest: bridge.capability_digest().to_owned(),
                }) {
                Ok(action) => action,
                Err(_) => continue,
            };
            if action != (LifecycleAction::StartProvider { generation }) {
                continue;
            }

            let start_result = self.start_rhino_provider(&current_record, &bridge).await;
            match start_result {
                Ok(mut process) => {
                    if self.rhino_lifecycle.provider_ready(generation).is_err() {
                        // This uncommitted candidate has never entered a Host snapshot.
                        let _ = process.stop().await;
                        continue;
                    }
                    if self
                        .commit_rhino_candidate(
                            &current_record,
                            generation,
                            process.ready.port,
                            bridge.provider_token(),
                        )
                        .await
                        .is_err()
                    {
                        let _ = process.stop().await;
                        continue;
                    }
                    let _ = self.packages.rhino.mark_native_active();
                    let _ = self.publish_snapshot().await;
                    let _ = self.packages.rhino.set_connection_state(
                        ConnectionStateV1::Connected,
                        AttachmentStateV1::Discovering,
                    );

                    let mut provider_failure = false;
                    loop {
                        #[derive(Clone, Copy)]
                        enum EndReason {
                            Bridge,
                            Provider,
                            Stop,
                            Shutdown,
                        }
                        let reason = tokio::select! {
                            _ = bridge.wait_for_disconnect() => EndReason::Bridge,
                            _ = self.rhino_stop.notified() => EndReason::Stop,
                            _ = tokio::time::sleep(std::time::Duration::from_millis(250)) => {
                                if self.closed.load(Ordering::Acquire) {
                                    EndReason::Shutdown
                                } else if process.is_running().await != Ok(true) {
                                    provider_failure = true;
                                    EndReason::Provider
                                } else {
                                    continue;
                                }
                            }
                        };
                        let recovery = if provider_failure {
                            self.rhino_lifecycle
                                .provider_failed(generation, true)
                                .ok()
                                .map(|failure| failure.recovery)
                        } else if matches!(reason, EndReason::Stop) {
                            None
                        } else {
                            let _ = self.rhino_lifecycle.bridge_disconnected(generation);
                            None
                        };
                        let force = self.rhino_force_stop.swap(false, Ordering::AcqRel);
                        self.teardown_rhino_provider(
                            &current_record.connector_instance_id,
                            generation,
                            process,
                            bridge,
                            force,
                        )
                        .await;
                        if matches!(reason, EndReason::Shutdown) {
                            return;
                        }
                        if recovery == Some(ProviderRecovery::AwaitExplicitRetry) {
                            let _ = self.packages.rhino.set_connection_state(
                                ConnectionStateV1::Error,
                                AttachmentStateV1::Error,
                            );
                        }
                        break;
                    }
                }
                Err(_) => {
                    if self.rhino_lifecycle.phase() == LifecyclePhase::WaitingForRhino {
                        let _ = self.packages.rhino.set_connection_state(
                            ConnectionStateV1::WaitingForRhino,
                            AttachmentStateV1::Detached,
                        );
                    } else {
                        let _ = self.rhino_lifecycle.provider_failed(generation, false);
                    }
                    drop(bridge);
                }
            }
        }
    }

    #[cfg(windows)]
    async fn start_rhino_provider<P>(
        &self,
        record: &super::host::installer::InstallationRecordV1,
        bridge: &super::rhino::bridge_control::BridgeSession<P>,
    ) -> Result<ProviderProcess, PluginError> {
        let _guard = tokio::select! {
            biased;
            _ = self.rhino_stop.notified() => return Err(PluginError::OperationCancelled),
            guard = self.mutation.lock() => guard,
        };
        if self.rhino_lifecycle.phase() != LifecyclePhase::StartingProvider {
            return Err(PluginError::OperationCancelled);
        }
        let current = self
            .installer
            .records()?
            .installations
            .into_iter()
            .find(|item| item.connector_instance_id == record.connector_instance_id)
            .ok_or(PluginError::RevisionConflict)?;
        if current.archive_digest != record.archive_digest || current.release != record.release {
            return Err(PluginError::RevisionConflict);
        }
        if self
            .runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .contains_key(&record.connector_instance_id)
        {
            return Err(PluginError::HostAlreadyRunning);
        }
        let directory = self.installer.package_path(&record.release)?;
        self.installer
            .verify_directory(&directory, &record.release)?;
        let contract_root = directory.join("contracts");
        if !contract_root.is_dir()
            || std::net::TcpListener::bind((std::net::Ipv4Addr::LOCALHOST, record.preferred_port))
                .is_err()
        {
            return Err(PluginError::PortInUse);
        }
        let launch = ProviderLaunchV1 {
            executable: directory.join(Path::new(&record.release.entrypoint)),
            working_directory: directory,
            contract_root,
            connector_instance_id: record.connector_instance_id.clone(),
            release_version: record.release.plugin_version.to_string(),
            provider_build_id: record.release.provider_build_id.clone(),
            generation: bridge.generation(),
            provider_port: record.preferred_port,
        };
        let process = ProviderProcess::start(&launch, bridge).await?;
        Ok(process)
    }

    async fn commit_rhino_candidate(
        &self,
        record: &super::host::installer::InstallationRecordV1,
        generation: u64,
        port: u16,
        bearer_token: &str,
    ) -> Result<(), PluginError> {
        let _guard = self.mutation.lock().await;
        if self.closed.load(Ordering::Acquire)
            || !self.rhino_lifecycle.accepts_provider_commit(generation)?
        {
            return Err(PluginError::OperationCancelled);
        }
        let mut runtime = self
            .runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if runtime.contains_key(&record.connector_instance_id) {
            return Err(PluginError::HostAlreadyRunning);
        }
        let committed = self
            .installer
            .update_record(&record.connector_instance_id, |current| {
                if current.archive_digest != record.archive_digest
                    || current.release != record.release
                {
                    return Err(PluginError::RevisionConflict);
                }
                current.generation = generation;
                Ok(())
            });
        if let Err(error) = committed {
            drop(runtime);
            // No published owner occupies the map. Restore the original startup-error
            // transition; the caller reaps only this unpublished, undispatched candidate.
            let _ = self.rhino_lifecycle.provider_failed(generation, false);
            let _ = self
                .packages
                .rhino
                .set_connection_state(ConnectionStateV1::Error, AttachmentStateV1::Error);
            return Err(error);
        }
        runtime.insert(
            record.connector_instance_id.clone(),
            RuntimeState {
                process_state: "running".into(),
                attachment_state: "discovering".into(),
                generation,
                port,
                bearer_token: Zeroizing::new(bearer_token.to_owned()),
            },
        );
        drop(runtime);
        self.agent_revision.fetch_add(1, Ordering::AcqRel);
        Ok(())
    }

    async fn retain_uncertain_resources_until_shutdown<P, B>(
        &self,
        process: P,
        bridge: B,
    ) -> (P, B) {
        // Same async owner keeps both handles and blocks any next generation. A normal
        // stop notification only wakes this wait; only Desktop lifetime exit releases it.
        while !self.closed.load(Ordering::Acquire) {
            tokio::select! {
                _ = self.rhino_stop.notified() => {},
                _ = tokio::time::sleep(std::time::Duration::from_millis(250)) => {},
            }
        }
        (process, bridge)
    }

    #[cfg(windows)]
    async fn teardown_rhino_provider<P>(
        &self,
        connector: &str,
        generation: u64,
        process: ProviderProcess,
        bridge: super::rhino::bridge_control::BridgeSession<P>,
        force: bool,
    ) {
        if let Ok(mut runtime) = self.runtime.lock() {
            if let Some(current) = runtime.get_mut(connector) {
                current.attachment_state = "error".into();
            }
        }
        let _ = self
            .packages
            .rhino
            .set_connection_state(ConnectionStateV1::Error, AttachmentStateV1::Error);
        self.emit_lifecycle_hint();
        let revision = self.agent_revision.load(Ordering::Acquire);
        if !force {
            if let Some(agent) = self.agent.read().await.clone() {
                let _ = agent
                    .drain_until_idle(
                        connector,
                        generation,
                        revision,
                        std::time::Duration::from_secs(5),
                    )
                    .await;
            }
        }
        let (process, bridge) = self
            .retain_uncertain_resources_until_shutdown(process, bridge)
            .await;
        if let Ok(mut runtime) = self.runtime.lock() {
            runtime.remove(connector);
        }
        self.agent_revision.fetch_add(1, Ordering::AcqRel);
        let _ = self.publish_snapshot().await;
        let _ = process.stop().await;
        drop(bridge);
        let (connection, attachment) =
            if self.rhino_lifecycle.phase() == LifecyclePhase::ProviderExited {
                (ConnectionStateV1::Error, AttachmentStateV1::Error)
            } else {
                (
                    ConnectionStateV1::WaitingForRhino,
                    AttachmentStateV1::Detached,
                )
            };
        let _ = self
            .packages
            .rhino
            .set_connection_state(connection, attachment);
    }

    fn installed_resource(
        &self,
        record: &super::host::installer::InstallationRecordV2,
    ) -> Result<serde_json::Value, PluginError> {
        Self::installed_resource_from(&self.installer, record)
    }

    fn installed_resource_from(
        installer: &Installer,
        record: &super::host::installer::InstallationRecordV2,
    ) -> Result<serde_json::Value, PluginError> {
        let configuration = installer.configuration(&record.release.package_id)?;
        Ok(serde_json::json!({
            "identity": {"sourceIdentity": super::host::marketplace::OFFICIAL_REPOSITORY,
                "packageId": record.release.package_id},
            "pluginVersion": record.release.plugin_version.to_string(),
            "artifactVariantId": record.release.artifact_variant_id,
            "providerBuildId": record.release.provider_build_id,
            "toolCatalogDigest": record.release.tool_catalog_digest,
            "configurationRevision": configuration.revision,
            "resourceRevision": configuration.effective_resource_revision,
            "secretRevision": configuration.credential_bundle_revision()?,
        }))
    }

    fn installed_submission_from(
        installer: &Installer,
        market: &super::host::marketplace::SharedMarketplace,
        record: &super::host::installer::InstallationRecordV2,
    ) -> Result<super::host::agent_contract_generated::InstalledPluginSubmissionV1, PluginError>
    {
        // Metadata used to authorize repair is not executable eligibility. Its
        // receipt/root binding and each schema/preview member remain authenticated,
        // even if an unrelated old asset is damaged or the archive was revoked.
        installer.verify_package_history(record, market)?;
        let root = installer.package_file(record, "plugin.json", 65536)?;
        if root != record.trusted_plugin_root.as_bytes() {
            return Err(PluginError::Tampered);
        }
        let manifest =
            super::host::manifest::parse_plugin_manifest(record.trusted_plugin_root.as_bytes())?;
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        let rules = Self::configuration_rules_for_verified_manifest(
            installer,
            market,
            &record.release.package_id,
            &manifest,
            Some(record),
        )?;
        let configuration = installer.configuration(&record.release.package_id)?;
        let secret_slots: Vec<_> = native.secret_slots.iter().map(|definition| {
            let slot = configuration.slots.iter().find(|slot| slot.field_id == definition.field_id);
            let required = rules.required_secret_fields.contains(&definition.field_id);
            let configured = slot.is_some_and(|slot| slot.pending_revision.is_none()
                && slot.observed_presence == Some(true));
            serde_json::json!({"fieldId":definition.field_id,"componentId":definition.component_id,
                "requiredForEngineering":required,"configured":configured,
                "revision":slot.map_or(0, |slot| slot.revision),
                "status":if configured {"storedUnverified"} else if required {"missingSecret"} else {"unverified"}})
        }).collect();
        let preview_path = if record.release.native.is_some() {
            "contracts/tool-catalog.json"
        } else {
            "tool-preview.json"
        };
        let preview_bytes = installer.package_file(record, preview_path, 4 * 1024 * 1024)?;
        let preview: serde_json::Value =
            serde_json::from_slice(&preview_bytes).map_err(|_| PluginError::Tampered)?;
        let mut publication = Self::installed_resource_from(installer, record)?;
        publication["schemaVersion"] = serde_json::json!(1);
        publication["configuration"] = serde_json::json!({"schemaVersion":1,
            "packageId":record.release.package_id,"revision":configuration.revision,
            "effectiveResourceRevision":configuration.effective_resource_revision,
            "pendingApply":configuration.revision != configuration.effective_resource_revision,
            "configurationSchema":rules.configuration_schema,"ordinarySchema":rules.ordinary_schema,
            "values":configuration.values,"secretSlots":secret_slots});
        publication["tools"] = preview["tools"].clone();
        super::host::agent_contract_validation::decode_private_control(
            &serde_json::to_vec(&publication).map_err(|_| PluginError::InvalidContract)?,
        )
    }

    fn terminal_observation(
        terminal: &mut TerminalResource,
    ) -> Result<serde_json::Value, PluginError> {
        if terminal.view.generation != terminal.descriptor.generation.get()
            || terminal.view.state != super::host::runtime::ExecutionState::Idle
            || terminal.view.sequence == 0
            || terminal.operation_id.is_nil()
        {
            return Err(PluginError::ResultUnknown);
        }
        terminal.view.sequence = terminal
            .view
            .sequence
            .checked_add(1)
            .filter(|value| *value <= super::host::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        let descriptor =
            serde_json::to_value(&terminal.descriptor).map_err(|_| PluginError::InvalidContract)?;
        let resource = serde_json::json!({
            "identity":descriptor["identity"], "pluginVersion":descriptor["pluginVersion"],
            "artifactVariantId":descriptor["artifactVariantId"], "providerBuildId":descriptor["providerBuildId"],
            "toolCatalogDigest":descriptor["toolCatalogDigest"], "configurationRevision":descriptor["configurationRevision"],
            "resourceRevision":descriptor["resourceRevision"], "secretRevision":descriptor["secretRevision"],
        });
        Ok(
            serde_json::json!({"resource":resource, "generation":terminal.view.generation,
            "sequence":terminal.view.sequence, "state":"idle", "ageMilliseconds":0}),
        )
    }

    fn age_publication_observations(
        observations: Vec<(serde_json::Value, Option<std::time::Instant>)>,
    ) -> Result<Vec<serde_json::Value>, PluginError> {
        observations
            .into_iter()
            .map(|(mut value, sampled_at)| {
                if let Some(sampled_at) = sampled_at {
                    let age = value["ageMilliseconds"]
                        .as_u64()
                        .ok_or(PluginError::InvalidContract)?;
                    let elapsed = sampled_at.elapsed().as_millis().min(5000) as u64;
                    let age = age.saturating_add(elapsed).min(5000);
                    value["ageMilliseconds"] = serde_json::json!(age);
                    if age >= 5000 {
                        value["state"] = serde_json::json!("unverifiable");
                    }
                }
                Ok(value)
            })
            .collect()
    }

    async fn await_reconciliation<T>(
        &self,
        reconciliation: impl std::future::Future<Output = T>,
    ) -> T {
        tokio::pin!(reconciliation);
        let mut renewal = Self::publication_renewal();
        loop {
            tokio::select! {
                biased;
                result = &mut reconciliation => return result,
                _ = renewal.tick() => {
                    // Reconciliation can itself be publishing. Never wait for
                    // its lock while suspending the future that owns that lock.
                    if let Ok(_publication) = self.snapshot_publish.try_lock() {
                        let agent = self.agent.read().await.clone();
                        if let Some(agent) = agent {
                            // A timed-out PUT may already be committed. Recover
                            // only its exact receipt before choosing the revision
                            // to renew; the old ACK is no longer live authority.
                            if self.acknowledge_pending_snapshot(&agent).await.is_err() {
                                let _ = self.invalidate_managed_attachments();
                                continue;
                            }
                            let revision = self.published_revision.load(Ordering::Acquire);
                            if revision == 0 {
                                continue;
                            }
                            // A failed liveness check withdraws attachment evidence,
                            // but must not cancel an in-progress maintenance action.
                            let _ = self.renew_published_snapshot(&agent, revision).await;
                        }
                    }
                }
            }
        }
    }

    fn publication_renewal() -> tokio::time::Interval {
        let cadence = std::time::Duration::from_secs(10);
        let mut renewal = tokio::time::interval_at(tokio::time::Instant::now() + cadence, cadence);
        renewal.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Delay);
        renewal
    }

    async fn await_publication_preparation<T>(
        &self,
        agent: &AgentPluginClient,
        published_revision: u64,
        renewal: &mut tokio::time::Interval,
        lease_active: &mut bool,
        preparation: impl std::future::Future<Output = Result<T, PluginError>>,
    ) -> Result<T, PluginError> {
        if self.published_revision.load(Ordering::Acquire) != published_revision {
            return Err(PluginError::AttachmentRejected);
        }
        tokio::pin!(preparation);
        let result = if published_revision == 0 || !*lease_active {
            preparation.await
        } else {
            loop {
                if !*lease_active {
                    break preparation.await;
                }
                tokio::select! {
                    biased;
                    _ = renewal.tick() => *lease_active = self.renew_publication_liveness(agent, published_revision).await?,
                    result = &mut preparation => break result,
                }
            }
        };
        // Blocking read-only work may finish after an error drops its waiter;
        // only this still-current writer may use its result for a replacement.
        if self.published_revision.load(Ordering::Acquire) != published_revision {
            return Err(PluginError::AttachmentRejected);
        }
        result
    }

    fn invalidate_managed_attachments(&self) -> Result<(), PluginError> {
        for owned in self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .values()
        {
            owned.attached_revision.store(0, Ordering::Release);
        }
        Ok(())
    }

    async fn enforce_current_hard_trust(&self, full_inventory: bool) -> Result<(), PluginError> {
        let _publication = self.snapshot_publish.lock().await;
        let agent = self.agent.read().await.clone();
        self.enforce_hard_trust_under_publication(
            agent.as_deref(),
            self.published_revision.load(Ordering::Acquire),
            full_inventory,
        )
        .await?;
        Ok(())
    }

    // Caller holds snapshot_publish. Renew is also called while that writer
    // prepares a publication, so this helper must never acquire it again.
    async fn enforce_hard_trust_under_publication(
        &self,
        agent: Option<&AgentPluginClient>,
        revision: u64,
        full_inventory: bool,
    ) -> Result<Vec<(String, u64)>, PluginError> {
        let installer = self.installer.clone();
        let records = tokio::task::spawn_blocking(move || installer.package_records())
            .await
            .map_err(|_| PluginError::StorageUnavailable)??;
        let managed = self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .clone();
        let mut drained = Vec::new();
        for (connector, owned) in managed {
            let descriptor = serde_json::to_value(&owned.descriptor)
                .map_err(|_| PluginError::InvalidContract)?;
            let matching = records.iter().find(|record| {
                self.installed_resource(record)
                    .is_ok_and(|resource| Self::same_release_resource(&descriptor, &resource))
            });
            let valid = if let Some(record) = matching {
                if full_inventory {
                    let installer = self.installer.clone();
                    let market = self.market.clone();
                    let record = record.clone();
                    tokio::task::spawn_blocking(move || {
                        Self::verify_shared_package(&installer, &market, &record)
                    })
                    .await
                    .map_err(|_| PluginError::StorageUnavailable)?
                    .is_ok()
                } else {
                    self.market
                        .trust()?
                        .verify_installed(&record.original_receipt, &record.acceptance)
                        .is_ok()
                }
            } else {
                false
            };
            if valid {
                continue;
            }
            owned.attached_revision.store(0, Ordering::Release);
            *owned
                .verified
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)? = None;
            // A busy process writer is not terminal evidence and must never
            // postpone withdrawal of an already authenticated hard restriction.
            let stopped = owned
                .process
                .try_lock()
                .is_ok_and(|process| process.is_none());
            if stopped {
                Self::retained_stopped_terminal(&owned).await?;
                continue;
            }
            let agent = agent.ok_or(PluginError::AgentUnavailable)?;
            if revision == 0 {
                return Err(PluginError::AttachmentRejected);
            }
            let generation = owned.descriptor.generation.get();
            let status = agent.drain(&connector, generation, revision).await?;
            if status.schema_version != 1 || status.status != "draining" {
                return Err(PluginError::AttachmentRejected);
            }
            drained.push((connector, generation));
            // An unmatched live owner has no receipt with which to establish
            // eligibility. Preserve it for reconciliation, never relabel it.
            if matching.is_none() {
                return Err(PluginError::AttachmentRejected);
            }
        }
        Ok(drained)
    }

    async fn renew_published_snapshot(
        &self,
        agent: &AgentPluginClient,
        published_revision: u64,
    ) -> Result<(), PluginError> {
        if self
            .renew_publication_liveness(agent, published_revision)
            .await?
        {
            Ok(())
        } else {
            Err(PluginError::AttachmentRejected)
        }
    }

    async fn renew_publication_liveness(
        &self,
        agent: &AgentPluginClient,
        published_revision: u64,
    ) -> Result<bool, PluginError> {
        #[cfg(debug_assertions)]
        let renewal_started = std::time::Instant::now();
        let result = async {
            if published_revision == 0
                || self.published_revision.load(Ordering::Acquire) != published_revision
            {
                return Err(PluginError::AttachmentRejected);
            }
            let drained = self
                .enforce_hard_trust_under_publication(Some(agent), published_revision, false)
                .await?;
            // This set belongs to the accepted snapshot. Disabled/retired
            // owners may remain retained without being advertised to new Runs.
            let expected = self
                .published_connectors
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .clone();
            let status = match agent
                .renew_liveness(&self.host_generation, published_revision)
                .await?
            {
                LeaseRenewal::Active(status) => status,
                LeaseRenewal::Expired => return Ok(false),
            };
            if self.published_revision.load(Ordering::Acquire) != published_revision {
                return Err(PluginError::AttachmentRejected);
            }
            for (connector, generation) in drained {
                if expected.contains(&(connector.clone(), generation))
                    && !status.connectors.iter().any(|entry| {
                        entry.connector_instance_id == connector
                            && entry.generation == generation
                            && entry.status == "draining"
                    })
                {
                    return Err(PluginError::AttachmentRejected);
                }
            }
            self.apply_agent_status_with_expected(status, published_revision, Some(&expected))?;
            Ok(true)
        }
        .await;
        if result != Ok(true) {
            #[cfg(debug_assertions)]
            eprintln!(
                "[plugins][publication] livenessUnconfirmed attemptedRevision={published_revision}, acceptedRevision={}, nextRevision={}, pendingRevision={:?}, elapsedMs={}",
                self.published_revision.load(Ordering::Acquire),
                self.agent_revision.load(Ordering::Acquire),
                self.pending_snapshot.try_lock().ok().and_then(|pending| pending.as_ref().map(|snapshot| snapshot.revision.get())),
                renewal_started.elapsed().as_millis()
            );
            let _ = self.invalidate_managed_attachments();
        }
        #[cfg(test)]
        if result == Ok(true) {
            eprintln!("control Host liveness renewed: revision={published_revision}");
        }
        result
    }

    async fn reconcile_cold_completions(&self) -> Result<(), PluginError> {
        let owners: Vec<_> = self
            .cold_observations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .values()
            .cloned()
            .collect();
        for owner in owners {
            let pending = owner.lock().await.pending_completion.clone();
            let Some(pending) = pending else {
                continue;
            };
            let current = self.agent.read().await.clone();
            if !current.is_some_and(|current| Arc::ptr_eq(&current, &pending.agent)) {
                return Err(PluginError::AgentUnavailable);
            }
            let decision = async {
                let decision = match pending
                    .agent
                    .complete_maintenance(&pending.completion)
                    .await
                {
                    Ok(decision) => decision,
                    Err(PluginError::AttachmentRejected) => {
                        // A completed receipt may be hidden behind an expired Host
                        // lease. Recover normal inventory first, omitting obsolete
                        // pending observations whose grant may already be gone.
                        self.publish_snapshot_locked(None).await?;
                        match pending
                            .agent
                            .complete_maintenance(&pending.completion)
                            .await
                        {
                            Ok(decision) => decision,
                            Err(PluginError::AttachmentRejected) => {
                                // An original grant can instead still be active with
                                // an expired idle sample. Only that Agent grant and
                                // its prior observation may admit this exact refresh.
                                let original = serde_json::to_value(&pending.request)
                                    .map_err(|_| PluginError::InvalidContract)?;
                                self.publish_snapshot_locked(Some(&original["resource"]))
                                    .await?;
                                pending
                                    .agent
                                    .complete_maintenance(&pending.completion)
                                    .await?
                            }
                            Err(error) => return Err(error),
                        }
                    }
                    Err(error) => return Err(error),
                };
                Ok::<_, PluginError>(decision)
            }
            .await;
            let decision = match decision {
                Ok(decision) => decision,
                // An exact receipt refusal keeps this owner's original grant
                // and completion. It must not prevent unrelated installations
                // and connectors from publishing their normal inventory.
                // No refusal constitutes idle proof or releases this fence.
                Err(PluginError::AttachmentRejected) => continue,
                Err(error) => return Err(error),
            };
            super::host::secrets::checked_maintenance(&pending.request, &decision)?;
            let mut owner = owner.lock().await;
            if owner.pending_completion.as_ref().is_some_and(|current| {
                current
                    .matches(&pending.agent, &pending.completion)
                    .unwrap_or(false)
            }) {
                owner.pending_completion = None;
                owner.maintenance_operation = None;
            }
        }
        Ok(())
    }

    // Called only after replace ACK, under the existing publication writer.
    // try_lock avoids both releasing an active verification and reversing the
    // mutation -> publication order used by normal commands.
    async fn reconcile_verification_completions(&self) -> Result<bool, PluginError> {
        let Ok(_mutation) = self.mutation.try_lock() else {
            return Ok(false);
        };
        let Some(agent) = self.agent.read().await.clone() else {
            return Ok(false);
        };
        let mut restored_connection = false;
        let pending: Vec<_> = self
            .package_maintenance
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .iter()
            .map(|(key, value)| (key.clone(), value.clone()))
            .collect();
        for (key, maintenance) in pending {
            let request = serde_json::to_value(&maintenance.request)
                .map_err(|_| PluginError::InvalidContract)?;
            if request["action"] != "verify"
                || !Arc::ptr_eq(&agent, &maintenance.agent)
                || maintenance.cold_observation.is_some()
            {
                continue;
            }
            let Some(owned) = maintenance.verification_owner.as_ref() else {
                continue;
            };
            let current = self
                .owned_managed
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .get(owned.descriptor.connector_instance_id.as_str())
                .cloned();
            if !current
                .as_ref()
                .is_some_and(|current| Arc::ptr_eq(current, owned))
            {
                continue;
            }
            let descriptor = serde_json::to_value(&owned.descriptor)
                .map_err(|_| PluginError::InvalidContract)?;
            if !request["resource"]
                .as_object()
                .ok_or(PluginError::InvalidContract)?
                .iter()
                .all(|(field, value)| descriptor.get(field) == Some(value))
            {
                continue;
            }
            let (view, age) = {
                let Ok(locked) = owned.process.try_lock() else {
                    continue;
                };
                let Some(process) = locked.as_ref() else {
                    continue;
                };
                process.execution_observation()?
            };
            if view.generation != owned.descriptor.generation.get()
                || view.sequence == 0
                || age >= 5000
                || view.state != super::host::runtime::ExecutionState::Idle
            {
                continue;
            }
            let observed = {
                let receipt = maintenance
                    .verification_completion
                    .lock()
                    .map_err(|_| PluginError::StorageUnavailable)?;
                receipt
                    .as_ref()
                    .map(serde_json::to_value)
                    .transpose()
                    .map_err(|_| PluginError::InvalidContract)?
                    .and_then(|value| value["observed"].as_str().map(str::to_owned))
                    .unwrap_or_else(|| "compensated".into())
            };
            let completion = maintenance.verification_receipt(&observed)?;
            // Agent remains the authority for in-flight, the admission sequence
            // anchor, freshness and exact receipt identity. Failure keeps owner.
            let Ok(decision) = maintenance.agent.complete_maintenance(&completion).await else {
                continue;
            };
            if super::host::secrets::checked_maintenance(&maintenance.request, &decision).is_err() {
                continue;
            }
            if observed == "completed" {
                // The original diagnostic persisted this exact secret/resource
                // verification before sending its completion. Recover that fact
                // after a late ACK, never by authenticating or reading the Key again.
                let package = owned.descriptor.identity.package_id.as_str();
                let recovered = (|| -> Result<Option<VerifiedConnection>, PluginError> {
                    let record = self
                        .installer
                        .package_records()?
                        .into_iter()
                        .find(|record| {
                            record.connector_instance_id
                                == owned.descriptor.connector_instance_id.as_str()
                        })
                        .ok_or(PluginError::RevisionConflict)?;
                    let (_, rules) = Self::projection_inputs_from(
                        &self.installer,
                        &self.market,
                        package,
                        Some(&record),
                    )?;
                    let configuration = self.installer.configuration(package)?;
                    if !Self::can_reuse_managed_configuration(
                        &descriptor,
                        &configuration,
                        owned.native_lease_generation,
                        owned.native_lease_generation,
                        None,
                    )? || rules.required_secret_fields.is_empty()
                        || !rules.required_secret_fields.iter().all(|field| {
                            configuration.slots.iter().any(|slot| {
                                slot.field_id == *field
                                    && slot.pending_revision.is_none()
                                    && slot.observed_presence == Some(true)
                                    && slot.verified_revision == Some(slot.revision)
                                    && slot.verified_resource_revision
                                        == Some(configuration.effective_resource_revision)
                            })
                        })
                    {
                        return Ok(None);
                    }
                    Ok(Some(VerifiedConnection {
                        generation: owned.descriptor.generation.get(),
                        configuration_revision: configuration.revision,
                        resource_revision: configuration.effective_resource_revision,
                        secret_revision: configuration.credential_bundle_revision()?,
                    }))
                })();
                if let Ok(Some(proof)) = recovered {
                    // A retained result is not an Agent attachment ACK. Keep
                    // public readiness withdrawn until the next replace succeeds.
                    owned.attached_revision.store(0, Ordering::Release);
                    owned
                        .connection_publication_revision
                        .store(0, Ordering::Release);
                    *owned
                        .verified
                        .lock()
                        .map_err(|_| PluginError::StorageUnavailable)? = Some(proof);
                    restored_connection = true;
                }
            }
            self.package_maintenance
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .remove(&key);
        }
        Ok(restored_connection)
    }

    async fn publish_snapshot(&self) -> Result<(), PluginError> {
        // Reconcile and lifecycle callbacks can both publish the same revision. Serialize the
        // full renew/replace transaction so the Agent never receives a duplicate revision from
        // two concurrent Host writers.
        let _snapshot_guard = self.snapshot_publish.lock().await;
        if let Some(agent) = self.agent.read().await.clone() {
            self.acknowledge_pending_snapshot(&agent).await?;
        }
        self.reconcile_cold_completions().await?;
        self.publish_snapshot_locked(None).await?;
        if self.reconcile_verification_completions().await? {
            // Publish the retained diagnostic outcome through the same writer
            // before projecting readiness. This is not a second verification.
            self.publish_snapshot_locked(None).await?;
        }
        drop(_snapshot_guard);
        self.emit_lifecycle_hint();
        let skills = self
            .skill_manager
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .upgrade();
        if let Some(skills) = skills {
            skills
                .synchronize_current()
                .await
                .map_err(|error| match error.category.as_str() {
                    "revisionConflict" => PluginError::RevisionConflict,
                    "digestMismatch" => PluginError::Tampered,
                    "trustRequired" => PluginError::UntrustedRelease,
                    "invalidRequest" | "requestTooLarge" => PluginError::InvalidContract,
                    "unavailable" => PluginError::StorageUnavailable,
                    _ => PluginError::AgentUnavailable,
                })?;
        }
        Ok(())
    }

    // Caller holds the existing snapshot writer through replace ACK. Internal
    // recovery publications neither recurse nor synchronize Skills under it.
    async fn publish_snapshot_locked(
        &self,
        pending_resource: Option<&serde_json::Value>,
    ) -> Result<(), PluginError> {
        #[cfg(test)]
        let publication_started = std::time::Instant::now();
        let Some(agent) = self.agent.read().await.clone() else {
            return Err(PluginError::AgentUnavailable);
        };
        self.acknowledge_pending_snapshot(&agent).await?;
        let installer = self.installer.clone();
        let (mut records, expected_store_revision) = tokio::task::spawn_blocking(move || {
            Ok::<_, PluginError>((installer.package_records()?, installer.records()?.revision))
        })
        .await
        .map_err(|_| PluginError::StorageUnavailable)??;
        for record in &mut records {
            if let Some(previous) =
                self.native_update_observation_record(&record.release.package_id)?
            {
                *record = previous;
            }
        }
        let published_revision = self.published_revision.load(Ordering::Acquire);
        let mut lease_active = published_revision > 0;
        if lease_active {
            // Renew only the accepted, still-live Host publication before slow
            // preparation. This is Host liveness, not a lifecycle observation
            // or a replay of a maintenance/engineering request.
            lease_active = self
                .renew_publication_liveness(&agent, published_revision)
                .await?;
        }
        let runtime = self
            .runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .clone();
        if !runtime.is_empty() {
            // Legacy runtime entries cannot establish a V2 resource/configuration binding.
            // In particular, an empty package inventory is no proof that these are idle.
            return Err(PluginError::AttachmentRejected);
        }
        // Every serialized V2 publication gets its own Agent revision. Installer CAS is
        // independent, and desired metadata edits must never be hidden behind a renewal.
        let revision = self
            .agent_revision
            .fetch_update(Ordering::AcqRel, Ordering::Acquire, |revision| {
                revision
                    .checked_add(1)
                    .filter(|next| *next <= super::host::types::MAX_REVISION)
            })
            .map_err(|_| PluginError::RevisionConflict)?
            + 1;
        #[cfg(test)]
        eprintln!(
            "control publication: revision={revision}, localPreparationMs={}",
            publication_started.elapsed().as_millis()
        );
        let mut installations = Vec::new();
        let managed = self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .clone();
        let mut connectors: Vec<serde_json::Value> = Vec::new();
        let mut observations = Vec::new();
        let mut prepared_records = Vec::new();
        // One cadence spans every item under this publication writer. Restarting
        // the timer per item could let many short preparations exhaust the lease.
        let mut renewal = Self::publication_renewal();
        for record in &records {
            // The signed preview is metadata. Only the Agent derives semantic fingerprints.
            let installer = self.installer.clone();
            let market = self.market.clone();
            let installed = record.clone();
            let preparation = tokio::task::spawn_blocking(move || {
                let submission = Self::installed_submission_from(&installer, &market, &installed)?;
                Ok::<_, PluginError>((
                    submission,
                    Self::installed_resource_from(&installer, &installed)?,
                    Self::verify_shared_package(&installer, &market, &installed).is_ok(),
                ))
            });
            let (submission, resource, mut execution_eligible) = self
                .await_publication_preparation(
                    &agent,
                    published_revision,
                    &mut renewal,
                    &mut lease_active,
                    async {
                        preparation
                            .await
                            .map_err(|_| PluginError::StorageUnavailable)?
                    },
                )
                .await?;
            if self.installer.records()?.revision != expected_store_revision {
                return Err(PluginError::RevisionConflict);
            }
            if !execution_eligible {
                // Omission is ordinary configuration semantics. A hard trust
                // failure must also close capabilities retained by old Runs.
                self.enforce_hard_trust_under_publication(Some(&agent), published_revision, true)
                    .await?;
            }
            if record.release.native.is_some() {
                let live = self.rhino_lifecycle.authenticated_bridge_generation()?;
                execution_eligible &= live.is_some()
                    && managed
                        .get(&record.connector_instance_id)
                        .is_some_and(|owned| owned.native_lease_generation == live);
            }
            agent.publish_installation(&submission).await?;
            installations.push(
                serde_json::json!({"resource":resource,"enabled":record.enabled && execution_eligible,
                "generation":record.generation}),
            );
            if runtime.contains_key(&record.connector_instance_id) {
                // Desired metadata cannot relabel a live legacy resource.
                return Err(PluginError::AttachmentRejected);
            }
            prepared_records.push((record, resource, execution_eligible));
        }
        // All trusted artifact preparation and installation HTTP has completed.
        // Sample the existing process owners only now, without relabeling them
        // from desired configuration or refreshing a previously sampled frame.
        for (record, resource, execution_eligible) in prepared_records {
            if let Some(owned) = managed.get(&record.connector_instance_id) {
                let mut connector = serde_json::to_value(&owned.descriptor)
                    .map_err(|_| PluginError::InvalidContract)?;
                let mut actual_resource = connector.clone();
                actual_resource
                    .as_object_mut()
                    .ok_or(PluginError::InvalidContract)?
                    .retain(|field, _| resource.get(field).is_some());
                let mut process = owned.process.lock().await;
                let (view, age, sampled_at) = if let Some(process) = process.as_mut() {
                    let alive = process.is_running()?;
                    connector["connectionState"] = serde_json::json!(if alive
                        && self.managed_connection_verified(record, owned)?
                    {
                        "connected"
                    } else {
                        "unverified"
                    });
                    // Retain the resource identity and unknown execution owner even
                    // after parent exit. Only its connection evidence is withdrawn.
                    if execution_eligible {
                        connectors.push(connector.clone());
                    }
                    let sampled_at = std::time::Instant::now();
                    let (view, age) = process.execution_observation()?;
                    (view, age, Some(sampled_at))
                } else {
                    let mut terminal = owned
                        .terminal
                        .lock()
                        .map_err(|_| PluginError::ResultUnknown)?;
                    let terminal = terminal.as_mut().ok_or(PluginError::ResultUnknown)?;
                    if terminal.view.generation != owned.descriptor.generation.get()
                        || terminal.view.state != super::host::runtime::ExecutionState::Idle
                        || terminal.view.sequence == 0
                        || terminal.operation_id.is_nil()
                    {
                        return Err(PluginError::ResultUnknown);
                    }
                    // Fresh Host observation of an immutable, locally proved empty owned tree.
                    // This does not refresh or manufacture a Provider lifecycle frame.
                    terminal.view.sequence = terminal
                        .view
                        .sequence
                        .checked_add(1)
                        .filter(|sequence| *sequence <= super::host::types::MAX_REVISION)
                        .ok_or(PluginError::RevisionConflict)?;
                    (terminal.view, 0, None)
                };
                observations.push((
                    serde_json::json!({"resource":actual_resource,"generation":view.generation,
                    "sequence":view.sequence,"state":match view.state {
                        super::host::runtime::ExecutionState::Idle => "idle",
                        super::host::runtime::ExecutionState::Running => "running",
                        super::host::runtime::ExecutionState::Unknown => "unknown",
                        super::host::runtime::ExecutionState::Draining => "draining",
                        super::host::runtime::ExecutionState::Unverifiable => "unverifiable",
                    },"ageMilliseconds":age}),
                    sampled_at,
                ));
                for terminal in owned
                    .retired
                    .lock()
                    .map_err(|_| PluginError::ResultUnknown)?
                    .iter_mut()
                    .rev()
                {
                    // Generation changes alone do not create a new ResourceRef.
                    // Keep every local stop proof, but publish the current owner
                    // (even unknown) or the newest retired generation only once.
                    let observation = Self::terminal_observation(terminal)?;
                    if !observations
                        .iter()
                        .any(|(value, _)| value["resource"] == observation["resource"])
                    {
                        observations.push((observation, None));
                    }
                }
            } else if record.generation > 0 {
                observations.push((serde_json::json!({"resource":resource,
                    "generation":record.generation,"sequence":0,"state":"unknown","ageMilliseconds":5000}), None));
            }
        }
        // Removed inventory does not erase the process owner's terminal proof.
        // Keep observing that exact empty tree until Agent acknowledges removal;
        // never synthesize an idle observation for an absent or live owner.
        for (connector, owned) in &managed {
            if records
                .iter()
                .any(|record| &record.connector_instance_id == connector)
            {
                continue;
            }
            if owned.process.lock().await.is_some() {
                return Err(PluginError::ResultUnknown);
            }
            let mut current = owned
                .terminal
                .lock()
                .map_err(|_| PluginError::ResultUnknown)?;
            let terminal = current.as_mut().ok_or(PluginError::ResultUnknown)?;
            observations.push((Self::terminal_observation(terminal)?, None));
            for terminal in owned
                .retired
                .lock()
                .map_err(|_| PluginError::ResultUnknown)?
                .iter_mut()
                .rev()
            {
                let observation = Self::terminal_observation(terminal)?;
                if !observations
                    .iter()
                    .any(|(value, _)| value["resource"] == observation["resource"])
                {
                    observations.push((observation, None));
                }
            }
        }
        // A cold probe has no callable descriptor. Keep its exact terminal fact
        // through the original maintenance completion, including a desired
        // configuration change, without relabeling it to that new resource.
        let cold: Vec<_> = self
            .cold_observations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .iter()
            .map(|(id, owner)| (id.clone(), owner.clone()))
            .collect();
        for (connector, owner) in cold {
            let Ok(mut owner) = owner.try_lock() else {
                continue;
            };
            let Some(mut terminal) = owner.terminal else {
                continue;
            };
            if owner.native_lease_generation.is_some_and(|generation| {
                self.rhino_lifecycle
                    .authenticated_bridge_generation()
                    .ok()
                    .flatten()
                    != Some(generation)
            }) {
                terminal.state = super::host::runtime::ExecutionState::Unknown;
            }
            if owner.candidate.is_some()
                || terminal.generation != owner.generation
                || terminal.sequence == 0
                || (owner.native_lease_generation.is_none()
                    && terminal.state != super::host::runtime::ExecutionState::Idle)
            {
                continue;
            }
            let current = records
                .iter()
                .find(|record| record.connector_instance_id == connector);
            let current_matches = current.is_some_and(|record| {
                record.generation == owner.generation
                    && self
                        .installed_resource(record)
                        .is_ok_and(|resource| resource == owner.resource)
            });
            if owner.pending_completion.is_some()
                && pending_resource != Some(&owner.resource)
                && !current_matches
            {
                continue;
            }
            if !current_matches && owner.maintenance_operation.is_none() {
                continue;
            }
            let existing: Vec<_> = observations
                .iter()
                .filter(|(value, _)| value["resource"] == owner.resource)
                .collect();
            if existing.iter().any(|(value, _)| {
                value["sequence"].as_u64().unwrap_or(0) > 0
                    || value["generation"].as_u64() != Some(owner.generation)
            }) {
                continue;
            }
            terminal.sequence = terminal
                .sequence
                .checked_add(1)
                .filter(|sequence| *sequence <= super::host::types::MAX_REVISION)
                .ok_or(PluginError::RevisionConflict)?;
            owner.terminal = Some(terminal);
            observations.retain(|(value, _)| value["resource"] != owner.resource);
            observations.push((
                serde_json::json!({"resource":owner.resource,
                "generation":terminal.generation,"sequence":terminal.sequence,
                "state":if terminal.state == super::host::runtime::ExecutionState::Idle {"idle"} else {"unknown"},"ageMilliseconds":0}),
                None,
            ));
        }
        let observations = Self::age_publication_observations(observations)?;
        let snapshot: super::host::agent_contract_generated::HostSnapshotV2 =
            super::host::agent_contract_validation::decode_private_control(
                &serde_json::to_vec(
                    &serde_json::json!({"schemaVersion":2,"hostGeneration":self.host_generation,
                    "revision":revision,"leaseTtlSeconds":30,"connectors":connectors,
                    "installations":installations,"executionObservations":observations}),
                )
                .map_err(|_| PluginError::InvalidContract)?,
            )?;
        if self.installer.records()?.revision != expected_store_revision {
            return Err(PluginError::RevisionConflict);
        }
        #[cfg(test)]
        eprintln!(
            "control publication submitting: revision={revision}, preparationMs={}, connectors={}, observations={}",
            publication_started.elapsed().as_millis(), snapshot.connectors.len(), snapshot.execution_observations.len()
        );
        *self
            .pending_snapshot
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)? = Some(snapshot.clone());
        match agent.replace_v2(&snapshot).await {
            Ok(status) => {
                #[cfg(test)]
                eprintln!(
                    "control publication acknowledged: revision={revision}, totalMs={}",
                    publication_started.elapsed().as_millis()
                );
                self.accept_snapshot_receipt(&snapshot, status)
            }
            Err(error) => {
                let _ = self.invalidate_managed_attachments();
                if let Ok(mut current) = self.runtime.lock() {
                    for state in current.values_mut() {
                        state.attachment_state = if state.process_state == "unknown" {
                            "error".into()
                        } else {
                            "waitingAgent".into()
                        };
                    }
                }
                self.mark_rhino_agent_waiting();
                Err(error)
            }
        }
    }

    // Caller owns snapshot_publish. The Agent recognizes only this exact typed
    // publication as a receipt read; it does not renew TTL or replay discovery.
    async fn acknowledge_pending_snapshot(
        &self,
        agent: &AgentPluginClient,
    ) -> Result<(), PluginError> {
        let pending = self
            .pending_snapshot
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .clone();
        let Some(snapshot) = pending else {
            return Ok(());
        };
        let Some(status) = agent.snapshot_receipt(&snapshot).await? else {
            // This negative receipt atomically abandons the old request on
            // the Agent, including a delayed original PUT. Never resend its
            // now-stale idle observations.
            // The normal path below samples fresh facts at a higher revision.
            self.invalidate_managed_attachments()?;
            *self
                .pending_snapshot
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)? = None;
            return Ok(());
        };
        self.accept_snapshot_receipt(&snapshot, status)
    }

    fn accept_snapshot_receipt(
        &self,
        snapshot: &super::host::agent_contract_generated::HostSnapshotV2,
        status: super::host::agent_connection::RegistryStatus,
    ) -> Result<(), PluginError> {
        let revision = snapshot.revision.get();
        let expected: Vec<_> = snapshot
            .connectors
            .iter()
            .map(|connector| {
                (
                    connector.connector_instance_id.to_string(),
                    connector.generation.get(),
                )
            })
            .collect();
        // An expired, exact receipt confirms commit identity only. It must
        // withdraw readiness before a fresh, higher-revision publication.
        self.apply_agent_status_with_expected_lease(status, revision, Some(&expected), true)?;
        let managed = self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        for owner in managed.values() {
            owner
                .connection_publication_revision
                .store(0, Ordering::Release);
        }
        for connector in &snapshot.connectors {
            if serde_json::to_value(connector).map_err(|_| PluginError::InvalidContract)?
                ["connectionState"]
                == "connected"
            {
                if let Some(owner) = managed.get(connector.connector_instance_id.as_str()) {
                    if owner.descriptor.generation.get() == connector.generation.get()
                        && owner.attached_revision.load(Ordering::Acquire) == revision
                    {
                        owner
                            .connection_publication_revision
                            .store(revision, Ordering::Release);
                    }
                }
            }
        }
        *self
            .published_connectors
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)? = expected;
        self.published_revision.store(revision, Ordering::Release);
        *self
            .pending_snapshot
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)? = None;
        Ok(())
    }

    fn sync_rhino_agent_attachment(
        &self,
        generation: u64,
        attached: bool,
    ) -> Result<(), PluginError> {
        let attachment = if attached {
            self.rhino_lifecycle.agent_discovered(generation)?;
            AttachmentStateV1::Attached
        } else {
            self.rhino_lifecycle.agent_detached(generation)?;
            AttachmentStateV1::Detached
        };
        self.packages
            .rhino
            .set_connection_state(ConnectionStateV1::Connected, attachment)
    }

    fn mark_rhino_agent_waiting(&self) {
        let (Ok(records), Ok(mut runtime)) = (self.installer.records(), self.runtime.lock()) else {
            return;
        };
        for record in records
            .installations
            .iter()
            .filter(|record| record.release.package_id == super::rhino::Package::ID)
        {
            if let Some(state) = runtime.get_mut(&record.connector_instance_id) {
                state.attachment_state = "waitingAgent".into();
                let _ = self.rhino_lifecycle.agent_detached(state.generation);
                let _ = self.packages.rhino.set_connection_state(
                    ConnectionStateV1::Connected,
                    AttachmentStateV1::Detached,
                );
            }
        }
    }

    #[cfg(test)]
    fn reconcile_agent_status(
        &self,
        status: super::host::agent_connection::RegistryStatus,
        revision: u64,
    ) -> Result<(), PluginError> {
        let result = self.apply_agent_status(status, revision);
        if result.is_err() {
            self.mark_rhino_agent_waiting();
        }
        result
    }

    #[cfg(test)]
    fn apply_agent_status(
        &self,
        status: super::host::agent_connection::RegistryStatus,
        revision: u64,
    ) -> Result<(), PluginError> {
        self.apply_agent_status_with_expected(status, revision, None)
    }

    fn apply_agent_status_with_expected(
        &self,
        status: super::host::agent_connection::RegistryStatus,
        revision: u64,
        expected: Option<&[(String, u64)]>,
    ) -> Result<(), PluginError> {
        self.apply_agent_status_with_expected_lease(status, revision, expected, false)
    }

    fn apply_agent_status_with_expected_lease(
        &self,
        status: super::host::agent_connection::RegistryStatus,
        revision: u64,
        expected: Option<&[(String, u64)]>,
        receipt_only_when_expired: bool,
    ) -> Result<(), PluginError> {
        if status.schema_version != 1
            || status.host_generation.as_deref() != Some(&self.host_generation)
            || status.revision != revision
            || (!status.lease_active && !receipt_only_when_expired)
        {
            self.invalidate_managed_attachments()?;
            return Err(PluginError::AttachmentRejected);
        }
        let mut current = self
            .runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let managed = self
            .owned_managed
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let duplicate = status
            .connectors
            .iter()
            .map(|connector| connector.connector_instance_id.as_str())
            .collect::<BTreeSet<_>>()
            .len()
            != status.connectors.len();
        let mismatched = duplicate
            || if let Some(expected) = expected {
                status.connectors.len() != expected.len()
                    || status
                        .connectors
                        .iter()
                        .map(|connector| connector.connector_instance_id.as_str())
                        .collect::<BTreeSet<_>>()
                        .len()
                        != expected.len()
                    || status.connectors.iter().any(|connector| {
                        !expected.iter().any(|(id, generation)| {
                            id == &connector.connector_instance_id
                                && *generation == connector.generation
                        })
                    })
            } else {
                status.connectors.len() != current.len() + managed.len()
                    || status.connectors.iter().any(|connector| {
                        current
                            .get(&connector.connector_instance_id)
                            .map(|state| state.generation)
                            .or_else(|| {
                                managed
                                    .get(&connector.connector_instance_id)
                                    .map(|owned| owned.descriptor.generation.get())
                            })
                            != Some(connector.generation)
                    })
            };
        if mismatched {
            for owned in managed.values() {
                owned.attached_revision.store(0, Ordering::Release);
            }
            return Err(PluginError::AttachmentRejected);
        }
        // Validate the entire status before changing any owner. Missing,
        // waiting or detached connectors withdraw only attachment readiness.
        for owned in managed.values() {
            owned.attached_revision.store(0, Ordering::Release);
        }
        for connector in &status.connectors {
            if let Some(owned) = managed.get(&connector.connector_instance_id) {
                if status.lease_active
                    && connector.status == "attached"
                    && owned.descriptor.generation.get() == connector.generation
                {
                    owned.attached_revision.store(revision, Ordering::Release);
                }
            }
        }
        drop(managed);
        for state in current.values_mut() {
            if state.process_state == "unknown" {
                state.attachment_state = "error".into();
            } else {
                state.attachment_state = "waitingAgent".into();
            }
        }
        let mut connector_status = BTreeMap::new();
        for connector in status.connectors {
            if let Some(state) = current.get_mut(&connector.connector_instance_id) {
                if state.generation == connector.generation {
                    let attached = status.lease_active
                        && connector.status == "attached"
                        && state.process_state != "unknown";
                    state.attachment_state = if state.process_state == "unknown" {
                        "error".into()
                    } else if attached {
                        "attached".into()
                    } else {
                        "waitingAgent".into()
                    };
                    connector_status.insert(
                        connector.connector_instance_id,
                        (connector.generation, attached),
                    );
                }
            }
        }
        drop(current);
        let installed = self.installer.records()?;
        for record in installed
            .installations
            .iter()
            .filter(|record| record.release.package_id == super::rhino::Package::ID)
        {
            if let Some((generation, attached)) =
                connector_status.get(&record.connector_instance_id)
            {
                self.sync_rhino_agent_attachment(*generation, *attached)?;
            }
        }
        Ok(())
    }

    fn emit_lifecycle_hint(&self) {
        let Ok(sink) = self.event_sink.read() else {
            return;
        };
        if let Some(sink) = sink.as_ref() {
            for package_id in self.packages.package_ids() {
                let Ok(plugin) = self.get_legacy(package_id) else {
                    continue;
                };
                sink(PluginLifecycleHintV1::from(&plugin));
            }
        }
    }

    pub fn configure_operation_events(&self, sink: OperationEventSink) {
        if let Ok(mut current) = self.operation_event_sink.write() {
            *current = Some(sink);
        }
    }

    fn emit_operation(&self, operation: &PluginOperationV3) {
        let Ok(sink) = self.operation_event_sink.read() else {
            return;
        };
        if let Some(sink) = sink.as_ref() {
            sink(operation.clone());
        }
    }

    fn update_operation<F>(
        &self,
        operation_id: &str,
        persist: bool,
        update: F,
    ) -> Result<PluginOperationV3, PluginError>
    where
        F: FnOnce(&mut PluginOperationV3),
    {
        let operation = self.operations.update(operation_id, persist, update)?;
        self.emit_operation(&operation);
        Ok(operation)
    }

    fn recover_operations(&self) -> Result<(), PluginError> {
        let records = self.installer.records()?;
        let package_records = self.installer.package_records()?;
        for record in &package_records {
            self.installer
                .verify_package_history(record, &*self.market)?;
        }
        let eligible_package_records: Vec<_> = package_records
            .iter()
            .filter(|record| {
                Self::verify_shared_package(&self.installer, &self.market, record).is_ok()
            })
            .collect();
        let recovered = self.operations.recover_active(|entry| {
            records.installations.iter().any(|record| {
                record.release.package_id == entry.operation.package_id.as_str()
                    && record.release.release_sequence == entry.target.release_sequence
                    && record.release.plugin_version == entry.target.plugin_version
                    && record.archive_digest == entry.target.archive_digest
            }) || eligible_package_records.iter().any(|record| {
                record.release.package_id == entry.operation.package_id
                    && record.release.release_sequence == entry.target.release_sequence
                    && record.release.plugin_version == entry.target.plugin_version
                    && record.archive_digest == entry.target.archive_digest
            })
        })?;
        for operation in recovered {
            let _ = std::fs::remove_file(
                self.root
                    .join("downloads")
                    .join(format!("{}.zip", operation.operation_id)),
            );
            let _ =
                std::fs::remove_dir_all(self.root.join("staging").join(&operation.operation_id));
        }
        Ok(())
    }

    fn reconcile_failed_rhino_install(
        &self,
        target: &ReleaseIdentityV1,
    ) -> Result<(), PluginError> {
        if target.package_id != super::rhino::Package::ID {
            return Ok(());
        }
        let records = self.installer.records()?;
        let Some(record) = records.installations.iter().find(|record| {
            record.release.package_id == target.package_id
                && record.release.plugin_version == target.version
                && record.archive_digest == target.sha256
        }) else {
            return Ok(());
        };
        self.operations.reconcile_failed_as_succeeded(|entry| {
            entry.operation.package_id.as_str() == super::rhino::Package::ID
                && entry.operation.stage == super::operation::PluginOperationStageV2::Activating
                && entry.operation.error == Some(PluginError::InvalidContract)
                && entry.target.release_sequence == record.release.release_sequence
                && entry.target.plugin_version == record.release.plugin_version
                && entry.target.archive_digest == record.archive_digest
        })?;
        Ok(())
    }

    pub fn get_operation(
        &self,
        operation_id: uuid::Uuid,
    ) -> Result<PluginOperationV3, PluginError> {
        self.operations.get(&operation_id.to_string())
    }

    pub fn cancel_operation(
        &self,
        operation_id: uuid::Uuid,
    ) -> Result<PluginOperationV3, PluginError> {
        let operation = self.operations.get(&operation_id.to_string())?;
        if !matches!(
            operation.state,
            PluginOperationStateV2::Queued | PluginOperationStateV2::Running
        ) {
            return Ok(operation);
        }
        if !operation.can_cancel {
            return Err(PluginError::UnsupportedOperation);
        }
        let operation = self
            .operations
            .cancel_requested(&operation_id.to_string())?;
        self.emit_operation(&operation);
        Ok(operation)
    }

    pub async fn uninstall(
        &self,
        connector: &str,
        expected: u64,
        delete_configuration: bool,
    ) -> Result<PluginViewV1, PluginError> {
        let _guard = self.mutation.lock().await;
        let records = self.installer.records()?;
        if records.revision != expected {
            return Err(PluginError::RevisionConflict);
        }
        if delete_configuration {
            // Purging credentials requires the same unavailable authoritative maintenance gate.
            return Err(PluginError::UnsupportedOperation);
        }
        let record = records
            .installations
            .iter()
            .find(|record| record.connector_instance_id == connector)
            .ok_or(PluginError::InvalidContract)?;
        let package_id = record.release.package_id.clone();
        let package = self.packages.resolve(&package_id)?;
        super::host::runtime::require_resource_maintenance()?;
        package.retain_owned_secret_reference(connector)?;
        if package_id == super::rhino::Package::ID {
            self.quiesce_rhino_session(connector).await?;
        } else if self
            .runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .contains_key(connector)
        {
            return Err(PluginError::PluginBusy);
        }
        let mut revision = expected;
        if delete_configuration && record.secret_revision > 0 {
            package.delete_secret(connector, record.secret_revision)?;
            revision = self.installer.records()?.revision;
        }
        let native_handler = package.native_install_handler();
        let record = record.clone();
        tokio::task::spawn_blocking(move || native_handler.uninstall(&record))
            .await
            .map_err(|_| PluginError::StorageUnavailable)??;
        self.installer
            .uninstall(connector, revision, !delete_configuration)?;
        if package_id == super::rhino::Package::ID {
            self.rhino_retry.notify_one();
        }
        self.get_legacy(&package_id)
    }

    pub async fn reassign_port(
        &self,
        connector: &str,
        expected: u64,
    ) -> Result<PluginViewV1, PluginError> {
        let _guard = self.mutation.lock().await;
        let records = self.installer.records()?;
        if expected != records.revision {
            return Err(PluginError::RevisionConflict);
        }
        let record = records
            .installations
            .iter()
            .find(|record| record.connector_instance_id == connector)
            .ok_or(PluginError::InvalidContract)?;
        let package_id = record.release.package_id.clone();
        self.packages.resolve(&package_id)?;
        if package_id == super::rhino::Package::ID {
            return Err(PluginError::UnsupportedOperation);
        }
        if self
            .runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .contains_key(connector)
        {
            return Err(PluginError::PluginBusy);
        }
        let reservation = std::net::TcpListener::bind((std::net::Ipv4Addr::LOCALHOST, 0))
            .map_err(|_| PluginError::StorageUnavailable)?;
        let port = reservation
            .local_addr()
            .map_err(|_| PluginError::StorageUnavailable)?
            .port();
        drop(reservation);
        self.installer.update_record(connector, |record| {
            record.preferred_port = port;
            Ok(())
        })?;
        self.get_legacy(&package_id)
    }

    pub fn export_diagnostics(&self, connector: &str) -> Result<String, PluginError> {
        let records = self.installer.records()?;
        let package_id = records
            .installations
            .iter()
            .find(|record| record.connector_instance_id == connector)
            .map(|record| record.release.package_id.as_str())
            .ok_or(PluginError::InvalidContract)?;
        let plugin = self.get_legacy(package_id)?;
        if plugin.connector_instance_id.as_deref() != Some(connector) {
            return Err(PluginError::InvalidContract);
        }
        serde_json::to_string(&plugin).map_err(|_| PluginError::StorageUnavailable)
    }

    pub async fn shutdown(&self) {
        self.closed.store(true, Ordering::Release);
        self.rhino_stop.notify_one();
        self.rhino_retry.notify_waiters();
        let task_ids: Vec<String> = self
            .operation_tasks
            .lock()
            .map(|tasks| tasks.keys().cloned().collect())
            .unwrap_or_default();
        for operation_id in task_ids {
            if let Ok(operation_id) = uuid::Uuid::parse_str(&operation_id) {
                let _ = self.cancel_operation(operation_id);
            }
        }
        let operation_tasks = self
            .operation_tasks
            .lock()
            .map(|mut tasks| std::mem::take(&mut *tasks))
            .unwrap_or_default();
        let deadline = tokio::time::Instant::now() + std::time::Duration::from_secs(5);
        for (_, mut task) in operation_tasks.into_iter() {
            if tokio::time::timeout_at(deadline, &mut task).await.is_err() {
                task.abort();
                let _ = task.await;
            }
        }
        if let Some(mut listener) = self.rhino_listener.lock().await.take() {
            if tokio::time::timeout(std::time::Duration::from_secs(8), &mut listener)
                .await
                .is_err()
            {
                listener.abort();
                let _ = listener.await;
            }
        }
        if let Ok(mut current) = self.runtime.lock() {
            current.clear();
        }
        let preparations = self
            .failed_preparations
            .lock()
            .map(|mut owners| std::mem::take(&mut *owners))
            .unwrap_or_default();
        for owner in preparations.into_values() {
            if let Ok(mut owner) =
                tokio::time::timeout(std::time::Duration::from_secs(5), owner.lock()).await
            {
                if let Some(mut candidate) = owner.candidate.take() {
                    let _ = candidate
                        .cleanup_prepared(std::time::Duration::from_secs(5))
                        .await;
                }
            }
        }
        let managed = self
            .owned_managed
            .lock()
            .map(|mut managed| std::mem::take(&mut *managed))
            .unwrap_or_default();
        let cold = self
            .cold_observations
            .lock()
            .map(|mut owners| std::mem::take(&mut *owners))
            .unwrap_or_default();
        for owner in cold.into_values() {
            if let Ok(mut owner) =
                tokio::time::timeout(std::time::Duration::from_secs(5), owner.lock()).await
            {
                if let Some(candidate) = owner.candidate.as_mut() {
                    let _ = candidate
                        .cleanup_prepared(std::time::Duration::from_secs(5))
                        .await;
                }
            }
        }
        for owned in managed.into_values() {
            if let Some(process) = owned.process.lock().await.take() {
                let _ = process.stop(std::time::Duration::from_secs(5)).await;
            }
        }
        self.agent_revision.fetch_add(1, Ordering::AcqRel);
        let _ = self.publish_snapshot().await;
        self.packages.shutdown().await;
    }
}

#[derive(Default)]
pub struct PluginManagerState(RwLock<Option<Arc<PluginManager>>>);

impl PluginManagerState {
    pub fn initialize(&self, root: &Path) -> Result<(), PluginError> {
        let manager = PluginManager::open(root)?;
        self.initialize_manager(manager)
    }
    #[cfg(all(feature = "plugin-acceptance", debug_assertions))]
    pub(crate) fn initialize_acceptance(&self) -> Result<(), PluginError> {
        let source = Arc::new(super::acceptance::AcceptanceSource::load_fixed()?);
        self.initialize_acceptance_with_source(
            source,
            super::acceptance::native_credential_backing()?,
        )
    }
    #[cfg(all(feature = "plugin-acceptance", debug_assertions))]
    fn initialize_acceptance_with_source(
        &self,
        source: Arc<super::acceptance::AcceptanceSource>,
        store: Arc<dyn super::host::secrets::PluginSecretStore>,
    ) -> Result<(), PluginError> {
        let store = source.credential_realm(store);
        let market = source.open_market()?;
        let mut manager = PluginManager::open_with_market_factory(
            &source.state_root(),
            market,
            |installer, root| {
                Ok(PackageRegistry {
                    dlubal_rfem: Arc::new(dlubal_rfem::Package::with_store(
                        installer.clone(),
                        store,
                        dlubal_rfem::software::load_salt(root)?,
                    )),
                    rhino: Arc::new(super::rhino::Package::open(installer, root)?),
                })
            },
        )?;
        Arc::get_mut(&mut manager)
            .ok_or(PluginError::InvalidContract)?
            .acceptance = Some(source);
        self.initialize_manager(manager)
    }
    fn initialize_manager(&self, manager: Arc<PluginManager>) -> Result<(), PluginError> {
        let mut state = self
            .0
            .write()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if state.is_some() {
            return Err(PluginError::InvalidContract);
        }
        *state = Some(manager);
        Ok(())
    }
    pub fn manager(&self) -> Result<Arc<PluginManager>, PluginError> {
        self.0
            .read()
            .map_err(|_| PluginError::StorageUnavailable)?
            .clone()
            .ok_or(PluginError::StorageUnavailable)
    }
}

#[cfg(test)]
mod path_tests {
    use super::PluginManager;

    #[test]
    fn manager_preserves_the_shell_visible_operational_root() {
        let root = tempfile::tempdir().expect("temporary plugin root");
        let manager = PluginManager::open(root.path()).expect("plugin manager");

        assert_eq!(manager.root, root.path());
    }
}

#[cfg(test)]
mod process_test_fixture {
    use super::*;
    use tokio::io::{AsyncReadExt, AsyncWriteExt};

    pub fn launch(root: &Path) -> super::super::dlubal_rfem::lifecycle::ProviderLaunch {
        let provider =
            Path::new(env!("CARGO_MANIFEST_DIR")).join("../../backend/plugins/dlubal-rfem");
        let cfg = std::fs::read_to_string(provider.join(".venv/pyvenv.cfg")).unwrap();
        let base = PathBuf::from(
            cfg.lines()
                .find_map(|line| line.strip_prefix("home = "))
                .unwrap(),
        );
        let runtime = root.join("runtime");
        std::fs::create_dir(&runtime).unwrap();
        for name in [
            "python.exe",
            "python3.dll",
            "python312.dll",
            "vcruntime140.dll",
            "vcruntime140_1.dll",
        ] {
            std::fs::copy(base.join(name), runtime.join(name)).unwrap();
        }
        std::fs::write(
            runtime.join("python312._pth"),
            format!(
                "{}\n{}\n{}\n",
                base.join("Lib").display(),
                base.join("DLLs").display(),
                root.display()
            ),
        )
        .unwrap();
        let package = root.join("dlubal_rfem_mcp");
        std::fs::create_dir(&package).unwrap();
        std::fs::write(package.join("__init__.py"), "").unwrap();
        std::fs::write(package.join("managed_bootstrap.py"), r#"
import json, os, pathlib, subprocess, sys, time
launch = json.loads(sys.stdin.buffer.read().decode('utf-8'))
root = pathlib.Path(launch['data']['executionDatabase']).parent
child = subprocess.Popen([sys.executable, '-I', '-s', '-B', '-m', 'fixture_background', str(root)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(json.dumps({'schemaVersion':1,'kind':'ready','connectorInstanceId':launch['connectorInstanceId'],'generation':launch['generation'],'providerBuildId':launch['providerBuildId'],'port':launch['bind']['port']}),flush=True)
while not (root / 'exit-parent').exists(): time.sleep(.01)
os._exit(0)
"#).unwrap();
        std::fs::write(
            root.join("fixture_background.py"),
            r#"
import pathlib, sys, time
root = pathlib.Path(sys.argv[1]); sequence = 0
while True:
    sequence += 1
    (root / 'heartbeat').write_text(str(sequence))
    time.sleep(.01)
"#,
        )
        .unwrap();
        super::super::dlubal_rfem::lifecycle::ProviderLaunch {
            executable: runtime.join("python.exe"),
            working_directory: root.to_owned(),
            module: "dlubal_rfem_mcp.managed_bootstrap".into(),
            connector_instance_id: format!("ci_{}", "d".repeat(32)),
            generation: 1,
            port: 8765,
            bearer_token: "fixture-bearer-only-0123456789abcdef".into(),
            credential_revision: 1,
            execution_database: root.join("executions.sqlite3"),
            software_identity: "si_fixture".into(),
            software_build: "6.14.0013.249".into(),
            provider_build_id: format!("sha256:{}", "a".repeat(64)),
        }
    }

    pub async fn agent(
        manager: &PluginManager,
    ) -> (
        Arc<std::sync::Mutex<Vec<serde_json::Value>>>,
        tokio::task::JoinHandle<()>,
    ) {
        agent_with_maintenance(manager, "busy").await
    }

    pub async fn live_control_agent(
        manager: &PluginManager,
    ) -> (tokio::process::Child, tokio::process::ChildStdin) {
        let (child, stdin, _) = live_control_agent_endpoint(manager).await;
        (child, stdin)
    }

    pub async fn live_control_agent_endpoint(
        manager: &PluginManager,
    ) -> (tokio::process::Child, tokio::process::ChildStdin, String) {
        let root = Path::new(env!("CARGO_MANIFEST_DIR"))
            .ancestors()
            .nth(3)
            .unwrap()
            .join("apps/backend/agent-server");
        let mut command = tokio::process::Command::new(root.join(".venv/Scripts/python.exe"));
        command
            .args(["-B", "-m", "tests.fixtures.plugin_control_http_server"])
            .current_dir(root)
            .env_clear()
            .stdin(std::process::Stdio::piped())
            .stdout(std::process::Stdio::piped())
            .stderr(std::process::Stdio::null())
            .kill_on_drop(true);
        for name in [
            "SystemRoot",
            "WINDIR",
            "TEMP",
            "TMP",
            "PATH",
            "USERPROFILE",
            "APPDATA",
            "LOCALAPPDATA",
        ] {
            if let Some(value) = std::env::var_os(name) {
                command.env(name, value);
            }
        }
        let mut child = command.spawn().unwrap();
        let mut stdin = child.stdin.take().unwrap();
        let token = "host-live-control-fixture-0123456789abcdef";
        stdin
            .write_all(format!("{}\n", serde_json::json!({"token":token,"port":0})).as_bytes())
            .await
            .unwrap();
        stdin.flush().await.unwrap();
        let mut stdout = tokio::io::BufReader::new(child.stdout.take().unwrap());
        use tokio::io::AsyncBufReadExt;
        let mut ready = String::new();
        tokio::time::timeout(
            std::time::Duration::from_secs(15),
            stdout.read_line(&mut ready),
        )
        .await
        .unwrap()
        .unwrap();
        let ready: serde_json::Value = serde_json::from_str(&ready).unwrap();
        let port = ready["port"].as_u64().unwrap();
        let client =
            AgentPluginClient::new(&format!("http://127.0.0.1:{port}"), token.into()).unwrap();
        *manager.agent.write().await = Some(Arc::new(client));
        (child, stdin, format!("http://127.0.0.1:{port}"))
    }

    pub async fn agent_with_maintenance(
        manager: &PluginManager,
        maintenance_status: &'static str,
    ) -> (
        Arc<std::sync::Mutex<Vec<serde_json::Value>>>,
        tokio::task::JoinHandle<()>,
    ) {
        agent_with_maintenance_capture(manager, maintenance_status, false).await
    }

    pub async fn agent_with_maintenance_capture(
        manager: &PluginManager,
        maintenance_status: &'static str,
        capture_operations: bool,
    ) -> (
        Arc<std::sync::Mutex<Vec<serde_json::Value>>>,
        tokio::task::JoinHandle<()>,
    ) {
        agent_with_maintenance_fault(manager, maintenance_status, capture_operations, false).await
    }

    pub async fn agent_with_maintenance_fault(
        manager: &PluginManager,
        maintenance_status: &'static str,
        capture_operations: bool,
        lose_first_begin_reply: bool,
    ) -> (
        Arc<std::sync::Mutex<Vec<serde_json::Value>>>,
        tokio::task::JoinHandle<()>,
    ) {
        agent_with_maintenance_faults(
            manager,
            maintenance_status,
            capture_operations,
            lose_first_begin_reply,
            false,
        )
        .await
    }

    pub async fn agent_with_maintenance_faults(
        manager: &PluginManager,
        maintenance_status: &'static str,
        capture_operations: bool,
        lose_first_begin_reply: bool,
        lose_first_completion_reply: bool,
    ) -> (
        Arc<std::sync::Mutex<Vec<serde_json::Value>>>,
        tokio::task::JoinHandle<()>,
    ) {
        agent_with_publication_gate(
            manager,
            maintenance_status,
            capture_operations,
            lose_first_begin_reply,
            lose_first_completion_reply,
            None,
        )
        .await
    }

    pub async fn agent_with_publication_gate(
        manager: &PluginManager,
        maintenance_status: &'static str,
        capture_operations: bool,
        lose_first_begin_reply: bool,
        lose_first_completion_reply: bool,
        publication_gate: Option<(Arc<tokio::sync::Notify>, Arc<tokio::sync::Notify>)>,
    ) -> (
        Arc<std::sync::Mutex<Vec<serde_json::Value>>>,
        tokio::task::JoinHandle<()>,
    ) {
        agent_with_completion_rejections(
            manager,
            maintenance_status,
            capture_operations,
            lose_first_begin_reply,
            lose_first_completion_reply,
            publication_gate,
            0,
        )
        .await
    }

    pub async fn agent_with_completion_rejections(
        manager: &PluginManager,
        maintenance_status: &'static str,
        capture_operations: bool,
        lose_first_begin_reply: bool,
        lose_first_completion_reply: bool,
        publication_gate: Option<(Arc<tokio::sync::Notify>, Arc<tokio::sync::Notify>)>,
        rejected_completions: usize,
    ) -> (
        Arc<std::sync::Mutex<Vec<serde_json::Value>>>,
        tokio::task::JoinHandle<()>,
    ) {
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let endpoint = format!("http://127.0.0.1:{}", listener.local_addr().unwrap().port());
        let snapshots = Arc::new(std::sync::Mutex::new(Vec::<serde_json::Value>::new()));
        let captured = snapshots.clone();
        let host = manager.host_generation.clone();
        let server = tokio::spawn(async move {
            let mut connectors = Vec::new();
            let mut original_begin: Option<serde_json::Value> = None;
            let mut original_completion: Option<serde_json::Value> = None;
            let mut completions = 0;
            loop {
                let (mut stream, _) = listener.accept().await.unwrap();
                let mut bytes = Vec::new();
                let header_end = loop {
                    let mut buffer = [0_u8; 4096];
                    let count = stream.read(&mut buffer).await.unwrap();
                    if count == 0 {
                        return;
                    }
                    bytes.extend_from_slice(&buffer[..count]);
                    if let Some(end) = bytes.windows(4).position(|value| value == b"\r\n\r\n") {
                        break end + 4;
                    }
                };
                let headers = String::from_utf8_lossy(&bytes[..header_end]).to_ascii_lowercase();
                let length = headers
                    .lines()
                    .find_map(|line| line.strip_prefix("content-length:"))
                    .unwrap()
                    .trim()
                    .parse::<usize>()
                    .unwrap();
                while bytes.len() < header_end + length {
                    let mut buffer = [0_u8; 4096];
                    let count = stream.read(&mut buffer).await.unwrap();
                    if count == 0 {
                        return;
                    }
                    bytes.extend_from_slice(&buffer[..count]);
                }
                let value: serde_json::Value =
                    serde_json::from_slice(&bytes[header_end..header_end + length]).unwrap();
                assert!(!headers.contains("/tools/") && !headers.contains("/execute"));
                if publication_gate.is_some()
                    && headers.starts_with("put ")
                    && headers.contains("/plugin-runtime/installations/")
                {
                    captured
                        .lock()
                        .unwrap()
                        .push(serde_json::json!({"publication":value}));
                }
                let response = if headers.contains("/drain ") {
                    serde_json::json!({"schemaVersion":1,"inFlight":0,"status":"draining"})
                } else if headers.contains("/maintenance ")
                    || headers.contains("/maintenance/complete ")
                {
                    if capture_operations {
                        captured
                            .lock()
                            .unwrap()
                            .push(serde_json::json!({"maintenance":value}));
                    }
                    if lose_first_begin_reply
                        && headers.starts_with("post ")
                        && original_begin.is_none()
                    {
                        original_begin = Some(value.clone());
                        // Accepted by this controlled owner, then the TCP response is lost.
                        drop(stream);
                        continue;
                    }
                    if lose_first_completion_reply
                        && value.get("observed").is_some()
                        && original_completion.is_none()
                    {
                        original_completion = Some(value.clone());
                        drop(stream);
                        continue;
                    }
                    if value.get("observed").is_some() {
                        if let Some(original) = &original_completion {
                            assert_eq!(original, &value, "completion retry must be exact");
                        }
                    }
                    let status = if lose_first_begin_reply
                        && headers.starts_with("post ")
                        && original_begin.as_ref() != Some(&value)
                    {
                        "unverifiable"
                    } else {
                        maintenance_status
                    };
                    serde_json::json!({"operationId":value["operationId"],"resource":value["resource"],
                        "revision":value["expectedRevision"],"status":status,"threadIds":[]})
                } else {
                    if let Some(items) = value["connectors"].as_array() {
                        captured.lock().unwrap().push(value.clone());
                        connectors = items.iter().map(|item| serde_json::json!({"connectorInstanceId":item["connectorInstanceId"],"generation":item["generation"],"status":"attached","inFlight":0})).collect();
                    }
                    serde_json::json!({"schemaVersion":1,"hostGeneration":host,"revision":value["revision"].as_u64().unwrap_or(1),"leaseActive":true,"connectors":connectors})
                };
                let rejected = if value.get("observed").is_some() {
                    completions += 1;
                    completions <= rejected_completions
                } else {
                    false
                };
                let response = if rejected {
                    serde_json::json!({"error":{"category":"resourceUnverifiable"}})
                } else {
                    response
                };
                let response = serde_json::to_vec(&response).unwrap();
                let status = if rejected { "409 Conflict" } else { "200 OK" };
                if headers.contains("/plugin-runtime/host-snapshot ") {
                    if let Some((received, release)) = &publication_gate {
                        received.notify_one();
                        release.notified().await;
                    }
                }
                stream.write_all(format!("HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", response.len()).as_bytes()).await.unwrap();
                stream.write_all(&response).await.unwrap();
            }
        });
        let client =
            AgentPluginClient::new(&endpoint, "fixture-runtime-token-0123456789abcdef".into())
                .unwrap()
                .with_registered_packages(manager.packages.package_ids());
        *manager.agent.write().await = Some(Arc::new(client));
        (snapshots, server)
    }

    pub async fn heartbeat(root: &Path) -> Option<u64> {
        tokio::time::timeout(std::time::Duration::from_secs(2), async {
            loop {
                if let Ok(value) = std::fs::read_to_string(root.join("heartbeat")) {
                    if let Ok(value) = value.parse() {
                        return value;
                    }
                }
                tokio::task::yield_now().await;
            }
        })
        .await
        .ok()
    }
}

#[cfg(test)]
mod rhino_attachment_tests {
    use super::{PluginAttachmentStateV1, PluginDetailV1, PluginManager, RuntimeState};
    use crate::plugins::host::agent_connection::{
        AgentPluginClient, ConnectorStatus, RegistryStatus,
    };
    use crate::plugins::host::types::PluginError;
    use crate::plugins::rhino::{
        lifecycle::{AuthenticatedBridge, LifecycleAdmission, LifecyclePhase},
        state::{InstallationStateV1, ReleaseIdentityV1, SoftwareStateV1},
    };
    use semver::Version;
    use std::fs;

    #[test]
    fn active_rhino_mutation_is_quiesced_while_other_active_packages_stay_busy() {
        assert!(!super::reject_busy_runtime("rhino", true));
        assert!(super::reject_busy_runtime("dlubal-rfem", true));
        assert!(!super::reject_busy_runtime("rhino", false));
    }

    fn installed_rhino_record(manager: &PluginManager, connector: &str, digest: &str) {
        let native_digest = format!("sha256:{}", "e".repeat(64));
        let manifest = serde_json::json!({
            "manifestSchemaVersion": 1,
            "packageId": "rhino",
            "pluginVersion": "0.1.0",
            "releaseSequence": 1,
            "artifactVariantId": "windows-x86_64-rhino-8",
            "platform": {"os": "windows", "architecture": "x86_64"},
            "hostContract": {"min": 1, "max": 1},
            "agentContract": {"min": 1, "max": 1},
            "startupEnvelopeVersion": 1,
            "entrypoint": "runtime/python/python.exe",
            "module": "rhino_mcp.managed_bootstrap",
            "components": [
                {"kind": "provider", "id": "rhino"},
                {"kind": "native", "id": "rhino-mcp-bridge"}
            ],
            "mcp": {"transport": "streamable-http", "path": "/mcp"},
            "software": {
                "product": "rhino",
                "major": 8,
                "supportedBuilds": ["8.26.25349.19001"]
            },
            "adapter": {"distribution": "rhino-mcp", "version": "0.1.0"},
            "providerBuildId": format!("sha256:{}", "a".repeat(64)),
            "toolCatalogDigest": format!("sha256:{}", "b".repeat(64)),
            "configurationSchemaVersion": 1,
            "filesDigest": format!("sha256:{}", "c".repeat(64)),
            "sbomDigest": format!("sha256:{}", "d".repeat(64)),
            "native": {
                "packageId": "rhino-mcp-bridge",
                "version": "0.1.0",
                "relativePath": "native/rhino-0.1.0.yak",
                "sha256": native_digest,
                "contractVersion": 1,
                "contractDigest": format!("sha256:{}", "f".repeat(64)),
                "capabilityDigest": format!("sha256:{}", "9".repeat(64)),
                "pluginId": "00000000-0000-0000-0000-000000000001"
            }
        });
        let record = serde_json::json!({
            "connectorInstanceId": connector,
            "release": manifest,
            "archiveDigest": digest,
            "preferredPort": 8765,
            "generation": 1,
            "secretRevision": 0,
            "pendingSecretRevision": null,
            "verifiedSecretRevision": null,
            "softwareIdentity": format!("si_{}", "1".repeat(32))
        });
        let installations = serde_json::json!({
            "schemaVersion": 1,
            "revision": 1,
            "installations": [record]
        });
        fs::write(
            manager.root.join("installations.json"),
            serde_json::to_vec(&installations).expect("serialize test installation"),
        )
        .expect("write test installation");
    }

    #[tokio::test]
    async fn rhino_candidate_record_cas_failure_restores_failed_startup_without_publication() {
        let root = tempfile::tempdir().unwrap();
        let manager = PluginManager::open(root.path()).unwrap();
        let connector = format!("ci_{}", "6".repeat(32));
        let digest = format!("sha256:{}", "a".repeat(64));
        installed_rhino_record(&manager, &connector, &digest);
        let mut candidate_record = manager.installer.records().unwrap().installations[0].clone();
        candidate_record.archive_digest = format!("sha256:{}", "b".repeat(64));
        manager
            .rhino_lifecycle
            .replace_release(
                Some(ReleaseIdentityV1 {
                    package_id: "rhino".into(),
                    version: Version::new(0, 1, 0),
                    sha256: digest.clone(),
                }),
                InstallationStateV1::Installed,
            )
            .unwrap();
        manager
            .rhino_lifecycle
            .update_admission(LifecycleAdmission {
                software: SoftwareStateV1::Compatible,
                installation: InstallationStateV1::Installed,
                agent_credential_available: true,
            })
            .unwrap();
        manager.rhino_lifecycle.begin_connect().unwrap();
        manager
            .rhino_lifecycle
            .authenticate_bridge(AuthenticatedBridge {
                release_digest: digest,
                generation: 2,
                port: 54000,
                capability_digest: format!("sha256:{}", "b".repeat(64)),
            })
            .unwrap();
        manager.rhino_lifecycle.provider_ready(2).unwrap();
        let result = manager
            .commit_rhino_candidate(
                &candidate_record,
                2,
                8765,
                "fixture-cas-bearer-0123456789abcdef",
            )
            .await;
        let phase = manager.rhino_lifecycle.phase();
        let generation_cleared = !manager.rhino_lifecycle.accepts_provider_commit(2).unwrap();
        let record_unchanged =
            manager.installer.records().unwrap().installations[0].generation == 1;
        let (snapshots, server) = super::process_test_fixture::agent(&manager).await;
        manager.publish_snapshot().await.unwrap();
        let unpublished = snapshots.lock().unwrap().last().unwrap()["connectors"]
            .as_array()
            .unwrap()
            .is_empty();
        manager.shutdown().await;
        server.abort();
        let _ = server.await;
        assert!(matches!(result, Err(PluginError::RevisionConflict)));
        assert_eq!(
            phase,
            LifecyclePhase::Connecting,
            "CAS-rejected unpublished candidate must not remain DiscoveringTools"
        );
        assert!(generation_cleared);
        assert!(record_unchanged && unpublished);
    }

    #[tokio::test]
    async fn legacy_rhino_accepted_generation_preserves_old_owner_but_rejects_unbound_v2_publication(
    ) {
        let root = tempfile::tempdir().unwrap();
        let manager = PluginManager::open(root.path()).unwrap();
        let connector = format!("ci_{}", "5".repeat(32));
        let digest = format!("sha256:{}", "a".repeat(64));
        installed_rhino_record(&manager, &connector, &digest);
        let record = manager.installer.records().unwrap().installations[0].clone();
        manager
            .rhino_lifecycle
            .replace_release(
                Some(ReleaseIdentityV1 {
                    package_id: "rhino".into(),
                    version: Version::new(0, 1, 0),
                    sha256: digest.clone(),
                }),
                InstallationStateV1::Installed,
            )
            .unwrap();
        manager
            .rhino_lifecycle
            .update_admission(LifecycleAdmission {
                software: SoftwareStateV1::Compatible,
                installation: InstallationStateV1::Installed,
                agent_credential_available: true,
            })
            .unwrap();
        manager.rhino_lifecycle.begin_connect().unwrap();
        manager
            .rhino_lifecycle
            .authenticate_bridge(AuthenticatedBridge {
                release_digest: digest,
                generation: 2,
                port: 54000,
                capability_digest: format!("sha256:{}", "b".repeat(64)),
            })
            .unwrap();
        assert!(matches!(
            manager
                .commit_rhino_candidate(
                    &record,
                    2,
                    8765,
                    "fixture-accepted-bearer-0123456789abcdef"
                )
                .await,
            Err(PluginError::OperationCancelled)
        ));
        manager.rhino_lifecycle.provider_ready(2).unwrap();
        assert!(matches!(
            manager
                .commit_rhino_candidate(&record, 3, 8765, "fixture-wrong-bearer-0123456789abcdef")
                .await,
            Err(PluginError::OperationCancelled)
        ));
        manager
            .commit_rhino_candidate(&record, 2, 8765, "fixture-accepted-bearer-0123456789abcdef")
            .await
            .unwrap();
        let revision = manager.installer.records().unwrap().revision;
        assert!(matches!(
            manager
                .commit_rhino_candidate(
                    &record,
                    2,
                    8766,
                    "fixture-replacement-bearer-0123456789abcdef"
                )
                .await,
            Err(PluginError::HostAlreadyRunning)
        ));
        assert_eq!(manager.installer.records().unwrap().revision, revision);
        assert_eq!(
            manager
                .runtime
                .lock()
                .unwrap()
                .get(&connector)
                .unwrap()
                .port,
            8765
        );
        let (snapshots, server) = super::process_test_fixture::agent(&manager).await;
        assert!(matches!(
            manager.publish_snapshot().await,
            Err(PluginError::AttachmentRejected)
        ));
        assert_eq!(
            manager
                .runtime
                .lock()
                .unwrap()
                .get(&connector)
                .unwrap()
                .generation,
            2
        );
        assert!(snapshots.lock().unwrap().is_empty());
        manager.shutdown().await;
        server.abort();
        let _ = server.await;
    }

    #[tokio::test]
    async fn rhino_rejected_startup_candidate_is_never_published_or_dispatched() {
        let root = tempfile::tempdir().unwrap();
        let manager = PluginManager::open(root.path()).unwrap();
        let connector = format!("ci_{}", "4".repeat(32));
        installed_rhino_record(&manager, &connector, &format!("sha256:{}", "a".repeat(64)));
        let record = manager.installer.records().unwrap().installations[0].clone();
        let (snapshots, server) = super::process_test_fixture::agent(&manager).await;
        let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
        let (reject_tx, reject_rx) = tokio::sync::oneshot::channel();
        let owner = manager.clone();
        let candidate = tokio::spawn(async move {
            let staged = owner
                .commit_rhino_candidate(
                    &record,
                    2,
                    8765,
                    "fixture-candidate-bearer-0123456789abcdef",
                )
                .await;
            entered_tx.send(()).unwrap();
            reject_rx.await.unwrap();
            let rejected = owner.rhino_lifecycle.provider_ready(2).is_err();
            (staged, rejected)
        });
        entered_rx.await.unwrap();
        let _ = manager.publish_snapshot().await;
        let exposed = snapshots.lock().unwrap().iter().any(|snapshot| {
            snapshot["connectors"]
                .as_array()
                .unwrap()
                .iter()
                .any(|item| item["connectorInstanceId"] == connector)
        });
        reject_tx.send(()).unwrap();
        let (staged, rejected) = candidate.await.unwrap();
        let committed_generation = manager.installer.records().unwrap().installations[0].generation;
        manager.shutdown().await;
        server.abort();
        let _ = server.await;
        assert!(rejected);
        assert!(
            !exposed,
            "concurrent actual snapshot must not publish a rejected candidate bearer"
        );
        assert!(staged.is_err());
        assert_eq!(committed_generation, 1);
    }

    #[tokio::test]
    async fn legacy_rfem_unbound_child_exit_retains_unknown_owner_and_blocks_new_generation_until_shutdown(
    ) {
        use crate::plugins::host::secrets::CredentialValue;
        let root = tempfile::tempdir().unwrap();
        let fixture = root.path().join("process-fixture");
        std::fs::create_dir(&fixture).unwrap();
        let manager = PluginManager::open(root.path()).unwrap();
        let mut launch = super::process_test_fixture::launch(&fixture);
        let receipt = super::generic_transaction_fixtures::untrusted_legacy_rfem_receipt();
        let release = &receipt.release;
        launch.provider_build_id = release.provider_build_id.clone();
        let connector = launch.connector_instance_id.clone();
        std::fs::write(root.path().join("installations.json"), serde_json::to_vec(&serde_json::json!({
            "schemaVersion":1,"revision":1,"installations":[{"connectorInstanceId":connector,"release":release,
                "archiveDigest":receipt.archive.sha256,"preferredPort":8765,"generation":1,"secretRevision":1,
                "pendingSecretRevision":null,"verifiedSecretRevision":null,"softwareIdentity":"si_fixture"}]
        })).unwrap()).unwrap();
        let key = CredentialValue::new(b"fixture-only-not-an-engineering-key".to_vec()).unwrap();
        let ready = manager
            .packages
            .dlubal_rfem
            .start_provider(launch.clone(), &key)
            .await
            .unwrap();
        manager.runtime.lock().unwrap().insert(
            connector.clone(),
            RuntimeState {
                process_state: "running".into(),
                attachment_state: "waitingAgent".into(),
                generation: ready.generation,
                port: ready.port,
                bearer_token: zeroize::Zeroizing::new(launch.bearer_token.clone()),
            },
        );
        let (snapshots, server) = super::process_test_fixture::agent(&manager).await;
        assert!(matches!(
            manager.publish_snapshot().await,
            Err(PluginError::AttachmentRejected)
        ));
        assert!(snapshots.lock().unwrap().is_empty());
        assert!(super::process_test_fixture::heartbeat(&fixture)
            .await
            .is_some());
        let owner = manager.clone();
        let monitored = connector.clone();
        let monitor = tokio::spawn(async move {
            owner
                .monitor_published_provider(&monitored, "dlubal-rfem")
                .await;
        });
        std::fs::write(
            fixture.join("exit-parent"),
            b"test-owned parent exits itself",
        )
        .unwrap();
        let monitor_completed = tokio::time::timeout(std::time::Duration::from_secs(3), monitor)
            .await
            .is_ok();
        let retained = manager.runtime.lock().unwrap().get(&connector).cloned();
        let no_publication_after_loss = snapshots.lock().unwrap().is_empty();
        let heartbeat_after_loss = super::process_test_fixture::heartbeat(&fixture).await;
        let child_kept = tokio::time::timeout(std::time::Duration::from_secs(1), async {
            loop {
                if super::process_test_fixture::heartbeat(&fixture).await > heartbeat_after_loss {
                    break;
                }
                tokio::task::yield_now().await;
            }
        })
        .await
        .is_ok();
        let rejected_host_start = manager
            .start(&connector, manager.installer.records().unwrap().revision)
            .await;
        let mut replacement = launch.clone();
        replacement.generation = 2;
        let restarted = manager
            .packages
            .dlubal_rfem
            .start_provider(replacement, &key)
            .await;
        manager.shutdown().await;
        let after_shutdown = super::process_test_fixture::heartbeat(&fixture).await;
        tokio::time::sleep(std::time::Duration::from_millis(50)).await;
        let descendant_stopped =
            super::process_test_fixture::heartbeat(&fixture).await == after_shutdown;
        let shutdown_cleared = manager.runtime.lock().unwrap().is_empty();
        server.abort();
        let _ = server.await;
        assert!(monitor_completed);
        let retained = retained.expect("owned legacy runtime identity must survive loss");
        assert_eq!(retained.generation, 1);
        assert_eq!(retained.port, ready.port);
        assert_eq!(retained.bearer_token.as_str(), launch.bearer_token);
        assert_eq!(retained.process_state, "unknown");
        assert!(
            no_publication_after_loss,
            "unbound legacy owner must not become authorized through parent exit"
        );
        assert!(
            child_kept,
            "owned Job owner must not be dropped when only parent exits"
        );
        assert!(matches!(rejected_host_start, Err(PluginError::PluginBusy)));
        assert_eq!(restarted.unwrap_err(), PluginError::PluginBusy);
        assert!(shutdown_cleared && descendant_stopped);
    }

    #[tokio::test]
    async fn disconnected_owner_retains_both_resources_through_user_stop_until_shutdown() {
        use std::sync::{
            atomic::{AtomicUsize, Ordering},
            Arc,
        };
        struct DropProbe(Arc<AtomicUsize>);
        impl Drop for DropProbe {
            fn drop(&mut self) {
                self.0.fetch_add(1, Ordering::SeqCst);
            }
        }
        let root = tempfile::tempdir().unwrap();
        let manager = PluginManager::open(root.path()).unwrap();
        let drops = Arc::new(AtomicUsize::new(0));
        let owner = manager.clone();
        let owned_drops = drops.clone();
        let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
        let task = tokio::spawn(async move {
            let process = DropProbe(owned_drops.clone());
            let bridge = DropProbe(owned_drops);
            entered_tx.send(()).unwrap();
            let resources = owner
                .retain_uncertain_resources_until_shutdown(process, bridge)
                .await;
            drop(resources);
        });
        entered_rx.await.unwrap();
        manager.rhino_stop.notify_one();
        tokio::task::yield_now().await;
        let before_shutdown = drops.load(Ordering::SeqCst);
        manager.shutdown().await;
        tokio::time::timeout(std::time::Duration::from_secs(1), task)
            .await
            .unwrap()
            .unwrap();
        assert_eq!(
            before_shutdown, 0,
            "user stop or unknown disconnect must not drop owned resources"
        );
        assert_eq!(drops.load(Ordering::SeqCst), 2);
    }

    #[tokio::test]
    async fn rhino_install_replacement_without_authority_has_zero_quiesce_or_native_effects() {
        let root = tempfile::tempdir().unwrap();
        let manager = PluginManager::open(root.path()).unwrap();
        let connector = format!("ci_{}", "3".repeat(32));
        installed_rhino_record(&manager, &connector, &format!("sha256:{}", "a".repeat(64)));
        let result = manager
            .install_package("rhino", None, 1, uuid::Uuid::new_v4())
            .await;
        assert!(matches!(result, Err(PluginError::UnsupportedOperation)));
        assert_eq!(
            manager
                .quiesce_attempts
                .load(std::sync::atomic::Ordering::SeqCst),
            0
        );
        assert!(!manager.rhino_lifecycle.manually_stopped());
        assert!(!root.path().join("downloads").exists());
        assert_eq!(manager.installer.records().unwrap().installations.len(), 1);
    }

    #[tokio::test]
    async fn rhino_uninstall_without_authority_has_zero_quiesce_or_native_effects() {
        let root = tempfile::tempdir().unwrap();
        let manager = PluginManager::open(root.path()).unwrap();
        let connector = format!("ci_{}", "2".repeat(32));
        installed_rhino_record(&manager, &connector, &format!("sha256:{}", "a".repeat(64)));
        manager
            .rhino_session_active
            .store(true, std::sync::atomic::Ordering::Release);
        let result = tokio::time::timeout(
            std::time::Duration::from_millis(50),
            manager.uninstall(&connector, 1, false),
        )
        .await;
        assert!(
            matches!(result, Ok(Err(PluginError::UnsupportedOperation))),
            "missing authority must reject before quiesce: {result:?}"
        );
        assert_eq!(
            manager
                .quiesce_attempts
                .load(std::sync::atomic::Ordering::SeqCst),
            0
        );
        assert!(!manager.rhino_lifecycle.manually_stopped());
        assert!(manager
            .rhino_session_active
            .load(std::sync::atomic::Ordering::Acquire));
        assert_eq!(manager.installer.records().unwrap().installations.len(), 1);
    }

    #[test]
    fn agent_detachment_workspaces_a_non_ready_public_rhino_state() {
        let root = tempfile::tempdir().expect("temporary plugin root");
        let manager = PluginManager::open(root.path()).expect("plugin manager");
        let connector = format!("ci_{}", "1".repeat(32));
        let digest = format!("sha256:{}", "a".repeat(64));
        installed_rhino_record(&manager, &connector, &digest);
        let release = ReleaseIdentityV1 {
            package_id: "rhino".into(),
            version: Version::new(0, 1, 0),
            sha256: digest,
        };
        manager
            .rhino_lifecycle
            .replace_release(Some(release.clone()), InstallationStateV1::Installed)
            .expect("release identity");
        manager
            .rhino_lifecycle
            .update_admission(LifecycleAdmission {
                software: SoftwareStateV1::Compatible,
                installation: InstallationStateV1::Installed,
                agent_credential_available: true,
            })
            .expect("admission");
        manager.rhino_lifecycle.begin_connect().expect("connect");
        manager
            .rhino_lifecycle
            .authenticate_bridge(AuthenticatedBridge {
                release_digest: release.sha256,
                generation: 1,
                port: 54000,
                capability_digest: format!("sha256:{}", "b".repeat(64)),
            })
            .expect("authenticated bridge");
        manager
            .rhino_lifecycle
            .provider_ready(1)
            .expect("provider ready");
        manager
            .packages
            .rhino
            .mark_native_active()
            .expect("native package active");
        manager.runtime.lock().expect("runtime state").insert(
            connector.clone(),
            RuntimeState {
                process_state: "running".into(),
                attachment_state: "waitingAgent".into(),
                generation: 1,
                port: 8765,
                bearer_token: zeroize::Zeroizing::new("test-bearer-token-value".into()),
            },
        );
        let status = |status: &str| RegistryStatus {
            schema_version: 1,
            host_generation: Some(manager.host_generation.clone()),
            revision: 1,
            lease_active: true,
            connectors: vec![ConnectorStatus {
                connector_instance_id: connector.clone(),
                generation: 1,
                status: status.into(),
                in_flight: 0,
            }],
        };
        manager
            .apply_agent_status(status("attached"), 1)
            .expect("Agent attachment");
        let attached = manager.get_legacy("rhino").expect("attached Rhino view");
        assert!(matches!(
            attached.detail,
            PluginDetailV1::Rhino {
                attachment_state: PluginAttachmentStateV1::Attached,
                ready: true,
                ..
            }
        ));

        manager
            .apply_agent_status(status("detached"), 1)
            .expect("Agent detachment");
        let detached = manager.get_legacy("rhino").expect("detached Rhino view");
        assert_eq!(
            manager.rhino_lifecycle.phase(),
            LifecyclePhase::DiscoveringTools
        );
        assert!(matches!(
            detached.detail,
            PluginDetailV1::Rhino {
                attachment_state: PluginAttachmentStateV1::Detached,
                ready: false,
                ..
            }
        ));

        manager
            .apply_agent_status(status("attached"), 1)
            .expect("Agent rediscovery");
        let reattached = manager.get_legacy("rhino").expect("reattached Rhino view");
        assert!(matches!(
            reattached.detail,
            PluginDetailV1::Rhino {
                attachment_state: PluginAttachmentStateV1::Attached,
                ready: true,
                ..
            }
        ));

        let mut expired = status("attached");
        expired.lease_active = false;
        assert!(manager.reconcile_agent_status(expired, 1).is_err());
        let waiting = manager.get_legacy("rhino").expect("waiting Rhino view");
        assert_eq!(
            manager.rhino_lifecycle.phase(),
            LifecyclePhase::DiscoveringTools
        );
        assert!(matches!(
            waiting.detail,
            PluginDetailV1::Rhino {
                attachment_state: PluginAttachmentStateV1::Detached,
                ready: false,
                ..
            }
        ));
    }

    #[tokio::test]
    async fn rhino_mutation_waits_for_listener_owned_runtime_cleanup() {
        let root = tempfile::tempdir().expect("temporary plugin root");
        let manager = PluginManager::open(root.path()).expect("plugin manager");
        let connector = format!("ci_{}", "2".repeat(32));
        manager.runtime.lock().expect("runtime state").insert(
            connector.clone(),
            RuntimeState {
                process_state: "running".into(),
                attachment_state: "attached".into(),
                generation: 7,
                port: 8765,
                bearer_token: zeroize::Zeroizing::new("test-bearer-token-value".into()),
            },
        );
        manager
            .rhino_session_active
            .store(true, std::sync::atomic::Ordering::Release);

        let stopping_manager = std::sync::Arc::clone(&manager);
        let stopping_connector = connector.clone();
        let stopping = tokio::spawn(async move {
            stopping_manager
                .quiesce_rhino_session(&stopping_connector)
                .await
        });
        manager.rhino_stop.notified().await;
        assert!(
            !stopping.is_finished(),
            "mutation must await session teardown"
        );

        manager
            .runtime
            .lock()
            .expect("runtime state")
            .remove(&connector);
        manager
            .rhino_session_active
            .store(false, std::sync::atomic::Ordering::Release);
        manager.rhino_session_changed.notify_one();

        stopping
            .await
            .expect("quiesce task")
            .expect("quiesce succeeds");
    }

    #[tokio::test]
    async fn rhino_mutation_blocks_a_listener_about_to_begin_connect() {
        let root = tempfile::tempdir().expect("temporary plugin root");
        let manager = PluginManager::open(root.path()).expect("plugin manager");
        manager
            .rhino_lifecycle
            .replace_release(
                Some(ReleaseIdentityV1 {
                    package_id: "rhino".into(),
                    version: Version::new(0, 1, 0),
                    sha256: format!("sha256:{}", "a".repeat(64)),
                }),
                InstallationStateV1::Installed,
            )
            .expect("installed release");
        manager
            .rhino_lifecycle
            .update_admission(LifecycleAdmission {
                software: SoftwareStateV1::Compatible,
                installation: InstallationStateV1::Installed,
                agent_credential_available: true,
            })
            .expect("admission");

        manager
            .quiesce_rhino_session("ci_33333333333333333333333333333333")
            .await
            .expect("quiesce idle listener");

        assert!(manager.rhino_lifecycle.begin_connect().is_err());
    }

    #[tokio::test]
    async fn rhino_mutation_fails_closed_when_agent_snapshot_cannot_be_confirmed() {
        let root = tempfile::tempdir().expect("temporary plugin root");
        let manager = PluginManager::open(root.path()).expect("plugin manager");
        let listener = std::net::TcpListener::bind(("127.0.0.1", 0)).expect("reserve port");
        let port = listener.local_addr().expect("reserved address").port();
        drop(listener);

        let client = AgentPluginClient::new(&format!("http://127.0.0.1:{port}"), "a".repeat(32))
            .expect("loopback Agent client");
        *manager.agent.write().await = Some(std::sync::Arc::new(client));

        let result = manager
            .quiesce_rhino_session("ci_44444444444444444444444444444444")
            .await;

        assert!(matches!(result, Err(PluginError::AgentUnavailable)));
    }
}

#[cfg(test)]
use crate::plugins::host as transaction_host;
#[cfg(test)]
#[path = "../../tests/fixtures/plugins/transactions.rs"]
pub(super) mod generic_transaction_fixtures;

#[cfg(test)]
mod generic_package_transaction_tests {
    include!("manager_installed_tests.rs");

    use super::*;
    use crate::plugins::host::{
        marketplace::{
            marketplace_signing_bytes, MarketplaceClient, OfficialSourceV1, MARKET_PATH,
            OFFICIAL_REPOSITORY, SNAPSHOT_PATH,
        },
        trust::{canonical_bytes, sha256, PublisherScope},
        types::{SignedMarketplaceV1, StableViewFileV1, StableViewInventoryV1},
    };
    use ed25519_dalek::{Signer, SigningKey};
    use std::{
        collections::BTreeSet,
        io::{Cursor, Read},
    };

    fn fixture_trust() -> PublisherTrust {
        PublisherTrust::with_scopes(
            [(
                "fixture".into(),
                SigningKey::from_bytes(&[9; 32]).verifying_key().to_bytes(),
            )],
            [(
                "fixture".into(),
                PublisherScope {
                    repository_identity: OFFICIAL_REPOSITORY.into(),
                    release_packages: BTreeSet::from(["fixture-engineering".into()]),
                    marketplace_packages: BTreeSet::from(["fixture-engineering".into()]),
                },
            )],
        )
    }

    fn market_files(
        receipt: crate::plugins::host::catalog::SignedReleaseV1,
        bytes: &[u8],
        sequence: u64,
        tombstones: Vec<crate::plugins::host::catalog::SignedReleaseV1>,
    ) -> BTreeMap<String, Vec<u8>> {
        let package_id = receipt.release.package_id.as_str().to_owned();
        let key = SigningKey::from_bytes(&[9; 32]);
        let mut portable = BTreeMap::new();
        let mut zip = zip::ZipArchive::new(Cursor::new(bytes)).unwrap();
        let mut paths: Vec<String> = [
            "plugin.json",
            "README.md",
            "configuration.schema.json",
            "tool-preview.json",
        ]
        .into_iter()
        .map(str::to_owned)
        .collect();
        paths.extend(
            zip.file_names()
                .filter(|path| path.starts_with("skills/") && path.ends_with("/SKILL.md"))
                .map(str::to_owned),
        );
        for path in paths {
            let mut file = zip.by_name(&path).unwrap();
            let mut value = Vec::new();
            file.read_to_end(&mut value).unwrap();
            portable.insert(path, value);
        }
        let raw=canonical_bytes(&serde_json::json!({"name":"team-stable","interface":{"displayName":"Official stable plugins"},"plugins":[{"name":package_id.clone(),"source":{"source":"local","path":format!("./published/{package_id}")},"policy":{"installation":"AVAILABLE","authentication":"ON_USE"},"category":"Engineering Design"}]})).unwrap();
        let view = StableViewInventoryV1 {
            package_id: package_id.clone(),
            source_path: format!("./published/{package_id}"),
            files: portable
                .iter()
                .map(|(path, value)| StableViewFileV1 {
                    path: path.clone(),
                    byte_length: value.len() as u64,
                    sha256: sha256(value),
                })
                .collect(),
        };
        let mut envelope = SignedMarketplaceV1 {
            marketplace_schema_version: 1,
            repository_identity: OFFICIAL_REPOSITORY.into(),
            sequence,
            marketplace_sha256: sha256(&raw),
            releases: std::iter::once(receipt).chain(tombstones).collect(),
            views: vec![view],
            publisher_key_id: "fixture".into(),
            not_before: 1,
            expires_at: 9999,
            signature: String::new(),
        };
        envelope.signature = key
            .sign(&marketplace_signing_bytes(&envelope).unwrap())
            .to_bytes()
            .iter()
            .map(|b| format!("{b:02x}"))
            .collect();
        let mut files: BTreeMap<_, _> = portable
            .into_iter()
            .map(|(path, value)| (format!("published/{package_id}/{path}"), value))
            .collect();
        files.insert(MARKET_PATH.into(), raw);
        files.insert(SNAPSHOT_PATH.into(), canonical_bytes(&envelope).unwrap());
        files
    }

    type ManagerFixture = (
        tempfile::TempDir,
        Arc<PluginManager>,
        crate::plugins::host::trust::VerifiedRelease,
        Vec<u8>,
        Vec<u8>,
    );

    fn setup(native: bool) -> ManagerFixture {
        setup_package(native, "fixture-engineering", false)
    }

    fn installed_toggle_fixture() -> (tempfile::TempDir, Arc<PluginManager>) {
        let (directory, manager, verified, bytes, root) = setup(false);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "6".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        (directory, manager)
    }

    fn installed_configuration_fixture() -> (tempfile::TempDir, Arc<PluginManager>) {
        let schema = serde_json::json!({"type":"object","additionalProperties":false,
            "properties":{"units":{"type":"string"}}});
        let (verified, bytes, root, _trust, receipt) =
            super::generic_transaction_fixtures::signed_package_with_configuration(
                false,
                false,
                "fixture-engineering",
                false,
                "0.1.0",
                Some(serde_json::to_vec(&schema).unwrap()),
            );
        let directory = tempfile::tempdir().unwrap();
        let mut market = MarketplaceClient::open(directory.path(), fixture_trust()).unwrap();
        market
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"1".repeat(40),
                market_files(receipt, &bytes, 1, vec![]),
                10,
            )
            .unwrap();
        let manager = PluginManager::open_with_market(directory.path(), market).unwrap();
        manager.final_install_clock.store(10, Ordering::Release);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "6".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        (directory, manager)
    }

    #[tokio::test]
    async fn configuration_save_reports_publication_failure_and_retains_desired_values() {
        let (_directory, manager) = installed_configuration_fixture();
        let result = manager
            .set_configuration(super::super::commands::SetPluginConfigurationRequestV1 {
                package_id: "fixture-engineering".into(),
                expected_revision: 2,
                request_id: uuid::Uuid::new_v4(),
                values: serde_json::json!({"units":"mm"}),
            })
            .await;
        assert_eq!(result.unwrap_err(), PluginError::AgentUnavailable);
        let desired = manager.get_configuration("fixture-engineering").unwrap();
        assert_eq!(desired.values, serde_json::json!({"units":"mm"}));
        assert_eq!(desired.revision, 1);
        assert!(desired.pending_apply);
        assert_eq!(manager.published_revision.load(Ordering::Acquire), 0);
    }

    #[tokio::test]
    async fn configuration_save_waits_for_agent_ack_and_publishes_latest_ordinary_values() {
        let (_directory, manager) = installed_configuration_fixture();
        let received = Arc::new(tokio::sync::Notify::new());
        let release = Arc::new(tokio::sync::Notify::new());
        let (captured, server) = super::process_test_fixture::agent_with_publication_gate(
            &manager,
            "busy",
            true,
            false,
            false,
            Some((received.clone(), release.clone())),
        )
        .await;
        let operator = manager.clone();
        let mut operation = tokio::spawn(async move {
            operator
                .set_configuration(super::super::commands::SetPluginConfigurationRequestV1 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: 2,
                    request_id: uuid::Uuid::new_v4(),
                    values: serde_json::json!({"units":"mm"}),
                })
                .await
        });
        tokio::time::timeout(std::time::Duration::from_secs(5), async {
            tokio::select! {
                _ = received.notified() => {},
                _ = &mut operation => panic!("configuration save returned before authoritative Agent ACK"),
            }
        }).await.unwrap();
        assert!(!operation.is_finished());
        let publication = captured
            .lock()
            .unwrap()
            .iter()
            .find_map(|request| request.get("publication").cloned())
            .unwrap();
        assert_eq!(
            publication["configuration"]["values"],
            serde_json::json!({"units":"mm"})
        );
        assert_eq!(publication["configuration"]["revision"], 1);
        assert_eq!(
            captured.lock().unwrap().last().unwrap()["installations"][0]["resource"]
                ["configurationRevision"],
            1
        );
        assert_eq!(manager.published_revision.load(Ordering::Acquire), 0);
        release.notify_one();
        operation.await.unwrap().unwrap();
        assert!(manager.published_revision.load(Ordering::Acquire) > 0);
        assert_eq!(
            manager
                .get_configuration("fixture-engineering")
                .unwrap()
                .values,
            serde_json::json!({"units":"mm"})
        );
        server.abort();
    }

    #[tokio::test]
    async fn configuration_save_retains_desired_values_when_agent_ack_is_lost() {
        let (_directory, manager) = installed_configuration_fixture();
        let received = Arc::new(tokio::sync::Notify::new());
        let release = Arc::new(tokio::sync::Notify::new());
        let (_, server) = super::process_test_fixture::agent_with_publication_gate(
            &manager,
            "busy",
            true,
            false,
            false,
            Some((received.clone(), release)),
        )
        .await;
        let operator = manager.clone();
        let operation = tokio::spawn(async move {
            operator
                .set_configuration(super::super::commands::SetPluginConfigurationRequestV1 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: 2,
                    request_id: uuid::Uuid::new_v4(),
                    values: serde_json::json!({"units":"mm"}),
                })
                .await
        });
        tokio::time::timeout(std::time::Duration::from_secs(5), received.notified())
            .await
            .unwrap();
        assert!(!operation.is_finished());
        server.abort();
        let _ = server.await;
        assert_eq!(
            operation.await.unwrap().unwrap_err(),
            PluginError::AgentUnavailable
        );
        let desired = manager.get_configuration("fixture-engineering").unwrap();
        assert_eq!(desired.values, serde_json::json!({"units":"mm"}));
        assert_eq!(desired.revision, 1);
        assert!(desired.pending_apply);
        assert_eq!(manager.published_revision.load(Ordering::Acquire), 0);
    }

    #[tokio::test]
    async fn skill_toggle_reports_publication_failure_without_rolling_back_desired_fact() {
        let (_directory, manager) = installed_toggle_fixture();
        let result = manager
            .set_enabled(super::super::commands::SetPluginEnabledRequestV1 {
                package_id: "fixture-engineering".into(),
                expected_revision: 2,
                request_id: uuid::Uuid::new_v4(),
                enabled: false,
            })
            .await;
        assert_eq!(result.unwrap_err(), PluginError::AgentUnavailable);
        assert!(!manager.installer.package_records().unwrap()[0].enabled);
    }

    #[tokio::test]
    async fn skill_toggle_waits_for_agent_ack_before_reporting_success() {
        let (_directory, manager) = installed_toggle_fixture();
        let received = Arc::new(tokio::sync::Notify::new());
        let release = Arc::new(tokio::sync::Notify::new());
        let (captured, server) = super::process_test_fixture::agent_with_publication_gate(
            &manager,
            "busy",
            true,
            false,
            false,
            Some((received.clone(), release.clone())),
        )
        .await;
        let before = manager.installer.package_records().unwrap().remove(0);
        let operator = manager.clone();
        let operation = tokio::spawn(async move {
            operator
                .set_enabled(super::super::commands::SetPluginEnabledRequestV1 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: 2,
                    request_id: uuid::Uuid::new_v4(),
                    enabled: false,
                })
                .await
        });
        tokio::time::timeout(std::time::Duration::from_secs(5), received.notified())
            .await
            .unwrap();
        assert!(
            !operation.is_finished(),
            "disable cannot report success before authoritative Agent ACK"
        );
        assert_eq!(
            captured.lock().unwrap().last().unwrap()["installations"][0]["enabled"],
            false
        );
        release.notify_one();
        assert!(!operation.await.unwrap().unwrap().enabled);
        let after = manager.installer.package_records().unwrap().remove(0);
        assert_eq!(after.generation, before.generation);
        assert_eq!(after.release, before.release);
        assert!(manager.package_maintenance.lock().unwrap().is_empty());
        server.abort();
    }

    fn install_independent_fixture_skill(
        skills: &crate::skills::manager::SkillManager,
        root: &Path,
    ) {
        let folder = root.join("local/fixture");
        std::fs::create_dir_all(&folder).unwrap();
        std::fs::write(folder.join("SKILL.md"), b"---\nname: fixture\ndescription: Independent imported skill\n---\n\nINDEPENDENT_IMPORTED_BODY\n").unwrap();
        let pending = skills.import_local(&folder).unwrap();
        let installed = skills
            .install(
                &pending.entry.id,
                &pending.entry.digest,
                Some(&pending.token),
            )
            .unwrap();
        skills
            .confirm_local_trust(&installed.id, &installed.digest, installed.revision)
            .unwrap();
    }

    #[tokio::test]
    async fn signed_plugin_skills_publish_to_real_agent_handler_and_reject_misbound_bytes() {
        use crate::skills::{agent_connection::AgentSkillClient, manager::SkillManager};
        use base64::Engine as _;
        let (directory, manager, verified, bytes, root) =
            setup_package_with_skill(false, "fixture-engineering", false, true);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "5".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let skills = Arc::new(
            SkillManager::new(
                Path::new(env!("CARGO_MANIFEST_DIR")).join("resources/skills"),
                directory.path().join("independent-skills"),
            )
            .unwrap(),
        );
        install_independent_fixture_skill(&skills, directory.path());
        skills.bind_plugins(&manager).unwrap();
        manager.bind_skills(&skills).unwrap();
        let (mut child, stdin, endpoint) =
            super::process_test_fixture::live_control_agent_endpoint(&manager).await;
        let client = AgentSkillClient::new(
            &endpoint,
            "host-live-control-fixture-0123456789abcdef".into(),
        )
        .unwrap();
        skills
            .synchronize_bootstrap(client.clone())
            .await
            .expect("production skill route accepts imported-only bootstrap");
        manager.publish_snapshot().await.expect(
            "accepted real plugin inventory refreshes merged skills through the same route",
        );
        let snapshot = skills.host_snapshot().unwrap();
        assert_eq!(snapshot.skills.len(), 2);
        assert_eq!(snapshot.skills[0].id.as_str(), "fixture");
        let plugin = &snapshot.skills[1];
        let ack = client.publish(&snapshot).await.unwrap();
        assert_eq!(ack.host_revision.unwrap() as u64, snapshot.revision);
        assert_eq!(ack.skills[1].digest.as_str(), plugin.digest.as_str());
        let metadata = serde_json::to_value(plugin).unwrap();
        assert_eq!(
            metadata["sourceIdentity"]["pluginIdentity"]["sourceIdentity"],
            OFFICIAL_REPOSITORY
        );
        let mut bad_identity = serde_json::to_value(&snapshot).unwrap();
        bad_identity["revision"] = serde_json::json!(snapshot.revision + 1);
        bad_identity["skills"][1]["sourceIdentity"]["sourceId"] = serde_json::json!("plugin-wrong");
        let bad_identity = serde_json::from_value(bad_identity).unwrap();
        assert_eq!(
            client.publish(&bad_identity).await.unwrap_err().category,
            "invalidRequest"
        );
        let mut bad_bytes = serde_json::to_value(&snapshot).unwrap();
        bad_bytes["revision"] = serde_json::json!(snapshot.revision + 1);
        bad_bytes["skills"][1]["files"][0]["contentBase64"] =
            serde_json::json!(base64::engine::general_purpose::STANDARD.encode(b"tampered"));
        let bad_bytes = serde_json::from_value(bad_bytes).unwrap();
        assert_eq!(
            client.publish(&bad_bytes).await.unwrap_err().category,
            "digestMismatch"
        );
        manager
            .set_enabled(super::super::commands::SetPluginEnabledRequestV1 {
                package_id: "fixture-engineering".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
                enabled: false,
            })
            .await
            .unwrap();
        let disabled = skills.host_snapshot().unwrap();
        assert_eq!(disabled.skills.len(), 1);
        assert_eq!(
            serde_json::to_value(&disabled.skills[0]).unwrap(),
            serde_json::to_value(&snapshot.skills[0]).unwrap()
        );
        assert_eq!(client.publish(&disabled).await.unwrap().skills.len(), 1);
        drop(stdin);
        tokio::time::timeout(std::time::Duration::from_secs(8), child.wait())
            .await
            .unwrap()
            .unwrap();
    }

    #[tokio::test]
    async fn merged_skill_snapshot_tracks_published_plugin_enable_and_preserves_import() {
        let (directory, manager, verified, bytes, root) = setup(false);
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        let skills = Arc::new(
            crate::skills::manager::SkillManager::new(
                Path::new(env!("CARGO_MANIFEST_DIR")).join("resources/skills"),
                directory.path().join("independent-skills"),
            )
            .unwrap(),
        );
        install_independent_fixture_skill(&skills, directory.path());
        skills.bind_plugins(&manager).unwrap();
        let bootstrap = skills.host_snapshot().unwrap();
        assert_eq!(
            bootstrap.skills.len(),
            1,
            "unpublished plugins are not available at bootstrap"
        );
        manager.published_revision.store(1, Ordering::Release);
        let merged = skills.host_snapshot().unwrap();
        assert_eq!(
            merged.skills.len(),
            2,
            "published signed installed plugin is merged"
        );
        let plugin = serde_json::to_value(&merged.skills[1]).unwrap();
        assert_eq!(plugin["source"], "plugin");
        assert_eq!(
            plugin["sourceIdentity"]["pluginIdentity"]["sourceIdentity"],
            OFFICIAL_REPOSITORY
        );
        assert_eq!(plugin["sourceIdentity"]["packageVersion"], "0.1.0");
        assert_eq!(plugin["sourceIdentity"]["contentDigest"], plugin["digest"]);
        assert!(merged.revision > bootstrap.revision);
        assert_eq!(skills.host_snapshot().unwrap().revision, merged.revision);
        let bootstrap_again = skills.bootstrap_snapshot().unwrap();
        assert_eq!(
            bootstrap_again.skills.len(),
            1,
            "new Agent bootstrap must not borrow old Agent publication"
        );
        manager
            .installer
            .set_package_enabled(
                "fixture-engineering",
                manager.installer.records().unwrap().revision,
                false,
                &*manager.market,
            )
            .unwrap();
        let disabled = skills.host_snapshot().unwrap();
        assert_eq!(disabled.skills.len(), 1);
        assert_eq!(
            serde_json::to_value(&disabled.skills[0]).unwrap(),
            serde_json::to_value(&bootstrap.skills[0]).unwrap()
        );
        assert!(disabled.revision > merged.revision);
    }

    #[tokio::test]
    async fn skill_source_disable_only_changes_enabled_fact_without_resource_maintenance() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        let before = manager.installer.package_records().unwrap().remove(0);
        let config = manager
            .installer
            .configuration("fixture-engineering")
            .unwrap();
        let revision = manager.installer.records().unwrap().revision;
        let (_, server) = super::process_test_fixture::agent(&manager).await;
        let disabled = manager
            .set_enabled(super::super::commands::SetPluginEnabledRequestV1 {
                package_id: "fixture-engineering".into(),
                expected_revision: revision,
                request_id: uuid::Uuid::new_v4(),
                enabled: false,
            })
            .await
            .unwrap();
        assert!(!disabled.enabled);
        let after = manager.installer.package_records().unwrap().remove(0);
        assert_eq!(after.release, before.release);
        assert_eq!(after.generation, before.generation);
        assert_eq!(after.secret_revision, before.secret_revision);
        assert_eq!(
            serde_json::to_value(
                manager
                    .installer
                    .configuration("fixture-engineering")
                    .unwrap()
            )
            .unwrap(),
            serde_json::to_value(config).unwrap()
        );
        assert!(manager.package_maintenance.lock().unwrap().is_empty());
        assert!(manager
            .installer
            .package_skill_files(&after, &*manager.market)
            .unwrap()
            .is_empty());
        let enabled = manager
            .set_enabled(super::super::commands::SetPluginEnabledRequestV1 {
                package_id: "fixture-engineering".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
                enabled: true,
            })
            .await
            .unwrap();
        assert!(enabled.enabled && !enabled.engineering_ready && !enabled.mcp_ready);
        assert_eq!(
            manager.installer.package_records().unwrap()[0].generation,
            before.generation
        );
        assert!(manager.package_maintenance.lock().unwrap().is_empty());
        assert_eq!(
            manager
                .set_enabled(super::super::commands::SetPluginEnabledRequestV1 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: revision,
                    request_id: uuid::Uuid::new_v4(),
                    enabled: false,
                })
                .await
                .unwrap_err(),
            PluginError::RevisionConflict
        );
        server.abort();
    }

    #[tokio::test]
    async fn t16_uninstall_prepare_failure_keeps_lost_compensation_owner() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        let installed = manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let request_id = uuid::Uuid::new_v4();
        manager
            .installer
            .prepare_package_uninstall("fixture-engineering", 2, request_id, &*manager.market)
            .unwrap();
        manager
            .save_configuration("fixture-engineering", 2, serde_json::json!({}))
            .unwrap();
        let revision = manager.installer.records().unwrap().revision;
        let (_, server) = super::process_test_fixture::agent_with_maintenance_faults(
            &manager, "granted", true, false, true,
        )
        .await;
        let request = || super::super::commands::UninstallPluginRequestV2 {
            package_id: "fixture-engineering".into(),
            expected_revision: revision,
            request_id,
        };
        assert_eq!(
            manager.uninstall_generic(request()).await.unwrap_err(),
            PluginError::AgentUnavailable
        );
        assert!(
            manager
                .package_maintenance
                .lock()
                .unwrap()
                .contains_key(&request_id.to_string()),
            "unknown compensation must retain the original grant"
        );
        let retried = manager.uninstall_generic(request()).await;
        server.abort();
        assert_eq!(retried.unwrap_err(), PluginError::RevisionConflict);
        assert!(manager.package_maintenance.lock().unwrap().is_empty());
        assert_eq!(manager.installer.records().unwrap().revision, revision);
        assert!(manager
            .installer
            .package_path(&installed.release)
            .unwrap()
            .is_dir());
    }

    #[tokio::test]
    async fn t16_lost_agent_before_asset_commit_preserves_installed_package() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        let installed = manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let (_requests, server) =
            super::process_test_fixture::agent_with_maintenance_capture(&manager, "granted", true)
                .await;
        let operation = uuid::Uuid::new_v4();
        let grant = manager
            .acquire_resource_maintenance("fixture-engineering", operation, "uninstall")
            .await
            .unwrap();
        manager
            .installer
            .prepare_package_uninstall("fixture-engineering", 2, operation, &*manager.market)
            .unwrap();
        let queued = manager
            .create_package_removal(&installed, PluginOperationKindV2::Uninstall, 2, operation)
            .unwrap();
        manager
            .package_maintenance
            .lock()
            .unwrap()
            .insert(queued.operation_id.clone(), grant);
        *manager.agent.write().await = None;
        let result = manager.run_package_uninstall(&queued.operation_id).await;
        server.abort();
        assert_eq!(result.err(), Some(PluginError::AgentUnavailable));
        assert_eq!(
            manager.installer.package_records().unwrap().len(),
            1,
            "a cached permit is insufficient after its Agent disappears"
        );
        assert!(manager
            .installer
            .package_path(&installed.release)
            .unwrap()
            .is_dir());
        assert_eq!(manager.installer.records().unwrap().revision, 2);
    }

    #[tokio::test]
    async fn t16_uninstall_settles_real_agent_owner_and_keeps_configuration() {
        t16_uninstall_fixture(false).await;
    }

    #[tokio::test]
    async fn t16_purge_after_real_uninstall_settlement_clears_only_retained_configuration() {
        t16_uninstall_fixture(true).await;
    }

    async fn t16_uninstall_fixture(purge: bool) {
        let (_directory, manager, verified, bytes, root) = setup(false);
        let connector = format!("ci_{}", uuid::Uuid::new_v4().simple());
        let installed = manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &connector,
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        manager
            .save_configuration("fixture-engineering", 2, serde_json::json!({}))
            .unwrap();
        let configuration = canonical_bytes(
            &manager
                .installer
                .configuration("fixture-engineering")
                .unwrap(),
        )
        .unwrap();
        let directory = manager.installer.package_path(&installed.release).unwrap();
        let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
        let request_id = uuid::Uuid::new_v4();
        let operation = manager
            .uninstall_generic(super::super::commands::UninstallPluginRequestV2 {
                package_id: "fixture-engineering".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id,
            })
            .await
            .unwrap();
        let terminal = tokio::time::timeout(std::time::Duration::from_secs(20), async {
            loop {
                let current = manager.operations.get(&operation.operation_id).unwrap();
                if matches!(
                    current.state,
                    PluginOperationStateV2::Succeeded | PluginOperationStateV2::Failed
                ) {
                    break current;
                }
                tokio::time::sleep(std::time::Duration::from_millis(10)).await;
            }
        })
        .await
        .unwrap();
        assert_eq!(
            terminal.state,
            PluginOperationStateV2::Succeeded,
            "{:?}",
            terminal.error
        );
        assert!(!directory.exists());
        assert!(manager.installer.package_records().unwrap().is_empty());
        assert_eq!(
            canonical_bytes(
                &manager
                    .installer
                    .configuration("fixture-engineering")
                    .unwrap()
            )
            .unwrap(),
            configuration
        );
        assert!(manager.package_maintenance.lock().unwrap().is_empty());
        assert!(manager
            .installer
            .retained_package_uninstall("fixture-engineering", &*manager.market)
            .unwrap()
            .unwrap()
            .maintenance_acknowledged());
        if purge {
            let operation = manager
                .purge_generic(super::super::commands::PurgePluginRequestV1 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: manager.installer.records().unwrap().revision,
                    request_id: uuid::Uuid::new_v4(),
                })
                .await;
            // Reap our own HTTP fixture even when the entry-point assertion fails.
            if let Ok(operation) = &operation {
                tokio::time::timeout(std::time::Duration::from_secs(20), async {
                    loop {
                        let current = manager.operations.get(&operation.operation_id).unwrap();
                        if !matches!(
                            current.state,
                            PluginOperationStateV2::Queued | PluginOperationStateV2::Running
                        ) {
                            return current;
                        }
                        tokio::time::sleep(std::time::Duration::from_millis(10)).await;
                    }
                })
                .await
                .unwrap();
            }
            drop(stdin);
            child.wait().await.unwrap();
            let operation = operation.unwrap();
            let terminal = manager.operations.get(&operation.operation_id).unwrap();
            assert_eq!(
                terminal.state,
                PluginOperationStateV2::Succeeded,
                "{:?}",
                terminal.error
            );
            let configuration = manager
                .installer
                .configuration("fixture-engineering")
                .unwrap();
            assert_eq!(configuration.revision, 0);
            assert!(configuration.slots.is_empty());
            assert!(manager
                .installer
                .retained_package_uninstall("fixture-engineering", &*manager.market)
                .unwrap()
                .unwrap()
                .purge_completed());
        } else {
            drop(stdin);
            child.wait().await.unwrap();
        }
    }

    #[tokio::test]
    async fn t16_lost_begin_reply_retains_exact_request_before_any_queue_or_side_effect() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let (requests, server) = super::process_test_fixture::agent_with_maintenance_fault(
            &manager, "granted", true, true,
        )
        .await;
        let revision = manager.installer.records().unwrap().revision;
        let request_id = uuid::Uuid::new_v4();
        let request = || super::super::commands::UninstallPluginRequestV2 {
            package_id: "fixture-engineering".into(),
            expected_revision: revision,
            request_id,
        };
        assert_eq!(
            manager.uninstall_generic(request()).await.unwrap_err(),
            PluginError::AgentUnavailable
        );
        assert!(manager.operations.get(&request_id.to_string()).is_err());
        assert_eq!(manager.installer.package_records().unwrap().len(), 1);
        let retried = manager.uninstall_generic(request()).await;
        if let Ok(operation) = &retried {
            tokio::time::timeout(std::time::Duration::from_secs(10), async {
                loop {
                    let state = manager
                        .operations
                        .get(&operation.operation_id)
                        .unwrap()
                        .state;
                    if !matches!(
                        state,
                        PluginOperationStateV2::Queued | PluginOperationStateV2::Running
                    ) {
                        break;
                    }
                    tokio::time::sleep(std::time::Duration::from_millis(10)).await;
                }
            })
            .await
            .unwrap();
        }
        server.abort();
        let operation = retried.unwrap();
        assert_eq!(
            manager
                .operations
                .get(&operation.operation_id)
                .unwrap()
                .state,
            PluginOperationStateV2::Succeeded
        );
        let recorded = requests.lock().unwrap();
        let maintenance: Vec<_> = recorded
            .iter()
            .filter_map(|row| row.get("maintenance"))
            .filter(|request| request.get("observed").is_none())
            .collect();
        assert_eq!(
            maintenance.len(),
            3,
            "lost reply, exact retry, and pre-delete live-owner confirmation"
        );
        assert!(
            maintenance.windows(2).all(|pair| pair[0] == pair[1]),
            "every retry must use the original Agent revision and resource"
        );
    }

    type NativeManagerFixture = (
        tempfile::TempDir,
        Arc<PluginManager>,
        super::super::host::trust::VerifiedRelease,
        Vec<u8>,
        Vec<u8>,
        Arc<NativeYakFixture>,
    );

    // Signed synthetic Rhino bytes exercise the real installer/routine, never a real SDK.
    fn setup_rhino_native() -> NativeManagerFixture {
        setup_rhino_native_version("0.1.0")
    }

    fn setup_rhino_native_version(version: &str) -> NativeManagerFixture {
        use std::io::Write;
        let (_, archive, _, _, mut receipt) = super::generic_transaction_fixtures::signed_package(
            false, true, "rhino", false, version,
        );
        let mut zip = zip::ZipArchive::new(Cursor::new(archive)).unwrap();
        let mut files = BTreeMap::new();
        for index in 0..zip.len() {
            let mut file = zip.by_index(index).unwrap();
            let mut bytes = Vec::new();
            file.read_to_end(&mut bytes).unwrap();
            files.insert(file.name().to_owned(), bytes);
        }
        let mut root: serde_json::Value = serde_json::from_slice(&files["plugin.json"]).unwrap();
        let native = &mut root["extensions"]["io.github.xiaoyugan666.native"];
        native["components"][1]["id"] = serde_json::json!("rhino-mcp-bridge");
        native["module"] = serde_json::json!("rhino_mcp.managed_bootstrap");
        native["adapter"] = serde_json::json!({"distribution":"rhino-common","version":"8.17.0"});
        native["native"]["version"] = serde_json::json!(version);
        native["native"]["packageId"] = serde_json::json!("rhino-mcp-bridge");
        native["native"]["relativePath"] =
            serde_json::json!(format!("native/rhino-mcp-bridge-{version}-rh8-win.yak"));
        native["native"]["pluginId"] = serde_json::json!("74a1e8f4-1134-4686-a3e5-ee8bf393dec9");
        native["native"]["capabilityDigest"] = serde_json::json!(sha256(b"synthetic-capability"));
        let mut release = serde_json::to_value(&receipt.release).unwrap();
        for field in ["module", "adapter", "components", "native"] {
            release[field] = native[field].clone();
        }
        release["artifactVariantId"] = serde_json::json!("windows-x86_64-rhino-8");
        let root = canonical_bytes(&root).unwrap();
        release["native"]["version"] = serde_json::json!(version);
        files.insert("plugin.json".into(), root.clone());
        let yak = files.remove("native/fixture-bridge.yak").unwrap();
        files.insert(
            format!("native/rhino-mcp-bridge-{version}-rh8-win.yak"),
            yak,
        );
        files.remove("files.json");
        files.remove("release.json");
        let inventory = canonical_bytes(&serde_json::json!({"schemaVersion":1,"files":files.iter().map(|(path,bytes)|serde_json::json!({"path":path,"byteLength":bytes.len(),"sha256":sha256(bytes)})).collect::<Vec<_>>()})).unwrap();
        release["filesDigest"] = serde_json::json!(sha256(&inventory));
        receipt.release = serde_json::from_value(release).unwrap();
        files.insert("files.json".into(), inventory);
        files.insert(
            "release.json".into(),
            canonical_bytes(&receipt.release).unwrap(),
        );
        let mut archive = zip::ZipWriter::new(Cursor::new(Vec::new()));
        for (path, bytes) in files {
            archive
                .start_file(path, zip::write::SimpleFileOptions::default())
                .unwrap();
            archive.write_all(&bytes).unwrap();
        }
        let bytes = archive.finish().unwrap().into_inner();
        receipt.archive.sha256 = sha256(&bytes);
        receipt.archive.byte_length = bytes.len() as u64;
        let key = SigningKey::from_bytes(&[9; 32]);
        receipt.signature = key
            .sign(&receipt.signing_bytes().unwrap())
            .to_bytes()
            .iter()
            .map(|b| format!("{b:02x}"))
            .collect();
        let trust = PublisherTrust::with_scopes(
            [("fixture".into(), key.verifying_key().to_bytes())],
            [(
                "fixture".into(),
                PublisherScope {
                    repository_identity: OFFICIAL_REPOSITORY.into(),
                    release_packages: BTreeSet::from(["rhino".into()]),
                    marketplace_packages: BTreeSet::from(["rhino".into()]),
                },
            )],
        );
        let verified = trust.verify(&receipt, 10, None).unwrap();
        let directory = tempfile::tempdir().unwrap();
        let mut market = MarketplaceClient::open(directory.path(), trust).unwrap();
        market
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"1".repeat(40),
                market_files(receipt, &bytes, 1, vec![]),
                10,
            )
            .unwrap();
        let mut manager = PluginManager::open_with_market(directory.path(), market).unwrap();
        manager.final_install_clock.store(10, Ordering::Release);
        let runner = Arc::new(NativeYakFixture::default());
        let package = super::super::rhino::Package::with_runner(
            manager.installer.clone(),
            &directory.path().join("rhino-native-state"),
            runner.clone(),
            [4; 32],
        )
        .unwrap();
        *package.software_evidence.lock().unwrap() = Some(vec![]);
        Arc::get_mut(&mut manager).unwrap().packages.rhino = Arc::new(package);
        (directory, manager, verified, bytes, root, runner)
    }

    #[derive(Default)]
    struct NativeYakFixture {
        applied: AtomicBool,
        pause_after_install: AtomicBool,
        installs: AtomicU64,
        uninstalls: AtomicU64,
        uninstall_failure: AtomicU64,
        lists: AtomicU64,
        fail_observation: AtomicBool,
        conflict: AtomicBool,
        upgraded: AtomicBool,
    }
    impl super::super::rhino::yak::YakProcessRunner for NativeYakFixture {
        fn run(
            &self,
            command: super::super::rhino::yak::YakCommand,
        ) -> Result<super::super::rhino::yak::YakOutput, PluginError> {
            assert!(!command.use_shell);
            match command.arguments.first().map(String::as_str) {
                Some("install") => {
                    self.installs.fetch_add(1, Ordering::SeqCst);
                    self.applied.store(true, Ordering::SeqCst);
                    self.upgraded
                        .store(command.arguments[1].contains("-0.2.0-"), Ordering::SeqCst);
                    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(5);
                    while self.pause_after_install.load(Ordering::SeqCst) {
                        if std::time::Instant::now() >= deadline {
                            return Err(PluginError::ProviderStartFailed);
                        }
                        std::thread::sleep(std::time::Duration::from_millis(1));
                    }
                }
                Some("list") => {
                    self.lists.fetch_add(1, Ordering::SeqCst);
                    if self.applied.load(Ordering::SeqCst)
                        && self.fail_observation.swap(false, Ordering::SeqCst)
                    {
                        return Err(PluginError::ResultUnknown);
                    }
                }
                Some("uninstall") => {
                    self.uninstalls.fetch_add(1, Ordering::SeqCst);
                    let failure = self.uninstall_failure.load(Ordering::SeqCst);
                    if failure != 2 {
                        self.applied.store(false, Ordering::SeqCst);
                    }
                    if failure != 0 {
                        return Err(PluginError::StorageUnavailable);
                    }
                }
                _ => panic!("unexpected native mutation"),
            }
            Ok(super::super::rhino::yak::YakOutput {
                stdout: if command.arguments == ["list"] {
                    if self.conflict.load(Ordering::SeqCst) || self.upgraded.load(Ordering::SeqCst)
                    {
                        b"Package directory: C:\\fixture\\packages\\8.0\nrhino-mcp-bridge (0.2.0)\n"
                            .to_vec()
                    } else if self.applied.load(Ordering::SeqCst) {
                        b"Package directory: C:\\fixture\\packages\\8.0\nrhino-mcp-bridge (0.1.0)\n"
                            .to_vec()
                    } else {
                        b"Package directory: C:\\fixture\\packages\\8.0\n".to_vec()
                    }
                } else {
                    vec![]
                },
            })
        }
    }

    fn show_rhino_software(directory: &tempfile::TempDir, manager: &PluginManager) {
        let system = directory.path().join("Rhino 8/System");
        std::fs::create_dir_all(&system).unwrap();
        std::fs::write(
            system.join("Rhino.exe"),
            b"controlled evidence, never executable",
        )
        .unwrap();
        std::fs::write(
            system.join("Yak.exe"),
            b"controlled evidence, never executable",
        )
        .unwrap();
        *manager.packages.rhino.software_evidence.lock().unwrap() =
            Some(vec![super::super::rhino::software::SoftwareEvidence {
                registry_identity: "local-machine/64/McNeel/Rhinoceros/8.0/Install".into(),
                install_path: system.parent().unwrap().to_path_buf(),
                system_path: system.clone(),
                rhino_executable: Some(system.join("Rhino.exe")),
                yak_executable: Some(system.join("Yak.exe")),
                file_version: "8.26.25349.19001".into(),
                architecture: "x86_64".into(),
                executable_digest: sha256(b"controlled evidence, never executable"),
                executable_is_regular_file: true,
                executable_is_reparse_point: false,
                yak_is_regular_file: true,
                yak_is_reparse_point: false,
            }]);
    }

    #[tokio::test]
    async fn native_activation_retries_only_read_only_publication_after_loading_race() {
        for conflicts in [1, 3] {
            let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: 1,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &verified).unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &request,
                    &verified,
                    &root,
                    10,
                    bytes,
                )
                .await
                .unwrap();
            show_rhino_software(&directory, &manager);
            let (captured, server) = super::process_test_fixture::agent_with_maintenance_capture(
                &manager, "granted", true,
            )
            .await;
            runner.pause_after_install.store(true, Ordering::SeqCst);
            let activation_manager = manager.clone();
            let key = operation.operation_id.clone();
            let activation = tokio::spawn(async move {
                activation_manager
                    .activate_generic_native(&key, "rhino")
                    .await
            });
            let applied = tokio::time::timeout(std::time::Duration::from_secs(3), async {
                while !runner.applied.load(Ordering::SeqCst) {
                    tokio::time::sleep(std::time::Duration::from_millis(1)).await;
                }
            })
            .await;
            if applied.is_err() {
                runner.pause_after_install.store(false, Ordering::SeqCst);
            }
            applied.unwrap();
            let before = manager.agent_revision.load(Ordering::Acquire);
            let observation_manager = manager.clone();
            let observation = tokio::spawn(async move {
                tokio::time::timeout(std::time::Duration::from_secs(3), async {
                    // This counter advances only after the publication's Store CAS
                    // was sampled, before its actual signed metadata preparation.
                    for offset in 0..conflicts {
                        while observation_manager.agent_revision.load(Ordering::Acquire)
                            <= before + offset
                        {
                            tokio::time::sleep(std::time::Duration::from_millis(1)).await;
                        }
                        let record = observation_manager
                            .installer
                            .package_records()
                            .unwrap()
                            .remove(0);
                        observation_manager
                            .installer
                            .observe_native_loading(&record, offset % 2 == 0)
                            .unwrap();
                    }
                })
                .await
                .unwrap();
            });
            runner.pause_after_install.store(false, Ordering::SeqCst);
            let result = activation.await.unwrap();
            observation.await.unwrap();
            if conflicts == 3 {
                assert_eq!(result, Err(PluginError::RevisionConflict));
                assert_eq!(
                    manager.package_maintenance.lock().unwrap().len(),
                    1,
                    "retain the original grant after bounded publication failure"
                );
                manager
                    .finish_generic_install(&operation.operation_id, result)
                    .unwrap();
                manager.reconcile_native("rhino", None, None).await.unwrap();
            } else {
                assert!(result.is_ok(), "a loading-only publication race must not orphan known native apply: {result:?}");
            }
            server.abort();
            assert!(
                manager.package_maintenance.lock().unwrap().is_empty(),
                "release only after completion ACK"
            );
            assert_eq!(
                runner.installs.load(Ordering::SeqCst),
                1,
                "never replay Yak to retry publication"
            );
            let events = captured.lock().unwrap();
            let requests: Vec<_> = events
                .iter()
                .filter_map(|row| row.get("maintenance"))
                .filter(|value| value.get("observed").is_none())
                .collect();
            let completions: Vec<_> = events
                .iter()
                .filter_map(|row| row.get("maintenance"))
                .filter(|value| value.get("observed").is_some())
                .collect();
            assert_eq!(requests.len(), 1);
            assert_eq!(completions.len(), 1);
            assert_eq!(requests[0]["operationId"], completions[0]["operationId"]);
            assert_eq!(requests[0]["resource"], completions[0]["resource"]);
        }
    }

    #[tokio::test]
    async fn native_uninstall_reads_back_package_state_after_failed_yak_exit() {
        for failure in [1, 2] {
            let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: 1,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &verified).unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &request,
                    &verified,
                    &root,
                    10,
                    bytes,
                )
                .await
                .unwrap();
            show_rhino_software(&directory, &manager);
            let (_, server) =
                super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
            manager
                .activate_generic_native(&operation.operation_id, "rhino")
                .await
                .unwrap();
            let record = manager.installer.package_records().unwrap().remove(0);
            let native = Installer::observed_native_record(&record).unwrap();
            runner.uninstall_failure.store(failure, Ordering::SeqCst);
            let result = manager.packages.rhino.uninstall_native(&native);
            if failure == 1 {
                assert!(result.is_ok(), "an independently observed absent package must settle without replay: {result:?}");
                assert!(manager
                    .packages
                    .rhino
                    .pending_install_journal()
                    .unwrap()
                    .is_none());
            } else {
                assert_eq!(result.unwrap_err(), PluginError::StorageUnavailable);
                assert!(manager
                    .packages
                    .rhino
                    .pending_install_journal()
                    .unwrap()
                    .is_some());
            }
            assert_eq!(runner.uninstalls.load(Ordering::SeqCst), 1);
            server.abort();
        }
    }

    #[tokio::test]
    async fn native_uninstall_refreshes_publication_before_rechecking_original_grant() {
        let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        show_rhino_software(&directory, &manager);
        let (captured, server) =
            super::process_test_fixture::agent_with_maintenance_capture(&manager, "granted", true)
                .await;
        manager
            .activate_generic_native(&operation.operation_id, "rhino")
            .await
            .unwrap();
        manager
            .finish_generic_install(&operation.operation_id, Ok(()))
            .unwrap();
        #[cfg(windows)]
        assert!(manager.refresh_rhino_admission().await.unwrap().is_some());
        captured.lock().unwrap().clear();
        let request_id = uuid::Uuid::new_v4();
        let removing = manager
            .uninstall_generic(super::super::commands::UninstallPluginRequestV2 {
                package_id: "rhino".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id,
            })
            .await
            .unwrap();
        let finished = tokio::time::timeout(std::time::Duration::from_secs(10), async {
            loop {
                let current = manager.operations.get(&removing.operation_id).unwrap();
                if matches!(
                    current.state,
                    PluginOperationStateV2::Succeeded | PluginOperationStateV2::Failed
                ) {
                    break current;
                }
                tokio::time::sleep(std::time::Duration::from_millis(10)).await;
            }
        })
        .await
        .unwrap();
        assert_eq!(
            finished.state,
            PluginOperationStateV2::Succeeded,
            "{:?}",
            finished.error
        );
        assert_eq!(runner.uninstalls.load(Ordering::SeqCst), 1);
        #[cfg(windows)]
        assert!(
            manager.rhino_lifecycle.retry_plugin().is_err(),
            "acknowledged removal must retire native admission before a same-version reinstall"
        );
        let events = captured.lock().unwrap();
        let admission: Vec<_> = events
            .iter()
            .enumerate()
            .filter(|(_, event)| {
                event["maintenance"]["action"] == "uninstall"
                    && event["maintenance"].get("observed").is_none()
            })
            .collect();
        assert_eq!(admission.len(), 2);
        assert_eq!(
            admission[0].1["maintenance"]["operationId"],
            request_id.to_string()
        );
        assert_eq!(
            admission[0].1["maintenance"], admission[1].1["maintenance"],
            "preparation cannot replace the original grant/request identity"
        );
        assert!(events[admission[0].0 + 1..admission[1].0].iter().any(|event| {
            event.get("installations").is_some()
                && event["revision"].as_u64().unwrap()
                    > admission[0].1["maintenance"]["expectedRevision"].as_u64().unwrap()
        }), "slow uninstall preparation must not recheck an expired observation without resampling its owners");
        drop(events);
        server.abort();
    }

    #[tokio::test]
    async fn t16_native_uninstall_proves_absence_before_removing_package_assets() {
        for unknown in [false, true] {
            let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: 1,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &verified).unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &request,
                    &verified,
                    &root,
                    10,
                    bytes,
                )
                .await
                .unwrap();
            show_rhino_software(&directory, &manager);
            let (mut child, stdin) =
                super::process_test_fixture::live_control_agent(&manager).await;
            manager
                .activate_generic_native(&operation.operation_id, "rhino")
                .await
                .unwrap();
            manager
                .finish_generic_install(&operation.operation_id, Ok(()))
                .unwrap();
            assert!(runner.applied.load(Ordering::SeqCst));
            let record = manager.installer.package_records().unwrap().remove(0);
            let asset_path = manager.installer.package_path(&record.release).unwrap();
            let revision = manager.installer.records().unwrap().revision;
            let request_id = uuid::Uuid::new_v4();
            let uninstall = || super::super::commands::UninstallPluginRequestV2 {
                package_id: "rhino".into(),
                expected_revision: revision,
                request_id,
            };
            runner.fail_observation.store(unknown, Ordering::SeqCst);
            let mut removing = manager.uninstall_generic(uninstall()).await.unwrap();
            for attempt in 0..=usize::from(unknown) {
                removing = tokio::time::timeout(std::time::Duration::from_secs(20), async {
                    loop {
                        let current = manager.operations.get(&removing.operation_id).unwrap();
                        if matches!(
                            current.state,
                            PluginOperationStateV2::Succeeded | PluginOperationStateV2::Failed
                        ) {
                            break current;
                        }
                        tokio::time::sleep(std::time::Duration::from_millis(10)).await;
                    }
                })
                .await
                .unwrap();
                if unknown && attempt == 0 {
                    assert_eq!(removing.state, PluginOperationStateV2::Failed);
                    assert_eq!(removing.error, Some(PluginError::ResultUnknown));
                    assert!(asset_path.is_dir());
                    assert_eq!(manager.installer.records().unwrap().revision, revision);
                    assert_eq!(runner.uninstalls.load(Ordering::SeqCst), 0);
                    removing = manager.uninstall_generic(uninstall()).await.unwrap();
                }
            }
            drop(stdin);
            child.wait().await.unwrap();
            assert_eq!(
                removing.state,
                PluginOperationStateV2::Succeeded,
                "{:?}",
                removing.error
            );
            assert!(!asset_path.exists());
            assert!(!runner.applied.load(Ordering::SeqCst));
            assert_eq!(runner.uninstalls.load(Ordering::SeqCst), 1);
        }
    }

    #[tokio::test]
    async fn native_uninstall_reconciles_only_its_own_loading_projection() {
        for change in [
            "native-only",
            "enabled",
            "configuration",
            "extra-observation",
            "invalid-repair",
        ] {
            let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
            let installing = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: 1,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager
                .create_generic_install(&installing, &verified)
                .unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &installing,
                    &verified,
                    &root,
                    10,
                    bytes,
                )
                .await
                .unwrap();
            manager
                .finish_generic_install(&operation.operation_id, Ok(()))
                .unwrap();
            show_rhino_software(&directory, &manager);
            let (_, server) =
                super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
            manager
                .activate_generic_native(&operation.operation_id, "rhino")
                .await
                .unwrap();
            let record = manager.installer.package_records().unwrap().remove(0);
            manager
                .installer
                .observe_native_loading(&record, true)
                .unwrap();
            let record = manager.installer.package_records().unwrap().remove(0);
            let revision = manager.installer.records().unwrap().revision;
            let request_id = uuid::Uuid::new_v4();
            let mutator = manager.mutation.lock().await;
            let removing = manager
                .uninstall_generic_locked(
                    super::super::commands::UninstallPluginRequestV2 {
                        package_id: "rhino".into(),
                        expected_revision: revision,
                        request_id,
                    },
                    &mutator,
                )
                .await
                .unwrap();
            // Actual peer teardown updates only its native-loading observation.
            // This runs before the spawned worker is polled, like listener cleanup.
            if change == "configuration" {
                manager
                    .save_configuration("rhino", revision, serde_json::json!({}))
                    .unwrap();
            } else {
                manager
                    .installer
                    .observe_native_loading(&record, false)
                    .unwrap();
                if change == "invalid-repair" {
                    manager
                        .installer
                        .reconcile_uninstall_native_observation(
                            request_id,
                            revision,
                            &*manager.market,
                        )
                        .unwrap();
                    manager
                        .installer
                        .record_native_state(
                            &record.connector_instance_id,
                            super::super::host::installer::NativeActivationStateV2::Repair,
                            PluginError::Tampered,
                        )
                        .unwrap();
                } else if change == "enabled" {
                    manager
                        .installer
                        .set_package_enabled("rhino", revision + 1, false, &*manager.market)
                        .unwrap();
                } else if change == "extra-observation" {
                    manager
                        .installer
                        .observe_native_loading(&record, true)
                        .unwrap();
                    manager
                        .installer
                        .observe_native_loading(&record, false)
                        .unwrap();
                }
            }
            drop(mutator);
            let finished = tokio::time::timeout(std::time::Duration::from_secs(10), async {
                loop {
                    let current = manager.operations.get(&removing.operation_id).unwrap();
                    if current.state != PluginOperationStateV2::Running {
                        break current;
                    }
                    tokio::time::sleep(std::time::Duration::from_millis(10)).await;
                }
            })
            .await
            .unwrap();
            assert_eq!(finished.operation_id, request_id.to_string());
            if change == "native-only" {
                assert_eq!(
                    finished.state,
                    PluginOperationStateV2::Succeeded,
                    "{:?}",
                    finished.error
                );
                assert_eq!(runner.uninstalls.load(Ordering::SeqCst), 1);
            } else {
                assert_eq!(
                    finished.error,
                    Some(PluginError::RevisionConflict),
                    "{change}"
                );
                assert_eq!(runner.uninstalls.load(Ordering::SeqCst), 0, "{change}");
                assert!(manager
                    .installer
                    .package_path(&record.release)
                    .unwrap()
                    .is_dir());
            }
            server.abort();
        }
    }

    #[tokio::test]
    async fn prepared_uninstall_after_host_restart_requires_fresh_original_operation_grant() {
        for status in [
            "busy",
            "granted",
            "removing-intact",
            "already-absent",
            "io-error-already-absent",
        ] {
            let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
            let installing = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: 1,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager
                .create_generic_install(&installing, &verified)
                .unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &installing,
                    &verified,
                    &root,
                    10,
                    bytes,
                )
                .await
                .unwrap();
            manager
                .finish_generic_install(&operation.operation_id, Ok(()))
                .unwrap();
            show_rhino_software(&directory, &manager);
            let (_, server) =
                super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
            manager
                .activate_generic_native(&operation.operation_id, "rhino")
                .await
                .unwrap();
            let record = manager.installer.package_records().unwrap().remove(0);
            manager
                .installer
                .observe_native_loading(&record, true)
                .unwrap();
            let original = super::super::commands::UninstallPluginRequestV2 {
                package_id: "rhino".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
            };
            // Retain the real Prepared transaction after a refused continuation.
            // Prior failure mechanics are covered separately; no native action ran.
            let maintenance = manager
                .acquire_resource_maintenance("rhino", original.request_id, "uninstall")
                .await
                .unwrap();
            manager
                .installer
                .prepare_package_uninstall(
                    "rhino",
                    original.expected_revision,
                    original.request_id,
                    &*manager.market,
                )
                .unwrap();
            let active_record = manager.installer.package_records().unwrap().remove(0);
            let removing = manager
                .create_package_removal(
                    &active_record,
                    PluginOperationKindV2::Uninstall,
                    original.expected_revision,
                    original.request_id,
                )
                .unwrap();
            manager
                .package_maintenance
                .lock()
                .unwrap()
                .insert(removing.operation_id.clone(), maintenance);
            manager
                .finish_generic_install(
                    &removing.operation_id,
                    Err(if status == "io-error-already-absent" {
                        PluginError::StorageUnavailable
                    } else if status == "removing-intact" {
                        PluginError::UnsafeArchive
                    } else {
                        PluginError::PluginBusy
                    }),
                )
                .unwrap();
            let evidence = manager
                .packages
                .rhino
                .software_evidence
                .lock()
                .unwrap()
                .clone();
            let old_host = manager.host_generation.clone();
            if status == "removing-intact" {
                // A path guard refused deletion after the durable phase advanced.
                // Only fixture journal state changes; all signed assets remain intact.
                let journal = directory
                    .path()
                    .join("journals")
                    .join(format!("{}.jsonl", original.request_id));
                let content = std::fs::read_to_string(&journal).unwrap();
                let mut lines: Vec<_> = content.lines().map(str::to_owned).collect();
                let mut last: serde_json::Value =
                    serde_json::from_str(lines.last().unwrap()).unwrap();
                last["payload"]["phase"] = serde_json::json!("removingAssets");
                last["payloadSha256"] =
                    serde_json::json!(sha256(&canonical_bytes(&last["payload"]).unwrap()));
                *lines.last_mut().unwrap() =
                    String::from_utf8(canonical_bytes(&last).unwrap()).unwrap();
                std::fs::write(journal, format!("{}\n", lines.join("\n"))).unwrap();
                let package = manager
                    .installer
                    .package_path(&active_record.release)
                    .unwrap();
                let readme = package.join("README.md");
                let readme_bytes = std::fs::read(&readme).unwrap();
                std::fs::remove_file(&readme).unwrap();
                // The SAME retained grant may continue its original partial deletion.
                // No Store/native projection changes: remaining signed bytes are
                // checked by commit_package_uninstall, not full install validation.
                manager
                    .installer
                    .reconcile_uninstall_native_observation(
                        original.request_id,
                        original.expected_revision,
                        &*manager.market,
                    )
                    .expect("retained authority can continue exact partial removal");
                assert!(
                    manager
                        .installer
                        .inspect_intact_uninstall_retry(
                            "rhino",
                            original.request_id,
                            original.expected_revision,
                            &active_record.archive_digest,
                            &*manager.market,
                        )
                        .is_err(),
                    "partial removal cannot reacquire authority"
                );
                std::fs::write(readme, readme_bytes).unwrap();
                let manifest = package.join("plugin.json");
                let intact = std::fs::read(&manifest).unwrap();
                std::fs::remove_file(&manifest).unwrap();
                assert!(
                    manager
                        .installer
                        .inspect_intact_uninstall_retry(
                            "rhino",
                            original.request_id,
                            original.expected_revision,
                            &active_record.archive_digest,
                            &*manager.market,
                        )
                        .is_err(),
                    "partial removal cannot acquire a new maintenance grant"
                );
                std::fs::write(manifest, intact).unwrap();
            }
            if status == "io-error-already-absent" {
                // Removal happened BEFORE the new Host opened. Install recovery
                // must not reinterpret that owned uninstall as a broken install.
                runner.applied.store(false, Ordering::SeqCst);
            }
            server.abort();
            let _ = server.await;
            drop(manager);
            runner.fail_observation.store(false, Ordering::SeqCst);
            let key = SigningKey::from_bytes(&[9; 32]);
            let trust = PublisherTrust::with_scopes(
                [("fixture".into(), key.verifying_key().to_bytes())],
                [(
                    "fixture".into(),
                    PublisherScope {
                        repository_identity: OFFICIAL_REPOSITORY.into(),
                        release_packages: BTreeSet::from(["rhino".into()]),
                        marketplace_packages: BTreeSet::from(["rhino".into()]),
                    },
                )],
            );
            let market = MarketplaceClient::open(directory.path(), trust).unwrap();
            let runner_copy = runner.clone();
            let reopened = PluginManager::open_with_market_factory(
                directory.path(),
                market,
                |installer, root| {
                    let mut packages = PackageRegistry::open(installer.clone(), root)?;
                    let package = super::super::rhino::Package::with_runner(
                        installer,
                        &root.join("rhino-native-state"),
                        runner_copy,
                        [4; 32],
                    )?;
                    *package.software_evidence.lock().unwrap() = evidence;
                    packages.rhino = Arc::new(package);
                    Ok(packages)
                },
            )
            .unwrap();
            assert_ne!(reopened.host_generation, old_host);
            assert!(reopened.package_maintenance.lock().unwrap().is_empty());
            assert_eq!(
                reopened.installer.records().unwrap().revision,
                original.expected_revision + 1
            );
            assert!(
                reopened.refresh_rhino_admission().await.unwrap().is_some(),
                "an unfinished uninstall retains native observation, never Provider admission"
            );
            let configuration = reopened.get_configuration("rhino").unwrap();
            assert!(matches!(
                reopened
                    .ensure_provider_with_native("rhino", &configuration, None)
                    .await,
                Err(PluginError::PluginBusy)
            ));
            if status.ends_with("already-absent") {
                runner.applied.store(false, Ordering::SeqCst);
            }
            let (captured, fresh_agent) =
                super::process_test_fixture::agent_with_maintenance_capture(
                    &reopened,
                    if status == "busy" { "busy" } else { "granted" },
                    true,
                )
                .await;
            assert_eq!(
                reopened
                    .retry_generic(super::super::commands::RetryPluginRequestV2 {
                        package_id: "rhino".into(),
                        expected_revision: original.expected_revision,
                        request_id: uuid::Uuid::new_v4(),
                    })
                    .await
                    .unwrap_err(),
                PluginError::RevisionConflict
            );
            assert!(
                captured.lock().unwrap().is_empty(),
                "stale UI CAS must reject before new authorization"
            );
            let retry = reopened
                .retry_generic(super::super::commands::RetryPluginRequestV2 {
                    package_id: original.package_id.clone(),
                    expected_revision: reopened.installer.records().unwrap().revision,
                    request_id: uuid::Uuid::new_v4(),
                })
                .await;
            if status == "busy" {
                assert_eq!(retry.unwrap_err(), PluginError::PluginBusy);
                assert!(reopened.package_maintenance.lock().unwrap().is_empty());
                let journal = reopened
                    .installer
                    .retained_package_uninstall("rhino", &*reopened.market)
                    .unwrap()
                    .unwrap();
                assert_eq!(
                    journal.expected_store_revision(),
                    original.expected_revision
                );
                assert_eq!(
                    journal.phase(),
                    super::super::host::installer::PackageUninstallPhase::Prepared
                );
                assert_eq!(runner.uninstalls.load(Ordering::SeqCst), 0);
            } else {
                assert_eq!(
                    retry.unwrap().operation_id,
                    Some(original.request_id.to_string())
                );
                let finished = tokio::time::timeout(std::time::Duration::from_secs(10), async {
                    loop {
                        let operation = reopened
                            .operations
                            .get(&original.request_id.to_string())
                            .unwrap();
                        if operation.state != PluginOperationStateV2::Running {
                            break operation;
                        }
                        tokio::time::sleep(std::time::Duration::from_millis(10)).await;
                    }
                })
                .await
                .unwrap();
                assert_eq!(
                    finished.state,
                    PluginOperationStateV2::Succeeded,
                    "{:?}",
                    finished.error
                );
                assert_eq!(
                    runner.uninstalls.load(Ordering::SeqCst),
                    u64::from(!status.ends_with("already-absent"))
                );
                let events = captured.lock().unwrap();
                let requests: Vec<_> = events
                    .iter()
                    .filter(|e| {
                        e["maintenance"]["action"] == "uninstall"
                            && e["maintenance"].get("observed").is_none()
                    })
                    .collect();
                assert_eq!(requests.len(), 2);
                for event in requests {
                    assert_eq!(
                        event["maintenance"]["operationId"],
                        original.request_id.to_string()
                    );
                    let publication = events
                        .iter()
                        .find(|publication| {
                            publication.get("installations").is_some()
                                && publication["revision"]
                                    == event["maintenance"]["expectedRevision"]
                        })
                        .unwrap();
                    assert_eq!(
                        publication["hostGeneration"],
                        reopened.host_generation.to_string()
                    );
                }
            }
            fresh_agent.abort();
        }
    }

    #[tokio::test]
    #[cfg(windows)]
    async fn test_later_installed_rhino_advances_pending_native() {
        let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        manager
            .finish_generic_install(&operation.operation_id, Ok(()))
            .unwrap();
        let before = manager.installer.package_records().unwrap().remove(0);
        assert!(before.enabled && before.software_identity.is_none());
        assert_eq!(
            before.native_activation,
            super::super::host::installer::NativeActivationStateV2::PendingSoftware
        );
        show_rhino_software(&directory, &manager);
        let (_, server) =
            super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
        manager.refresh_rhino_admission().await.unwrap();
        let after = manager.installer.package_records().unwrap().remove(0);
        assert_eq!(
            after.native_activation,
            super::super::host::installer::NativeActivationStateV2::PendingStart
        );
        assert_eq!(
            after.software_identity.unwrap().exact_build,
            "8.26.25349.19001"
        );
        assert_eq!(
            manager
                .packages
                .rhino
                .pending_install_journal()
                .unwrap()
                .unwrap()
                .phase,
            super::super::rhino::state::JournalPhase::Committed
        );
        assert_eq!(
            manager.packages.rhino.state().unwrap().installation_state,
            super::super::rhino::state::InstallationStateV1::ActivationPending
        );
        assert!(!manager.get("rhino").unwrap().engineering_ready);
        let installs = runner.installs.load(Ordering::SeqCst);
        let lists = runner.lists.load(Ordering::SeqCst);
        assert!(
            manager.refresh_rhino_admission().await.unwrap().is_some(),
            "V2 installed native release must be available to the peer listener"
        );
        assert_eq!(installs, 1);
        assert_eq!(runner.installs.load(Ordering::SeqCst), installs);
        assert_eq!(runner.lists.load(Ordering::SeqCst), lists);
        server.abort();
    }

    #[tokio::test]
    #[cfg(windows)]
    async fn test_transient_native_admission_recovers_automatically_after_task_settlement() {
        for initial_status in [None, Some("busy"), Some("unverifiable")] {
            let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: 1,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &verified).unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &request,
                    &verified,
                    &root,
                    10,
                    bytes,
                )
                .await
                .unwrap();
            manager
                .finish_generic_install(&operation.operation_id, Ok(()))
                .unwrap();
            show_rhino_software(&directory, &manager);
            let (denied, initial_server) = if let Some(status) = initial_status {
                let (captured, server) =
                    super::process_test_fixture::agent_with_maintenance_capture(
                        &manager, status, true,
                    )
                    .await;
                (captured, Some(server))
            } else {
                (
                    Arc::new(std::sync::Mutex::new(Vec::<serde_json::Value>::new())),
                    None,
                )
            };
            let expected = if initial_status.is_some() {
                PluginError::PluginBusy
            } else {
                PluginError::AgentUnavailable
            };
            assert_eq!(
                manager.refresh_rhino_admission().await.unwrap_err(),
                expected
            );
            assert_eq!(runner.installs.load(Ordering::SeqCst), 0);
            assert_eq!(runner.lists.load(Ordering::SeqCst), 0);
            assert!(manager
                .packages
                .rhino
                .pending_install_journal()
                .unwrap()
                .is_none());
            assert_eq!(
                denied
                    .lock()
                    .unwrap()
                    .iter()
                    .filter(|value| value.get("maintenance").is_some())
                    .count(),
                usize::from(initial_status.is_some())
            );
            if let Some(server) = initial_server {
                server.abort();
            }
            let (granted, settled_server) =
                super::process_test_fixture::agent_with_maintenance_capture(
                    &manager, "granted", true,
                )
                .await;
            // No new retry command, operation, package, or software identity is introduced.
            manager.refresh_rhino_admission().await.unwrap();
            assert!(
                granted.lock().unwrap().is_empty(),
                "the 500ms listener must not hot-loop full verification/admission"
            );
            tokio::time::sleep(std::time::Duration::from_millis(2100)).await;
            manager.refresh_rhino_admission().await.unwrap();
            assert_eq!(
                manager.installer.package_records().unwrap()[0].native_activation,
                super::super::host::installer::NativeActivationStateV2::PendingStart
            );
            assert_eq!(runner.installs.load(Ordering::SeqCst), 1);
            let maintenance: Vec<_> = granted
                .lock()
                .unwrap()
                .iter()
                .filter_map(|value| value.get("maintenance").cloned())
                .collect();
            assert_eq!(maintenance.len(), 2);
            assert_eq!(maintenance[0]["action"], "activate");
            assert_eq!(maintenance[1]["observed"], "pendingActivation");
            assert_eq!(maintenance[0]["operationId"], maintenance[1]["operationId"]);
            if initial_status.is_some() {
                assert_ne!(
                    maintenance[0]["operationId"],
                    denied
                        .lock()
                        .unwrap()
                        .iter()
                        .find_map(|value| value.get("maintenance"))
                        .unwrap()["operationId"]
                );
            }
            settled_server.abort();
        }
    }

    #[tokio::test]
    #[cfg(windows)]
    async fn test_refused_user_update_does_not_queue_the_market_target_for_native_apply() {
        let (directory, mut manager, verified, bytes, root, runner) = setup_rhino_native();
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        manager
            .finish_generic_install(&operation.operation_id, Ok(()))
            .unwrap();
        let (
            _target_directory,
            _target_manager,
            target,
            target_bytes,
            _target_root,
            _target_runner,
        ) = setup_rhino_native_version("0.2.0");
        Arc::get_mut(&mut Arc::get_mut(&mut manager).unwrap().market)
            .unwrap()
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"2".repeat(40),
                market_files(target.signed.clone(), &target_bytes, 2, vec![]),
                10,
            )
            .unwrap();
        let revision = manager.installer.records().unwrap().revision;
        assert_eq!(
            manager
                .update_generic(
                    super::super::commands::UpdatePluginRequestV1 {
                        package_id: "rhino".into(),
                        expected_revision: revision,
                        request_id: uuid::Uuid::new_v4(),
                    },
                    10
                )
                .await
                .unwrap_err(),
            PluginError::AgentUnavailable
        );
        assert_eq!(manager.installer.records().unwrap().revision, revision);
        show_rhino_software(&directory, &manager);
        let (_, server) =
            super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
        manager.refresh_rhino_admission().await.unwrap();
        let installed = manager.installer.package_records().unwrap().remove(0);
        assert_eq!(installed.release.plugin_version.to_string(), "0.1.0");
        assert_eq!(
            installed.native_activation,
            super::super::host::installer::NativeActivationStateV2::PendingStart
        );
        assert_eq!(runner.installs.load(Ordering::SeqCst), 1);
        assert!(
            !runner.upgraded.load(Ordering::SeqCst),
            "the rejected market update must not become a deferred binary request"
        );
        assert_eq!(
            manager
                .packages
                .rhino
                .pending_install_journal()
                .unwrap()
                .unwrap()
                .target_release
                .version
                .to_string(),
            "0.1.0"
        );
        server.abort();
    }

    #[tokio::test]
    async fn test_retry_routes_native_and_recovers_unknown_apply_without_replay() {
        let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        manager
            .finish_generic_install(&operation.operation_id, Ok(()))
            .unwrap();
        show_rhino_software(&directory, &manager);
        runner.fail_observation.store(true, Ordering::SeqCst);
        let (_, server) =
            super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
        manager
            .activate_generic_native(&operation.operation_id, "rhino")
            .await
            .unwrap();
        assert_eq!(runner.installs.load(Ordering::SeqCst), 1);
        assert_eq!(
            manager.installer.package_records().unwrap()[0].native_activation,
            super::super::host::installer::NativeActivationStateV2::Repair
        );
        #[cfg(windows)]
        {
            let lists_before = runner.lists.load(Ordering::SeqCst);
            assert!(manager.refresh_rhino_admission().await.unwrap().is_none());
            assert_eq!(
                runner.lists.load(Ordering::SeqCst),
                lists_before,
                "unknown apply must not enter automatic native dispatch"
            );
            assert_eq!(runner.installs.load(Ordering::SeqCst), 1);
        }
        let view = manager.get("rhino").unwrap();
        let retried = manager
            .retry_generic(super::super::commands::RetryPluginRequestV2 {
                package_id: "rhino".into(),
                expected_revision: view.revision,
                request_id: uuid::Uuid::new_v4(),
            })
            .await
            .unwrap();
        assert_eq!(
            retried.installation_state,
            PluginInstallationStateV1::ActivationPending
        );
        assert_eq!(
            runner.installs.load(Ordering::SeqCst),
            1,
            "unknown apply must only be observed"
        );
        assert_eq!(
            manager.installer.package_records().unwrap()[0].native_activation,
            super::super::host::installer::NativeActivationStateV2::PendingStart
        );
        server.abort();
    }

    #[tokio::test]
    async fn native_activation_publishes_current_inventory_before_completion() {
        let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        show_rhino_software(&directory, &manager);
        let (captured, server) =
            super::process_test_fixture::agent_with_maintenance_capture(&manager, "granted", true)
                .await;
        manager
            .activate_generic_native(&operation.operation_id, "rhino")
            .await
            .unwrap();
        assert_eq!(runner.installs.load(Ordering::SeqCst), 1);
        assert_eq!(
            manager.installer.package_records().unwrap()[0].native_activation,
            super::super::host::installer::NativeActivationStateV2::PendingStart
        );
        let events = captured.lock().unwrap();
        let begin = events
            .iter()
            .position(|event| {
                event["maintenance"]["action"] == "activate"
                    && event["maintenance"].get("observed").is_none()
            })
            .unwrap();
        let completion = events
            .iter()
            .position(|event| event["maintenance"]["observed"] == "pendingActivation")
            .unwrap();
        assert!(
            events[begin + 1..completion].iter().any(|event| {
                event.get("installations").is_some()
                    && event["revision"].as_u64().unwrap()
                        > events[begin]["maintenance"]["expectedRevision"].as_u64().unwrap()
            }),
            "native work can outlast idle evidence; publish fresh owner observations before settling the original grant"
        );
        assert_eq!(
            events[begin]["maintenance"]["operationId"],
            events[completion]["maintenance"]["operationId"]
        );
        drop(events);
        server.abort();
    }

    #[tokio::test]
    async fn test_native_maintenance_busy_or_unknown_has_no_yak_side_effect() {
        for status in ["busy", "unverifiable"] {
            let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: 1,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &verified).unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &request,
                    &verified,
                    &root,
                    10,
                    bytes,
                )
                .await
                .unwrap();
            show_rhino_software(&directory, &manager);
            let (_, server) =
                super::process_test_fixture::agent_with_maintenance(&manager, status).await;
            assert_eq!(
                manager
                    .activate_generic_native(&operation.operation_id, "rhino")
                    .await
                    .unwrap_err(),
                PluginError::PluginBusy
            );
            assert_eq!(runner.installs.load(Ordering::SeqCst), 0);
            assert_eq!(runner.lists.load(Ordering::SeqCst), 0);
            assert!(manager
                .packages
                .rhino
                .pending_install_journal()
                .unwrap()
                .is_none());
            assert_eq!(
                manager.installer.package_records().unwrap()[0].native_activation,
                super::super::host::installer::NativeActivationStateV2::PendingSoftware
            );
            server.abort();
        }
    }

    #[tokio::test]
    async fn test_native_conflict_and_missing_software_do_not_apply_or_report_active() {
        let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        show_rhino_software(&directory, &manager);
        runner.conflict.store(true, Ordering::SeqCst);
        let (_, server) =
            super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
        manager
            .activate_generic_native(&operation.operation_id, "rhino")
            .await
            .unwrap();
        assert_eq!(runner.installs.load(Ordering::SeqCst), 0);
        assert_eq!(
            manager.installer.package_records().unwrap()[0].native_activation,
            super::super::host::installer::NativeActivationStateV2::Repair
        );
        *manager.packages.rhino.software_evidence.lock().unwrap() = Some(vec![]);
        manager
            .activate_generic_native(&operation.operation_id, "rhino")
            .await
            .unwrap();
        assert_eq!(runner.installs.load(Ordering::SeqCst), 0);
        assert!(!manager.get("rhino").unwrap().engineering_ready);
        server.abort();
    }

    #[tokio::test]
    async fn test_yak_apply_needs_no_running_rhino() {
        let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        show_rhino_software(&directory, &manager);
        let (_, server) =
            super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
        manager
            .activate_generic_native(&operation.operation_id, "rhino")
            .await
            .unwrap();
        let terminal = manager
            .finish_generic_install(&operation.operation_id, Ok(()))
            .unwrap();
        assert_eq!(terminal.state, PluginOperationStateV2::Succeeded);
        assert_eq!(runner.installs.load(Ordering::SeqCst), 1);
        assert_eq!(
            manager.installer.package_records().unwrap()[0].native_activation,
            super::super::host::installer::NativeActivationStateV2::PendingStart
        );
        assert_eq!(
            manager.packages.rhino.state().unwrap().connection_state,
            ConnectionStateV1::WaitingForRhino
        );
        assert!(
            manager.runtime.lock().unwrap().is_empty()
                && manager.owned_managed.lock().unwrap().is_empty()
        );
        server.abort();
    }

    #[tokio::test]
    async fn test_owned_native_update_observes_old_receipt_then_waits_for_normal_restart() {
        for unknown_previous_apply in [false, true] {
            let (directory, mut manager, verified, bytes, root, runner) = setup_rhino_native();
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: 1,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &verified).unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &request,
                    &verified,
                    &root,
                    10,
                    bytes,
                )
                .await
                .unwrap();
            manager
                .finish_generic_install(&operation.operation_id, Ok(()))
                .unwrap();
            show_rhino_software(&directory, &manager);
            let (_, server) =
                super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
            manager
                .activate_generic_native(&operation.operation_id, "rhino")
                .await
                .unwrap();
            let old = manager
                .packages
                .rhino
                .pending_install_journal()
                .unwrap()
                .unwrap();
            let old_record = manager.installer.package_records().unwrap().remove(0);
            if unknown_previous_apply {
                let mut unknown = old.clone();
                unknown.phase = super::super::rhino::state::JournalPhase::NativeInstalling;
                let state = super::super::rhino::state::RhinoPackageState::open(
                    &directory.path().join("rhino-native-state"),
                )
                .unwrap();
                state.write_journal(&unknown).unwrap();
            }
            let (
                _target_directory,
                _target_manager,
                target,
                target_bytes,
                target_root,
                _target_runner,
            ) = setup_rhino_native_version("0.2.0");
            let market = Arc::get_mut(&mut Arc::get_mut(&mut manager).unwrap().market).unwrap();
            market
                .refresh_tree(
                    &OfficialSourceV1::approved(),
                    &"2".repeat(40),
                    market_files(target.signed.clone(), &target_bytes, 2, vec![]),
                    10,
                )
                .unwrap();
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &target).unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &request,
                    &target,
                    &target_root,
                    10,
                    target_bytes,
                )
                .await
                .unwrap();
            assert_eq!(
                manager
                    .installer
                    .observe_native_loading(&old_record, true)
                    .unwrap_err(),
                PluginError::RevisionConflict
            );
            let activation = manager
                .activate_generic_native(&operation.operation_id, "rhino")
                .await;
            if unknown_previous_apply {
                assert!(
                    matches!(activation, Err(PluginError::ResultUnknown)),
                    "an unresolved native apply must not complete the update grant"
                );
                assert!(manager
                    .package_maintenance
                    .lock()
                    .unwrap()
                    .contains_key(&operation.operation_id));
            } else {
                activation.unwrap();
            }
            #[cfg(windows)]
            {
                let current = manager.installer.package_records().unwrap().remove(0);
                let (stale_peer, _client) = native_peer_fixture(&manager, &old_record, false)
                    .await
                    .unwrap();
                assert_eq!(
                    manager
                        .observe_rhino_native_peer(
                            &old_record,
                            stale_peer,
                            RhinoSessionActivityGuard::enter(
                                &manager.rhino_session_active,
                                &manager.rhino_session_changed
                            )
                        )
                        .await
                        .unwrap_err(),
                    PluginError::ArtifactMismatch
                );
                assert_eq!(
                    native_peer_fixture(&manager, &current, true).await.err(),
                    Some(PluginError::AttachmentRejected)
                );
            }
            if unknown_previous_apply {
                assert_eq!(
                    manager.installer.package_records().unwrap()[0].native_activation,
                    super::super::host::installer::NativeActivationStateV2::Repair
                );
                assert_eq!(
                    runner.installs.load(Ordering::SeqCst),
                    1,
                    "old unknown apply cannot authorize replacement"
                );
                server.abort();
                continue;
            }
            assert_eq!(
                manager.installer.package_records().unwrap()[0].native_activation,
                super::super::host::installer::NativeActivationStateV2::PendingStart
            );
            assert_eq!(runner.installs.load(Ordering::SeqCst), 2);
            let journal = manager
                .packages
                .rhino
                .pending_install_journal()
                .unwrap()
                .unwrap();
            assert_eq!(journal.previous_release, Some(old.target_release));
            assert_eq!(
                journal.phase,
                super::super::rhino::state::JournalPhase::Committed
            );
            assert_eq!(journal.expected_native.version.to_string(), "0.2.0");
            assert!(!manager.get("rhino").unwrap().engineering_ready);
            server.abort();
        }
    }

    #[tokio::test]
    async fn native_update_holds_the_original_grant_until_native_installation_settles() {
        for enabled in [true, false] {
            let (directory, mut manager, verified, bytes, root, runner) = setup_rhino_native();
            let initial = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: 1,
                request_id: uuid::Uuid::new_v4(),
            };
            let first = manager.create_generic_install(&initial, &verified).unwrap();
            manager
                .commit_generic_package(&first.operation_id, &initial, &verified, &root, 10, bytes)
                .await
                .unwrap();
            manager
                .finish_generic_install(&first.operation_id, Ok(()))
                .unwrap();
            show_rhino_software(&directory, &manager);
            let (captured, server) = super::process_test_fixture::agent_with_maintenance_capture(
                &manager, "granted", true,
            )
            .await;
            manager
                .activate_generic_native(&first.operation_id, "rhino")
                .await
                .unwrap();
            if !enabled {
                manager
                    .installer
                    .set_package_enabled(
                        "rhino",
                        manager.installer.records().unwrap().revision,
                        false,
                        &*manager.market,
                    )
                    .unwrap();
            }
            let (_, _, target, target_bytes, target_root, _) = setup_rhino_native_version("0.2.0");
            let market = Arc::get_mut(&mut Arc::get_mut(&mut manager).unwrap().market).unwrap();
            market
                .refresh_tree(
                    &OfficialSourceV1::approved(),
                    &"2".repeat(40),
                    market_files(target.signed.clone(), &target_bytes, 2, vec![]),
                    10,
                )
                .unwrap();
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &target).unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &request,
                    &target,
                    &target_root,
                    10,
                    target_bytes,
                )
                .await
                .unwrap();
            assert_eq!(runner.installs.load(Ordering::SeqCst), 1);
            assert!(
                captured.lock().unwrap().iter().all(|row| {
                    let receipt = &row["maintenance"];
                    receipt["operationId"] != operation.operation_id
                        || receipt["observed"] != "completed"
                }),
                "the original update grant must not complete before the new native installation"
            );
            manager
                .activate_generic_native(&operation.operation_id, "rhino")
                .await
                .unwrap();
            assert_eq!(runner.installs.load(Ordering::SeqCst), 2);
            let rows = captured.lock().unwrap();
            assert_eq!(
                rows.iter()
                    .filter(|row| {
                        let receipt = &row["maintenance"];
                        receipt["operationId"] == operation.operation_id
                            && receipt["action"] == "update"
                            && receipt["observed"] == "completed"
                    })
                    .count(),
                1
            );
            assert!(rows.iter().all(|row| {
            let request = &row["maintenance"];
            request["action"] != "activate" || request["resource"]["pluginVersion"] != "0.2.0"
        }), "the original update grant covers native replacement; do not acquire a new unobserved resource grant");
            assert!(
                !manager.rhino_lifecycle.manually_stopped(),
                "only a settled update may rearm normal automatic connection"
            );
            server.abort();
        }
    }

    #[tokio::test]
    async fn native_update_does_not_publish_a_new_package_before_its_old_session_closes() {
        let (directory, mut manager, verified, bytes, root, runner) = setup_rhino_native();
        let initial = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let first = manager.create_generic_install(&initial, &verified).unwrap();
        manager
            .commit_generic_package(&first.operation_id, &initial, &verified, &root, 10, bytes)
            .await
            .unwrap();
        manager
            .finish_generic_install(&first.operation_id, Ok(()))
            .unwrap();
        show_rhino_software(&directory, &manager);
        let (_, server) =
            super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
        manager
            .activate_generic_native(&first.operation_id, "rhino")
            .await
            .unwrap();
        let previous = manager.installer.package_records().unwrap().remove(0);
        let (_, _, target, target_bytes, target_root, _) = setup_rhino_native_version("0.2.0");
        let market = Arc::get_mut(&mut Arc::get_mut(&mut manager).unwrap().market).unwrap();
        market
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"2".repeat(40),
                market_files(target.signed.clone(), &target_bytes, 2, vec![]),
                10,
            )
            .unwrap();
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: manager.installer.records().unwrap().revision,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &target).unwrap();
        // The native owner remains active and cannot acknowledge closure. A
        // maintenance grant cannot substitute for that local lifecycle fact.
        let activity = RhinoSessionActivityGuard::enter(
            &manager.rhino_session_active,
            &manager.rhino_session_changed,
        );
        let result = manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &target,
                &target_root,
                10,
                target_bytes,
            )
            .await;
        assert!(
            matches!(result, Err(PluginError::PluginBusy)),
            "a native session without closure acknowledgement must prevent package replacement"
        );
        assert_eq!(
            canonical_bytes(&manager.installer.package_records().unwrap()[0]).unwrap(),
            canonical_bytes(&previous).unwrap()
        );
        assert_eq!(runner.installs.load(Ordering::SeqCst), 1);
        drop(activity);
        server.abort();
    }

    #[tokio::test]
    async fn committed_update_history_binds_the_original_transaction_and_signed_predecessor() {
        let (directory, mut manager, verified, bytes, root, _) = setup_rhino_native();
        let initial = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let first = manager.create_generic_install(&initial, &verified).unwrap();
        manager
            .commit_generic_package(&first.operation_id, &initial, &verified, &root, 10, bytes)
            .await
            .unwrap();
        manager
            .finish_generic_install(&first.operation_id, Ok(()))
            .unwrap();
        let previous = manager.installer.package_records().unwrap().remove(0);
        let (_, _, target, target_bytes, target_root, _) = setup_rhino_native_version("0.2.0");
        let market = Arc::get_mut(&mut Arc::get_mut(&mut manager).unwrap().market).unwrap();
        market
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"2".repeat(40),
                market_files(target.signed.clone(), &target_bytes, 2, vec![]),
                10,
            )
            .unwrap();
        let (captured, server) =
            super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: manager.installer.records().unwrap().revision,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &target).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &target,
                &target_root,
                10,
                target_bytes,
            )
            .await
            .unwrap();
        manager
            .finish_generic_install(
                &operation.operation_id,
                Err(PluginError::AttachmentRejected),
            )
            .unwrap();
        let operation_id = uuid::Uuid::parse_str(&operation.operation_id).unwrap();
        let current = manager.installer.package_records().unwrap().remove(0);
        let state_path = directory.path().join("installations.jsonl");
        let state_before = std::fs::read(&state_path).unwrap();
        let recovered = manager
            .installer
            .previous_package_for_committed_update(
                "rhino",
                operation_id,
                request.expected_revision,
                &current.archive_digest,
                &*manager.market,
            )
            .unwrap();
        assert_eq!(
            canonical_bytes(&recovered).unwrap(),
            canonical_bytes(&previous).unwrap()
        );
        assert_ne!(
            recovered.release.plugin_version,
            current.release.plugin_version
        );
        for (package, id, revision, digest) in [
            (
                "rhino",
                uuid::Uuid::new_v4(),
                request.expected_revision,
                current.archive_digest.clone(),
            ),
            (
                "rhino",
                operation_id,
                request.expected_revision + 1,
                current.archive_digest.clone(),
            ),
            (
                "rhino",
                operation_id,
                request.expected_revision,
                format!("sha256:{}", "0".repeat(64)),
            ),
            (
                "other-package",
                operation_id,
                request.expected_revision,
                current.archive_digest.clone(),
            ),
        ] {
            assert!(
                manager
                    .installer
                    .previous_package_for_committed_update(
                        package,
                        id,
                        revision,
                        &digest,
                        &*manager.market,
                    )
                    .is_err(),
                "mismatched transaction evidence must not authorize recovery"
            );
        }
        assert_eq!(std::fs::read(state_path).unwrap(), state_before);
        manager
            .begin_native_update_observation(&operation.operation_id)
            .await
            .unwrap();
        manager.publish_snapshot().await.unwrap();
        // Metadata may identify the signed old native owner; it must never roll
        // back the installed package or make a callable from historical bytes.
        assert_eq!(
            manager.installer.package_records().unwrap()[0].archive_digest,
            current.archive_digest
        );
        let rows = captured.lock().unwrap();
        let snapshot = rows
            .iter()
            .rev()
            .find(|row| row.get("installations").is_some())
            .unwrap();
        assert_eq!(
            snapshot["installations"][0]["resource"]["pluginVersion"],
            previous.release.plugin_version.to_string()
        );
        assert_eq!(snapshot["installations"][0]["enabled"], false);
        assert!(snapshot["connectors"].as_array().unwrap().is_empty());
        assert!(
            snapshot["executionObservations"]
                .as_array()
                .unwrap()
                .is_empty(),
            "history metadata cannot manufacture an idle execution observation"
        );
        drop(rows);
        manager
            .installer
            .set_package_enabled(
                "rhino",
                manager.installer.records().unwrap().revision,
                false,
                &*manager.market,
            )
            .unwrap();
        assert!(matches!(manager.installer.previous_package_for_committed_update(
            "rhino", operation_id, request.expected_revision, &current.archive_digest, &*manager.market,
        ), Err(PluginError::RevisionConflict)),
            "native reconciliation fields may advance; an unrelated enabled/configuration change must not be adopted");
        server.abort();
    }

    #[cfg(windows)]
    async fn native_update_fixture() -> (
        NativeManagerFixture,
        super::super::host::installer::InstallationRecordV2,
    ) {
        let (directory, mut manager, verified, bytes, root, runner) = setup_rhino_native();
        let initial = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let first = manager.create_generic_install(&initial, &verified).unwrap();
        manager
            .commit_generic_package(&first.operation_id, &initial, &verified, &root, 10, bytes)
            .await
            .unwrap();
        show_rhino_software(&directory, &manager);
        let (_, setup_server) =
            super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
        manager
            .activate_generic_native(&first.operation_id, "rhino")
            .await
            .unwrap();
        manager
            .finish_generic_install(&first.operation_id, Ok(()))
            .unwrap();
        setup_server.abort();
        let _ = setup_server.await;
        // Fixture-only historical resource: no process or engine is started.
        let store = directory.path().join("installations.jsonl");
        let content = std::fs::read_to_string(&store).unwrap();
        let mut lines: Vec<_> = content.lines().map(str::to_owned).collect();
        let mut last: serde_json::Value = serde_json::from_str(lines.last().unwrap()).unwrap();
        last["payload"]["installations"][0]["record"]["generation"] = serde_json::json!(7);
        last["payloadSha256"] =
            serde_json::json!(sha256(&canonical_bytes(&last["payload"]).unwrap()));
        *lines.last_mut().unwrap() = String::from_utf8(canonical_bytes(&last).unwrap()).unwrap();
        std::fs::write(&store, format!("{}\n", lines.join("\n"))).unwrap();
        let previous = manager.installer.package_records().unwrap().remove(0);
        let (_, _, target, target_bytes, target_root, _) = setup_rhino_native_version("0.2.0");
        let market = Arc::get_mut(&mut Arc::get_mut(&mut manager).unwrap().market).unwrap();
        market
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"2".repeat(40),
                market_files(target.signed.clone(), &target_bytes, 2, vec![]),
                10,
            )
            .unwrap();
        (
            (
                directory,
                manager,
                target,
                target_bytes,
                target_root,
                runner,
            ),
            previous,
        )
    }

    #[tokio::test]
    #[cfg(windows)]
    async fn native_partial_update_reauthenticates_old_peer_before_finishing_original_transaction()
    {
        let ((_directory, manager, target, target_bytes, target_root, runner), previous) =
            native_update_fixture().await;
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: manager.installer.records().unwrap().revision,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &target).unwrap();
        // Reproduce the old incomplete transaction through the fixture Installer:
        // package commit exists, native still old, no surviving Host grant.
        manager
            .installer
            .install_package(
                &target,
                &target_bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::parse_str(&operation.operation_id).unwrap(),
                    connector_id: &previous.connector_instance_id,
                    expected_revision: request.expected_revision,
                    accepted_at: 10,
                    trusted_plugin_root: &target_root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        manager
            .finish_generic_install(
                &operation.operation_id,
                Err(PluginError::AttachmentRejected),
            )
            .unwrap();
        assert!(
            matches!(
                manager
                    .validate_intent(
                        "rhino",
                        manager.installer.records().unwrap().revision,
                        uuid::Uuid::new_v4()
                    )
                    .await,
                Err(PluginError::PluginBusy)
            ),
            "a committed but unsettled native update must reject competing configuration intents"
        );
        let (captured, server) =
            super::process_test_fixture::agent_with_maintenance_capture(&manager, "granted", true)
                .await;
        let repair_manager = manager.clone();
        let retry_request = super::super::commands::RetryPluginRequestV2 {
            package_id: "rhino".into(),
            expected_revision: manager.installer.records().unwrap().revision,
            request_id: uuid::Uuid::new_v4(),
        };
        let repair = tokio::spawn(async move { repair_manager.retry_generic(retry_request).await });
        tokio::time::timeout(std::time::Duration::from_secs(5), async {
            while manager.native_update_observation_record("rhino").unwrap().is_none() {
                assert!(!repair.is_finished(), "repair must authenticate the signed predecessor, not probe the unobserved target");
                tokio::time::sleep(std::time::Duration::from_millis(10)).await;
            }
        }).await.unwrap();
        // A concurrent mutation may prevent the first cold observation. The
        // authenticated predecessor must stay alive while this exact update
        // owns its observation window, even though the Store already has target.
        assert!(manager
            .native_peer_record_is_current(&previous, true)
            .unwrap());
        let committed_target = manager.installer.package_records().unwrap().remove(0);
        assert!(
            !manager
                .native_peer_record_is_current(&committed_target, true)
                .unwrap(),
            "the predecessor window does not authenticate the new target"
        );
        assert!(
            !manager
                .native_peer_record_is_current(&previous, false)
                .unwrap(),
            "historical observation is never callable admission"
        );
        let mut unrelated = previous.clone();
        unrelated.archive_digest = format!("sha256:{}", "f".repeat(64));
        assert!(!manager
            .native_peer_record_is_current(&unrelated, true)
            .unwrap());
        let observation_gate = manager.mutation.lock().await;
        let (peer, _client) = native_peer_fixture(&manager, &previous, false)
            .await
            .unwrap();
        let observer = manager.clone();
        let observed = previous.clone();
        let observation = tokio::spawn(async move {
            let activity = RhinoSessionActivityGuard::enter(
                &observer.rhino_session_active,
                &observer.rhino_session_changed,
            );
            observer
                .observe_rhino_native_peer(&observed, peer, activity)
                .await
        });
        tokio::time::timeout(std::time::Duration::from_secs(5), async {
            while manager
                .rhino_lifecycle
                .authenticated_bridge_generation()
                .unwrap()
                .is_none()
            {
                assert!(!observation.is_finished());
                tokio::time::sleep(std::time::Duration::from_millis(10)).await;
            }
        })
        .await
        .unwrap();
        tokio::time::sleep(std::time::Duration::from_millis(750)).await;
        assert!(!observation.is_finished(), "signed predecessor observation must survive one missed preparation; target Store identity is intentionally different");
        drop(observation_gate);
        tokio::time::timeout(std::time::Duration::from_secs(25), repair)
            .await
            .unwrap()
            .unwrap()
            .unwrap();
        tokio::time::timeout(std::time::Duration::from_secs(5), observation)
            .await
            .unwrap()
            .unwrap()
            .unwrap();
        assert_eq!(runner.installs.load(Ordering::SeqCst), 2);
        assert_eq!(
            manager
                .operations
                .get(&operation.operation_id)
                .unwrap()
                .state,
            PluginOperationStateV2::Succeeded
        );
        assert_eq!(
            manager.installer.package_records().unwrap()[0]
                .release
                .plugin_version
                .to_string(),
            "0.2.0"
        );
        assert!(manager.native_update_observation.lock().unwrap().is_none());
        assert!(
            !manager
                .native_peer_record_is_current(&previous, true)
                .unwrap(),
            "completed window must not keep predecessor admission alive"
        );
        assert!(manager.owned_managed.lock().unwrap().is_empty());
        let rows = captured.lock().unwrap();
        let completions: Vec<_> = rows
            .iter()
            .filter_map(|row| row.get("maintenance"))
            .filter(|request| request.get("observed").is_some())
            .collect();
        assert_eq!(completions.len(), 1);
        assert_eq!(completions[0]["operationId"], operation.operation_id);
        assert_eq!(completions[0]["resource"]["pluginVersion"], "0.1.0");
        assert_eq!(completions[0]["observed"], "completed");
        assert!(
            rows.iter()
                .all(|row| row["connectors"].as_array().is_none_or(Vec::is_empty)),
            "historical observation must never launch a callable Provider"
        );
        drop(rows);
        server.abort();
    }

    #[tokio::test]
    #[cfg(windows)]
    async fn native_update_controlled_close_preserves_the_staged_store_revision() {
        for (rejected_completions, detection_failure) in [(0, false), (1, false), (0, true)] {
            let ((_directory, manager, target, target_bytes, target_root, runner), previous) =
                native_update_fixture().await;
            let (_, server) = super::process_test_fixture::agent_with_completion_rejections(
                &manager,
                "granted",
                true,
                false,
                false,
                None,
                rejected_completions,
            )
            .await;
            let (peer, _client) = native_peer_fixture(&manager, &previous, false)
                .await
                .unwrap();
            let observer = manager.clone();
            let observed = previous.clone();
            let observation = tokio::spawn(async move {
                let activity = RhinoSessionActivityGuard::enter(
                    &observer.rhino_session_active,
                    &observer.rhino_session_changed,
                );
                observer
                    .observe_rhino_native_peer(&observed, peer, activity)
                    .await
            });
            tokio::time::timeout(
                std::time::Duration::from_secs(5),
                manager.wait_for_native_update_observation(&previous),
            )
            .await
            .unwrap()
            .unwrap();
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &target).unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &request,
                    &target,
                    &target_root,
                    10,
                    target_bytes,
                )
                .await
                .unwrap();
            assert_eq!(manager.installer.records().unwrap().revision, request.expected_revision + 1,
            "controlled native closure must not introduce an unrelated Store revision between staging and commit");
            if detection_failure {
                let poisoned = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                    let _evidence = manager.packages.rhino.software_evidence.lock().unwrap();
                    panic!("test-only unavailable software detector");
                }));
                assert!(poisoned.is_err());
            }
            let activated = manager
                .activate_generic_native(&operation.operation_id, "rhino")
                .await;
            if detection_failure {
                assert!(matches!(activated, Err(PluginError::StorageUnavailable)), "update detection failure must remain retryable, not report success with an unacknowledged grant: {activated:?}");
                assert_eq!(runner.installs.load(Ordering::SeqCst), 1);
                manager
                    .finish_generic_install(&operation.operation_id, activated)
                    .unwrap();
                manager.packages.rhino.software_evidence.clear_poison();
                manager
                    .retry_generic(super::super::commands::RetryPluginRequestV2 {
                        package_id: "rhino".into(),
                        expected_revision: manager.installer.records().unwrap().revision,
                        request_id: uuid::Uuid::new_v4(),
                    })
                    .await
                    .unwrap();
                assert_eq!(
                    manager
                        .operations
                        .get(&operation.operation_id)
                        .unwrap()
                        .state,
                    PluginOperationStateV2::Succeeded
                );
                assert!(!manager
                    .package_maintenance
                    .lock()
                    .unwrap()
                    .contains_key(&operation.operation_id));
            } else if rejected_completions == 0 {
                activated.unwrap();
            } else {
                assert!(matches!(activated, Err(PluginError::AttachmentRejected)));
                assert_eq!(runner.installs.load(Ordering::SeqCst), 2);
                manager
                    .finish_generic_install(&operation.operation_id, activated)
                    .unwrap();
                manager
                    .retry_generic(super::super::commands::RetryPluginRequestV2 {
                        package_id: "rhino".into(),
                        expected_revision: manager.installer.records().unwrap().revision,
                        request_id: uuid::Uuid::new_v4(),
                    })
                    .await
                    .unwrap();
            }
            tokio::time::timeout(std::time::Duration::from_secs(5), observation)
                .await
                .unwrap()
                .unwrap()
                .unwrap();
            assert_eq!(runner.installs.load(Ordering::SeqCst), 2);
            server.abort();
        }
    }

    #[tokio::test]
    #[cfg(windows)]
    async fn native_partial_update_refuses_unknown_peer_without_native_replay() {
        let ((_directory, manager, target, target_bytes, target_root, runner), previous) =
            native_update_fixture().await;
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: manager.installer.records().unwrap().revision,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &target).unwrap();
        manager
            .installer
            .install_package(
                &target,
                &target_bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::parse_str(&operation.operation_id).unwrap(),
                    connector_id: &previous.connector_instance_id,
                    expected_revision: request.expected_revision,
                    accepted_at: 10,
                    trusted_plugin_root: &target_root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        manager
            .finish_generic_install(
                &operation.operation_id,
                Err(PluginError::AttachmentRejected),
            )
            .unwrap();
        let (captured, server) =
            super::process_test_fixture::agent_with_maintenance_capture(&manager, "granted", true)
                .await;
        let repair_manager = manager.clone();
        let retry_request = super::super::commands::RetryPluginRequestV2 {
            package_id: "rhino".into(),
            expected_revision: manager.installer.records().unwrap().revision,
            request_id: uuid::Uuid::new_v4(),
        };
        let repair = tokio::spawn(async move { repair_manager.retry_generic(retry_request).await });
        tokio::time::timeout(std::time::Duration::from_secs(5), async {
            while manager
                .native_update_observation_record("rhino")
                .unwrap()
                .is_none()
            {
                tokio::time::sleep(std::time::Duration::from_millis(10)).await;
            }
        })
        .await
        .unwrap();
        let (peer, _client) = native_peer_fixture_with_state(&manager, &previous, false, "unknown")
            .await
            .unwrap();
        let observer = manager.clone();
        let observed = previous.clone();
        let observation = tokio::spawn(async move {
            let activity = RhinoSessionActivityGuard::enter(
                &observer.rhino_session_active,
                &observer.rhino_session_changed,
            );
            observer
                .observe_rhino_native_peer(&observed, peer, activity)
                .await
        });
        let refused = tokio::time::timeout(std::time::Duration::from_secs(35), repair)
            .await
            .unwrap()
            .unwrap();
        assert!(matches!(refused, Err(PluginError::PluginBusy)));
        assert_eq!(runner.installs.load(Ordering::SeqCst), 1);
        assert!(manager.package_maintenance.lock().unwrap().is_empty());
        assert!(manager.owned_managed.lock().unwrap().is_empty());
        assert!(
            captured
                .lock()
                .unwrap()
                .iter()
                .all(|row| row.get("maintenance").is_none()),
            "metadata and an unknown native peer cannot authorize a maintenance grant"
        );
        manager
            .quiesce_rhino_session(&previous.connector_instance_id)
            .await
            .unwrap();
        tokio::time::timeout(std::time::Duration::from_secs(5), observation)
            .await
            .unwrap()
            .unwrap()
            .unwrap();
        assert_eq!(
            manager
                .operations
                .get(&operation.operation_id)
                .unwrap()
                .state,
            PluginOperationStateV2::Failed
        );
        server.abort();
    }

    #[tokio::test]
    async fn test_no_native_apply_uninstall_needs_no_yak() {
        let (_directory, manager, verified, bytes, root, runner) = setup_rhino_native();
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        let installed = manager.installer.package_records().unwrap().remove(0);
        let native = super::super::host::installer::InstallationRecordV1 {
            connector_instance_id: installed.connector_instance_id.clone(),
            release: installed.release.clone(),
            archive_digest: installed.archive_digest.clone(),
            preferred_port: installed.preferred_port,
            generation: installed.generation,
            secret_revision: installed.secret_revision,
            pending_secret_revision: installed.pending_secret_revision,
            verified_secret_revision: installed.verified_secret_revision,
            software_identity: String::new(),
        };
        manager.packages.rhino.uninstall_native(&native).unwrap();
        assert_eq!(runner.installs.load(Ordering::SeqCst), 0);
        assert_eq!(runner.lists.load(Ordering::SeqCst), 0);
        assert!(manager
            .packages
            .rhino
            .pending_install_journal()
            .unwrap()
            .is_none());
        // Native-component no-op only; package/assets remain owned by the T16 transaction.
        assert_eq!(manager.installer.package_records().unwrap().len(), 1);
    }

    #[cfg(windows)]
    impl super::super::rhino::bridge_control::BridgeControlIo for tokio::io::DuplexStream {
        fn client_process_id(&self) -> Result<u32, PluginError> {
            Ok(4242)
        }
    }

    #[cfg(windows)]
    async fn native_peer_fixture(
        manager: &PluginManager,
        record: &super::super::host::installer::InstallationRecordV2,
        old_bridge: bool,
    ) -> Result<
        (
            super::super::rhino::bridge_control::BridgeSession<tokio::io::DuplexStream>,
            tokio::io::DuplexStream,
        ),
        PluginError,
    > {
        native_peer_fixture_with_state(manager, record, old_bridge, "quiescent").await
    }

    #[cfg(windows)]
    async fn native_peer_fixture_with_state(
        manager: &PluginManager,
        record: &super::super::host::installer::InstallationRecordV2,
        old_bridge: bool,
        previous_state: &str,
    ) -> Result<
        (
            super::super::rhino::bridge_control::BridgeSession<tokio::io::DuplexStream>,
            tokio::io::DuplexStream,
        ),
        PluginError,
    > {
        use super::super::rhino::bridge_control::*;
        use tokio::io::AsyncWriteExt;
        let evidence = manager
            .packages
            .rhino
            .software_evidence
            .lock()
            .unwrap()
            .as_ref()
            .unwrap()[0]
            .clone();
        let (pipe, mut client) = tokio::io::duplex(64 * 1024);
        let release = BridgeReleaseIdentity::from_release(&record.release)?;
        let mut registration = serde_json::json!({"schemaVersion":1,"kind":"register","protocol":"rhino-mcp-control-v1",
            "pluginId":release.plugin_id.to_string(),"bridgeVersion":release.bridge_version.to_string(),"bridgeContractVersion":release.contract_version,"rhinoMajor":8,
            "providerBuildId":release.provider_build_id,"contractDigest":release.contract_digest,"capabilityDigest":release.capability_digest});
        if old_bridge {
            registration["providerBuildId"] =
                serde_json::json!(format!("sha256:{}", "8".repeat(64)));
        }
        for value in [
            registration,
            serde_json::json!({"schemaVersion":2,"kind":"bridgeReady","previousSessionState":previous_state,"generation":1,"port":45001,"capabilityDigest":release.capability_digest}),
        ] {
            let bytes = serde_json::to_vec(&value).unwrap();
            client
                .write_all(&(bytes.len() as u32).to_be_bytes())
                .await
                .unwrap();
            client.write_all(&bytes).await.unwrap();
        }
        let expected = BridgeProcessExpectation {
            user_sid: "S-1-5-21-controlled-fixture".into(),
            elevated: false,
            image_path: evidence.rhino_executable.clone().unwrap(),
            exact_build: evidence.file_version.clone(),
            architecture: evidence.architecture.clone(),
            executable_digest: evidence.executable_digest.clone(),
            supported_builds: vec!["8.26.25349.19001".into()],
        };
        let session = authenticate_registration(
            pipe,
            &expected,
            &release,
            BridgeAdmissionState {
                software: super::super::rhino::state::SoftwareStateV1::Compatible,
                installation: super::super::rhino::state::InstallationStateV1::ActivationPending,
            },
            1,
            &BridgeControlState::default(),
            |pid| {
                Ok(BridgeProcessEvidence {
                    process_id: pid,
                    user_sid: expected.user_sid.clone(),
                    elevated: false,
                    image_path: expected.image_path.clone(),
                    file_version: expected.exact_build.clone(),
                    architecture: expected.architecture.clone(),
                    executable_digest: expected.executable_digest.clone(),
                    is_alive: true,
                    process_lifetime: None,
                })
            },
        )
        .await?;
        Ok((session, client))
    }

    #[tokio::test]
    #[cfg(windows)]
    async fn native_bootstrap_context_uses_only_the_authenticated_session_identity() {
        let (_directory, manager, verified, bytes, root, _runner) = setup_rhino_native();
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        show_rhino_software(&_directory, &manager);
        let record = manager.installer.package_records().unwrap().remove(0);
        let (session, _client) = native_peer_fixture(&manager, &record, false).await.unwrap();
        let context = NativeProviderContext::from_session(&record, &session).unwrap();
        let value = context.private_value();
        assert_eq!(value["generation"], session.generation());
        assert_eq!(value["port"], session.port());
        assert_eq!(value["token"], session.bridge_token());
        assert_ne!(value["token"], session.provider_token());
        assert_eq!(value["providerBuildId"], record.release.provider_build_id);
        let mut wrong = record.clone();
        wrong.release.provider_build_id = format!("sha256:{}", "e".repeat(64));
        assert!(NativeProviderContext::from_session(&wrong, &session).is_err());
        let (unknown_session, _unknown_client) =
            native_peer_fixture_with_state(&manager, &record, false, "unknown")
                .await
                .unwrap();
        let unknown = NativeProviderContext::from_session(&record, &unknown_session).unwrap();
        for existing_owner in [false, true] {
            let mut observed = record.clone();
            if existing_owner {
                observed.generation = 7;
                let (_fixture, _manager, _record, owned) = managed_connection_policy_fixture(None);
                manager
                    .owned_managed
                    .lock()
                    .unwrap()
                    .insert(record.connector_instance_id.clone(), Arc::new(owned));
            }
            let result = manager
                .observe_native_cold_resource(&observed, &unknown)
                .await;
            assert!(matches!(result, Err(PluginError::PluginBusy)),
                "native unknown must be checked before generation-zero or existing-owner shortcuts: {result:?}");
            let configuration = manager.get_configuration("rhino").unwrap();
            let result = manager
                .ensure_provider_with_native("rhino", &configuration, Some(&unknown))
                .await;
            assert!(
                matches!(result, Err(PluginError::PluginBusy)),
                "native unknown must refuse before Provider bootstrap"
            );
            assert!(manager.failed_preparations.lock().unwrap().is_empty());
            manager
                .owned_managed
                .lock()
                .unwrap()
                .remove(&record.connector_instance_id);
        }
        let configuration = manager.get_configuration("rhino").unwrap();
        let _mutator = manager.mutation.lock().await;
        let result = tokio::time::timeout(
            std::time::Duration::from_millis(100),
            manager.ensure_provider_with_native("rhino", &configuration, Some(&context)),
        )
        .await
        .expect("native preparation must not queue behind a quiescing mutator");
        assert!(matches!(result, Err(PluginError::PluginBusy)));
        assert!(manager.owned_managed.lock().unwrap().is_empty());
        assert!(manager.failed_preparations.lock().unwrap().is_empty());
    }

    #[tokio::test]
    #[cfg(windows)]
    async fn pending_native_uninstall_keeps_only_authenticated_observation() {
        for (previous_state, grant, stopping, replace_agent) in [
            ("quiescent", false, false, false),
            ("unknown", false, false, false),
            ("quiescent", true, true, false),
            ("unknown", true, true, false),
            ("quiescent", true, false, false),
            ("quiescent", true, true, true),
        ] {
            let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: 1,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &verified).unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &request,
                    &verified,
                    &root,
                    10,
                    bytes,
                )
                .await
                .unwrap();
            manager
                .finish_generic_install(&operation.operation_id, Ok(()))
                .unwrap();
            show_rhino_software(&directory, &manager);
            let (_, activation_server) =
                super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
            manager
                .activate_generic_native(&operation.operation_id, "rhino")
                .await
                .unwrap();
            activation_server.abort();
            // Only the isolated fixture synthesizes an old Provider generation.
            let store = directory.path().join("installations.jsonl");
            let content = std::fs::read_to_string(&store).unwrap();
            let mut lines: Vec<_> = content.lines().map(str::to_owned).collect();
            let mut last: serde_json::Value = serde_json::from_str(lines.last().unwrap()).unwrap();
            last["payload"]["installations"][0]["record"]["generation"] = serde_json::json!(7);
            last["payloadSha256"] =
                serde_json::json!(sha256(&canonical_bytes(&last["payload"]).unwrap()));
            *lines.last_mut().unwrap() =
                String::from_utf8(canonical_bytes(&last).unwrap()).unwrap();
            std::fs::write(store, format!("{}\n", lines.join("\n"))).unwrap();
            let record = manager.installer.package_records().unwrap().remove(0);
            let revision = manager.installer.records().unwrap().revision;
            let removal_id = uuid::Uuid::new_v4();
            manager
                .installer
                .prepare_package_uninstall("rhino", revision, removal_id, &*manager.market)
                .unwrap();
            let removal = manager
                .create_package_removal(
                    &record,
                    PluginOperationKindV2::Uninstall,
                    revision,
                    removal_id,
                )
                .unwrap();
            manager
                .finish_generic_install(&removal.operation_id, Err(PluginError::PluginBusy))
                .unwrap();
            let (captured, server) = super::process_test_fixture::agent_with_maintenance(
                &manager,
                if grant { "granted" } else { "busy" },
            )
            .await;
            assert!(manager.refresh_rhino_admission().await.unwrap().is_some(),
                "a retained uninstall must permit authenticated observation without engineering admission");
            let (peer, client) =
                native_peer_fixture_with_state(&manager, &record, false, previous_state)
                    .await
                    .unwrap();
            let observer = manager.clone();
            let observed = record.clone();
            let observation = tokio::spawn(async move {
                let activity = RhinoSessionActivityGuard::enter(
                    &observer.rhino_session_active,
                    &observer.rhino_session_changed,
                );
                observer
                    .observe_rhino_native_peer(&observed, peer, activity)
                    .await
            });
            let expected = if previous_state == "quiescent" {
                "idle"
            } else {
                "unknown"
            };
            let mut sample = serde_json::Value::Null;
            for _ in 0..100 {
                sample = captured
                    .lock()
                    .unwrap()
                    .iter()
                    .rev()
                    .find_map(|row| {
                        row["executionObservations"].as_array().and_then(|items| {
                            items
                                .iter()
                                .find(|item| item["generation"] == 7 && item["state"] == expected)
                                .cloned()
                        })
                    })
                    .unwrap_or_default();
                if (previous_state == "unknown" || !sample.is_null())
                    && manager
                        .rhino_lifecycle
                        .authenticated_bridge_generation()
                        .unwrap()
                        .is_some()
                {
                    break;
                }
                tokio::time::sleep(std::time::Duration::from_millis(25)).await;
            }
            assert!(manager
                .rhino_lifecycle
                .authenticated_bridge_generation()
                .unwrap()
                .is_some());
            if previous_state == "quiescent" {
                assert_eq!(
                    sample["state"], "idle",
                    "only the authenticated drain state can prove idle"
                );
            } else {
                assert!(captured.lock().unwrap().iter().all(|row|
                    row["executionObservations"].as_array().is_none_or(|items|
                        items.iter().all(|item| item["generation"] != 7 || item["state"] != "idle"))),
                    "unknown native state must never become idle; missing evidence also refuses maintenance");
            }
            assert!(manager.owned_managed.lock().unwrap().is_empty());
            assert!(manager.failed_preparations.lock().unwrap().is_empty());
            assert!(captured
                .lock()
                .unwrap()
                .iter()
                .all(|row| row["connectors"].as_array().is_none_or(Vec::is_empty)));
            assert_eq!(
                manager.installer.records().unwrap().revision,
                revision,
                "observation must not toggle native activation inside the retained transaction"
            );
            assert_eq!(runner.uninstalls.load(Ordering::SeqCst), 0);
            let configuration = manager.get_configuration("rhino").unwrap();
            assert!(matches!(
                manager
                    .ensure_provider_with_native("rhino", &configuration, None)
                    .await,
                Err(PluginError::PluginBusy)
            ));
            if grant {
                let maintenance = manager
                    .acquire_resource_maintenance("rhino", removal_id, "uninstall")
                    .await
                    .unwrap();
                manager
                    .package_maintenance
                    .lock()
                    .unwrap()
                    .insert(removal_id.to_string(), maintenance);
            }
            let replacement = if replace_agent {
                Some(super::process_test_fixture::agent(&manager).await)
            } else {
                None
            };
            let active_capture = replacement
                .as_ref()
                .map_or(&captured, |(capture, _)| capture);
            if stopping {
                manager
                    .quiesce_rhino_session(&record.connector_instance_id)
                    .await
                    .unwrap();
            } else {
                drop(client);
            }
            tokio::time::timeout(std::time::Duration::from_secs(3), observation)
                .await
                .unwrap()
                .unwrap()
                .unwrap();
            assert_eq!(manager.installer.records().unwrap().revision, revision);
            let after = active_capture
                .lock()
                .unwrap()
                .iter()
                .rev()
                .find_map(|row| {
                    row["executionObservations"].as_array().and_then(|items| {
                        items.iter().find(|item| item["generation"] == 7).cloned()
                    })
                })
                .unwrap_or_default();
            let terminal_idle =
                previous_state == "quiescent" && grant && stopping && !replace_agent;
            assert_eq!(after["state"].as_str() == Some("idle"), terminal_idle,
                "only a never-exposed observation session closed under its current uninstall grant can retain idle: {previous_state}/{grant}/{stopping}/{replace_agent}: {after}");
            if let Some((_, replacement_server)) = replacement {
                replacement_server.abort();
            }
            server.abort();
        }
    }

    #[tokio::test]
    #[cfg(windows)]
    async fn native_update_keeps_a_never_exposed_observer_terminal_after_controlled_close() {
        for credential_was_exported in [false, true] {
            let (directory, manager, verified, bytes, root, _) = setup_rhino_native();
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: 1,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &verified).unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &request,
                    &verified,
                    &root,
                    10,
                    bytes,
                )
                .await
                .unwrap();
            manager
                .finish_generic_install(&operation.operation_id, Ok(()))
                .unwrap();
            show_rhino_software(&directory, &manager);
            let (_, activation_server) =
                super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
            manager
                .activate_generic_native(&operation.operation_id, "rhino")
                .await
                .unwrap();
            activation_server.abort();

            // Fixture only: represent a resource used in the previous Host lifetime.
            let store = directory.path().join("installations.jsonl");
            let content = std::fs::read_to_string(&store).unwrap();
            let mut lines: Vec<_> = content.lines().map(str::to_owned).collect();
            let mut last: serde_json::Value = serde_json::from_str(lines.last().unwrap()).unwrap();
            last["payload"]["installations"][0]["record"]["generation"] = serde_json::json!(7);
            last["payloadSha256"] =
                serde_json::json!(sha256(&canonical_bytes(&last["payload"]).unwrap()));
            *lines.last_mut().unwrap() =
                String::from_utf8(canonical_bytes(&last).unwrap()).unwrap();
            std::fs::write(store, format!("{}\n", lines.join("\n"))).unwrap();
            let record = manager.installer.package_records().unwrap().remove(0);
            let (captured, server) =
                super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
            manager.refresh_rhino_admission().await.unwrap();
            let (peer, _client) = native_peer_fixture(&manager, &record, false).await.unwrap();
            manager.rhino_lifecycle.begin_connect().unwrap();
            manager
                .rhino_lifecycle
                .authenticate_bridge(AuthenticatedBridge {
                    release_digest: record.archive_digest.clone(),
                    generation: peer.generation(),
                    port: peer.port(),
                    capability_digest: peer.capability_digest().to_owned(),
                })
                .unwrap();
            let context = NativeProviderContext::from_session(&record, &peer).unwrap();
            manager
                .observe_native_cold_resource(&record, &context)
                .await
                .unwrap();
            let update_id = uuid::Uuid::new_v4();
            let maintenance = manager
                .acquire_resource_maintenance("rhino", update_id, "update")
                .await
                .unwrap();
            manager
                .package_maintenance
                .lock()
                .unwrap()
                .insert(update_id.to_string(), maintenance);
            assert!(manager.owned_managed.lock().unwrap().is_empty());
            assert!(manager.failed_preparations.lock().unwrap().is_empty());
            context
                .execution_credential_exported
                .store(credential_was_exported, Ordering::Release);

            // The authenticated, observation-only session is closed under its exact
            // update grant. This is not ordinary disconnect or engineering success.
            // Match the listener's close callback: stop admission, drop the peer,
            // retain its proof, then publish. The outer quiesce method publishes
            // only after this callback releases its activity guard.
            manager.rhino_lifecycle.stop_by_user().unwrap();
            drop(peer);
            manager
                .retain_closed_native_observation(&record, &context)
                .await
                .unwrap();
            manager.publish_snapshot().await.unwrap();
            let after = captured
                .lock()
                .unwrap()
                .iter()
                .rev()
                .find_map(|row| {
                    row["executionObservations"].as_array().and_then(|items| {
                        items.iter().find(|item| item["generation"] == 7).cloned()
                    })
                })
                .unwrap();
            assert_eq!(after["state"], if credential_was_exported { "unknown" } else { "idle" },
            "only an authenticated never-exposed observer closed under its update grant may retain terminal proof");
            server.abort();
        }
    }

    #[tokio::test]
    #[cfg(windows)]
    async fn native_cold_observation_requires_quiescent_peer_and_revokes_on_disconnect() {
        for (previous_state, uninstall) in [
            ("quiescent", false),
            ("unknown", false),
            ("quiescent", true),
            ("unknown", true),
        ] {
            let (directory, manager, verified, bytes, root, _runner) = setup_rhino_native();
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "rhino".into(),
                expected_revision: 1,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &verified).unwrap();
            manager
                .commit_generic_package(
                    &operation.operation_id,
                    &request,
                    &verified,
                    &root,
                    10,
                    bytes,
                )
                .await
                .unwrap();
            manager
                .finish_generic_install(&operation.operation_id, Ok(()))
                .unwrap();
            show_rhino_software(&directory, &manager);
            let (_, server) =
                super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
            manager
                .activate_generic_native(&operation.operation_id, "rhino")
                .await
                .unwrap();
            server.abort();
            // Temporary fixture journal represents a previous generation without a live owner.
            let journal = directory.path().join("installations.jsonl");
            let content = std::fs::read_to_string(&journal).unwrap();
            let mut lines: Vec<_> = content.lines().map(str::to_owned).collect();
            let mut last: serde_json::Value = serde_json::from_str(lines.last().unwrap()).unwrap();
            last["payload"]["installations"][0]["record"]["generation"] = serde_json::json!(7);
            last["payloadSha256"] =
                serde_json::json!(sha256(&canonical_bytes(&last["payload"]).unwrap()));
            *lines.last_mut().unwrap() =
                String::from_utf8(canonical_bytes(&last).unwrap()).unwrap();
            std::fs::write(journal, format!("{}\n", lines.join("\n"))).unwrap();
            if uninstall {
                manager
                    .installer
                    .set_package_enabled(
                        "rhino",
                        manager.installer.records().unwrap().revision,
                        false,
                        &*manager.market,
                    )
                    .unwrap();
            }
            let record = manager.installer.package_records().unwrap().remove(0);
            assert_eq!(record.generation, 7, "isolated old-generation fixture");
            let (captured, server) = super::process_test_fixture::agent_with_maintenance(
                &manager,
                if uninstall { "granted" } else { "busy" },
            )
            .await;
            manager.publish_snapshot().await.unwrap();
            let initial_publications = captured.lock().unwrap().len();
            let (peer, client) =
                native_peer_fixture_with_state(&manager, &record, false, previous_state)
                    .await
                    .unwrap();
            let observer = manager.clone();
            let observed = record.clone();
            let observation = tokio::spawn(async move {
                observer
                    .observe_rhino_native_peer(
                        &observed,
                        peer,
                        RhinoSessionActivityGuard::enter(
                            &observer.rhino_session_active,
                            &observer.rhino_session_changed,
                        ),
                    )
                    .await
            });
            let mut before = serde_json::Value::Null;
            for _ in 0..100 {
                before = captured
                    .lock()
                    .unwrap()
                    .iter()
                    .rev()
                    .find_map(|snapshot| {
                        snapshot["executionObservations"]
                            .as_array()
                            .and_then(|items| {
                                items.iter().find(|item| item["generation"] == 7).cloned()
                            })
                    })
                    .unwrap_or_default();
                if captured.lock().unwrap().len() > initial_publications
                    && before["state"]
                        == if previous_state == "quiescent" {
                            "idle"
                        } else {
                            "unknown"
                        }
                {
                    break;
                }
                tokio::time::sleep(std::time::Duration::from_millis(25)).await;
            }
            if uninstall {
                // Match the production uninstall's existing mutation owner.
                let _mutator = manager.mutation.lock().await;
                let operation = uuid::Uuid::new_v4();
                let maintenance = manager
                    .acquire_resource_maintenance("rhino", operation, "uninstall")
                    .await
                    .unwrap();
                manager
                    .installer
                    .prepare_package_uninstall(
                        "rhino",
                        manager.installer.records().unwrap().revision,
                        operation,
                        &*manager.market,
                    )
                    .unwrap();
                manager
                    .package_maintenance
                    .lock()
                    .unwrap()
                    .insert(operation.to_string(), maintenance);
                assert!(manager.owned_managed.lock().unwrap().is_empty());
                assert!(manager.failed_preparations.lock().unwrap().is_empty());
                manager
                    .quiesce_rhino_session(&record.connector_instance_id)
                    .await
                    .unwrap();
            } else {
                drop(client);
            }
            tokio::time::timeout(std::time::Duration::from_secs(3), observation)
                .await
                .unwrap()
                .unwrap()
                .unwrap();
            let after = captured
                .lock()
                .unwrap()
                .iter()
                .rev()
                .find_map(|snapshot| {
                    snapshot["executionObservations"]
                        .as_array()
                        .and_then(|items| {
                            items.iter().find(|item| item["generation"] == 7).cloned()
                        })
                })
                .unwrap_or_default();
            manager.shutdown().await;
            server.abort();
            assert_eq!(before["state"], if previous_state == "quiescent" {"idle"} else {"unknown"}, "only authenticated previous-session evidence may authorize the old native generation");
            assert_eq!(
                after["state"], if uninstall && previous_state == "quiescent" { "idle" } else { "unknown" },
                "ordinary loss stays unknown; an explicitly closed never-exposed disabled session may settle its original uninstall"
            );
            if previous_state == "quiescent" {
                assert!(after["sequence"].as_u64().unwrap() > before["sequence"].as_u64().unwrap());
            }
        }
    }

    #[tokio::test]
    #[cfg(windows)]
    async fn test_current_native_peer_is_observed_without_provider_ready_and_loss_returns_pending()
    {
        use super::super::host::installer::NativeActivationStateV2;
        let (directory, manager, verified, bytes, root, runner) = setup_rhino_native();
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        manager
            .finish_generic_install(&operation.operation_id, Ok(()))
            .unwrap();
        show_rhino_software(&directory, &manager);
        let (_, installation_server) =
            super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
        manager
            .activate_generic_native(&operation.operation_id, "rhino")
            .await
            .unwrap();
        installation_server.abort();
        let (captured, observation_server) =
            super::process_test_fixture::agent_with_maintenance_capture(&manager, "busy", true)
                .await;
        let record = manager.installer.package_records().unwrap().remove(0);
        assert_eq!(
            native_peer_fixture(&manager, &record, true).await.err(),
            Some(PluginError::AttachmentRejected)
        );
        assert_eq!(
            manager.installer.package_records().unwrap()[0].native_activation,
            NativeActivationStateV2::PendingStart
        );
        let configuration_before = manager.installer.configuration("rhino").unwrap();
        let (session, client) = native_peer_fixture(&manager, &record, false).await.unwrap();
        let observer = manager.clone();
        let observed = record.clone();
        let observation = tokio::spawn(async move {
            observer
                .observe_rhino_native_peer(
                    &observed,
                    session,
                    RhinoSessionActivityGuard::enter(
                        &observer.rhino_session_active,
                        &observer.rhino_session_changed,
                    ),
                )
                .await
        });
        for _ in 0..100 {
            if manager.installer.package_records().unwrap()[0].native_activation
                == NativeActivationStateV2::Active
            {
                break;
            }
            tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        }
        assert_eq!(
            manager.installer.package_records().unwrap()[0].native_activation,
            NativeActivationStateV2::Active
        );
        assert_eq!(
            manager.installer.package_records().unwrap()[0].generation,
            0
        );
        let view = manager.get("rhino").unwrap();
        assert!(!view.mcp_ready && !view.engineering_ready);
        assert!(
            manager.owned_managed.lock().unwrap().is_empty()
                && manager.runtime.lock().unwrap().is_empty()
        );
        assert_eq!(
            manager
                .installer
                .configuration("rhino")
                .unwrap()
                .effective_resource_revision,
            configuration_before.effective_resource_revision
        );
        assert_eq!(runner.installs.load(Ordering::SeqCst), 1);
        // The authenticated observation survives a complete health-check tick,
        // independently of a Provider that has not reached ready.
        tokio::time::sleep(std::time::Duration::from_millis(600)).await;
        assert_eq!(
            manager.installer.package_records().unwrap()[0].native_activation,
            NativeActivationStateV2::Active
        );
        assert!(
            captured.lock().unwrap().is_empty(),
            "read-only native observation must not request exclusive maintenance"
        );
        drop(client);
        tokio::time::timeout(std::time::Duration::from_secs(2), observation)
            .await
            .unwrap()
            .unwrap()
            .unwrap();
        assert_eq!(
            manager.installer.package_records().unwrap()[0].native_activation,
            NativeActivationStateV2::PendingStart
        );
        // Stale persisted loading evidence is downgraded before a new connection attempt.
        manager
            .installer
            .observe_native_loading(&record, true)
            .unwrap();
        manager.refresh_rhino_admission().await.unwrap();
        assert_eq!(
            manager.installer.package_records().unwrap()[0].native_activation,
            NativeActivationStateV2::PendingStart
        );
        // An immutable target that changed while handshake was in flight cannot be observed active.
        let (session, _client) = native_peer_fixture(&manager, &record, false).await.unwrap();
        manager
            .installer
            .record_native_state(
                &record.connector_instance_id,
                NativeActivationStateV2::Repair,
                PluginError::ResultUnknown,
            )
            .unwrap();
        assert_eq!(
            manager
                .observe_rhino_native_peer(
                    &record,
                    session,
                    RhinoSessionActivityGuard::enter(
                        &manager.rhino_session_active,
                        &manager.rhino_session_changed
                    )
                )
                .await
                .unwrap_err(),
            PluginError::RevisionConflict
        );
        assert_eq!(
            manager.installer.package_records().unwrap()[0].native_activation,
            NativeActivationStateV2::Repair
        );
        observation_server.abort();
    }

    #[tokio::test]
    async fn native_session_releases_physical_owner_before_slow_final_publication() {
        let (directory, manager, verified, bytes, root, _runner) = setup_rhino_native();
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        manager
            .finish_generic_install(&operation.operation_id, Ok(()))
            .unwrap();
        show_rhino_software(&directory, &manager);
        let (_, install_server) =
            super::process_test_fixture::agent_with_maintenance(&manager, "granted").await;
        manager
            .activate_generic_native(&operation.operation_id, "rhino")
            .await
            .unwrap();
        install_server.abort();
        let (_, server) =
            super::process_test_fixture::agent_with_maintenance(&manager, "busy").await;
        let record = manager.installer.package_records().unwrap().remove(0);
        let (peer, client) = native_peer_fixture(&manager, &record, false).await.unwrap();
        let observer = manager.clone();
        let observation = tokio::spawn(async move {
            let _activity = RhinoSessionActivityGuard::enter(
                &observer.rhino_session_active,
                &observer.rhino_session_changed,
            );
            observer
                .observe_rhino_native_peer(&record, peer, _activity)
                .await
        });
        tokio::time::timeout(std::time::Duration::from_secs(3), async {
            while manager.installer.package_records().unwrap()[0].native_activation
                != super::super::host::installer::NativeActivationStateV2::Active
            {
                tokio::time::sleep(std::time::Duration::from_millis(10)).await;
            }
        })
        .await
        .unwrap();
        // Hold the existing publication writer, like a slow authenticated ACK.
        let publication = manager.snapshot_publish.lock().await;
        manager.rhino_stop.notify_one();
        let released = tokio::time::timeout(std::time::Duration::from_secs(2), async {
            while manager.rhino_session_active.load(Ordering::Acquire) {
                tokio::time::sleep(std::time::Duration::from_millis(10)).await;
            }
        })
        .await
        .is_ok();
        drop(publication);
        drop(client);
        tokio::time::timeout(std::time::Duration::from_secs(3), observation)
            .await
            .unwrap()
            .unwrap()
            .unwrap();
        server.abort();
        assert!(
            released,
            "a released physical Bridge must not remain active behind a final publication ACK"
        );
    }

    fn setup_package(native: bool, package_id: &str, required_secret: bool) -> ManagerFixture {
        setup_package_with_skill(native, package_id, required_secret, false)
    }

    fn setup_package_with_skill(
        native: bool,
        package_id: &str,
        required_secret: bool,
        valid_skill: bool,
    ) -> ManagerFixture {
        let (mut verified, mut bytes, root, _, mut receipt) =
            super::generic_transaction_fixtures::signed_package(
                false,
                native,
                package_id,
                required_secret,
                "0.1.0",
            );
        if valid_skill {
            use std::io::Write;
            let mut archive = zip::ZipArchive::new(Cursor::new(&bytes)).unwrap();
            let mut files = BTreeMap::new();
            for index in 0..archive.len() {
                let mut file = archive.by_index(index).unwrap();
                let mut content = Vec::new();
                file.read_to_end(&mut content).unwrap();
                files.insert(file.name().to_owned(), content);
            }
            drop(archive);
            files.insert("skills/fixture/SKILL.md".into(), b"---\nname: fixture\ndescription: Signed static fixture skill\n---\n\nHOST_SIGNED_SKILL_BODY\n".to_vec());
            let inventory = canonical_bytes(&serde_json::json!({ "schemaVersion": 1, "files": files.iter()
                .filter(|(path, _)| !matches!(path.as_str(), "files.json" | "release.json"))
                .map(|(path, content)| serde_json::json!({"path": path, "byteLength": content.len(), "sha256": sha256(content)}))
                .collect::<Vec<_>>() })).unwrap();
            receipt.release.files_digest = sha256(&inventory);
            files.insert("files.json".into(), inventory);
            files.insert(
                "release.json".into(),
                canonical_bytes(&receipt.release).unwrap(),
            );
            let mut writer = zip::ZipWriter::new(Cursor::new(Vec::new()));
            for (path, content) in files {
                writer
                    .start_file(path, zip::write::SimpleFileOptions::default())
                    .unwrap();
                writer.write_all(&content).unwrap();
            }
            bytes = writer.finish().unwrap().into_inner();
            receipt.archive.byte_length = bytes.len() as u64;
            receipt.archive.sha256 = sha256(&bytes);
            receipt.signature = SigningKey::from_bytes(&[9; 32])
                .sign(&receipt.signing_bytes().unwrap())
                .to_bytes()
                .iter()
                .map(|byte| format!("{byte:02x}"))
                .collect();
            verified = fixture_trust().verify(&receipt, 10, None).unwrap();
        }
        let key = SigningKey::from_bytes(&[9; 32]);
        let trust = PublisherTrust::with_scopes(
            [("fixture".into(), key.verifying_key().to_bytes())],
            [(
                "fixture".into(),
                PublisherScope {
                    repository_identity: OFFICIAL_REPOSITORY.into(),
                    release_packages: BTreeSet::from([package_id.into()]),
                    marketplace_packages: BTreeSet::from([package_id.into()]),
                },
            )],
        );
        let files = market_files(receipt, &bytes, 1, vec![]);
        let directory = tempfile::tempdir().unwrap();
        let mut market = MarketplaceClient::open(directory.path(), trust).unwrap();
        market
            .refresh_tree(&OfficialSourceV1::approved(), &"1".repeat(40), files, 10)
            .unwrap();
        let manager = PluginManager::open_with_market(directory.path(), market).unwrap();
        manager.final_install_clock.store(10, Ordering::Release);
        (directory, manager, verified, bytes, root)
    }

    #[tokio::test]
    async fn operation_verified_inputs_reject_each_tampered_asset_before_any_publication() {
        for target in [
            "plugin.json",
            "configuration.schema.json",
            "tool-preview.json",
        ] {
            let (_directory, manager, verified, bytes, root) = setup(false);
            manager
                .installer
                .install_package(
                    &verified,
                    &bytes,
                    &super::super::host::installer::PackageInstallOperationContext {
                        cancelled: &AtomicBool::new(false),
                        operation_id: uuid::Uuid::new_v4(),
                        connector_id: &format!("ci_{}", "7".repeat(32)),
                        expected_revision: 1,
                        accepted_at: 10,
                        trusted_plugin_root: &root,
                        report_stage: |_| {},
                    },
                )
                .unwrap();
            let record = manager.installer.package_records().unwrap().remove(0);
            let configuration = manager.get_configuration("fixture-engineering").unwrap();
            let manifest = manager.manifest("fixture-engineering").unwrap();
            let name = if target == "configuration.schema.json" {
                manifest
                    .native
                    .as_ref()
                    .unwrap()
                    .configuration_schema_path
                    .as_str()
            } else {
                target
            };
            manager
                .installer
                .verify_package_record(&record, &*manager.market)
                .unwrap();
            let path = manager
                .installer
                .package_path(&record.release)
                .unwrap()
                .join(name);
            let mut changed = std::fs::read(&path).unwrap();
            changed.push(b' ');
            std::fs::write(&path, changed).unwrap();
            if target != "plugin.json" {
                assert!(
                    matches!(
                        manager
                            .installer
                            .package_file(&record, name, 4 * 1024 * 1024),
                        Err(PluginError::Tampered)
                    ),
                    "actual bytes must remain hash-bound after full package validation"
                );
            }
            let (captured, server) = super::process_test_fixture::agent(&manager).await;
            assert!(matches!(
                manager.get_configuration("fixture-engineering"),
                Err(PluginError::Tampered)
            ));
            assert!(matches!(
                manager.save_configuration("fixture-engineering", 2, serde_json::json!({})),
                Err(PluginError::Tampered)
            ));
            assert!(matches!(
                manager
                    .ensure_provider("fixture-engineering", &configuration)
                    .await,
                Err(PluginError::Tampered)
            ));
            assert!(matches!(
                manager.publish_snapshot().await,
                Err(PluginError::Tampered)
            ));
            assert!(captured.lock().unwrap().is_empty());
            assert_eq!(
                manager
                    .installer
                    .configuration("fixture-engineering")
                    .unwrap()
                    .revision,
                0
            );
            server.abort();
        }
    }

    #[test]
    fn verified_configuration_save_projects_saved_record_and_keeps_owner_revision_cas() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "7".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let saved = manager
            .save_configuration("fixture-engineering", 2, serde_json::json!({}))
            .unwrap();
        let actual = manager
            .installer
            .configuration("fixture-engineering")
            .unwrap();
        assert_eq!(saved.revision, actual.revision);
        assert_eq!(saved.values, actual.values);
        assert!(saved.pending_apply);
        assert_eq!(saved.effective_resource_revision, 0);
        assert!(matches!(
            manager.save_configuration("fixture-engineering", 2, serde_json::json!({})),
            Err(PluginError::RevisionConflict)
        ));
        assert_eq!(
            manager
                .get_configuration("fixture-engineering")
                .unwrap()
                .revision,
            saved.revision
        );
    }

    #[test]
    fn ordinary_configuration_save_persists_without_required_key_or_apply_ack() {
        let (_directory, manager, verified, bytes, root) =
            setup_package(false, "fixture-engineering", true);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &crate::plugins::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "a".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let saved = manager.save_configuration("fixture-engineering", 2, serde_json::json!({}));
        assert!(
            saved.is_ok(),
            "valid ordinary save must persist without a required key: {:?}",
            saved.as_ref().err()
        );
        let read = manager.get_configuration("fixture-engineering").unwrap();
        assert_eq!(read.revision, 1);
        assert_eq!(read.values, serde_json::json!({}));
        assert!(!read.secret_slots[0].configured);
    }

    #[tokio::test]
    async fn actual_snapshot_contains_complete_installed_inventory_without_runtime() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "7".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let (snapshots, server) = super::process_test_fixture::agent(&manager).await;
        manager.publish_snapshot().await.unwrap();
        let snapshot = snapshots.lock().unwrap().last().unwrap().clone();
        server.abort();
        assert_eq!(snapshot["schemaVersion"], 2);
        assert_eq!(
            snapshot["installations"][0]["resource"]["identity"]["packageId"],
            "fixture-engineering"
        );
        assert_eq!(
            snapshot["installations"][0]["resource"]["configurationRevision"],
            0
        );
        assert_eq!(
            snapshot["installations"][0]["resource"]["resourceRevision"],
            0
        );
        assert_eq!(snapshot["installations"][0]["enabled"], true);
        assert_eq!(snapshot["installations"][0]["generation"], 0);
        assert_eq!(snapshot["connectors"], serde_json::json!([]));
        assert_eq!(snapshot["executionObservations"], serde_json::json!([]));
    }

    #[tokio::test]
    async fn generic_secret_busy_calls_agent_before_any_native_secret_access() {
        use crate::plugins::host::secrets::{CredentialValue, PluginSecretStore};
        #[derive(Default)]
        struct CountingStore(AtomicU64);
        impl PluginSecretStore for CountingStore {
            fn read(&self, _: &str) -> Result<Option<CredentialValue>, PluginError> {
                self.0.fetch_add(1, Ordering::SeqCst);
                Ok(None)
            }
            fn write(&self, _: &str, _: &CredentialValue) -> Result<(), PluginError> {
                self.0.fetch_add(1, Ordering::SeqCst);
                Ok(())
            }
            fn delete(&self, _: &str) -> Result<(), PluginError> {
                self.0.fetch_add(1, Ordering::SeqCst);
                Ok(())
            }
        }
        let (_directory, mut manager, verified, bytes, root) =
            setup_package(false, "dlubal-rfem", true);
        let store = Arc::new(CountingStore::default());
        let owner = Arc::get_mut(&mut manager).unwrap();
        owner.packages.dlubal_rfem = Arc::new(dlubal_rfem::Package::with_store(
            owner.installer.clone(),
            store.clone(),
            [0; 32],
        ));
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "7".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let (_snapshots, server) = super::process_test_fixture::agent(&manager).await;
        let result = manager
            .set_secret_generic(super::super::commands::SetPluginSecretRequestV1 {
                package_id: "dlubal-rfem".into(),
                expected_revision: 2,
                request_id: uuid::Uuid::new_v4(),
                field_id: "dlubal-api-key".into(),
                value: "manual-fixture-only".into(),
            })
            .await;
        server.abort();
        assert!(matches!(result, Err(PluginError::PluginBusy)), "{result:?}");
        assert_eq!(store.0.load(Ordering::SeqCst), 0);
        assert_eq!(manager.installer.records().unwrap().revision, 2);
    }

    #[tokio::test]
    async fn fixed_verification_missing_key_rejects_before_agent_sdk() {
        let (_directory, manager, verified, bytes, root) =
            setup_package(false, "dlubal-rfem", true);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "7".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let result = manager
            .verify_connection(super::super::commands::VerifyPluginConnectionRequestV1 {
                package_id: "dlubal-rfem".into(),
                expected_revision: 2,
                request_id: uuid::Uuid::new_v4(),
            })
            .await;
        assert!(
            matches!(result, Err(PluginError::MissingSecret)),
            "no key, no Agent SDK: {result:?}"
        );
        assert_eq!(manager.installer.records().unwrap().revision, 2);
    }

    #[tokio::test]
    #[ignore = "requires the independent Agent environment and production control HTTP helper"]
    async fn actual_secret_callers_use_production_control_handlers_and_exact_completion() {
        use crate::plugins::host::secrets::{CredentialValue, PluginSecretStore};
        #[derive(Default)]
        struct NativeFixture {
            values: StdMutex<BTreeMap<String, Vec<u8>>>,
            reads: AtomicU64,
            writes: AtomicU64,
            deletes: AtomicU64,
        }
        impl PluginSecretStore for NativeFixture {
            fn read(&self, target: &str) -> Result<Option<CredentialValue>, PluginError> {
                self.reads.fetch_add(1, Ordering::SeqCst);
                self.values
                    .lock()
                    .unwrap()
                    .get(target)
                    .map(|value| CredentialValue::new(value.clone()))
                    .transpose()
            }
            fn write(&self, target: &str, value: &CredentialValue) -> Result<(), PluginError> {
                self.writes.fetch_add(1, Ordering::SeqCst);
                self.values
                    .lock()
                    .unwrap()
                    .insert(target.into(), value.expose().to_vec());
                Ok(())
            }
            fn delete(&self, target: &str) -> Result<(), PluginError> {
                self.deletes.fetch_add(1, Ordering::SeqCst);
                self.values.lock().unwrap().remove(target);
                Ok(())
            }
            fn read_target(&self, target: &str) -> Result<Option<CredentialValue>, PluginError> {
                self.read(target)
            }
            fn write_target(
                &self,
                target: &str,
                value: &CredentialValue,
            ) -> Result<(), PluginError> {
                self.write(target, value)
            }
            fn delete_target(&self, target: &str) -> Result<(), PluginError> {
                self.delete(target)
            }
        }
        let (_directory, mut manager, verified, bytes, root) =
            setup_package(false, "dlubal-rfem", true);
        let native = Arc::new(NativeFixture::default());
        let owner = Arc::get_mut(&mut manager).unwrap();
        owner.packages.dlubal_rfem = Arc::new(dlubal_rfem::Package::with_store(
            owner.installer.clone(),
            native.clone(),
            [0; 32],
        ));
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "7".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
        let held = manager
            .acquire_resource_maintenance("dlubal-rfem", uuid::Uuid::new_v4(), "configure")
            .await
            .unwrap();
        let busy = manager
            .set_secret_generic(super::super::commands::SetPluginSecretRequestV1 {
                package_id: "dlubal-rfem".into(),
                expected_revision: 2,
                request_id: uuid::Uuid::new_v4(),
                field_id: "dlubal-api-key".into(),
                value: "busy-must-not-touch-native".into(),
            })
            .await;
        assert!(
            matches!(busy, Err(PluginError::PluginBusy)),
            "actual production busy: {busy:?}"
        );
        assert_eq!(native.writes.load(Ordering::SeqCst), 0);
        assert_eq!(native.reads.load(Ordering::SeqCst), 0);
        assert_eq!(native.deletes.load(Ordering::SeqCst), 0);
        held.finish("compensated").await.unwrap();
        let saved = manager
            .set_secret_generic(super::super::commands::SetPluginSecretRequestV1 {
                package_id: "dlubal-rfem".into(),
                expected_revision: 2,
                request_id: uuid::Uuid::new_v4(),
                field_id: "dlubal-api-key".into(),
                value: "manual-live-fixture-only".into(),
            })
            .await;
        if saved.is_err() {
            drop(stdin);
            let _ = child.wait().await;
            panic!("actual production handler key save failed: {saved:?}");
        }
        let saved = saved.unwrap();
        assert_eq!(native.writes.load(Ordering::SeqCst), 1);
        let deleted = manager
            .delete_secret_generic(super::super::commands::DeletePluginSecretRequestV1 {
                package_id: "dlubal-rfem".into(),
                expected_revision: saved.revision,
                request_id: uuid::Uuid::new_v4(),
                field_id: "dlubal-api-key".into(),
            })
            .await;
        assert!(
            deleted.is_ok(),
            "actual production handler delete failed: {deleted:?}"
        );
        // Signed fixture journal recovery seam: represent a prior generation whose owned
        // process/status decoder is absent after Host restart, never a genuine software run.
        let journal = _directory.path().join("installations.jsonl");
        let content = std::fs::read_to_string(&journal).unwrap();
        let mut lines: Vec<String> = content.lines().map(str::to_owned).collect();
        let mut last: serde_json::Value = serde_json::from_str(lines.last().unwrap()).unwrap();
        last["payload"]["installations"][0]["record"]["generation"] = serde_json::json!(1);
        last["payloadSha256"] =
            serde_json::json!(sha256(&canonical_bytes(&last["payload"]).unwrap()));
        *lines.last_mut().unwrap() = String::from_utf8(canonical_bytes(&last).unwrap()).unwrap();
        std::fs::write(&journal, format!("{}\n", lines.join("\n"))).unwrap();
        let before = (
            native.reads.load(Ordering::SeqCst),
            native.writes.load(Ordering::SeqCst),
            native.deletes.load(Ordering::SeqCst),
        );
        let unknown = manager
            .set_secret_generic(super::super::commands::SetPluginSecretRequestV1 {
                package_id: "dlubal-rfem".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
                field_id: "dlubal-api-key".into(),
                value: "unknown-zero-native".into(),
            })
            .await;
        assert!(
            matches!(unknown, Err(PluginError::PluginBusy)),
            "actual recovered Unknown: {unknown:?}"
        );
        let stopped = manager
            .stop_owned_provider(
                "dlubal-rfem",
                manager.installer.records().unwrap().revision,
                uuid::Uuid::new_v4(),
            )
            .await;
        assert!(
            matches!(stopped, Err(PluginError::PluginBusy)),
            "recovered unknown inventory must protect generic Stop: {stopped:?}"
        );
        assert_eq!(
            before,
            (
                native.reads.load(Ordering::SeqCst),
                native.writes.load(Ordering::SeqCst),
                native.deletes.load(Ordering::SeqCst)
            )
        );
        drop(stdin);
        tokio::time::timeout(std::time::Duration::from_secs(10), child.wait())
            .await
            .unwrap()
            .unwrap();
        assert!(
            deleted.is_ok(),
            "actual production handler delete failed: {deleted:?}"
        );
        assert_eq!(native.deletes.load(Ordering::SeqCst), 1);
        assert_eq!(
            manager.installer.package_records().unwrap()[0].generation,
            1
        );
    }

    #[tokio::test]
    #[ignore = "requires HOST_PREPARE_FIXTURE_ARCHIVE and the production control HTTP helper"]
    async fn missing_key_prepare_compensates_so_a_later_key_save_can_acquire() {
        let archive = PathBuf::from(std::env::var_os("HOST_PREPARE_FIXTURE_ARCHIVE").unwrap());
        let actual_bytes = std::fs::read(archive).unwrap();
        let mut actual = zip::ZipArchive::new(Cursor::new(actual_bytes)).unwrap();
        let (_old, synthetic, root, _, mut receipt) =
            super::generic_transaction_fixtures::signed_package(
                false,
                false,
                "fixture-engineering",
                true,
                "0.1.0",
            );
        let mut zip = zip::ZipArchive::new(Cursor::new(synthetic)).unwrap();
        let names: Vec<_> = zip
            .file_names()
            .filter(|name| !matches!(*name, "files.json" | "release.json"))
            .map(str::to_owned)
            .collect();
        let mut files = Vec::new();
        for name in names {
            let mut bytes = Vec::new();
            zip.by_name(&name).unwrap().read_to_end(&mut bytes).unwrap();
            files.push((name, bytes));
        }
        for name in ["startup-envelope.schema.json", "lifecycle.schema.json"] {
            let mut bytes = Vec::new();
            actual
                .by_name(name)
                .unwrap()
                .read_to_end(&mut bytes)
                .unwrap();
            files.push((name.to_owned(), bytes));
        }
        let inventory = canonical_bytes(&serde_json::json!({"schemaVersion":1,"files":files.iter()
            .map(|(name, bytes)| serde_json::json!({"path":name,"byteLength":bytes.len(),"sha256":sha256(bytes)}))
            .collect::<Vec<_>>()})).unwrap();
        receipt.release.files_digest = sha256(&inventory);
        files.push(("files.json".into(), inventory));
        files.push((
            "release.json".into(),
            canonical_bytes(&receipt.release).unwrap(),
        ));
        use std::io::Write;
        let mut archive = zip::ZipWriter::new(Cursor::new(Vec::new()));
        for (name, bytes) in files {
            archive
                .start_file(name, zip::write::SimpleFileOptions::default())
                .unwrap();
            archive.write_all(&bytes).unwrap();
        }
        let bytes = archive.finish().unwrap().into_inner();
        receipt.archive.sha256 = sha256(&bytes);
        receipt.archive.byte_length = bytes.len() as u64;
        receipt.signature = SigningKey::from_bytes(&[9; 32])
            .sign(&receipt.signing_bytes().unwrap())
            .to_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect();
        let trust = fixture_trust();
        let verified = trust.verify(&receipt, 10, None).unwrap();
        let directory = tempfile::tempdir().unwrap();
        let mut market = MarketplaceClient::open(directory.path(), trust).unwrap();
        market
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"1".repeat(40),
                market_files(receipt, &bytes, 1, vec![]),
                10,
            )
            .unwrap();
        let manager = PluginManager::open_with_market(directory.path(), market).unwrap();
        manager.final_install_clock.store(10, Ordering::Release);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "7".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let state_path = directory.path().join("installations.jsonl");
        let mut lines: Vec<String> = std::fs::read_to_string(&state_path)
            .unwrap()
            .lines()
            .map(str::to_owned)
            .collect();
        let mut last: serde_json::Value = serde_json::from_str(lines.last().unwrap()).unwrap();
        last["payload"]["installations"][0]["record"]["softwareIdentity"] = serde_json::json!({
            "safeIdentity":format!("si_{}", "a".repeat(32)),"displayName":"Synthetic fixture",
            "product":"fixture-engineering","exactBuild":"synthetic-1","architecture":"x86_64","compatibility":"compatible"});
        last["payloadSha256"] =
            serde_json::json!(sha256(&canonical_bytes(&last["payload"]).unwrap()));
        *lines.last_mut().unwrap() = String::from_utf8(canonical_bytes(&last).unwrap()).unwrap();
        std::fs::write(state_path, format!("{}\n", lines.join("\n"))).unwrap();
        let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
        let configuration = manager.get_configuration("fixture-engineering").unwrap();
        let failed = manager
            .ensure_provider("fixture-engineering", &configuration)
            .await;
        assert!(
            matches!(failed, Err(PluginError::MissingSecret)),
            "{failed:?}"
        );
        let subsequent = manager
            .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "configure")
            .await;
        let admitted = subsequent.is_ok();
        if let Ok(maintenance) = subsequent {
            maintenance.finish("compensated").await.unwrap();
        }
        drop(stdin);
        child.wait().await.unwrap();
        assert!(
            admitted,
            "a known missing-key failure must not leak its actual Agent grant"
        );
        assert_eq!(
            manager.installer.package_records().unwrap()[0].generation,
            0
        );
    }

    #[tokio::test]
    async fn prepare_requires_signed_startup_schema_without_manufacturing_epochs() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "7".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let configuration = manager.get_configuration("fixture-engineering").unwrap();
        let result = manager
            .ensure_provider("fixture-engineering", &configuration)
            .await;
        assert!(
            matches!(result, Err(PluginError::InvalidContract)),
            "{result:?}"
        );
        let stored = manager
            .installer
            .configuration("fixture-engineering")
            .unwrap();
        assert_eq!(
            (stored.revision, stored.effective_resource_revision),
            (0, 0)
        );
        assert_eq!(
            manager.installer.package_records().unwrap()[0].generation,
            0
        );
        assert!(manager.runtime.lock().unwrap().is_empty());
    }

    #[test]
    fn real_prepared_commit_uses_owner_cas_and_generated_empty_ordinary_default() {
        use crate::plugins::host::agent_contract_validation::decode_private_control;
        let (_directory, manager, verified, bytes, root) = setup(false);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "7".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let desired = manager
            .installer
            .save_configuration(
                "fixture-engineering",
                2,
                0,
                &serde_json::json!({"type":"object","additionalProperties":false,"properties":{}}),
                serde_json::json!({}),
            )
            .unwrap();
        let record = manager.installer.package_records().unwrap().remove(0);
        let resource = manager.installed_resource(&record).unwrap();
        let request_json = serde_json::json!({"operationId":uuid::Uuid::new_v4(),"resource":resource,
            "expectedRevision":99,"action":"configure"});
        let request = decode_private_control(&serde_json::to_vec(&request_json).unwrap()).unwrap();
        let decision = decode_private_control(
            &serde_json::to_vec(&serde_json::json!({
            "operationId":request_json["operationId"],"resource":resource,"revision":99,
            "status":"granted","threadIds":[]}))
            .unwrap(),
        )
        .unwrap();
        let mut completion = request_json;
        completion["observed"] = serde_json::json!("completed");
        let completion = decode_private_control(&serde_json::to_vec(&completion).unwrap()).unwrap();
        let software = SoftwareIdentityV1 {
            safe_identity: format!("si_{}", "a".repeat(32)),
            display_name: "Synthetic fixture".into(),
            product: "fixture-engineering".into(),
            exact_build: "synthetic-1".into(),
            architecture: "x86_64".into(),
            compatibility: Compatibility::Compatible,
        };
        let mut descriptor = resource;
        descriptor["resourceRevision"] = serde_json::json!(1);
        descriptor["connectorInstanceId"] = serde_json::json!(record.connector_instance_id);
        descriptor["generation"] = serde_json::json!(1);
        descriptor["url"] = serde_json::json!("http://127.0.0.1:8765/mcp");
        descriptor["bearerToken"] =
            serde_json::json!("internal-fixture-only-bearer-0123456789abcdef");
        descriptor["softwareIdentity"] = serde_json::json!(software.safe_identity);
        descriptor["ordinaryConfiguration"] = serde_json::json!({});
        descriptor["connectionState"] = serde_json::json!("unverified");
        let descriptor = decode_private_control(&serde_json::to_vec(&descriptor).unwrap()).unwrap();
        manager
            .installer
            .commit_prepared_resource(
                &request,
                &decision,
                &completion,
                (3, &desired),
                (&descriptor, &software),
            )
            .unwrap();
        assert_eq!(
            manager.installer.package_records().unwrap()[0].generation,
            1
        );
        assert_eq!(
            manager
                .installer
                .configuration("fixture-engineering")
                .unwrap()
                .effective_resource_revision,
            1
        );
    }

    #[tokio::test]
    async fn actual_control_publication_after_blocking_metadata_gap_does_not_reuse_dead_socket() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "7".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
        manager.publish_snapshot().await.unwrap();
        // Reproduce the current synchronous signed-file workload keeping this
        // test's HTTP driver from observing the real server's idle FIN.
        std::thread::sleep(std::time::Duration::from_secs(6));
        let result = manager.publish_snapshot().await;
        drop(stdin);
        child.wait().await.unwrap();
        assert!(
            result.is_ok(),
            "real control publication after metadata workload: {result:?}"
        );
    }

    #[tokio::test]
    async fn actual_publication_two_bounded_preparation_phases_preserve_live_host_lease() {
        let fixture = ReplacementFixture::new_with_live_control(true).await;
        fixture.maintenance.finish("compensated").await.unwrap();
        let started = std::time::Instant::now();
        tokio::time::sleep(std::time::Duration::from_secs(16)).await;
        let process_guard = fixture.old.process.lock().await;
        let manager = fixture.manager.clone();
        let publication = tokio::spawn(async move { manager.publish_snapshot().await });
        tokio::time::sleep(std::time::Duration::from_secs(16)).await;
        drop(process_guard);
        let result = publication.await.unwrap();
        eprintln!(
            "control bounded preparation phases elapsedMs={}",
            started.elapsed().as_millis()
        );
        fixture.cleanup().await;
        assert!(
            result.is_ok(),
            "two bounded phases must preserve still-live Host lease: {result:?}"
        );
    }

    #[tokio::test]
    async fn authoritative_v2_parent_exit_retains_published_descriptor_and_owned_descendant_until_cleanup(
    ) {
        let heartbeat = tempfile::tempdir().unwrap();
        let fixture =
            ReplacementFixture::new_with_native_source(true, Some(heartbeat.path())).await;
        fixture.maintenance.finish("compensated").await.unwrap();
        let original = serde_json::to_value(&fixture.old.descriptor).unwrap();
        assert!(super::process_test_fixture::heartbeat(heartbeat.path())
            .await
            .is_some());
        std::fs::write(
            heartbeat.path().join("exit-parent"),
            b"test-owned parent exits itself",
        )
        .unwrap();
        tokio::time::timeout(std::time::Duration::from_secs(3), async {
            loop {
                if !fixture
                    .old
                    .process
                    .lock()
                    .await
                    .as_mut()
                    .unwrap()
                    .is_running()
                    .unwrap()
                {
                    break;
                }
                tokio::time::sleep(std::time::Duration::from_millis(10)).await;
            }
        })
        .await
        .unwrap();
        let before = super::process_test_fixture::heartbeat(heartbeat.path()).await;
        tokio::time::sleep(std::time::Duration::from_millis(100)).await;
        assert!(
            super::process_test_fixture::heartbeat(heartbeat.path()).await > before,
            "same owned Job descendant must continue after only parent exits"
        );
        fixture.manager.publish_snapshot().await.unwrap();
        let client = fixture.manager.agent.read().await.clone().unwrap();
        let published_revision = fixture.manager.published_revision.load(Ordering::Acquire);
        let status = client
            .renew(&fixture.manager.host_generation, published_revision)
            .await
            .unwrap();
        assert_eq!(status.connectors.len(), 1);
        assert_eq!(status.connectors[0].generation, 1);
        assert_eq!(
            serde_json::to_value(&fixture.old.descriptor).unwrap(),
            original
        );
        let mut request = serde_json::to_value(&fixture.maintenance.request).unwrap();
        request["operationId"] = serde_json::json!(uuid::Uuid::new_v4());
        request["expectedRevision"] = serde_json::json!(published_revision);
        let request = super::super::host::agent_contract_validation::decode_private_control(
            &serde_json::to_vec(&request).unwrap(),
        )
        .unwrap();
        let decision = client.request_maintenance(&request).await.unwrap();
        assert_eq!(
            serde_json::to_value(decision).unwrap()["status"],
            "unverifiable"
        );
        let maintenance = fixture
            .manager
            .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "configure")
            .await;
        assert!(
            matches!(maintenance, Err(PluginError::PluginBusy)),
            "actual Agent must reject unverifiable old owned resource"
        );
        let stopped = fixture
            .manager
            .stop_owned_provider(
                "fixture-engineering",
                fixture.manager.installer.records().unwrap().revision,
                uuid::Uuid::new_v4(),
            )
            .await;
        assert!(matches!(stopped, Err(PluginError::PluginBusy)));
        let result = fixture
            .manager
            .ensure_provider(
                "fixture-engineering",
                &fixture
                    .manager
                    .get_configuration("fixture-engineering")
                    .unwrap(),
            )
            .await;
        // The tiny signed metadata fixture intentionally has no Provider bootstrap
        // schemas. This independent early failure is not a maintenance-gate proof;
        // the fully signed startup/Unknown-R1 counterpart runs separately.
        assert!(
            matches!(result, Err(PluginError::InvalidContract)),
            "early tiny-fixture schema failure: {:?}",
            result.as_ref().err()
        );
        assert_eq!(
            fixture.manager.installer.package_records().unwrap()[0].generation,
            1
        );
        assert_eq!(
            fixture
                .manager
                .installer
                .configuration("fixture-engineering")
                .unwrap()
                .effective_resource_revision,
            1
        );
        assert!(Arc::ptr_eq(
            fixture
                .manager
                .owned_managed
                .lock()
                .unwrap()
                .get(original["connectorInstanceId"].as_str().unwrap())
                .unwrap(),
            &fixture.old
        ));
        assert!(fixture.old.process.lock().await.is_some());
        assert_eq!(
            serde_json::to_value(&fixture.old.descriptor).unwrap(),
            original
        );
        std::fs::write(
            heartbeat.path().join("exit-descendant"),
            b"test-owned descendant exits itself",
        )
        .unwrap();
        // Same actual retained handle: success checks native Job0 and complete
        // transport EOF without converting its failed Provider observation to Idle.
        fixture
            .old
            .process
            .lock()
            .await
            .as_mut()
            .unwrap()
            .cleanup_prepared(std::time::Duration::from_secs(3))
            .await
            .unwrap();
        fixture.manager.shutdown().await;
        let stopped = super::process_test_fixture::heartbeat(heartbeat.path()).await;
        tokio::time::sleep(std::time::Duration::from_millis(100)).await;
        assert_eq!(
            super::process_test_fixture::heartbeat(heartbeat.path()).await,
            stopped
        );
        fixture.cleanup().await;
    }

    #[tokio::test]
    async fn actual_control_replacement_preserves_original_resource_grant() {
        let mut fixture = ReplacementFixture::new_with_live_control(true).await;
        let result = fixture.finish().await;
        fixture.cleanup().await;
        assert!(result.is_ok(), "actual HTTP replacement: {result:?}");
    }

    #[tokio::test]
    async fn actual_stopped_resource_can_reacquire_maintenance_after_observation_expiry() {
        let fixture = ReplacementFixture::new_with_live_control(true).await;
        fixture.maintenance.finish("compensated").await.unwrap();
        let revision = fixture.manager.installer.records().unwrap().revision;
        let stopped = fixture
            .manager
            .stop_owned_provider("fixture-engineering", revision, uuid::Uuid::new_v4())
            .await;
        assert!(stopped.is_ok(), "initial actual native stop: {stopped:?}");
        let first_sequence = fixture
            .old
            .terminal
            .lock()
            .unwrap()
            .as_ref()
            .unwrap()
            .view
            .sequence;
        tokio::time::sleep(std::time::Duration::from_millis(5200)).await;
        let grant = fixture
            .manager
            .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "configure")
            .await;
        let next_sequence = fixture
            .old
            .terminal
            .lock()
            .unwrap()
            .as_ref()
            .unwrap()
            .view
            .sequence;
        let granted = grant.is_ok();
        if let Ok(grant) = grant {
            grant.finish("compensated").await.unwrap();
        }
        fixture.cleanup().await;
        assert!(
            granted,
            "irreversibly stopped current resource must remain maintainable after 5s"
        );
        assert!(
            next_sequence > first_sequence,
            "new Host terminal observation must advance its sequence"
        );
    }

    struct ReplacementFixture {
        _directory: tempfile::TempDir,
        manager: Arc<PluginManager>,
        old: Arc<OwnedManagedResource>,
        desired: super::super::host::configuration::ConfigurationRecord,
        target: super::super::host::agent_contract_generated::ConnectorDescriptorV2,
        software: SoftwareIdentityV1,
        maintenance: ResourceMaintenance,
        store_revision: u64,
        candidate: Option<super::super::host::runtime::ManagedProviderProcess>,
        captured: Arc<StdMutex<Vec<serde_json::Value>>>,
        server: tokio::task::JoinHandle<()>,
        live_control: Option<(tokio::process::Child, tokio::process::ChildStdin)>,
    }

    #[tokio::test]
    async fn skill_toggle_preserves_existing_owned_resource_and_requests_no_maintenance() {
        let fixture = ReplacementFixture::new().await;
        let captured_before = fixture.captured.lock().unwrap().len();
        let descriptor_before = serde_json::to_value(&fixture.old.descriptor).unwrap();
        let result = fixture
            .manager
            .set_enabled(super::super::commands::SetPluginEnabledRequestV1 {
                package_id: "fixture-engineering".into(),
                expected_revision: fixture.manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
                enabled: false,
            })
            .await;
        let old_live = fixture
            .old
            .process
            .lock()
            .await
            .as_mut()
            .unwrap()
            .is_running()
            .unwrap();
        let descriptor_after = serde_json::to_value(&fixture.old.descriptor).unwrap();
        let added_maintenance = fixture.captured.lock().unwrap()[captured_before..]
            .iter()
            .any(|request| request.get("maintenance").is_some());
        fixture.cleanup().await;
        assert!(!result.unwrap().enabled);
        assert!(
            old_live,
            "turning off new task sources cannot stop an owned resource"
        );
        assert_eq!(descriptor_before, descriptor_after);
        assert!(!added_maintenance);
    }

    #[tokio::test]
    async fn publication_never_refreshes_idle_sample_while_another_resource_prepares() {
        use super::super::host::runtime::{shutdown_tests, ExecutionState};
        let a = shutdown_tests::owned_native_fixture(1, false).await;
        let b = shutdown_tests::owned_native_fixture(1, false).await;
        let (a_view, a_age) = a.execution_observation().unwrap();
        assert_eq!(a_view.state, ExecutionState::Idle);
        assert!(a_view.sequence > 0);
        let a_sample = std::time::Instant::now();
        // A's real owned pipe reaches EOF while a second resource's read-only
        // preparation is delayed. Neither event may refresh A's captured idle.
        let (stopped, ()) = tokio::join!(
            a.stop(std::time::Duration::from_secs(5)),
            tokio::time::sleep(std::time::Duration::from_secs(6)),
        );
        stopped.unwrap();
        let (b_view, b_age) = b.execution_observation().unwrap();
        assert_eq!(b_view.state, ExecutionState::Idle);
        let observations = PluginManager::age_publication_observations(vec![
            (
                serde_json::json!({"resource":"a", "state":"idle", "sequence":a_view.sequence,
                "ageMilliseconds":a_age}),
                Some(a_sample),
            ),
            (
                serde_json::json!({"resource":"b", "state":"idle", "sequence":b_view.sequence,
                "ageMilliseconds":b_age}),
                Some(std::time::Instant::now()),
            ),
            (
                serde_json::json!({"resource":"empty-tree", "state":"idle", "ageMilliseconds":0}),
                None,
            ),
        ])
        .unwrap();
        b.stop(std::time::Duration::from_secs(5)).await.unwrap();
        assert_eq!(observations[0]["state"], "unverifiable");
        assert_eq!(observations[0]["ageMilliseconds"], 5000);
        assert_eq!(observations[1]["state"], "idle");
        assert!(observations[1]["ageMilliseconds"].as_u64().unwrap() < 5000);
        assert_eq!(observations[2]["ageMilliseconds"], 0);
    }

    #[tokio::test]
    async fn actual_reconciliation_recovers_exact_pending_ack_before_renewing_lease() {
        let (_directory, manager, _verified, _bytes, _root) = setup(false);
        let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
        manager.publish_snapshot().await.unwrap();
        let client = manager.agent.read().await.clone().unwrap();
        let old_revision = manager.published_revision.load(Ordering::Acquire);
        let revision = old_revision + 1;
        let snapshot = super::super::host::agent_contract_validation::decode_private_control(
            &serde_json::to_vec(&serde_json::json!({
                "schemaVersion": 2, "hostGeneration": manager.host_generation,
                "revision": revision, "leaseTtlSeconds": 30,
                "connectors": [], "installations": [], "executionObservations": []
            }))
            .unwrap(),
        )
        .unwrap();
        // The real Agent committed the replacement, but the Host did not get
        // its ACK. Preserve the exact request as the normal timeout path does.
        client.replace_v2(&snapshot).await.unwrap();
        manager.agent_revision.store(revision, Ordering::Release);
        *manager.pending_snapshot.lock().unwrap() = Some(snapshot);
        assert_eq!(
            manager.published_revision.load(Ordering::Acquire),
            old_revision
        );
        manager
            .await_reconciliation(tokio::time::sleep(std::time::Duration::from_secs(31)))
            .await;
        let renewed = client.renew(&manager.host_generation, revision).await;
        let accepted = manager.published_revision.load(Ordering::Acquire);
        let pending = manager.pending_snapshot.lock().unwrap().is_some();
        drop(stdin);
        child.wait().await.unwrap();
        assert!(
            renewed.is_ok(),
            "reconciliation must recover the exact ACK and keep that committed lease live: {renewed:?}"
        );
        assert_eq!(accepted, revision);
        assert!(!pending);
    }

    #[tokio::test]
    async fn actual_publication_preparation_preserves_lease_across_many_short_items() {
        let (_directory, manager, _verified, _bytes, _root) = setup(false);
        let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
        manager.publish_snapshot().await.unwrap();
        let client = manager.agent.read().await.clone().unwrap();
        let revision = manager.published_revision.load(Ordering::Acquire);
        let writer = manager.snapshot_publish.lock().await;
        let mut renewal = PluginManager::publication_renewal();
        for _ in 0..4 {
            manager
                .await_publication_preparation(&client, revision, &mut renewal, &mut true, async {
                    tokio::time::sleep(std::time::Duration::from_secs(8)).await;
                    Ok(())
                })
                .await
                .unwrap();
        }
        let renewed = client.renew(&manager.host_generation, revision).await;
        drop(writer);
        drop(stdin);
        child.wait().await.unwrap();
        assert!(
            renewed.is_ok(),
            "several individually short items must retain the accepted lease: {renewed:?}"
        );
        assert_eq!(manager.published_revision.load(Ordering::Acquire), revision);
    }

    #[tokio::test]
    async fn actual_publication_preparation_preserves_accepted_lease_during_slow_readonly_work() {
        let (_directory, manager, _verified, _bytes, _root) = setup(false);
        let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
        manager.publish_snapshot().await.unwrap();
        let client = manager.agent.read().await.clone().unwrap();
        let revision = manager.published_revision.load(Ordering::Acquire);
        assert!(revision > 0);
        let writer = manager.snapshot_publish.lock().await;
        let mut renewal = PluginManager::publication_renewal();
        let prepared = manager
            .await_publication_preparation(&client, revision, &mut renewal, &mut true, async {
                tokio::time::sleep(std::time::Duration::from_secs(31)).await;
                Ok(())
            })
            .await;
        let renewed = client.renew(&manager.host_generation, revision).await;
        drop(writer);
        drop(stdin);
        child.wait().await.unwrap();
        assert!(prepared.is_ok());
        let renewed =
            renewed.expect("slow read-only preparation must keep the accepted publication alive");
        assert!(renewed.lease_active);
        assert_eq!(renewed.revision, revision);
        assert_eq!(
            renewed.host_generation.as_deref(),
            Some(manager.host_generation.as_str())
        );
        assert_eq!(manager.published_revision.load(Ordering::Acquire), revision);
    }

    #[tokio::test]
    async fn publication_preparation_rejects_changed_ack_before_late_result() {
        let (_directory, manager, _verified, _bytes, _root) = setup(false);
        manager.published_revision.store(2, Ordering::Release);
        let client = AgentPluginClient::new(
            "http://127.0.0.1:1",
            "fixture-runtime-token-0123456789abcdef".into(),
        )
        .unwrap();
        let mut renewal = PluginManager::publication_renewal();
        let result = manager
            .await_publication_preparation(&client, 1, &mut renewal, &mut true, async { Ok(()) })
            .await;
        assert!(matches!(result, Err(PluginError::AttachmentRejected)));
        assert_eq!(manager.published_revision.load(Ordering::Acquire), 2);
    }

    #[tokio::test]
    async fn actual_publication_preparation_rejects_closed_control_before_blocking_work_finishes() {
        let (_directory, manager, _verified, _bytes, _root) = setup(false);
        let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
        manager.publish_snapshot().await.unwrap();
        let client = manager.agent.read().await.clone().unwrap();
        let revision = manager.published_revision.load(Ordering::Acquire);
        drop(stdin);
        child.wait().await.unwrap();
        let (release, blocked) = std::sync::mpsc::channel();
        let (completed, completion) = tokio::sync::oneshot::channel();
        let readonly = tokio::task::spawn_blocking(move || {
            blocked.recv().unwrap();
            let _ = completed.send(());
            Ok(())
        });
        let writer = manager.snapshot_publish.lock().await;
        let mut renewal = PluginManager::publication_renewal();
        let result = tokio::time::timeout(
            // First renewal is at 10s and the existing control client has a
            // 10s request deadline; the fixture must allow that failure to arrive.
            std::time::Duration::from_secs(25),
            manager.await_publication_preparation(
                &client,
                revision,
                &mut renewal,
                &mut true,
                async {
                    readonly
                        .await
                        .map_err(|_| PluginError::StorageUnavailable)?
                },
            ),
        )
        .await;
        release.send(()).unwrap();
        completion.await.unwrap();
        drop(writer);
        assert!(
            matches!(result, Ok(Err(_))),
            "a closed control plane must reject before read-only work finishes: {result:?}"
        );
        assert_eq!(manager.published_revision.load(Ordering::Acquire), revision);
    }

    #[tokio::test]
    async fn publication_preparation_with_no_ack_does_not_create_a_lease() {
        let (_directory, manager, _verified, _bytes, _root) = setup(false);
        let client = AgentPluginClient::new(
            "http://127.0.0.1:1",
            "fixture-runtime-token-0123456789abcdef".into(),
        )
        .unwrap();
        let mut renewal = PluginManager::publication_renewal();
        let result = manager
            .await_publication_preparation(&client, 0, &mut renewal, &mut true, async {
                tokio::time::sleep(std::time::Duration::from_secs(11)).await;
                Ok(())
            })
            .await;
        assert!(result.is_ok());
        assert_eq!(manager.published_revision.load(Ordering::Acquire), 0);
    }

    #[test]
    fn lifecycle_query_without_owned_installation_remains_unknown() {
        let (_directory, manager, _verified, _bytes, _root) = setup(false);
        let observed = manager
            .observe_provider_status("fixture-engineering")
            .unwrap();
        assert_eq!(observed.generation, 0);
        assert_eq!(observed.sequence, 0);
        assert_eq!(
            observed.state,
            super::super::host::runtime::ExecutionState::Unknown
        );
    }

    #[tokio::test]
    async fn lifecycle_query_reads_same_owned_observation_and_is_conservative_on_contention() {
        let fixture = ReplacementFixture::new().await;
        let observed = fixture
            .manager
            .observe_provider_status("fixture-engineering")
            .unwrap();
        let actual = fixture
            .old
            .process
            .lock()
            .await
            .as_ref()
            .unwrap()
            .execution_observation()
            .unwrap()
            .0;
        let guard = fixture.old.process.lock().await;
        let contended = fixture
            .manager
            .observe_provider_status("fixture-engineering")
            .unwrap();
        drop(guard);
        fixture.cleanup().await;
        assert_eq!(observed.generation, actual.generation);
        assert_eq!(observed.state, actual.state);
        assert!(observed.sequence > 0);
        assert_eq!(
            observed.state,
            super::super::host::runtime::ExecutionState::Idle
        );
        assert_eq!(
            contended.state,
            super::super::host::runtime::ExecutionState::Unknown
        );
    }

    impl ReplacementFixture {
        async fn new() -> Self {
            Self::new_with_live_control(false).await
        }

        async fn new_with_live_control(live: bool) -> Self {
            Self::new_with_native_source(live, None).await
        }

        async fn new_with_native_source(live: bool, heartbeat: Option<&Path>) -> Self {
            use super::super::host::{
                agent_contract_validation::decode_private_control, runtime::shutdown_tests,
            };
            let (directory, manager, verified, bytes, root) = setup(false);
            let connector = format!("ci_{}", "7".repeat(32));
            manager
                .installer
                .install_package(
                    &verified,
                    &bytes,
                    &super::super::host::installer::PackageInstallOperationContext {
                        cancelled: &AtomicBool::new(false),
                        operation_id: uuid::Uuid::new_v4(),
                        connector_id: &connector,
                        expected_revision: 1,
                        accepted_at: 10,
                        trusted_plugin_root: &root,
                        report_stage: |_| {},
                    },
                )
                .unwrap();
            let software = SoftwareIdentityV1 {
                safe_identity: format!("si_{}", "a".repeat(32)),
                display_name: "Synthetic native component".into(),
                product: "fixture-engineering".into(),
                exact_build: "synthetic-1".into(),
                architecture: "x86_64".into(),
                compatibility: Compatibility::Compatible,
            };
            let (captured, server) = super::process_test_fixture::agent_with_maintenance_capture(
                &manager, "granted", true,
            )
            .await;
            let live_control = if live {
                Some(super::process_test_fixture::live_control_agent(&manager).await)
            } else {
                None
            };
            let first = manager.installer.save_configuration("fixture-engineering", 2, 0,
                &serde_json::json!({"type":"object","additionalProperties":false,"properties":{}}), serde_json::json!({})).unwrap();
            let first_grant = manager
                .acquire_resource_maintenance(
                    "fixture-engineering",
                    uuid::Uuid::new_v4(),
                    "configure",
                )
                .await
                .unwrap();
            let record = manager.installer.package_records().unwrap().remove(0);
            let mut descriptor = manager.installed_resource(&record).unwrap();
            descriptor["resourceRevision"] = serde_json::json!(1);
            descriptor["connectorInstanceId"] = serde_json::json!(connector);
            descriptor["generation"] = serde_json::json!(1);
            descriptor["url"] = serde_json::json!("http://127.0.0.1:8765/mcp");
            descriptor["bearerToken"] =
                serde_json::json!("internal-fixture-only-bearer-0123456789abcdef");
            descriptor["softwareIdentity"] = serde_json::json!(software.safe_identity);
            descriptor["ordinaryConfiguration"] = serde_json::json!({});
            descriptor["connectionState"] = serde_json::json!("unverified");
            let first_descriptor =
                decode_private_control(&serde_json::to_vec(&descriptor).unwrap()).unwrap();
            let mut first_process = Some(if let Some(root) = heartbeat {
                shutdown_tests::owned_native_heartbeat_fixture(1, root).await
            } else {
                shutdown_tests::owned_native_fixture(1, false).await
            });
            manager
                .finalize_prepared_resource(
                    &first_grant,
                    (3, &first),
                    (first_descriptor, &software),
                    &mut first_process,
                    None,
                )
                .await
                .unwrap();
            let old = manager
                .owned_managed
                .lock()
                .unwrap()
                .get(&connector)
                .unwrap()
                .clone();
            let desired = manager.installer.save_configuration("fixture-engineering", 4, 1,
                &serde_json::json!({"type":"object","additionalProperties":false,"properties":{}}), serde_json::json!({})).unwrap();
            let maintenance = manager
                .acquire_resource_maintenance(
                    "fixture-engineering",
                    uuid::Uuid::new_v4(),
                    "configure",
                )
                .await
                .unwrap();
            descriptor["configurationRevision"] = serde_json::json!(2);
            descriptor["resourceRevision"] = serde_json::json!(2);
            descriptor["generation"] = serde_json::json!(2);
            descriptor["url"] = serde_json::json!("http://127.0.0.1:8766/mcp");
            let target = decode_private_control(&serde_json::to_vec(&descriptor).unwrap()).unwrap();
            let candidate = Some(
                shutdown_tests::owned_native_fixture_state(
                    2,
                    false,
                    super::super::host::runtime::ExecutionState::Unknown,
                )
                .await,
            );
            Self {
                _directory: directory,
                manager,
                old,
                desired,
                target,
                software,
                maintenance,
                store_revision: 5,
                candidate,
                captured,
                server,
                live_control,
            }
        }

        async fn finish(
            &mut self,
        ) -> Result<super::super::host::agent_contract_generated::ConnectorDescriptorV2, PluginError>
        {
            self.manager
                .finalize_prepared_resource(
                    &self.maintenance,
                    (self.store_revision, &self.desired),
                    (self.target.clone(), &self.software),
                    &mut self.candidate,
                    None,
                )
                .await
        }

        async fn cleanup(mut self) {
            if let Some(candidate) = self.candidate.take() {
                candidate
                    .stop(std::time::Duration::from_secs(3))
                    .await
                    .unwrap();
            }
            self.manager.shutdown().await;
            self.server.abort();
            if let Some((mut child, stdin)) = self.live_control.take() {
                drop(stdin);
                child.wait().await.unwrap();
            }
        }
    }

    #[tokio::test]
    async fn t16_lost_final_update_begin_can_compensate_without_asset_replay() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let (requests, server) = super::process_test_fixture::agent_with_maintenance_fault(
            &manager, "granted", true, true,
        )
        .await;
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: 2,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        let result = manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await;
        assert_eq!(result.err(), Some(PluginError::AgentUnavailable));
        manager
            .finish_generic_install(&operation.operation_id, Err(PluginError::AgentUnavailable))
            .unwrap();
        let original_store = canonical_bytes(&manager.installer.records().unwrap()).unwrap();
        let retried = manager.install_generic(&request, 10).await.unwrap();
        server.abort();
        assert_eq!(retried.state, PluginOperationStateV2::Failed);
        assert!(
            manager.unconfirmed_maintenance.lock().unwrap().is_empty(),
            "the original begin must be settled"
        );
        assert!(manager.package_maintenance.lock().unwrap().is_empty());
        assert_eq!(
            canonical_bytes(&manager.installer.records().unwrap()).unwrap(),
            original_store
        );
        let rows = requests.lock().unwrap();
        let begins: Vec<_> = rows
            .iter()
            .filter_map(|row| row.get("maintenance"))
            .filter(|value| value.get("observed").is_none())
            .collect();
        assert_eq!(begins.len(), 2);
        assert_eq!(begins[0], begins[1]);
        assert_eq!(
            rows.iter()
                .filter_map(|row| row.get("maintenance"))
                .filter(|value| value["observed"] == "compensated")
                .count(),
            1
        );
    }

    #[tokio::test]
    async fn t16_cancelled_update_compensates_its_retained_grant() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let (_, server) =
            super::process_test_fixture::agent_with_maintenance_capture(&manager, "granted", true)
                .await;
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: 2,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        let grant = manager
            .acquire_resource_maintenance(
                "fixture-engineering",
                uuid::Uuid::parse_str(&operation.operation_id).unwrap(),
                "update",
            )
            .await
            .unwrap();
        manager
            .package_maintenance
            .lock()
            .unwrap()
            .insert(operation.operation_id.clone(), grant);
        manager
            .operations
            .entry(&operation.operation_id)
            .unwrap()
            .cancelled
            .store(true, Ordering::Release);
        manager
            .finish_generic_install(
                &operation.operation_id,
                Err(PluginError::OperationCancelled),
            )
            .unwrap();
        let retried = manager.install_generic(&request, 10).await.unwrap();
        server.abort();
        assert_eq!(retried.state, PluginOperationStateV2::Cancelled);
        assert!(
            manager.package_maintenance.lock().unwrap().is_empty(),
            "cancelled assets still need grant settlement"
        );
        assert_eq!(manager.installer.records().unwrap().revision, 2);
    }

    #[tokio::test]
    async fn t16_updated_release_prepares_new_resource_using_retained_old_terminal() {
        let mut fixture = ReplacementFixture::new_with_live_control(true).await;
        fixture.maintenance.finish("compensated").await.unwrap();
        let grant = fixture
            .manager
            .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "update")
            .await
            .unwrap();
        fixture
            .manager
            .stop_owned_under_grant(&fixture.old, &grant)
            .await
            .unwrap();
        fixture.manager.publish_snapshot().await.unwrap();
        let (next, bytes, root, _, _) = super::generic_transaction_fixtures::signed_package(
            false,
            false,
            "fixture-engineering",
            false,
            "0.2.0",
        );
        // The Installer is the signed-release owner; no engineering software is used.
        let record = fixture
            .manager
            .installer
            .install_package(
                &next,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &fixture.old.descriptor.connector_instance_id,
                    expected_revision: fixture.store_revision,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        fixture.manager.publish_snapshot().await.unwrap();
        grant.finish("completed").await.unwrap();
        let preparing = fixture
            .manager
            .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "configure")
            .await;
        let result = if let Ok(preparing) = preparing {
            let mut target = serde_json::to_value(&fixture.target).unwrap();
            let current = fixture.manager.installed_resource(&record).unwrap();
            for field in [
                "identity",
                "pluginVersion",
                "artifactVariantId",
                "providerBuildId",
                "toolCatalogDigest",
            ] {
                target[field] = current[field].clone();
            }
            fixture.target = super::super::host::agent_contract_validation::decode_private_control(
                &serde_json::to_vec(&target).unwrap(),
            )
            .unwrap();
            fixture
                .manager
                .finalize_prepared_resource(
                    &preparing,
                    (
                        fixture.manager.installer.records().unwrap().revision,
                        &fixture.desired,
                    ),
                    (fixture.target.clone(), &fixture.software),
                    &mut fixture.candidate,
                    None,
                )
                .await
        } else {
            Err(preparing.err().unwrap())
        };
        fixture.cleanup().await;
        assert!(
            result.is_ok(),
            "new release must inherit proof, not reuse the old resource: {result:?}"
        );
        let descriptor = serde_json::to_value(result.unwrap()).unwrap();
        assert_eq!(descriptor["pluginVersion"], "0.2.0");
        assert_eq!(descriptor["generation"], 2);
    }

    #[tokio::test]
    async fn t16_update_lost_finish_ack_retries_settlement_without_asset_replay() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let (requests, server) = super::process_test_fixture::agent_with_maintenance_faults(
            &manager, "granted", true, false, true,
        )
        .await;
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: 2,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        let result = manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await;
        assert_eq!(result.err(), Some(PluginError::AgentUnavailable));
        manager
            .finish_generic_install(&operation.operation_id, Err(PluginError::AgentUnavailable))
            .unwrap();
        let committed_store = canonical_bytes(&manager.installer.records().unwrap()).unwrap();
        let retried = manager.install_generic(&request, 10).await.unwrap();
        let terminal = tokio::time::timeout(std::time::Duration::from_secs(15), async {
            loop {
                let current = manager.operations.get(&retried.operation_id).unwrap();
                if matches!(
                    current.state,
                    PluginOperationStateV2::Succeeded | PluginOperationStateV2::Failed
                ) {
                    break current;
                }
                tokio::time::sleep(std::time::Duration::from_millis(10)).await;
            }
        })
        .await
        .unwrap();
        server.abort();
        assert_eq!(
            terminal.state,
            PluginOperationStateV2::Succeeded,
            "{:?}",
            terminal.error
        );
        assert_eq!(
            canonical_bytes(&manager.installer.records().unwrap()).unwrap(),
            committed_store
        );
        assert!(manager.package_maintenance.lock().unwrap().is_empty());
        let rows = requests.lock().unwrap();
        let completions: Vec<_> = rows
            .iter()
            .filter_map(|row| row.get("maintenance"))
            .filter(|value| value["observed"] == "completed")
            .collect();
        assert_eq!(completions.len(), 2);
        assert_eq!(completions[0], completions[1]);
    }

    #[tokio::test]
    async fn t16_never_started_update_settles_with_real_agent() {
        let (directory, manager, old, old_bytes, old_root) = setup(false);
        manager
            .installer
            .install_package(
                &old,
                &old_bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &old_root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        drop(manager);
        let (next, bytes, root, _, receipt) = super::generic_transaction_fixtures::signed_package(
            false,
            false,
            "fixture-engineering",
            false,
            "0.2.0",
        );
        let mut market = MarketplaceClient::open(directory.path(), fixture_trust()).unwrap();
        market
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"2".repeat(40),
                market_files(receipt, &bytes, 2, vec![]),
                10,
            )
            .unwrap();
        let manager = PluginManager::open_with_market(directory.path(), market).unwrap();
        manager.final_install_clock.store(10, Ordering::Release);
        let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: 2,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &next).unwrap();
        let result = manager
            .commit_generic_package(&operation.operation_id, &request, &next, &root, 10, bytes)
            .await;
        drop(stdin);
        child.wait().await.unwrap();
        assert!(
            result.is_ok(),
            "never-started update requires an actual owner ACK: {result:?}"
        );
        assert_eq!(
            manager.installer.package_records().unwrap()[0]
                .release
                .plugin_version
                .to_string(),
            "0.2.0"
        );
        assert!(manager.package_maintenance.lock().unwrap().is_empty());
    }

    #[tokio::test]
    async fn t16_final_update_grant_precedes_asset_publication() {
        for status in ["busy", "granted"] {
            let (directory, manager, old, old_bytes, old_root) = setup(false);
            manager
                .installer
                .install_package(
                    &old,
                    &old_bytes,
                    &super::super::host::installer::PackageInstallOperationContext {
                        cancelled: &AtomicBool::new(false),
                        operation_id: uuid::Uuid::new_v4(),
                        connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
                        expected_revision: 1,
                        accepted_at: 10,
                        trusted_plugin_root: &old_root,
                        report_stage: |_| {},
                    },
                )
                .unwrap();
            drop(manager);
            let (next, bytes, root, _, receipt) =
                super::generic_transaction_fixtures::signed_package(
                    false,
                    false,
                    "fixture-engineering",
                    false,
                    "0.2.0",
                );
            let mut market = MarketplaceClient::open(directory.path(), fixture_trust()).unwrap();
            market
                .refresh_tree(
                    &OfficialSourceV1::approved(),
                    &"2".repeat(40),
                    market_files(receipt, &bytes, 2, vec![]),
                    10,
                )
                .unwrap();
            let manager = PluginManager::open_with_market(directory.path(), market).unwrap();
            manager.final_install_clock.store(10, Ordering::Release);
            let (requests, server) =
                super::process_test_fixture::agent_with_maintenance_capture(&manager, status, true)
                    .await;
            let request = super::super::commands::InstallPluginRequestV3 {
                package_id: "fixture-engineering".into(),
                expected_revision: 2,
                request_id: uuid::Uuid::new_v4(),
            };
            let operation = manager.create_generic_install(&request, &next).unwrap();
            let result = manager
                .commit_generic_package(&operation.operation_id, &request, &next, &root, 10, bytes)
                .await;
            server.abort();
            let installed = manager.installer.package_records().unwrap().remove(0);
            if status == "busy" {
                assert_eq!(result.err(), Some(PluginError::PluginBusy));
                assert_eq!(installed.release.plugin_version.to_string(), "0.1.0");
                assert_eq!(manager.installer.records().unwrap().revision, 2);
            } else {
                result.unwrap();
                assert_eq!(installed.release.plugin_version.to_string(), "0.2.0");
                let rows = requests.lock().unwrap();
                assert!(
                    rows.iter().any(|row| row
                        .get("maintenance")
                        .is_some_and(
                            |value| value["action"] == "update" && value.get("observed").is_none()
                        )),
                    "an update cannot publish assets without its final Agent grant"
                );
                assert!(rows.iter().any(|row| row
                    .get("maintenance")
                    .is_some_and(
                        |value| value["action"] == "update" && value["observed"] == "completed"
                    )));
            }
        }
    }

    #[tokio::test]
    async fn t16_update_capacity_rejects_before_requesting_another_grant() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let (_, first_server) =
            super::process_test_fixture::agent_with_maintenance_capture(&manager, "granted", true)
                .await;
        let grant = manager
            .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "update")
            .await
            .unwrap();
        first_server.abort();
        for _ in 0..32 {
            manager
                .package_maintenance
                .lock()
                .unwrap()
                .insert(uuid::Uuid::new_v4().to_string(), grant.clone());
        }
        let (requests, server) =
            super::process_test_fixture::agent_with_maintenance_capture(&manager, "busy", true)
                .await;
        let result = manager
            .update_generic(
                super::super::commands::UpdatePluginRequestV1 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: 2,
                    request_id: uuid::Uuid::new_v4(),
                },
                10,
            )
            .await;
        server.abort();
        assert_eq!(result.err(), Some(PluginError::PluginBusy));
        assert!(
            !requests
                .lock()
                .unwrap()
                .iter()
                .any(|row| row.get("maintenance").is_some()),
            "capacity must be checked before acquiring an additional grant"
        );
        assert_eq!(manager.package_maintenance.lock().unwrap().len(), 32);
    }

    #[tokio::test]
    async fn t16_update_busy_rejects_before_any_operation_is_queued() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let (_requests, server) =
            super::process_test_fixture::agent_with_maintenance_capture(&manager, "busy", true)
                .await;
        let request_id = uuid::Uuid::new_v4();
        let result = manager
            .update_generic(
                super::super::commands::UpdatePluginRequestV1 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: 2,
                    request_id,
                },
                10,
            )
            .await;
        server.abort();
        assert_eq!(result.err(), Some(PluginError::PluginBusy));
        assert!(!manager
            .operations
            .active_for_package("fixture-engineering")
            .unwrap());
        assert_eq!(manager.installer.records().unwrap().revision, 2);
    }

    #[tokio::test]
    async fn t16_update_and_uninstall_stop_only_the_exact_granted_owned_tree() {
        for action in ["update", "uninstall"] {
            let fixture = ReplacementFixture::new().await;
            fixture.maintenance.finish("compensated").await.unwrap();
            let grant = fixture
                .manager
                .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), action)
                .await
                .unwrap();
            let stopped = fixture
                .manager
                .stop_owned_under_grant(&fixture.old, &grant)
                .await;
            let terminal = fixture.old.terminal.lock().unwrap().is_some();
            fixture.cleanup().await;
            assert!(stopped.is_ok(), "{action}: {stopped:?}");
            assert!(terminal, "stopping needs a retained exact terminal proof");
        }
    }

    #[tokio::test]
    async fn t16_uninstalled_owned_terminal_survives_slow_asset_removal_publication() {
        let fixture = ReplacementFixture::new_with_live_control(true).await;
        fixture.maintenance.finish("compensated").await.unwrap();
        let operation = uuid::Uuid::new_v4();
        let grant = fixture
            .manager
            .acquire_resource_maintenance("fixture-engineering", operation, "uninstall")
            .await
            .unwrap();
        fixture
            .manager
            .stop_owned_under_grant(&fixture.old, &grant)
            .await
            .unwrap();
        fixture.manager.publish_snapshot().await.unwrap();
        let revision = fixture.manager.installer.records().unwrap().revision;
        fixture
            .manager
            .installer
            .prepare_package_uninstall(
                "fixture-engineering",
                revision,
                operation,
                &*fixture.manager.market,
            )
            .unwrap();
        fixture
            .manager
            .installer
            .commit_package_uninstall(operation, revision, &*fixture.manager.market)
            .unwrap();
        tokio::time::sleep(std::time::Duration::from_secs(6)).await;
        let published = fixture.manager.publish_snapshot().await;
        let finished = if published.is_ok() {
            Some(grant.finish("completed").await)
        } else {
            None
        };
        fixture.cleanup().await;
        assert!(
            published.is_ok(),
            "absence must retain its exact terminal observation: {published:?}"
        );
        assert!(finished.unwrap().is_ok());
    }

    #[tokio::test]
    async fn replacement_proves_old_native_tree_terminal_and_publishes_new_unknown_under_exact_grant(
    ) {
        let mut fixture = ReplacementFixture::new().await;
        let result = fixture.finish().await;
        let current = fixture
            .manager
            .owned_managed
            .lock()
            .unwrap()
            .get::<str>(&fixture.target.connector_instance_id)
            .unwrap()
            .clone();
        let old_stopped = fixture.old.process.lock().await.is_none();
        let terminal = fixture.old.terminal.lock().unwrap().clone();
        let retired = current.retired.lock().unwrap().clone();
        let snapshots = fixture.captured.lock().unwrap().clone();
        let grant = serde_json::to_value(&fixture.maintenance.request).unwrap();
        fixture.cleanup().await;
        assert!(result.is_ok(), "{result:?}");
        assert!(
            old_stopped,
            "R1 must be stopped and its real native tree proved empty before replacement"
        );
        assert!(
            terminal.is_some(),
            "old owner must retain exact native terminal proof"
        );
        assert_eq!(
            retired.len(),
            1,
            "old R1 terminal observation must survive new R2 insertion"
        );
        let final_snapshot = snapshots
            .iter()
            .rev()
            .find(|item| item.get("executionObservations").is_some())
            .unwrap();
        assert!(final_snapshot["executionObservations"]
            .as_array()
            .unwrap()
            .iter()
            .any(|item| item["resource"]["resourceRevision"] == 1 && item["state"] == "idle"));
        assert!(final_snapshot["executionObservations"]
            .as_array()
            .unwrap()
            .iter()
            .any(|item| item["resource"]["resourceRevision"] == 2 && item["state"] == "unknown"));
        let completion = &snapshots
            .iter()
            .rev()
            .find(|item| item["maintenance"]["observed"] == "completed")
            .unwrap()["maintenance"];
        assert_eq!(completion["operationId"], grant["operationId"]);
        assert_eq!(completion["resource"], grant["resource"]);
        assert_eq!(completion["expectedRevision"], grant["expectedRevision"]);
    }

    #[tokio::test]
    async fn replacement_owner_cas_race_before_stop_keeps_original_live_handle() {
        let mut fixture = ReplacementFixture::new().await;
        fixture
            .manager
            .save_configuration("fixture-engineering", 5, serde_json::json!({}))
            .unwrap();
        let result = fixture.finish().await;
        let old_live = fixture
            .old
            .process
            .lock()
            .await
            .as_mut()
            .unwrap()
            .is_running()
            .unwrap();
        let effective = fixture
            .manager
            .installer
            .configuration("fixture-engineering")
            .unwrap()
            .effective_resource_revision;
        fixture.cleanup().await;
        assert!(
            matches!(result, Err(PluginError::RevisionConflict)),
            "{result:?}"
        );
        assert!(old_live);
        assert_eq!(effective, 1);
    }

    #[tokio::test]
    async fn replacement_known_precommit_failure_compensates_exact_old_grant_after_candidate_cleanup(
    ) {
        let mut fixture = ReplacementFixture::new().await;
        fixture
            .manager
            .save_configuration("fixture-engineering", 5, serde_json::json!({}))
            .unwrap();
        let result = fixture.finish().await;
        let connector = fixture.target.connector_instance_id.to_string();
        let owner = fixture
            .manager
            .reserve_preparation(&connector, fixture.maintenance.clone())
            .unwrap();
        owner.lock().await.candidate = fixture.candidate.take();
        fixture
            .manager
            .compensate_preparation_failure(&connector, result.as_ref().err().unwrap())
            .await
            .unwrap();
        let original = serde_json::to_value(&fixture.maintenance.request).unwrap();
        let completed = fixture
            .captured
            .lock()
            .unwrap()
            .iter()
            .filter(|item| {
                item["maintenance"]["operationId"] == original["operationId"]
                    && item["maintenance"]["observed"] == "compensated"
            })
            .count();
        let old_live = fixture
            .old
            .process
            .lock()
            .await
            .as_mut()
            .unwrap()
            .is_running()
            .unwrap();
        fixture.cleanup().await;
        assert_eq!(
            completed, 1,
            "existing R1 map membership is not publication of this candidate"
        );
        assert!(old_live, "known rejected R2 candidate must leave R1 alive");
    }

    #[tokio::test]
    async fn readiness_timeout_retains_real_candidate_in_manager_after_caller_drops() {
        let mut fixture = ReplacementFixture::new().await;
        fixture
            .candidate
            .take()
            .unwrap()
            .stop(std::time::Duration::from_secs(2))
            .await
            .unwrap();
        let connector = fixture.target.connector_instance_id.to_string();
        let preparation = fixture
            .manager
            .reserve_preparation(&connector, fixture.maintenance.clone())
            .unwrap();
        {
            let mut owner = preparation.lock().await;
            owner.candidate = Some(
                super::super::host::runtime::shutdown_tests::owned_native_fixture_source(
                    2,
                    false,
                    super::super::host::runtime::ExecutionState::Unknown,
                    false,
                    true,
                )
                .await,
            );
            let result = owner
                .candidate
                .as_mut()
                .unwrap()
                .bootstrap(b"{}", std::time::Duration::from_millis(100))
                .await;
            assert!(
                matches!(result, Err(PluginError::ResultUnknown)),
                "{result:?}"
            );
        }
        drop(preparation);
        let retained = fixture
            .manager
            .failed_preparations
            .lock()
            .unwrap()
            .get(&connector)
            .cloned();
        let still_live = if let Some(retained) = &retained {
            retained
                .lock()
                .await
                .candidate
                .as_mut()
                .unwrap()
                .is_running()
                .unwrap()
        } else {
            false
        };
        let no_finish = !fixture.captured.lock().unwrap().iter().any(|item| {
            item["maintenance"]["operationId"]
                == serde_json::to_value(&fixture.maintenance.request).unwrap()["operationId"]
                && item["maintenance"].get("observed").is_some()
        });
        let no_duplicate = fixture
            .manager
            .check_preparation_capacity(&connector)
            .is_err();
        fixture
            .manager
            .settle_failed_preparation(&connector, std::time::Duration::from_secs(1))
            .await
            .unwrap();
        let settled = fixture
            .manager
            .failed_preparations
            .lock()
            .unwrap()
            .is_empty();
        fixture.cleanup().await;
        assert!(
            retained.is_some() && still_live,
            "Manager must retain the actual unknown bootstrap handle after its caller drops"
        );
        assert!(no_finish);
        assert!(no_duplicate);
        assert!(settled);
    }

    #[tokio::test]
    async fn failed_candidate_descendant_keeps_manager_owner_and_grant_until_same_handle_recheck() {
        let mut fixture = ReplacementFixture::new().await;
        fixture
            .candidate
            .take()
            .unwrap()
            .stop(std::time::Duration::from_secs(2))
            .await
            .unwrap();
        let connector = fixture.target.connector_instance_id.to_string();
        let preparation = fixture
            .manager
            .reserve_preparation(&connector, fixture.maintenance.clone())
            .unwrap();
        preparation.lock().await.candidate = Some(
            super::super::host::runtime::shutdown_tests::owned_native_fixture_state(
                2,
                true,
                super::super::host::runtime::ExecutionState::Unknown,
            )
            .await,
        );
        drop(preparation);
        let first = fixture
            .manager
            .settle_failed_preparation(&connector, std::time::Duration::from_millis(200))
            .await;
        assert!(
            matches!(first, Err(PluginError::ResultUnknown)),
            "{first:?}"
        );
        let retained = fixture
            .manager
            .failed_preparations
            .lock()
            .unwrap()
            .get(&connector)
            .cloned()
            .unwrap();
        assert!(retained.lock().await.candidate.is_some());
        let original = serde_json::to_value(&fixture.maintenance.request).unwrap();
        assert!(!fixture
            .captured
            .lock()
            .unwrap()
            .iter()
            .any(
                |item| item["maintenance"]["operationId"] == original["operationId"]
                    && item["maintenance"].get("observed").is_some()
            ));
        assert!(fixture
            .old
            .process
            .lock()
            .await
            .as_mut()
            .unwrap()
            .is_running()
            .unwrap());
        tokio::time::sleep(std::time::Duration::from_secs(2)).await;
        fixture
            .manager
            .settle_failed_preparation(&connector, std::time::Duration::from_secs(1))
            .await
            .unwrap();
        let removed = fixture
            .manager
            .failed_preparations
            .lock()
            .unwrap()
            .is_empty();
        let completed = fixture
            .captured
            .lock()
            .unwrap()
            .iter()
            .filter(|item| {
                item["maintenance"]["operationId"] == original["operationId"]
                    && item["maintenance"]["observed"] == "compensated"
            })
            .count();
        fixture.cleanup().await;
        assert!(removed);
        assert_eq!(completed, 1);
    }

    #[tokio::test]
    async fn replacement_global_observation_budget_is_checked_before_stop_or_commit() {
        let mut fixture = ReplacementFixture::new().await;
        // Seed the existing owner's bounded history to the public Host limit.
        // No fake Provider frame is delivered or used to authorize this test.
        let history = TerminalResource {
            descriptor: fixture.old.descriptor.clone(),
            view: super::super::host::runtime::ProviderExecutionViewV1 {
                generation: 1,
                sequence: 1,
                state: super::super::host::runtime::ExecutionState::Idle,
            },
            operation_id: uuid::Uuid::new_v4(),
        };
        fixture
            .old
            .retired
            .lock()
            .unwrap()
            .extend(std::iter::repeat_n(history, 127));
        let result = fixture.finish().await;
        let old_live = fixture
            .old
            .process
            .lock()
            .await
            .as_mut()
            .unwrap()
            .is_running()
            .unwrap();
        let effective = fixture
            .manager
            .installer
            .configuration("fixture-engineering")
            .unwrap()
            .effective_resource_revision;
        fixture.cleanup().await;
        assert!(
            result.is_err(),
            "the prospective R2 observation would exceed the global 128 limit"
        );
        assert!(old_live);
        assert_eq!(
            effective, 1,
            "budget overflow must not commit any candidate epoch"
        );
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    #[ignore = "requires HOST_PREPARE_FIXTURE_ARCHIVE from the read-only independent fixture build"]
    async fn actual_prepare_starts_verified_independent_fixture_and_commits_real_epochs() {
        actual_prepare_with_issued_lifecycle(None).await;
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    #[ignore = "requires HOST_PREPARE_FIXTURE_ARCHIVE with independently typed lifecycle status"]
    async fn actual_prepare_publishes_issued_idle_status_to_live_agent() {
        actual_prepare_with_issued_lifecycle(Some("idle")).await;
    }

    async fn actual_prepare_with_issued_lifecycle(lifecycle_state: Option<&str>) {
        eprintln!("fixture joint: validating signed installation");
        let archive = PathBuf::from(std::env::var_os("HOST_PREPARE_FIXTURE_ARCHIVE").unwrap());
        let bytes = std::fs::read(&archive).unwrap();
        let mut candidate: serde_json::Value = serde_json::from_slice(
            &std::fs::read(archive.parent().unwrap().join("unsigned-receipt.json")).unwrap(),
        )
        .unwrap();
        candidate["archive"]["url"] = serde_json::json!("https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-fixture-engineering-v0.1.0/fixture-engineering.zip");
        candidate["publisherKeyId"] = serde_json::json!("fixture");
        candidate["notBefore"] = serde_json::json!(1);
        candidate["expiresAt"] = serde_json::json!(9999);
        candidate["signature"] = serde_json::json!("");
        let mut receipt: crate::plugins::host::catalog::SignedReleaseV1 =
            serde_json::from_value(candidate).unwrap();
        receipt.signature = SigningKey::from_bytes(&[9; 32])
            .sign(&receipt.signing_bytes().unwrap())
            .to_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect();
        let trust = fixture_trust();
        let now = receipt.not_before + 1;
        let verified = trust.verify(&receipt, now, None).unwrap();
        let directory = tempfile::tempdir().unwrap();
        let mut market = MarketplaceClient::open(directory.path(), trust).unwrap();
        market
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"1".repeat(40),
                market_files(receipt, &bytes, 1, vec![]),
                now,
            )
            .unwrap();
        let manager = PluginManager::open_with_market(directory.path(), market).unwrap();
        manager.final_install_clock.store(10, Ordering::Release);
        let mut zip = zip::ZipArchive::new(Cursor::new(&bytes)).unwrap();
        let mut root = Vec::new();
        zip.by_name("plugin.json")
            .unwrap()
            .read_to_end(&mut root)
            .unwrap();
        let connector = format!("ci_{}", "7".repeat(32));
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &connector,
                    expected_revision: 1,
                    accepted_at: now,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        // External software-detection fixture only, in this test's temporary owned journal.
        let state_path = directory.path().join("installations.jsonl");
        let state = std::fs::read_to_string(&state_path).unwrap();
        let mut lines: Vec<String> = state.lines().map(str::to_owned).collect();
        let mut last: serde_json::Value = serde_json::from_str(lines.last().unwrap()).unwrap();
        last["payload"]["installations"][0]["record"]["softwareIdentity"] = serde_json::json!({
            "safeIdentity":format!("si_{}", "a".repeat(32)), "displayName":"Synthetic fixture",
            "product":"fixture-engineering", "exactBuild":"synthetic-1", "architecture":"x86_64",
            "compatibility":"compatible"});
        last["payloadSha256"] =
            serde_json::json!(sha256(&canonical_bytes(&last["payload"]).unwrap()));
        *lines.last_mut().unwrap() = String::from_utf8(canonical_bytes(&last).unwrap()).unwrap();
        std::fs::write(&state_path, format!("{}\n", lines.join("\n"))).unwrap();
        eprintln!("fixture joint: production control startup");
        let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
        if let Some(state) = lifecycle_state {
            manager
                .save_configuration(
                    "fixture-engineering",
                    manager.installer.records().unwrap().revision,
                    serde_json::json!({"lifecycleTestState":state}),
                )
                .unwrap();
        }
        let configuration = manager.get_configuration("fixture-engineering").unwrap();
        eprintln!("fixture joint: real prepare");
        let result = manager
            .ensure_provider("fixture-engineering", &configuration)
            .await;
        eprintln!("fixture joint: prepare returned");
        if let Err(error) = &result {
            eprintln!("fixture joint: failed safe category {error:?}; cleanup");
            manager.shutdown().await;
            eprintln!("fixture joint: owned shutdown returned");
            drop(stdin);
            child.wait().await.unwrap();
            panic!("production control prepare must succeed: {result:?}");
        }
        assert!(
            result.is_ok(),
            "actual verified fixture prepare must succeed: {result:?}"
        );
        let descriptor = serde_json::to_value(result.unwrap()).unwrap();
        assert_eq!(descriptor["configurationRevision"], 1);
        assert_eq!(descriptor["resourceRevision"], 1);
        assert_eq!(descriptor["generation"], 1);
        assert_eq!(
            manager.installer.package_records().unwrap()[0].generation,
            1
        );
        assert_eq!(
            manager
                .installer
                .configuration("fixture-engineering")
                .unwrap()
                .effective_resource_revision,
            1
        );
        // This fixture attaches the actual control client directly, without
        // configure_agent's production keepalive. Keep the accepted lease
        // alive during synchronous fixture work, never during a publication.
        let keepalive = tokio::spawn({
            let manager = manager.clone();
            async move {
                loop {
                    tokio::time::sleep(std::time::Duration::from_secs(2)).await;
                    let _publication = manager.snapshot_publish.lock().await;
                    let revision = manager.published_revision.load(Ordering::Acquire);
                    if revision == 0 {
                        continue;
                    }
                    let Some(agent) = manager.agent.read().await.clone() else {
                        return;
                    };
                    if agent
                        .renew(&manager.host_generation, revision)
                        .await
                        .is_err()
                    {
                        return;
                    }
                }
            }
        });
        if lifecycle_state.is_some() {
            let observed = tokio::time::timeout(std::time::Duration::from_secs(5), async {
                loop {
                    let query_started = std::time::Instant::now();
                    let observed = manager
                        .observe_provider_status("fixture-engineering")
                        .unwrap();
                    eprintln!(
                        "fixture lifecycle query: elapsedMs={}, state={:?}, sequence={}",
                        query_started.elapsed().as_millis(),
                        observed.state,
                        observed.sequence
                    );
                    if observed.state == super::super::host::runtime::ExecutionState::Idle
                        && observed.sequence > 0
                    {
                        break observed;
                    }
                    tokio::time::sleep(std::time::Duration::from_millis(20)).await;
                }
            })
            .await;
            let admission = if observed.is_ok() {
                manager.publish_snapshot().await.unwrap();
                manager
                    .acquire_resource_maintenance(
                        "fixture-engineering",
                        uuid::Uuid::new_v4(),
                        "configure",
                    )
                    .await
            } else {
                Err(PluginError::ResultUnknown)
            };
            let admitted = admission.is_ok();
            if let Ok(grant) = admission {
                grant.finish("compensated").await.unwrap();
            }
            // The signed R1 owns its real, monotonic status stream. Exercise
            // replacement from this actual idle source, without substituting
            // a native test process with a fresh sequence counter.
            let old = manager
                .owned_managed
                .lock()
                .unwrap()
                .get(&connector)
                .unwrap()
                .clone();
            let replacement = if admitted {
                let desired = manager
                    .save_configuration(
                        "fixture-engineering",
                        manager.installer.records().unwrap().revision,
                        serde_json::json!({"lifecycleTestState":"idle"}),
                    )
                    .unwrap();
                assert_eq!(desired.revision, 2);
                eprintln!("fixture joint: actual signed idle R1 replacement with signed R2");
                manager
                    .ensure_provider("fixture-engineering", &desired)
                    .await
            } else {
                Err(PluginError::ResultUnknown)
            };
            let terminal = old.terminal.lock().unwrap().clone();
            let current = manager
                .owned_managed
                .lock()
                .unwrap()
                .get(&connector)
                .unwrap()
                .clone();
            let retired = current.retired.lock().unwrap().clone();
            let replacement_live = current
                .process
                .lock()
                .await
                .as_mut()
                .is_some_and(|process| process.is_running().unwrap());
            let keepalive_healthy = !keepalive.is_finished();
            keepalive.abort();
            manager.shutdown().await;
            drop(stdin);
            child.wait().await.unwrap();
            assert!(
                observed.is_ok(),
                "production prepare never decoded fresh issued idle status"
            );
            assert!(
                admitted,
                "live Agent must admit maintenance after actual idle observation publication"
            );
            let replacement = serde_json::to_value(
                replacement.expect("actual signed idle R1 must safely prepare signed R2"),
            )
            .unwrap();
            assert_eq!(replacement["configurationRevision"], 2);
            assert_eq!(replacement["resourceRevision"], 2);
            assert_eq!(replacement["generation"], 2);
            assert_eq!(
                replacement["providerBuildId"],
                descriptor["providerBuildId"]
            );
            assert_eq!(
                replacement["toolCatalogDigest"],
                descriptor["toolCatalogDigest"]
            );
            assert!(replacement_live, "signed R2 must own a real live process");
            assert_eq!(
                terminal.unwrap().view.state,
                super::super::host::runtime::ExecutionState::Idle
            );
            assert_eq!(retired.len(), 1);
            assert!(
                keepalive_healthy,
                "test-owned accepted-lease renewal failed"
            );
            return;
        }
        assert_eq!(
            manager
                .installer
                .configuration("fixture-engineering")
                .unwrap()
                .effective_resource_revision,
            1
        );
        let revision = manager.installer.records().unwrap().revision;
        eprintln!("fixture joint: unknown stop guard");
        let stopped = manager
            .stop_owned_provider("fixture-engineering", revision, uuid::Uuid::new_v4())
            .await;
        assert!(
            matches!(stopped, Err(PluginError::PluginBusy)),
            "actual Unknown must guard owned Stop: {stopped:?}"
        );
        let owned = manager
            .owned_managed
            .lock()
            .unwrap()
            .get(&connector)
            .unwrap()
            .clone();
        assert!(owned
            .process
            .lock()
            .await
            .as_mut()
            .unwrap()
            .is_running()
            .unwrap());
        // Hold the existing owner gate while a desired R2 save becomes visible. An apply
        // waiting at this barrier must still protect and retain the actual running R1.
        let owner_gate = manager.mutation.lock().await;
        let desired = manager
            .save_configuration("fixture-engineering", revision, serde_json::json!({}))
            .unwrap();
        assert_eq!(desired.revision, 2);
        assert_eq!(
            serde_json::to_value(&owned.descriptor).unwrap()["resourceRevision"],
            1
        );
        let entered = Arc::new(tokio::sync::Notify::new());
        let waiting = entered.notified();
        let apply = {
            let manager = manager.clone();
            let entered = entered.clone();
            tokio::spawn(async move {
                entered.notify_one();
                manager
                    .ensure_provider("fixture-engineering", &desired)
                    .await
            })
        };
        waiting.await;
        tokio::task::yield_now().await;
        assert!(!apply.is_finished());
        drop(owner_gate);
        let denied = apply.await.unwrap();
        assert!(
            matches!(denied, Err(PluginError::PluginBusy)),
            "unknown old R1 must block desired R2 with maintenance busy: {:?}",
            denied.as_ref().err()
        );
        assert_eq!(
            serde_json::to_value(&owned.descriptor).unwrap()["resourceRevision"],
            1
        );
        assert!(owned
            .process
            .lock()
            .await
            .as_mut()
            .unwrap()
            .is_running()
            .unwrap());
        // The true signed R1 remains Unknown and must retain its resource.
        // The positive signed R1 -> R2 path is exercised by the idle case above.
        let keepalive_healthy = !keepalive.is_finished();
        keepalive.abort();
        manager.shutdown().await;
        drop(stdin);
        child.wait().await.unwrap();
        assert!(
            keepalive_healthy,
            "test-owned accepted-lease renewal failed"
        );
    }

    #[tokio::test]
    async fn legacy_secret_entrypoints_reject_without_resource_authority() {
        use crate::plugins::host::secrets::{CredentialValue, PluginSecretStore};
        #[derive(Default)]
        struct CountingStore(std::sync::atomic::AtomicU64);
        impl PluginSecretStore for CountingStore {
            fn read(&self, _: &str) -> Result<Option<CredentialValue>, PluginError> {
                Ok(None)
            }
            fn write(&self, _: &str, _: &CredentialValue) -> Result<(), PluginError> {
                self.0.fetch_add(1, Ordering::SeqCst);
                Ok(())
            }
            fn delete(&self, _: &str) -> Result<(), PluginError> {
                self.0.fetch_add(1, Ordering::SeqCst);
                Ok(())
            }
        }
        let (directory, mut manager, _, _, _) = setup_package(false, "dlubal-rfem", true);
        let store = Arc::new(CountingStore::default());
        let owner = Arc::get_mut(&mut manager).unwrap();
        owner.packages.dlubal_rfem = Arc::new(dlubal_rfem::Package::with_store(
            owner.installer.clone(),
            store.clone(),
            [0; 32],
        ));
        let connector = format!("ci_{}", "b".repeat(32));
        let receipt = super::generic_transaction_fixtures::untrusted_legacy_rfem_receipt();
        let release = &receipt.release;
        std::fs::write(directory.path().join("installations.json"), serde_json::to_vec(&serde_json::json!({
            "schemaVersion":1,"revision":1,"installations":[{"connectorInstanceId":connector,
                "release":release,"archiveDigest":receipt.archive.sha256,"preferredPort":8765,"generation":1,
                "secretRevision":0,"pendingSecretRevision":null,"verifiedSecretRevision":null,"softwareIdentity":"si_fixture"}]
        })).unwrap()).unwrap();
        let revision = manager.installer.records().unwrap().revision;
        assert!(matches!(
            manager
                .set_secret(&connector, revision, "manual-fixture-only".into())
                .await,
            Err(PluginError::UnsupportedOperation)
        ));
        assert!(matches!(
            manager.delete_secret(&connector, revision).await,
            Err(PluginError::UnsupportedOperation)
        ));
        assert_eq!(store.0.load(Ordering::SeqCst), 0);
        assert_eq!(manager.installer.records().unwrap().revision, revision);
        let before = serde_json::to_value(manager.installer.records().unwrap()).unwrap();
        assert!(matches!(
            manager.uninstall(&connector, revision, true).await,
            Err(PluginError::UnsupportedOperation)
        ));
        assert_eq!(
            serde_json::to_value(manager.installer.records().unwrap()).unwrap(),
            before
        );
        assert_eq!(store.0.load(Ordering::SeqCst), 0);
    }

    #[tokio::test]
    async fn stop_without_authority_preserves_retained_transport_even_when_forced() {
        let (directory, manager, _, _, _) = setup_package(false, "dlubal-rfem", true);
        let connector = format!("ci_{}", "c".repeat(32));
        // A retired record is a refusal input, never installation authority.
        let receipt = super::generic_transaction_fixtures::untrusted_legacy_rfem_receipt();
        let release = &receipt.release;
        std::fs::write(directory.path().join("installations.json"), serde_json::to_vec(&serde_json::json!({
            "schemaVersion":1,"revision":1,"installations":[{"connectorInstanceId":connector,
                "release":release,"archiveDigest":receipt.archive.sha256,"preferredPort":8765,"generation":1,
                "secretRevision":0,"pendingSecretRevision":null,"verifiedSecretRevision":null,"softwareIdentity":"si_fixture"}]
        })).unwrap()).unwrap();
        manager.runtime.lock().unwrap().insert(
            connector.clone(),
            super::RuntimeState {
                process_state: "running".into(),
                attachment_state: "retained".into(),
                generation: 1,
                port: 8765,
                bearer_token: Zeroizing::new("fixture-only-bearer-0123456789abcdef".into()),
            },
        );
        let stop_attempts = super::PROVIDER_STOP_ATTEMPTS.load(Ordering::SeqCst);
        let before = manager.agent_revision.load(Ordering::Acquire);
        for force in [false, true] {
            let result = manager.stop(&connector, 1, force).await;
            assert!(
                matches!(result, Err(PluginError::UnsupportedOperation)),
                "{result:?}"
            );
            assert_eq!(
                super::PROVIDER_STOP_ATTEMPTS.load(Ordering::SeqCst),
                stop_attempts
            );
            assert!(manager.runtime.lock().unwrap().contains_key(&connector));
            assert_eq!(manager.agent_revision.load(Ordering::Acquire), before);
        }
    }

    #[tokio::test]
    async fn same_worker_core_commits_native_pending_and_registry_reopens_without_market_membership(
    ) {
        let (directory, manager, verified, bytes, root) = setup(true);
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        manager.prepare_generic_install(&request, 10).unwrap();
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        let result = manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await;
        let terminal = manager
            .finish_generic_install(&operation.operation_id, result)
            .unwrap();
        assert_eq!(terminal.state, PluginOperationStateV2::Succeeded);
        let view = manager.get("fixture-engineering").unwrap();
        assert!(view.enabled && !view.mcp_ready && !view.engineering_ready);
        assert_eq!(
            view.installation_state,
            PluginInstallationStateV1::ActivationPending
        );
        assert_eq!(
            view.connection_settings.state,
            crate::plugins::host::types::PluginConnectionStateV1::SoftwareUnavailable
        );
        let record = &manager.installer.package_records().unwrap()[0];
        assert!(record.software_identity.is_none());
        assert_eq!(
            record.native_activation,
            super::super::host::installer::NativeActivationStateV2::PendingSoftware
        );
        drop(manager);
        let market = MarketplaceClient::open(directory.path(), fixture_trust()).unwrap();
        // The cache can be unavailable while its trusted installed root remains the identity owner.
        let mut reopened = PluginManager::open_with_market(directory.path(), market).unwrap();
        reopened.final_install_clock.store(10, Ordering::Release);
        Arc::get_mut(&mut reopened).unwrap().market =
            Arc::new(super::super::host::marketplace::SharedMarketplace::new(
                MarketplaceClient::open(&directory.path().join("empty-market"), fixture_trust())
                    .unwrap(),
            ));
        assert_eq!(
            reopened
                .get_operation(uuid::Uuid::parse_str(&operation.operation_id).unwrap())
                .unwrap()
                .state,
            PluginOperationStateV2::Succeeded
        );
        assert_eq!(reopened.list().unwrap().len(), 1);
        assert!(reopened.get("fixture-engineering").unwrap().enabled);
    }

    #[tokio::test]
    async fn same_worker_pre_cancel_has_no_asset_and_retains_one_registry_identity() {
        let (_directory, manager, verified, bytes, root) = setup(false);
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .cancel_operation(uuid::Uuid::parse_str(&operation.operation_id).unwrap())
            .unwrap();
        let result = manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await;
        let terminal = manager
            .finish_generic_install(&operation.operation_id, result)
            .unwrap();
        assert_eq!(terminal.state, PluginOperationStateV2::Cancelled);
        assert!(manager.installer.package_records().unwrap().is_empty());
        assert_eq!(
            manager
                .operations
                .find_request(
                    "fixture-engineering",
                    &request.request_id.to_string(),
                    1,
                    None
                )
                .unwrap()
                .unwrap()
                .operation_id,
            operation.operation_id
        );
    }

    #[tokio::test]
    async fn observed_unsupported_native_build_is_distinct_from_missing_software() {
        let (_directory, manager, verified, bytes, root) = setup(true);
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        let installed = manager.installer.package_records().unwrap().remove(0);
        assert!(manager
            .observe_native_install_condition(&installed, vec![])
            .unwrap()
            .is_none());
        assert_eq!(
            manager
                .get("fixture-engineering")
                .unwrap()
                .connection_settings
                .state,
            crate::plugins::host::types::PluginConnectionStateV1::SoftwareUnavailable
        );
        let mut observed = SoftwareIdentityV1 {
            safe_identity: "si_observed_fixture".into(),
            display_name: "Synthetic observed Rhino".into(),
            product: "rhino".into(),
            exact_build: "8.25.0".into(),
            architecture: "x86_64".into(),
            compatibility: Compatibility::UnsupportedBuild,
        };
        assert!(manager
            .observe_native_install_condition(&installed, vec![observed.clone()])
            .unwrap()
            .is_none());
        let view = manager.get("fixture-engineering").unwrap();
        assert!(view.enabled && !view.engineering_ready);
        assert_eq!(
            view.installation_state,
            PluginInstallationStateV1::ActivationPending
        );
        assert_eq!(
            view.connection_settings.state,
            crate::plugins::host::types::PluginConnectionStateV1::UnsupportedSoftwareVersion
        );
        assert_eq!(view.error, Some(PluginError::UnsupportedRhinoVersion));
        assert!(manager.installer.package_records().unwrap()[0]
            .software_identity
            .is_none());
        observed.exact_build = "8.26.25349.19001".into();
        observed.compatibility = Compatibility::Compatible;
        assert_eq!(
            manager
                .observe_native_install_condition(&installed, vec![observed])
                .unwrap()
                .unwrap()
                .safe_identity,
            "si_observed_fixture"
        );
    }

    #[tokio::test]
    async fn observed_native_recovery_repair_preserves_installed_v2_authority() {
        let (_directory, manager, verified, bytes, root) = setup_package(true, "rhino", false);
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "rhino".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        let record = manager.installer.package_records().unwrap().remove(0);
        let observed = SoftwareIdentityV1 {
            safe_identity: "si_observed_fixture".into(),
            display_name: "Synthetic Rhino".into(),
            product: "rhino".into(),
            exact_build: "8.26.25349.19001".into(),
            architecture: "x86_64".into(),
            compatibility: Compatibility::Compatible,
        };
        manager
            .installer
            .activate_package(
                &record.connector_instance_id,
                observed,
                &*manager.market,
                &AtomicBool::new(false),
                |_, _| Ok(()),
            )
            .unwrap();
        manager.packages.rhino.mark_repair_required().unwrap();
        let bound = manager.installer.package_records().unwrap().remove(0);
        use crate::plugins::rhino::state::{
            JournalPhase, NativeIdentityV1, NativeInstallJournalV1, RhinoPackageState,
        };
        let native = bound.release.native.as_ref().unwrap();
        let journal = NativeInstallJournalV1::new(
            ReleaseIdentityV1 {
                package_id: bound.release.package_id.clone(),
                version: bound.release.plugin_version.clone(),
                sha256: bound.archive_digest.clone(),
            },
            None,
            NativeIdentityV1 {
                package_id: crate::plugins::rhino::yak::RHINO_BRIDGE_PACKAGE_ID.into(),
                version: native.version.clone(),
                sha256: native.sha256.clone(),
            },
            JournalPhase::NativeInstalled,
        );
        let state = RhinoPackageState::open(&manager.root.join("rhino-native-state")).unwrap();
        state.write_journal(&journal).unwrap();
        PluginManager::sync_native_recovery(
            &manager.installer,
            Some(&bound),
            &Ok(super::super::rhino::state::NativeRecoveryAction::RepairRequired),
        )
        .unwrap();
        let view = manager.get("rhino").unwrap();
        assert!(view.enabled && !view.engineering_ready);
        assert_eq!(
            view.installation_state,
            PluginInstallationStateV1::RepairRequired
        );
        assert_eq!(view.error, Some(PluginError::OperationInterrupted));
        PluginManager::sync_native_recovery(
            &manager.installer,
            Some(&bound),
            &Err(PluginError::ArtifactMismatch),
        )
        .unwrap();
        assert_eq!(
            manager.get("rhino").unwrap().error,
            Some(PluginError::ArtifactMismatch)
        );
        assert!(manager.installer.package_records().unwrap()[0]
            .software_identity
            .is_some());
        assert_eq!(state.read_journal().unwrap(), Some(journal));
    }

    #[tokio::test]
    async fn t16_repair_metadata_rejects_tampered_declarations_before_any_grant() {
        for preview in [true, false] {
            let (_directory, manager, verified, bytes, root) = setup(false);
            let installed = manager
                .installer
                .install_package(
                    &verified,
                    &bytes,
                    &super::super::host::installer::PackageInstallOperationContext {
                        cancelled: &AtomicBool::new(false),
                        operation_id: uuid::Uuid::new_v4(),
                        connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
                        expected_revision: 1,
                        accepted_at: 10,
                        trusted_plugin_root: &root,
                        report_stage: |_| {},
                    },
                )
                .unwrap();
            let manifest = super::super::host::manifest::parse_plugin_manifest(&root).unwrap();
            let path = if preview {
                "tool-preview.json".to_owned()
            } else {
                manifest.native.unwrap().configuration_schema_path
            };
            std::fs::write(
                manager
                    .installer
                    .package_path(&installed.release)
                    .unwrap()
                    .join(path),
                b"{}",
            )
            .unwrap();
            let (requests, server) = super::process_test_fixture::agent_with_maintenance_capture(
                &manager, "granted", true,
            )
            .await;
            let result = manager
                .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "update")
                .await;
            server.abort();
            assert!(
                result.is_err(),
                "repair metadata still requires each signed declaration"
            );
            assert!(!requests
                .lock()
                .unwrap()
                .iter()
                .any(|row| row.get("maintenance").is_some()));
            assert_eq!(manager.installer.records().unwrap().revision, 2);
        }
    }

    async fn assert_tampered_execution_rejected_after_metadata_read(manager: &PluginManager) {
        let revision = manager.installer.records().unwrap().revision;
        let installed_before =
            serde_json::to_value(manager.installer.package_records().unwrap()).unwrap();
        let configuration_before = serde_json::to_value(
            manager
                .installer
                .configuration("fixture-engineering")
                .unwrap(),
        )
        .unwrap();
        let view = manager.get("fixture-engineering").unwrap();
        let configuration = manager.get_configuration("fixture-engineering").unwrap();
        assert!(!view.mcp_ready && !view.engineering_ready);
        assert!(matches!(
            manager
                .ensure_provider("fixture-engineering", &configuration)
                .await,
            Err(PluginError::Tampered)
        ));
        assert_eq!(manager.installer.records().unwrap().revision, revision);
        assert_eq!(
            serde_json::to_value(manager.installer.package_records().unwrap()).unwrap(),
            installed_before,
            "installed identity and generation must remain unchanged"
        );
        assert_eq!(
            serde_json::to_value(
                manager
                    .installer
                    .configuration("fixture-engineering")
                    .unwrap()
            )
            .unwrap(),
            configuration_before
        );
        assert!(manager.owned_managed.lock().unwrap().is_empty());
        assert!(manager.runtime.lock().unwrap().is_empty());
    }

    async fn replacement_after_old_failure(revoked: bool) {
        let (_directory, mut manager, old, bytes, root) = setup(false);
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &old).unwrap();
        let result = manager
            .commit_generic_package(&operation.operation_id, &request, &old, &root, 10, bytes)
            .await;
        manager
            .finish_generic_install(&operation.operation_id, result)
            .unwrap();
        let installed = manager.installer.package_records().unwrap().remove(0);
        let mut forged = old.clone();
        forged.signed.signature = "0".repeat(128);
        let mut unauthentic = installed.clone();
        unauthentic.original_receipt = forged.signed.clone();
        unauthentic.acceptance =
            crate::plugins::host::marketplace::InstallationAcceptanceV1::accept_package(
                &forged, 10, &root,
            )
            .unwrap();
        assert_eq!(
            manager
                .installer
                .verify_package_history(&unauthentic, &*manager.market),
            Err(PluginError::UntrustedRelease)
        );
        if !revoked {
            std::fs::write(
                manager
                    .installer
                    .package_path(&installed.release)
                    .unwrap()
                    .join("NOTICES.txt"),
                b"tampered-old-asset",
            )
            .unwrap();
        }
        let (target, new_bytes, new_root, _, receipt) =
            super::generic_transaction_fixtures::signed_package(
                false,
                false,
                "fixture-engineering",
                false,
                "0.2.0",
            );
        let tombstones = if revoked {
            let mut tombstone = installed.original_receipt.clone();
            tombstone.revoked = true;
            tombstone.signature = SigningKey::from_bytes(&[9; 32])
                .sign(&tombstone.signing_bytes().unwrap())
                .to_bytes()
                .iter()
                .map(|b| format!("{b:02x}"))
                .collect();
            vec![tombstone]
        } else {
            vec![]
        };
        Arc::get_mut(&mut Arc::get_mut(&mut manager).unwrap().market)
            .unwrap()
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"2".repeat(40),
                market_files(receipt.clone(), &new_bytes, 2, tombstones),
                11,
            )
            .unwrap();
        let expected_failure = if revoked {
            PluginError::ReleaseRevoked
        } else {
            PluginError::Tampered
        };
        assert_eq!(
            PluginManager::verify_shared_package(&manager.installer, &manager.market, &installed),
            Err(expected_failure)
        );
        if revoked {
            assert!(matches!(
                manager.get("fixture-engineering"),
                Err(PluginError::ReleaseRevoked)
            ));
        } else {
            assert_tampered_execution_rejected_after_metadata_read(&manager).await;
        }
        let interrupted_request = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: manager.installer.records().unwrap().revision,
            request_id: uuid::Uuid::new_v4(),
        };
        let interrupted = manager
            .create_generic_install(&interrupted_request, &old)
            .unwrap();
        let reopen_root = manager.root.clone();
        drop(manager);
        let market = MarketplaceClient::open(&reopen_root, fixture_trust()).unwrap();
        manager = PluginManager::open_with_market(&reopen_root, market)
            .expect("old execution failure must not block control-plane repair");
        manager.final_install_clock.store(11, Ordering::Release);
        let recovered = manager.operations.get(&interrupted.operation_id).unwrap();
        assert_eq!(recovered.state, PluginOperationStateV2::Failed);
        assert_eq!(recovered.error, Some(PluginError::OperationInterrupted));
        assert_eq!(
            PluginManager::verify_shared_package(&manager.installer, &manager.market, &installed),
            Err(expected_failure)
        );
        if revoked {
            assert!(matches!(
                manager.get("fixture-engineering"),
                Err(PluginError::ReleaseRevoked)
            ));
        } else {
            assert_tampered_execution_rejected_after_metadata_read(&manager).await;
        }
        let replace = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: manager.installer.records().unwrap().revision,
            request_id: uuid::Uuid::new_v4(),
        };
        let admitted = manager.prepare_generic_install(&replace, 11).expect(
            "current higher trusted replacement is independent of old execution eligibility",
        );
        assert_eq!(admitted.archive_digest(), target.archive_digest());
        assert!(manager.prepare_generic_install(&replace, 10000).is_err());
        let (maintenance_requests, maintenance_server) =
            super::process_test_fixture::agent_with_maintenance_capture(&manager, "granted", true)
                .await;
        let operation = manager.create_generic_install(&replace, &admitted).unwrap();
        let result = manager
            .commit_generic_package(
                &operation.operation_id,
                &replace,
                &admitted,
                &new_root,
                11,
                new_bytes,
            )
            .await;
        maintenance_server.abort();
        assert!(
            result.is_ok(),
            "trusted replacement still needs its repair-only maintenance path: {result:?}"
        );
        assert!(maintenance_requests.lock().unwrap().iter().any(|row| row
            .get("maintenance")
            .is_some_and(|request| request["action"] == "update")));
        assert!(
            maintenance_requests
                .lock()
                .unwrap()
                .iter()
                .any(
                    |row| row["installations"].as_array().is_some_and(|items| items
                        .iter()
                        .any(|item| item["resource"]["pluginVersion"] == "0.1.0"
                            && item["enabled"] == false))
                        && row["connectors"]
                            .as_array()
                            .is_some_and(|items| items.is_empty())
                ),
            "old repair declarations never authorize a callable connection"
        );
        manager
            .finish_generic_install(&operation.operation_id, result)
            .unwrap();
        let replacement = manager.installer.package_records().unwrap().remove(0);
        assert_eq!(
            replacement.release.plugin_version,
            semver::Version::new(0, 2, 0)
        );
        manager
            .installer
            .verify_package_record(&replacement, &*manager.market)
            .unwrap();
        assert!(manager.get("fixture-engineering").unwrap().enabled);
        assert!(
            manager
                .installer
                .verify_package_record(&installed, &*manager.market)
                .is_err(),
            "replacement never regrants old execution"
        );
        let retry = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: manager.installer.records().unwrap().revision,
            request_id: uuid::Uuid::new_v4(),
        };
        let (_, bad_bytes, _, _, mut bad_receipt) =
            super::generic_transaction_fixtures::signed_package(
                false,
                false,
                "fixture-engineering",
                false,
                "0.3.0",
            );
        bad_receipt.signature = "0".repeat(128);
        assert!(
            Arc::get_mut(&mut Arc::get_mut(&mut manager).unwrap().market)
                .unwrap()
                .refresh_tree(
                    &OfficialSourceV1::approved(),
                    &"3".repeat(40),
                    market_files(bad_receipt, &bad_bytes, 3, vec![]),
                    11
                )
                .is_err()
        );
        assert!(manager.prepare_generic_install(&retry, 11).is_err());
        let mut target_tombstone = receipt.clone();
        target_tombstone.revoked = true;
        target_tombstone.signature = SigningKey::from_bytes(&[9; 32])
            .sign(&target_tombstone.signing_bytes().unwrap())
            .to_bytes()
            .iter()
            .map(|b| format!("{b:02x}"))
            .collect();
        let (_, target_bytes, _, _, _) = super::generic_transaction_fixtures::signed_package(
            false,
            false,
            "fixture-engineering",
            false,
            "0.2.0",
        );
        assert!(
            Arc::get_mut(&mut Arc::get_mut(&mut manager).unwrap().market)
                .unwrap()
                .refresh_tree(
                    &OfficialSourceV1::approved(),
                    &"4".repeat(40),
                    market_files(target_tombstone, &target_bytes, 4, vec![]),
                    11
                )
                .is_err()
        );
        assert!(manager.prepare_generic_install(&retry, 11).is_err());
        assert_eq!(
            manager
                .market
                .trust()
                .unwrap()
                .verify(&receipt, 11, None)
                .err(),
            Some(PluginError::ReleaseRevoked)
        );
        assert!(manager.get("fixture-engineering").is_err());
        assert_eq!(
            manager.installer.package_records().unwrap()[0].archive_digest,
            replacement.archive_digest
        );
    }

    #[tokio::test]
    async fn tampered_old_directory_allows_current_trusted_higher_replacement() {
        replacement_after_old_failure(false).await;
    }

    #[tokio::test]
    async fn revoked_old_archive_allows_current_trusted_higher_replacement() {
        replacement_after_old_failure(true).await;
    }

    #[tokio::test]
    async fn installed_rfem_missing_and_retained_key_project_actual_presence_without_claiming_ready(
    ) {
        use crate::plugins::dlubal_rfem::secrets::{PluginSecretStore, SecretValue};
        #[derive(Default)]
        struct MemoryStore(StdMutex<BTreeSet<String>>);
        impl PluginSecretStore for MemoryStore {
            fn read(&self, connector: &str) -> Result<Option<SecretValue>, PluginError> {
                if self.0.lock().unwrap().contains(connector) {
                    Ok(Some(SecretValue::new(b"presence-fixture-only".to_vec())?))
                } else {
                    Ok(None)
                }
            }
            fn write(&self, connector: &str, _value: &SecretValue) -> Result<(), PluginError> {
                self.0.lock().unwrap().insert(connector.into());
                Ok(())
            }
            fn delete(&self, connector: &str) -> Result<(), PluginError> {
                self.0.lock().unwrap().remove(connector);
                Ok(())
            }
        }
        let (_directory, mut manager, verified, bytes, root) =
            setup_package(false, "dlubal-rfem", true);
        let store = Arc::new(MemoryStore::default());
        let owner = Arc::get_mut(&mut manager).unwrap();
        owner.packages.dlubal_rfem = Arc::new(dlubal_rfem::Package::with_store(
            owner.installer.clone(),
            store.clone(),
            [0; 32],
        ));
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "dlubal-rfem".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.create_generic_install(&request, &verified).unwrap();
        manager
            .commit_generic_package(
                &operation.operation_id,
                &request,
                &verified,
                &root,
                10,
                bytes,
            )
            .await
            .unwrap();
        let missing = manager.get("dlubal-rfem").unwrap();
        assert!(missing.enabled && !missing.engineering_ready && !missing.mcp_ready);
        assert_eq!(
            missing.installation_state,
            PluginInstallationStateV1::Installed
        );
        assert_eq!(
            missing.connection_settings.state,
            crate::plugins::host::types::PluginConnectionStateV1::MissingSecret
        );
        let record = manager.installer.package_records().unwrap().remove(0);
        assert_eq!(record.secret_revision, 0);
        store
            .write(
                &record.connector_instance_id,
                &SecretValue::new(b"presence-fixture-only".to_vec()).unwrap(),
            )
            .unwrap();
        let retained = manager.get("dlubal-rfem").unwrap();
        assert!(retained.enabled && !retained.engineering_ready && !retained.mcp_ready);
        assert_eq!(
            retained.connection_settings.state,
            crate::plugins::host::types::PluginConnectionStateV1::StoredUnverified
        );
        assert!(retained.connection_settings.secret_slots[0].configured);
        assert!(!serde_json::to_string(&retained)
            .unwrap()
            .contains("presence-fixture-only"));
        store.delete(&record.connector_instance_id).unwrap();
        assert_eq!(
            manager
                .get("dlubal-rfem")
                .unwrap()
                .connection_settings
                .state,
            crate::plugins::host::types::PluginConnectionStateV1::MissingSecret
        );
    }

    #[tokio::test]
    async fn public_generic_install_queues_real_worker_and_rechecks_current_expiry_before_download()
    {
        let (_directory, manager, _, _, _) = setup(false);
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: 1,
            request_id: uuid::Uuid::new_v4(),
        };
        let operation = manager.install_generic(&request, 10).await.unwrap();
        assert_eq!(operation.state, PluginOperationStateV2::Queued);
        let task = manager
            .operation_tasks
            .lock()
            .unwrap()
            .remove(&operation.operation_id)
            .unwrap();
        task.await.unwrap();
        let terminal = manager.operations.get(&operation.operation_id).unwrap();
        assert_eq!(terminal.state, PluginOperationStateV2::Failed);
        assert_eq!(terminal.error, Some(PluginError::ReleaseExpired));
        assert!(manager.installer.package_records().unwrap().is_empty());
        assert_eq!(
            manager
                .install_generic(&request, 10)
                .await
                .unwrap()
                .operation_id,
            operation.operation_id
        );
    }
}

#[cfg(all(test, feature = "plugin-acceptance", debug_assertions))]
mod acceptance_secret_initialization_tests {
    use super::super::host::secrets::{CredentialValue, PluginSecretStore};
    use super::*;
    struct Backing(StdMutex<BTreeMap<String, Vec<u8>>>);
    impl PluginSecretStore for Backing {
        fn read(&self, _: &str) -> Result<Option<CredentialValue>, PluginError> {
            Ok(None)
        }
        fn write(&self, _: &str, _: &CredentialValue) -> Result<(), PluginError> {
            Err(PluginError::UnsupportedOperation)
        }
        fn delete(&self, _: &str) -> Result<(), PluginError> {
            Err(PluginError::UnsupportedOperation)
        }
        fn read_target(&self, target: &str) -> Result<Option<CredentialValue>, PluginError> {
            self.0
                .lock()
                .unwrap()
                .get(target)
                .cloned()
                .map(CredentialValue::new)
                .transpose()
        }
        fn write_target(&self, target: &str, value: &CredentialValue) -> Result<(), PluginError> {
            self.0
                .lock()
                .unwrap()
                .insert(target.into(), value.expose().to_vec());
            Ok(())
        }
        fn delete_target(&self, target: &str) -> Result<(), PluginError> {
            self.0.lock().unwrap().remove(target);
            Ok(())
        }
    }
    #[test]
    fn acceptance_secret_initialization_injects_realm_before_package_recovery_and_consumer_reads() {
        let root = tempfile::tempdir().unwrap();
        let (_, bytes, _, _, receipt) = super::generic_transaction_fixtures::signed_package(
            false,
            false,
            "dlubal-rfem",
            true,
            "0.1.0",
        );
        std::fs::write(root.path().join("candidate.zip"), bytes).unwrap();
        std::fs::write(
            root.path().join("candidate.receipt.json"),
            serde_json::to_vec(&receipt).unwrap(),
        )
        .unwrap();
        std::fs::write(
            root.path().join("fixtures.json"),
            br#"{"fixtures":[{"archive":"candidate.zip","receipt":"candidate.receipt.json"}]}"#,
        )
        .unwrap();
        let source = Arc::new(
            super::super::acceptance::AcceptanceSource::load_test_directory(root.path()).unwrap(),
        );
        let logical = format!(
            "plugin-runtime/slot/{}",
            super::super::host::trust::sha256(
                &super::super::host::trust::canonical_bytes(&serde_json::json!([
                    super::super::host::marketplace::OFFICIAL_REPOSITORY,
                    "dlubal-rfem",
                    "dlubal-api-key"
                ]))
                .unwrap()
            )
            .trim_start_matches("sha256:")
        );
        let backing = Arc::new(Backing(StdMutex::new(BTreeMap::from([(
            logical.clone(),
            b"production-fixture-sentinel".to_vec(),
        )]))));
        let state = PluginManagerState::default();
        state
            .initialize_acceptance_with_source(source.clone(), backing.clone())
            .unwrap();
        let manager = state.manager().unwrap();
        assert!(manager.acceptance.is_some());
        let consumer = manager.packages.dlubal_rfem.native_secret_store();
        assert!(consumer.read_target(&logical).unwrap().is_none(),"the actual acceptance initialization must inject the realm before any consumer can read production");
        consumer
            .write_target(
                &logical,
                &CredentialValue::new(b"acceptance-fixture-sentinel".to_vec()).unwrap(),
            )
            .unwrap();
        assert!(
            backing.read_target(&logical).unwrap().unwrap().expose()
                == b"production-fixture-sentinel"
        );
        let config = root.path().join("fixtures.json");
        let mut document: serde_json::Value =
            serde_json::from_slice(&std::fs::read(&config).unwrap()).unwrap();
        document["stateProfile"] = serde_json::json!("nativeDispatchV2");
        std::fs::write(&config, serde_json::to_vec(&document).unwrap()).unwrap();
        let retest_source = Arc::new(
            super::super::acceptance::AcceptanceSource::load_test_directory(root.path()).unwrap(),
        );
        assert_ne!(source.state_root(), retest_source.state_root());
        let retest_state = PluginManagerState::default();
        retest_state
            .initialize_acceptance_with_source(retest_source, backing.clone())
            .unwrap();
        let retest_manager = retest_state.manager().unwrap();
        let retest_consumer = retest_manager.packages.dlubal_rfem.native_secret_store();
        assert!(
            retest_consumer.read_target(&logical).unwrap().is_none(),
            "actual retest initialization must not adopt the original acceptance Key"
        );
        retest_consumer
            .write_target(
                &logical,
                &CredentialValue::new(b"retest-fixture-sentinel".to_vec()).unwrap(),
            )
            .unwrap();
        assert_eq!(
            consumer.read_target(&logical).unwrap().unwrap().expose(),
            b"acceptance-fixture-sentinel"
        );
        retest_consumer.delete_target(&logical).unwrap();
        assert_eq!(
            consumer.read_target(&logical).unwrap().unwrap().expose(),
            b"acceptance-fixture-sentinel"
        );
    }
}
