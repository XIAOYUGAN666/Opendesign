use std::{
    collections::{BTreeMap, VecDeque},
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
        agent_connection::{AgentPluginClient, ConnectorDescriptor, HostSnapshot},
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
        state::{AttachmentStateV1, ConnectionStateV1, ReleaseIdentityV1},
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
    market: super::host::marketplace::MarketplaceClient,
    trust: PublisherTrust,
    packages: PackageRegistry,
    mutation: Mutex<()>,
    snapshot_publish: Mutex<()>,
    request_results: StdMutex<MutationRequestCache>,
    operations: OperationRegistry,
    operation_tasks: StdMutex<BTreeMap<String, tauri::async_runtime::JoinHandle<()>>>,
    runtime: StdMutex<BTreeMap<String, RuntimeState>>,
    agent: tokio::sync::RwLock<Option<Arc<AgentPluginClient>>>,
    host_generation: String,
    agent_revision: AtomicU64,
    published_revision: AtomicU64,
    reconciliation_started: AtomicBool,
    rhino_listener_started: AtomicBool,
    rhino_retry: tokio::sync::Notify,
    rhino_stop: tokio::sync::Notify,
    rhino_session_active: AtomicBool,
    #[cfg(test)]
    quiesce_attempts: AtomicU64,
    rhino_session_changed: tokio::sync::Notify,
    rhino_force_stop: AtomicBool,
    rhino_listener: Mutex<Option<tauri::async_runtime::JoinHandle<()>>>,
    rhino_lifecycle: RhinoLifecycle,
    closed: AtomicBool,
    event_sink: RwLock<Option<LifecycleEventSink>>,
    operation_event_sink: RwLock<Option<OperationEventSink>>,
}

