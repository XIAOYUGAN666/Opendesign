use std::{
    collections::BTreeMap,
    fs::{File, OpenOptions},
    io::{Read, Write},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, AtomicU64, Ordering},
        Arc, Mutex as StdMutex, RwLock,
    },
    time::{SystemTime, UNIX_EPOCH},
};

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use tokio::sync::Mutex;
use zeroize::Zeroize;
use zeroize::Zeroizing;

use super::{
    agent_connection::{AgentPluginClient, ConnectorDescriptor, HostSnapshot},
    catalog::CatalogV1,
    download,
    installer::Installer,
    lifecycle::{ProviderLaunch, ProviderLifecycle},
    secrets::{SecretService, SecretValue},
    software_detection::{detect, Compatibility, SoftwareIdentityV1},
    trust::PublisherTrust,
    types::PluginError,
};

const BUNDLED_CATALOG: &[u8] = include_bytes!("../../resources/plugins/catalog.v1.json");

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginViewV1 {
    pub schema_version: u32,
    pub package_id: String,
    pub display_name: String,
    pub plugin_version: String,
    pub connector_instance_id: Option<String>,
    pub generation: Option<u64>,
    pub revision: u64,
    pub installation_state: String,
    pub process_state: String,
    pub attachment_state: String,
    pub software_state: String,
    pub credential_configured: bool,
    pub secret_revision: u64,
    pub detected_software: Vec<SoftwareIdentityV1>,
    pub operation_id: Option<String>,
    pub error: Option<PluginError>,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginOperationV1 {
    pub schema_version: u32,
    pub operation_id: String,
    pub state: String,
    pub error: Option<PluginError>,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginLifecycleHintV1 {
    pub connector_instance_id: Option<String>,
    pub generation: Option<u64>,
    pub revision: u64,
    pub operation_id: Option<String>,
}

impl From<&PluginViewV1> for PluginLifecycleHintV1 {
    fn from(plugin: &PluginViewV1) -> Self {
        Self {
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
    trust: PublisherTrust,
    secrets: SecretService,
    lifecycle: Arc<ProviderLifecycle>,
    salt: [u8; 32],
    mutation: Mutex<()>,
    operations: StdMutex<BTreeMap<String, (PluginOperationV1, Arc<AtomicBool>)>>,
    runtime: StdMutex<BTreeMap<String, RuntimeState>>,
    agent: tokio::sync::RwLock<Option<Arc<AgentPluginClient>>>,
    host_generation: String,
    agent_revision: AtomicU64,
    published_revision: AtomicU64,
    reconciliation_started: AtomicBool,
    closed: AtomicBool,
    event_sink: RwLock<Option<LifecycleEventSink>>,
}

type LifecycleEventSink = Arc<dyn Fn(PluginLifecycleHintV1) + Send + Sync>;

#[derive(Clone, Default)]
struct RuntimeState {
    process_state: String,
    attachment_state: String,
    generation: u64,
    port: u16,
    bearer_token: Zeroizing<String>,
}

impl PluginManager {
    pub fn open(root: &Path) -> Result<Self, PluginError> {
        if !root.is_absolute() {
            return Err(PluginError::StorageUnavailable);
        }
        let installer = Arc::new(Installer::open(root)?);
        installer.recover()?;
        let salt = load_salt(root)?;
        let catalog = CatalogV1::decode(BUNDLED_CATALOG)?;
        #[cfg(windows)]
        let store = Arc::new(super::secrets::WindowsCredentialStore::new()?);
        #[cfg(not(windows))]
        return Err(PluginError::SecretStoreUnavailable);
        Ok(Self {
            // Keep the shell-visible app-data path for child process arguments. On packaged
            // Windows applications canonicalization may expose a protected WpSystem backing
            // path that exists to the host but cannot be used by CreateProcess or Python.
            // Installer owns canonical paths for containment and integrity checks.
            root: root.to_path_buf(),
            secrets: SecretService::new(installer.clone(), store),
            installer,
            catalog,
            trust: PublisherTrust::production(),
            lifecycle: Arc::new(ProviderLifecycle::default()),
            salt,
            mutation: Mutex::new(()),
            operations: StdMutex::new(BTreeMap::new()),
            runtime: StdMutex::new(BTreeMap::new()),
            agent: tokio::sync::RwLock::new(None),
            host_generation: uuid::Uuid::new_v4().hyphenated().to_string(),
            agent_revision: AtomicU64::new(1),
            published_revision: AtomicU64::new(0),
            reconciliation_started: AtomicBool::new(false),
            closed: AtomicBool::new(false),
            event_sink: RwLock::new(None),
        })
    }

    pub fn list(&self) -> Result<Vec<PluginViewV1>, PluginError> {
        Ok(vec![self.get("dlubal-rfem")?])
    }

    pub fn get(&self, package_id: &str) -> Result<PluginViewV1, PluginError> {
        if package_id != "dlubal-rfem" {
            return Err(PluginError::InvalidContract);
        }
        let software = detect(&self.salt)?;
        let records = self.installer.records()?;
        let record = records
            .installations
            .iter()
            .find(|record| record.release.package_id == package_id);
        let software_state = if software
            .iter()
            .any(|item| item.compatibility == Compatibility::Compatible)
        {
            "compatible"
        } else if software.is_empty() {
            "notDetected"
        } else {
            "unsupported"
        };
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
        Ok(PluginViewV1 {
            schema_version: 1,
            package_id: package_id.into(),
            display_name: "Dlubal RFEM".into(),
            plugin_version: record.map_or_else(
                || "0.1.0".into(),
                |item| item.release.plugin_version.to_string(),
            ),
            connector_instance_id: record.map(|item| item.connector_instance_id.clone()),
            generation: (!runtime.process_state.is_empty()).then_some(runtime.generation),
            revision: records.revision,
            installation_state: if installed {
                "installed"
            } else {
                "notInstalled"
            }
            .into(),
            process_state: if runtime.process_state.is_empty() {
                "stopped".into()
            } else {
                runtime.process_state
            },
            attachment_state: if runtime.attachment_state.is_empty() {
                "detached".into()
            } else {
                runtime.attachment_state
            },
            software_state: software_state.into(),
            credential_configured: record.is_some_and(|item| {
                item.secret_revision > 0 && item.pending_secret_revision.is_none()
            }),
            secret_revision: record.map_or(0, |item| item.secret_revision),
            detected_software: software,
            operation_id: None,
            error: None,
        })
    }

    pub async fn install(
        &self,
        package_id: &str,
        software_identity: &str,
        expected_revision: u64,
    ) -> Result<PluginOperationV1, PluginError> {
        let _guard = self.mutation.lock().await;
        if package_id != "dlubal-rfem" {
            return Err(PluginError::InvalidContract);
        }
        let records = self.installer.records()?;
        if expected_revision != records.revision {
            return Err(PluginError::RevisionConflict);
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
        if package_running {
            return Err(PluginError::PluginBusy);
        }
        let software = detect(&self.salt)?
            .into_iter()
            .find(|item| {
                item.safe_identity == software_identity
                    && item.compatibility == Compatibility::Compatible
            })
            .ok_or(PluginError::InvalidContract)?;
        let signed = self
            .catalog
            .select_latest(package_id, &software.exact_build)
            .map_err(|_| PluginError::CatalogUnavailable)?;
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
        self.operations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .insert(
                operation_id.clone(),
                (
                    PluginOperationV1 {
                        schema_version: 1,
                        operation_id: operation_id.clone(),
                        state: "running".into(),
                        error: None,
                    },
                    cancelled.clone(),
                ),
            );
        let downloads = self.root.join("downloads");
        std::fs::create_dir_all(&downloads).map_err(|_| PluginError::StorageUnavailable)?;
        let result = async {
            // Production keeps the operator's system proxy: a locked-down host may reach GitHub
            // only through it. No destination is excluded, so the signed origin and the
            // credential-free CDN hop follow the same operator policy.
            let archive = download::download(&verified, &downloads, &cancelled).await?;
            let connector = records
                .installations
                .iter()
                .find(|record| record.release.package_id == package_id)
                .map(|record| record.connector_instance_id.clone())
                .unwrap_or_else(|| format!("ci_{}", uuid::Uuid::new_v4().simple()));
            self.installer.install(
                archive.path(),
                &verified,
                &connector,
                software_identity,
                &cancelled,
            )?;
            Ok::<(), PluginError>(())
        }
        .await;
        let operation = PluginOperationV1 {
            schema_version: 1,
            operation_id: operation_id.clone(),
            state: if result.is_ok() {
                "succeeded"
            } else {
                "failed"
            }
            .into(),
            error: result.as_ref().err().copied(),
        };
        if let Ok(mut operations) = self.operations.lock() {
            operations.insert(operation_id, (operation.clone(), cancelled));
        }
        result.map(|_| operation)
    }

    pub async fn set_secret(
        &self,
        connector: &str,
        expected: u64,
        mut value: String,
    ) -> Result<PluginViewV1, PluginError> {
        let _guard = self.mutation.lock().await;
        let records = self.installer.records()?;
        if records.revision != expected {
            value.zeroize();
            return Err(PluginError::RevisionConflict);
        }
        let secret_revision = records
            .installations
            .iter()
            .find(|record| record.connector_instance_id == connector)
            .map(|record| record.secret_revision)
            .ok_or(PluginError::InvalidContract)?;
        let secret = SecretValue::new(value.as_bytes().to_vec());
        value.zeroize();
        self.secrets.save(connector, secret_revision, &secret?)?;
        self.get("dlubal-rfem")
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
        let secret_revision = records
            .installations
            .iter()
            .find(|record| record.connector_instance_id == connector)
            .map(|record| record.secret_revision)
            .ok_or(PluginError::InvalidContract)?;
        self.secrets.delete(connector, secret_revision)?;
        self.get("dlubal-rfem")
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
        if self
            .runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .contains_key(connector)
        {
            return self.get("dlubal-rfem");
        }
        let record = records
            .installations
            .iter()
            .find(|item| item.connector_instance_id == connector)
            .ok_or(PluginError::InvalidContract)?;
        let software = detect(&self.salt)?
            .into_iter()
            .find(|item| {
                item.safe_identity == record.software_identity
                    && item.compatibility == Compatibility::Compatible
                    && record
                        .release
                        .software
                        .supported_builds
                        .contains(&item.exact_build)
            })
            .ok_or(PluginError::InvalidContract)?;
        let verified_directory = self.installer.package_path(&record.release)?;
        self.installer
            .verify_directory(&verified_directory, &record.release)?;
        let directory = verified_directory;
        if std::net::TcpListener::bind((std::net::Ipv4Addr::LOCALHOST, record.preferred_port))
            .is_err()
        {
            return Err(PluginError::PortInUse);
        }
        let secret = self.secrets.read_for_start(connector)?;
        let generation = record
            .generation
            .checked_add(1)
            .filter(|value| *value <= super::types::MAX_REVISION)
            .ok_or(PluginError::InvalidContract)?;
        let mut bearer = [0_u8; 32];
        getrandom::fill(&mut bearer).map_err(|_| PluginError::ProviderStartFailed)?;
        let bearer_token = Zeroizing::new(
            bearer
                .iter()
                .map(|byte| format!("{byte:02x}"))
                .collect::<String>(),
        );
        bearer.zeroize();
        let data = self.root.join("data").join(connector);
        std::fs::create_dir_all(&data).map_err(|_| PluginError::StorageUnavailable)?;
        let ready = self
            .lifecycle
            .start(
                ProviderLaunch {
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
        tauri::async_runtime::spawn(async move {
            loop {
                tokio::time::sleep(std::time::Duration::from_millis(250)).await;
                if manager.closed.load(Ordering::Acquire) {
                    break;
                }
                match manager.lifecycle.is_running(&monitored).await {
                    Ok(true) => continue,
                    Ok(false) | Err(_) => {
                        if let Ok(mut runtime) = manager.runtime.lock() {
                            runtime.remove(&monitored);
                        }
                        manager.agent_revision.fetch_add(1, Ordering::AcqRel);
                        let _ = manager.publish_snapshot().await;
                        break;
                    }
                }
            }
        });
        self.get("dlubal-rfem")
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
        if !records
            .installations
            .iter()
            .any(|record| record.connector_instance_id == connector)
        {
            return Err(PluginError::InvalidContract);
        }
        let runtime = self
            .runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(connector)
            .cloned();
        if !force {
            if let (Some(runtime), Some(agent)) =
                (runtime.as_ref(), self.agent.read().await.clone())
            {
                let drained = agent
                    .drain(
                        connector,
                        runtime.generation,
                        self.agent_revision.load(Ordering::Acquire),
                    )
                    .await?;
                if drained.in_flight != 0 {
                    return Err(PluginError::PluginBusy);
                }
            }
        }
        self.lifecycle.stop(connector).await?;
        self.runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .remove(connector);
        self.agent_revision.fetch_add(1, Ordering::AcqRel);
        let _ = self.publish_snapshot().await;
        self.get("dlubal-rfem")
    }

    pub async fn configure_agent(
        self: &Arc<Self>,
        client: AgentPluginClient,
        event_sink: LifecycleEventSink,
    ) {
        *self.agent.write().await = Some(Arc::new(client));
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
        let _ = self.publish_snapshot().await;
    }

    async fn publish_snapshot(&self) -> Result<(), PluginError> {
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
                    let result = self.apply_agent_status(status, revision);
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
                let result = self.apply_agent_status(status, revision);
                if result.is_ok() {
                    self.emit_lifecycle_hint();
                }
                result
            }
            Err(error) => {
                if error == PluginError::AttachmentRejected {
                    if let Ok(status) = agent.renew(&self.host_generation, revision).await {
                        self.published_revision.store(revision, Ordering::Release);
                        let result = self.apply_agent_status(status, revision);
                        if result.is_ok() {
                            self.emit_lifecycle_hint();
                        }
                        return result;
                    }
                }
                if let Ok(mut current) = self.runtime.lock() {
                    for state in current.values_mut() {
                        state.attachment_state = "waitingAgent".into();
                    }
                }
                Err(error)
            }
        }
    }

    fn apply_agent_status(
        &self,
        status: super::agent_connection::RegistryStatus,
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
            state.attachment_state = "waitingAgent".into();
        }
        for connector in status.connectors {
            if connector.status == "attached" {
                if let Some(state) = current.get_mut(&connector.connector_instance_id) {
                    if state.generation == connector.generation {
                        state.attachment_state = "attached".into();
                    }
                }
            }
        }
        Ok(())
    }

    fn emit_lifecycle_hint(&self) {
        let Ok(sink) = self.event_sink.read() else {
            return;
        };
        let Ok(plugin) = self.get("dlubal-rfem") else {
            return;
        };
        if let Some(sink) = sink.as_ref() {
            sink(PluginLifecycleHintV1::from(&plugin));
        }
    }

    pub fn get_operation(
        &self,
        operation_id: uuid::Uuid,
    ) -> Result<PluginOperationV1, PluginError> {
        self.operations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(&operation_id.to_string())
            .map(|(operation, _)| operation.clone())
            .ok_or(PluginError::InvalidContract)
    }

    pub fn cancel_operation(
        &self,
        operation_id: uuid::Uuid,
    ) -> Result<PluginOperationV1, PluginError> {
        let mut operations = self
            .operations
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let (operation, cancelled) = operations
            .get_mut(&operation_id.to_string())
            .ok_or(PluginError::InvalidContract)?;
        if operation.state == "running" {
            cancelled.store(true, Ordering::Release);
            operation.state = "cancelled".into();
            operation.error = Some(PluginError::OperationCancelled);
        }
        Ok(operation.clone())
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
        if self
            .runtime
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .contains_key(connector)
        {
            return Err(PluginError::PluginBusy);
        }
        let record = records
            .installations
            .iter()
            .find(|record| record.connector_instance_id == connector)
            .ok_or(PluginError::InvalidContract)?;
        let mut revision = expected;
        if delete_configuration && record.secret_revision > 0 {
            self.secrets.delete(connector, record.secret_revision)?;
            revision = self.installer.records()?.revision;
        }
        self.installer
            .uninstall(connector, revision, !delete_configuration)?;
        self.get("dlubal-rfem")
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
        if !records
            .installations
            .iter()
            .any(|record| record.connector_instance_id == connector)
        {
            return Err(PluginError::InvalidContract);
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
        self.get("dlubal-rfem")
    }

    pub fn export_diagnostics(&self, connector: &str) -> Result<String, PluginError> {
        let plugin = self.get("dlubal-rfem")?;
        if plugin.connector_instance_id.as_deref() != Some(connector) {
            return Err(PluginError::InvalidContract);
        }
        serde_json::to_string(&plugin).map_err(|_| PluginError::StorageUnavailable)
    }

    pub async fn shutdown(&self) {
        self.closed.store(true, Ordering::Release);
        if let Ok(mut current) = self.runtime.lock() {
            current.clear();
        }
        self.agent_revision.fetch_add(1, Ordering::AcqRel);
        let _ = self.publish_snapshot().await;
        self.lifecycle.shutdown().await;
    }
}

fn load_salt(root: &Path) -> Result<[u8; 32], PluginError> {
    let path = root.join("software-identity-salt.bin");
    let mut salt = [0_u8; 32];
    if path.exists() {
        let mut file = File::open(path).map_err(|_| PluginError::StorageUnavailable)?;
        file.read_exact(&mut salt)
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut extra = [0_u8; 1];
        if file
            .read(&mut extra)
            .map_err(|_| PluginError::StorageUnavailable)?
            != 0
        {
            return Err(PluginError::Tampered);
        }
    } else {
        getrandom::fill(&mut salt).map_err(|_| PluginError::StorageUnavailable)?;
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)
            .map_err(|_| PluginError::StorageUnavailable)?;
        file.write_all(&salt)
            .map_err(|_| PluginError::StorageUnavailable)?;
        file.sync_all()
            .map_err(|_| PluginError::StorageUnavailable)?;
    }
    Ok(salt)
}

#[derive(Default)]
pub struct PluginManagerState(RwLock<Option<Arc<PluginManager>>>);

impl PluginManagerState {
    pub fn initialize(&self, root: &Path) -> Result<(), PluginError> {
        let manager = Arc::new(PluginManager::open(root)?);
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