type LifecycleEventSink = Arc<dyn Fn(PluginLifecycleHintV1) + Send + Sync>;
pub type OperationEventSink = Arc<dyn Fn(PluginOperationV3) + Send + Sync>;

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
    port: u16,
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
        if !root.is_absolute() {
            return Err(PluginError::StorageUnavailable);
        }
        let installer = Arc::new(Installer::open(root)?);
        let catalog = CatalogV1::decode(BUNDLED_CATALOG)?;
        let packages = PackageRegistry::open(installer.clone(), root)?;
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
        let mut rhino_execution_error = None;
        if let Some(record) = &rhino_package_record {
            installer.verify_package_history(record, market.trust())?;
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
            market,
            trust: PublisherTrust::production(),
            packages,
            mutation: Mutex::new(()),
            snapshot_publish: Mutex::new(()),
            request_results: StdMutex::new(MutationRequestCache::default()),
            operations,
            operation_tasks: StdMutex::new(BTreeMap::new()),
            runtime: StdMutex::new(BTreeMap::new()),
            agent: tokio::sync::RwLock::new(None),
            host_generation: uuid::Uuid::new_v4().hyphenated().to_string(),
            agent_revision: AtomicU64::new(1),
            published_revision: AtomicU64::new(0),
            reconciliation_started: AtomicBool::new(false),
            rhino_listener_started: AtomicBool::new(false),
            rhino_retry: tokio::sync::Notify::new(),
            rhino_stop: tokio::sync::Notify::new(),
            rhino_session_active: AtomicBool::new(false),
            rhino_session_changed: tokio::sync::Notify::new(),
            rhino_force_stop: AtomicBool::new(false),
            #[cfg(test)]
            quiesce_attempts: AtomicU64::new(0),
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

    fn manifest(
        &self,
        package_id: &str,
    ) -> Result<super::host::manifest::VerifiedPluginManifest, PluginError> {
        if !super::host::types::valid_domain_id(package_id) {
            return Err(PluginError::InvalidContract);
        }
        if let Some(record) = self
            .installer
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == package_id)
        {
            self.installer
                .verify_package_record(&record, self.market.trust())?;
            return super::host::manifest::parse_plugin_manifest(
                record.trusted_plugin_root.as_bytes(),
            );
        }
        let snapshot = self.market.cached().ok_or_else(|| {
            self.market
                .cache_error()
                .unwrap_or(PluginError::CatalogUnavailable)
        })?;
        let bytes = snapshot
            .plugin_root_bytes(package_id)
            .ok_or(PluginError::InvalidContract)?;
        super::host::manifest::parse_plugin_manifest(bytes)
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
        let manifest = self.manifest(package_id)?;
        let presentation = super::presentation::presentation_for_manifest(&manifest);
        let configuration = self.get_configuration(package_id)?;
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
        // Existing native packages retain their installation owner. Generic V2 acceptance
        // and enabled persistence are integrated by T12/T13, never inferred from a market entry.
        let installation_state = if let Some(package) = &package_record {
            self.installer
                .verify_package_record(package, self.market.trust())?;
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
                    self.market.trust().verify(receipt, now, None)?;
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
        let state = if configuration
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
        Ok(PluginViewV2 {
            schema_version: 2,
            package_id: manifest.identity.package_id,
            display_name: presentation.name.clone(),
            description: presentation.description.clone(),
            plugin_version: presentation.version.clone(),
            presentation,
            revision: records.revision,
            enabled,
            installation_state,
            mcp_ready: false,
            engineering_ready: false,
            connection_settings: PluginConnectionSettingsV1 {
                state,
                secret_slots: configuration.secret_slots,
            },
            error: package_record
                .as_ref()
                .and_then(|r| r.native_error)
                .or_else(|| (record.is_some()).then_some(PluginError::UnsupportedOperation)),
        })
    }

    fn configuration_rules(
        &self,
        package_id: &str,
    ) -> Result<super::host::manifest::ConfigurationRules, PluginError> {
        let manifest = self.manifest(package_id)?;
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::UnsupportedOperation)?;
        let installed = self
            .installer
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == package_id);
        let bytes = if let Some(record) = &installed {
            self.installer
                .verify_package_record(record, self.market.trust())?;
            let path = self
                .installer
                .package_path(&record.release)?
                .join(&native.configuration_schema_path);
            if std::fs::metadata(&path)
                .map_err(|_| PluginError::StorageUnavailable)?
                .len()
                > 65536
            {
                return Err(PluginError::InvalidContract);
            }
            std::fs::read(path).map_err(|_| PluginError::StorageUnavailable)?
        } else {
            self.market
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
        use super::host::types::PluginConfigurationV1;
        let rules = self.configuration_rules(package_id)?;
        let manifest = self.manifest(package_id)?;
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::UnsupportedOperation)?;
        let installed = self
            .installer
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == package_id);
        let slots = native
            .secret_slots
            .iter()
            .map(|slot| {
                let owned = match (&installed, self.packages.resolve(package_id)) {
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
        let stored = self.installer.configuration(package_id)?;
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

    fn validate_intent(
        &self,
        package_id: &str,
        revision: u64,
        request_id: uuid::Uuid,
    ) -> Result<(), PluginError> {
        self.validate_mutation_identity(package_id, revision, request_id)?;
        self.manifest(package_id)?;
        Ok(())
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
                .verify_package_history(record, self.market.trust())?;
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
        let receipt = self
            .market
            .cached()
            .ok_or(PluginError::CatalogUnavailable)?
            .releases()
            .find(|r| r.release.package_id == request.package_id)
            .ok_or(PluginError::CatalogUnavailable)?;
        let verified = self.market.authorize_install(receipt, now)?;
        self.market.trust().verify(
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
            return Ok(operation);
        }
        let verified = self.prepare_generic_install(request, now)?;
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
        let progress = move |completed: u64, total: u64| {
            let _ = manager.update_operation(&key, false, |operation| {
                operation.bytes_completed = Some(completed.min(total));
                operation.bytes_total = Some(total);
            });
        };
        let archive = download::download_for_operation(
            verified,
            &downloads,
            operation_id,
            &entry.cancelled,
            Some(&progress),
        )
        .await?;
        let bytes = std::fs::read(archive.path()).map_err(|_| PluginError::StorageUnavailable)?;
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
        if self
            .market
            .cached()
            .and_then(|snapshot| snapshot.plugin_root_bytes(&request.package_id))
            != Some(trusted_root)
        {
            return Err(PluginError::ArtifactMismatch);
        }
        let previous_package = self
            .installer
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == request.package_id);
        if let Some(record) = &previous_package {
            self.installer
                .verify_package_history(record, self.market.trust())?;
        }
        let previous_legacy = self
            .installer
            .records()?
            .installations
            .into_iter()
            .find(|r| r.release.package_id == request.package_id);
        let connector = previous_package
            .map(|r| r.connector_instance_id)
            .or_else(|| previous_legacy.map(|r| r.connector_instance_id))
            .unwrap_or_else(|| format!("ci_{}", uuid::Uuid::new_v4().simple()));
        let installer = Arc::clone(&self.installer);
        let verified = verified.clone();
        let trusted_root = trusted_root.to_vec();
        let operation_uuid =
            uuid::Uuid::parse_str(operation_id).map_err(|_| PluginError::InvalidContract)?;
        let expected_revision = request.expected_revision;
        let manager = Arc::clone(self);
        let key = operation_id.to_owned();
        let cancelled = entry.cancelled.clone();
        let _installed = tokio::task::spawn_blocking(move || {
            installer.install_package(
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
        let entry = self.operations.entry(operation_id)?;
        let installed = self
            .installer
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == package_id)
            .ok_or(PluginError::InvalidContract)?;
        if installed.release.native.is_some() && !entry.cancelled.load(Ordering::Acquire) {
            let identities = match self.packages.rhino.detect() {
                Ok(identities) => identities,
                Err(error) => {
                    self.installer.record_native_state(
                        &installed.connector_instance_id,
                        super::host::installer::NativeActivationStateV2::PendingSoftware,
                        error,
                    )?;
                    return Ok(());
                }
            };
            if let Some(software) = self.observe_native_install_condition(&installed, identities)? {
                let installer = Arc::clone(&self.installer);
                let native = Arc::clone(&self.packages.rhino);
                let manager = Arc::clone(self);
                let cancelled = entry.cancelled.clone();
                tokio::task::spawn_blocking(move || {
                    installer.activate_package(
                        &installed.connector_instance_id,
                        software,
                        manager.market.trust(),
                        &cancelled,
                        |record, directory| {
                            native.install_native(record, directory)?;
                            native.finish_native_install(record)
                        },
                    )
                })
                .await
                .map_err(|_| PluginError::StorageUnavailable)??;
            }
        }
        Ok(())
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
        if compatible.is_none() && observed_product {
            self.installer.record_native_state(
                &installed.connector_instance_id,
                super::host::installer::NativeActivationStateV2::PendingSoftware,
                PluginError::UnsupportedRhinoVersion,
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

    pub fn set_configuration(
        &self,
        request: super::commands::SetPluginConfigurationRequestV1,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        self.validate_intent(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )?;
        self.save_configuration(
            &request.package_id,
            request.expected_revision,
            request.values,
        )?;
        self.get(&request.package_id)
    }

    pub fn save_configuration(
        &self,
        package_id: &str,
        expected_revision: u64,
        values: serde_json::Value,
    ) -> Result<super::host::types::PluginConfigurationV1, PluginError> {
        let rules = self.configuration_rules(package_id)?;
        let configuration = self.installer.configuration(package_id)?;
        super::host::manifest::validate_configuration(&rules.ordinary_schema, &values)?;
        self.installer.save_configuration(
            package_id,
            expected_revision,
            configuration.revision,
            &rules.ordinary_schema,
            values,
        )?;
        self.get_configuration(package_id)
    }

    /// Generic entrypoints stay closed until a trusted native bootstrap and resource
    /// admission are both available. Signed preview and desired configuration remain readable.
    pub async fn ensure_provider(
        &self,
        package_id: &str,
        configuration: &super::host::types::PluginConfigurationV1,
    ) -> Result<super::host::agent_contract_generated::ConnectorDescriptorV2, PluginError> {
        let current = self.get_configuration(package_id)?;
        if configuration.package_id != package_id
            || configuration.schema_version != 1
            || configuration.revision != current.revision
            || configuration.effective_resource_revision != current.effective_resource_revision
            || configuration.values != current.values
        {
            return Err(PluginError::RevisionConflict);
        }
        let record = self.installer.configuration(package_id)?;
        let _bundle_revision = record.credential_bundle_revision()?;
        if current
            .secret_slots
            .iter()
            .any(|slot| slot.required_for_engineering && !slot.configured)
        {
            return Err(PluginError::MissingSecret);
        }
        // Legacy startup uses a distinct envelope. Do not misrepresent it as V2 startup.
        Err(PluginError::UnsupportedOperation)
    }

    pub async fn reconcile_provider(
        &self,
        package_id: &str,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        self.get(package_id)
    }

    pub fn observe_provider_status(
        &self,
        package_id: &str,
    ) -> Result<super::host::runtime::ProviderExecutionViewV1, PluginError> {
        self.get(package_id)?;
        let generation = self
            .installer
            .package_records()?
            .iter()
            .find(|record| record.release.package_id == package_id)
            .map_or(0, |record| record.generation);
        // No published production lifecycle schema/decoder: ready and child-alive cannot
        // prove idle, including pending credentials or a registry with zero in-flight calls.
        Ok(super::host::runtime::ProviderExecutionViewV1 {
            generation,
            sequence: 0,
            state: super::host::runtime::ExecutionState::Unknown,
        })
    }

    pub fn verify_connection(
        &self,
        request: super::commands::VerifyPluginConnectionRequestV1,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        self.validate_intent(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )?;
        Err(PluginError::UnsupportedOperation)
    }

    pub fn set_enabled(
        &self,
        request: super::commands::SetPluginEnabledRequestV1,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        self.validate_intent(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )?;
        Err(PluginError::UnsupportedOperation)
    }

    pub fn set_secret_generic(
        &self,
        mut request: super::commands::SetPluginSecretRequestV1,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        let result = self
            .validate_intent(
                &request.package_id,
                request.expected_revision,
                request.request_id,
            )
            .and_then(|()| self.validate_secret_slot(&request.package_id, &request.field_id));
        let valid_value = !request.value.is_empty() && request.value.len() <= 4096;
        request.value.zeroize();
        result?;
        if !valid_value {
            return Err(PluginError::InvalidContract);
        }
        Err(PluginError::UnsupportedOperation)
    }

    pub fn delete_secret_generic(
        &self,
        request: super::commands::DeletePluginSecretRequestV1,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        self.validate_intent(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )?;
        self.validate_secret_slot(&request.package_id, &request.field_id)?;
        Err(PluginError::UnsupportedOperation)
    }

    fn validate_secret_slot(&self, package_id: &str, field_id: &str) -> Result<(), PluginError> {
        let manifest = self.manifest(package_id)?;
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

    pub fn update_generic(
        &self,
        request: super::commands::UpdatePluginRequestV1,
        now: u64,
    ) -> Result<PluginOperationV3, PluginError> {
        self.prepare_generic_install(
            &super::commands::InstallPluginRequestV3 {
                package_id: request.package_id,
                expected_revision: request.expected_revision,
                request_id: request.request_id,
            },
            now,
        )?;
        Err(PluginError::UnsupportedOperation)
    }

    pub fn uninstall_generic(
        &self,
        request: super::commands::UninstallPluginRequestV2,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        self.validate_intent(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )?;
        Err(PluginError::UnsupportedOperation)
    }

    pub fn purge_generic(
        &self,
        request: super::commands::PurgePluginRequestV1,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        self.validate_intent(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )?;
        Err(PluginError::UnsupportedOperation)
    }

    pub fn retry_generic(
        &self,
        request: super::commands::RetryPluginRequestV2,
    ) -> Result<super::host::types::PluginViewV2, PluginError> {
        self.validate_intent(
            &request.package_id,
            request.expected_revision,
            request.request_id,
        )?;
        Err(PluginError::UnsupportedOperation)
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
            self.publish_snapshot().await?;
        }
        Ok(())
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
        *self.agent.write().await = Some(Arc::new(client));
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
        self.published_revision.store(0, Ordering::Release);
        if !self.reconciliation_started.swap(true, Ordering::AcqRel) {
            let manager = self.clone();
            tauri::async_runtime::spawn(async move {
                while !manager.closed.load(Ordering::Acquire) {
                    let _ = manager.publish_snapshot().await;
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
        self.packages.rhino.detect()?;
        let state = self.packages.rhino.state()?;
        let record = self
            .installer
            .records()?
            .installations
            .into_iter()
            .find(|record| record.release.package_id == super::rhino::Package::ID);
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
            if self.rhino_lifecycle.begin_connect().is_err() {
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
                .filter(|value| *value <= super::host::types::MAX_REVISION)
            {
                Some(generation) => generation,
                None => continue,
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
                _ = tokio::time::sleep(std::time::Duration::from_millis(250)), if self.closed.load(Ordering::Acquire) => false,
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

    async fn publish_snapshot(&self) -> Result<(), PluginError> {
        // Reconcile and lifecycle callbacks can both publish the same revision. Serialize the
        // full renew/replace transaction so the Agent never receives a duplicate revision from
        // two concurrent Host writers.
        let _snapshot_guard = self.snapshot_publish.lock().await;
        let Some(agent) = self.agent.read().await.clone() else {
            return Err(PluginError::AgentUnavailable);
        };
        let records = self.installer.records()?;
        let runtime = self
            .runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .clone();
        struct OwnedConnector {
            connector_instance_id: String,
            package_id: String,
            plugin_version: String,
            artifact_variant_id: String,
            provider_build_id: String,
            generation: u64,
            port: u16,
            bearer_token: String,
            tool_catalog_digest: String,
            software_identity: String,
        }
        let owned: Vec<_> = records
            .installations
            .iter()
            .filter_map(|record| {
                let running = runtime.get(&record.connector_instance_id)?;
                Some(OwnedConnector {
                    connector_instance_id: record.connector_instance_id.clone(),
                    package_id: record.release.package_id.clone(),
                    plugin_version: record.release.plugin_version.to_string(),
                    artifact_variant_id: record.release.artifact_variant_id.clone(),
                    provider_build_id: record.release.provider_build_id.clone(),
                    generation: running.generation,
                    port: running.port,
                    bearer_token: running.bearer_token.to_string(),
                    tool_catalog_digest: record.release.tool_catalog_digest.clone(),
                    software_identity: record.software_identity.clone(),
                })
            })
            .collect();
        let revision = self.agent_revision.load(Ordering::Acquire);
        if self.published_revision.load(Ordering::Acquire) == revision {
            match agent.renew(&self.host_generation, revision).await {
                Ok(status) => {
                    let result = self.reconcile_agent_status(status, revision);
                    if result.is_ok() {
                        self.emit_lifecycle_hint();
                    }
                    return result;
                }
                Err(_) => self.published_revision.store(0, Ordering::Release),
            }
        }
        let connectors = owned
            .iter()
            .map(|item| ConnectorDescriptor {
                connector_instance_id: &item.connector_instance_id,
                package_id: &item.package_id,
                plugin_version: &item.plugin_version,
                artifact_variant_id: &item.artifact_variant_id,
                provider_build_id: &item.provider_build_id,
                generation: item.generation,
                url: format!("http://127.0.0.1:{}/mcp", item.port),
                bearer_token: &item.bearer_token,
                tool_catalog_digest: &item.tool_catalog_digest,
                software_identity: &item.software_identity,
            })
            .collect();
        match agent
            .replace(&HostSnapshot {
                schema_version: 1,
                host_generation: &self.host_generation,
                revision,
                lease_ttl_seconds: 30,
                connectors,
            })
            .await
        {
            Ok(status) => {
                self.published_revision.store(revision, Ordering::Release);
                let result = self.reconcile_agent_status(status, revision);
                if result.is_ok() {
                    self.emit_lifecycle_hint();
                }
                result
            }
            Err(error) => {
                if error == PluginError::AttachmentRejected {
                    if let Ok(status) = agent.renew(&self.host_generation, revision).await {
                        self.published_revision.store(revision, Ordering::Release);
                        let result = self.reconcile_agent_status(status, revision);
                        if result.is_ok() {
                            self.emit_lifecycle_hint();
                        }
                        return result;
                    }
                }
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

    fn apply_agent_status(
        &self,
        status: super::host::agent_connection::RegistryStatus,
        revision: u64,
    ) -> Result<(), PluginError> {
        if status.schema_version != 1
            || status.host_generation.as_deref() != Some(&self.host_generation)
            || status.revision != revision
            || !status.lease_active
        {
            return Err(PluginError::AttachmentRejected);
        }
        let mut current = self
            .runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if status.connectors.len() != current.len()
            || status.connectors.iter().any(|connector| {
                current
                    .get(&connector.connector_instance_id)
                    .is_none_or(|state| state.generation != connector.generation)
            })
        {
            return Err(PluginError::AttachmentRejected);
        }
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
                    let attached =
                        connector.status == "attached" && state.process_state != "unknown";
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
                .verify_package_history(record, self.market.trust())?;
        }
        let eligible_package_records: Vec<_> = package_records
            .iter()
            .filter(|record| {
                self.installer
                    .verify_package_record(record, self.market.trust())
                    .is_ok()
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
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let endpoint = format!("http://127.0.0.1:{}", listener.local_addr().unwrap().port());
        let snapshots = Arc::new(std::sync::Mutex::new(Vec::<serde_json::Value>::new()));
        let captured = snapshots.clone();
        let host = manager.host_generation.clone();
        let server = tokio::spawn(async move {
            let mut connectors = Vec::new();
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
                let response = if headers.contains("/drain ") {
                    serde_json::json!({"schemaVersion":1,"inFlight":0,"status":"draining"})
                } else {
                    if let Some(items) = value["connectors"].as_array() {
                        captured.lock().unwrap().push(value.clone());
                        connectors = items.iter().map(|item| serde_json::json!({"connectorInstanceId":item["connectorInstanceId"],"generation":item["generation"],"status":"attached","inFlight":0})).collect();
                    }
                    serde_json::json!({"schemaVersion":1,"hostGeneration":host,"revision":value["revision"],"leaseActive":true,"connectors":connectors})
                };
                let response = serde_json::to_vec(&response).unwrap();
                stream.write_all(format!("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", response.len()).as_bytes()).await.unwrap();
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
    async fn rhino_accepted_generation_commits_once_after_readiness_and_preserves_old_owner_on_conflict(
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
        manager.publish_snapshot().await.unwrap();
        assert_eq!(
            snapshots.lock().unwrap().last().unwrap()["connectors"][0]["generation"],
            2
        );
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
    async fn rfem_published_child_exit_retains_unknown_owner_and_blocks_new_generation_until_shutdown(
    ) {
        use crate::plugins::host::secrets::CredentialValue;
        let root = tempfile::tempdir().unwrap();
        let fixture = root.path().join("process-fixture");
        std::fs::create_dir(&fixture).unwrap();
        let manager = PluginManager::open(root.path()).unwrap();
        let mut launch = super::process_test_fixture::launch(&fixture);
        let release = manager
            .catalog
            .releases
            .iter()
            .find(|r| r.release.package_id == "dlubal-rfem")
            .unwrap();
        launch.provider_build_id = release.release.provider_build_id.clone();
        let connector = launch.connector_instance_id.clone();
        std::fs::write(root.path().join("installations.json"), serde_json::to_vec(&serde_json::json!({
            "schemaVersion":1,"revision":1,"installations":[{"connectorInstanceId":connector,"release":release.release,
                "archiveDigest":release.archive.sha256,"preferredPort":8765,"generation":1,"secretRevision":1,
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
        manager.publish_snapshot().await.unwrap();
        let published = snapshots.lock().unwrap().last().unwrap()["connectors"].clone();
        assert_eq!(published.as_array().unwrap().len(), 1);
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
        let after_loss = snapshots.lock().unwrap().last().unwrap()["connectors"].clone();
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
        let retained = retained.expect("published runtime identity must survive loss");
        assert_eq!(retained.generation, 1);
        assert_eq!(retained.port, ready.port);
        assert_eq!(retained.bearer_token.as_str(), launch.bearer_token);
        assert_eq!(retained.process_state, "unknown");
        assert_eq!(
            after_loss, published,
            "descriptor facts must remain for retained resources"
        );
        assert!(
            child_kept,
            "published Job owner must not be dropped when only parent exits"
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
mod generic_transaction_fixtures;

#[cfg(test)]
mod generic_package_transaction_tests {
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
        for path in [
            "plugin.json",
            "README.md",
            "configuration.schema.json",
            "tool-preview.json",
            "skills/fixture/SKILL.md",
        ] {
            let mut file = zip.by_name(path).unwrap();
            let mut value = Vec::new();
            file.read_to_end(&mut value).unwrap();
            portable.insert(path.to_owned(), value);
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

    fn setup_package(native: bool, package_id: &str, required_secret: bool) -> ManagerFixture {
        let (verified, bytes, root, _, receipt) =
            super::generic_transaction_fixtures::signed_package(
                false,
                native,
                package_id,
                required_secret,
                "0.1.0",
            );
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
        (directory, manager, verified, bytes, root)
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
        let saved =
            manager.set_configuration(super::super::commands::SetPluginConfigurationRequestV1 {
                package_id: "fixture-engineering".into(),
                expected_revision: 2,
                request_id: uuid::Uuid::new_v4(),
                values: serde_json::json!({}),
            });
        assert!(
            saved.is_ok(),
            "valid ordinary save must persist without a required key: {saved:?}"
        );
        let read = manager.get_configuration("fixture-engineering").unwrap();
        assert_eq!(read.revision, 1);
        assert_eq!(read.values, serde_json::json!({}));
        assert!(!read.secret_slots[0].configured);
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
        let release = manager
            .catalog
            .releases
            .iter()
            .find(|r| r.release.package_id == "dlubal-rfem")
            .unwrap();
        std::fs::write(directory.path().join("installations.json"), serde_json::to_vec(&serde_json::json!({
            "schemaVersion":1,"revision":1,"installations":[{"connectorInstanceId":connector,
                "release":release.release,"archiveDigest":release.archive.sha256,"preferredPort":8765,"generation":1,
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
        let release = manager
            .catalog
            .releases
            .iter()
            .find(|r| r.release.package_id == "dlubal-rfem")
            .unwrap();
        std::fs::write(directory.path().join("installations.json"), serde_json::to_vec(&serde_json::json!({
            "schemaVersion":1,"revision":1,"installations":[{"connectorInstanceId":connector,
                "release":release.release,"archiveDigest":release.archive.sha256,"preferredPort":8765,"generation":1,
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
        Arc::get_mut(&mut reopened).unwrap().market =
            MarketplaceClient::open(&directory.path().join("empty-market"), fixture_trust())
                .unwrap();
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
                manager.market.trust(),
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
                .verify_package_history(&unauthentic, manager.market.trust()),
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
        Arc::get_mut(&mut manager)
            .unwrap()
            .market
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"2".repeat(40),
                market_files(receipt.clone(), &new_bytes, 2, tombstones),
                11,
            )
            .unwrap();
        assert!(
            manager.get("fixture-engineering").is_err(),
            "old execution remains ineligible"
        );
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
        let recovered = manager.operations.get(&interrupted.operation_id).unwrap();
        assert_eq!(recovered.state, PluginOperationStateV2::Failed);
        assert_eq!(recovered.error, Some(PluginError::OperationInterrupted));
        assert!(manager.get("fixture-engineering").is_err());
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
            .verify_package_record(&replacement, manager.market.trust())
            .unwrap();
        assert!(manager.get("fixture-engineering").unwrap().enabled);
        assert!(
            manager
                .installer
                .verify_package_record(&installed, manager.market.trust())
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
        assert!(Arc::get_mut(&mut manager)
            .unwrap()
            .market
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"3".repeat(40),
                market_files(bad_receipt, &bad_bytes, 3, vec![]),
                11
            )
            .is_err());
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
        assert!(Arc::get_mut(&mut manager)
            .unwrap()
            .market
            .refresh_tree(
                &OfficialSourceV1::approved(),
                &"4".repeat(40),
                market_files(target_tombstone, &target_bytes, 4, vec![]),
                11
            )
            .is_err());
        assert!(manager.prepare_generic_install(&retry, 11).is_err());
        assert_eq!(
            manager.market.trust().verify(&receipt, 11, None).err(),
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
