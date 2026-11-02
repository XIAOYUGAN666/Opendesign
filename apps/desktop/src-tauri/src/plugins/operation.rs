use std::{
    collections::BTreeMap,
    fs,
    path::{Path, PathBuf},
    sync::{atomic::AtomicBool, Arc, Mutex},
};

use schemars::JsonSchema;
use semver::Version;
use serde::{Deserialize, Serialize};
use uuid::Uuid;

use super::host::{
    snapshot::{append_json_snapshot, read_json_snapshot},
    types::PluginError,
};

const MAX_OPERATION_BYTES: u64 = 64 * 1024;
const MAX_OPERATION_LOG_BYTES: u64 = 512 * 1024;
const MAX_OPERATION_RECORDS: usize = 32;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum PluginOperationKindV2 {
    Install,
    Update,
    Uninstall,
    Purge,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum PluginOperationStateV2 {
    Queued,
    Running,
    Succeeded,
    Failed,
    Cancelled,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum PluginOperationStageV2 {
    Queued,
    Validating,
    Downloading,
    Extracting,
    Verifying,
    Publishing,
    Activating,
    Reconciling,
    Removing,
    Purging,
    Completed,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginOperationV3 {
    #[schemars(range(min = 3, max = 3))]
    pub schema_version: u32,
    pub operation_id: String,
    #[serde(deserialize_with = "super::commands::deserialize_package_id")]
    pub package_id: String,
    pub kind: PluginOperationKindV2,
    pub state: PluginOperationStateV2,
    pub stage: PluginOperationStageV2,
    #[schemars(range(min = 1, max = super::host::types::MAX_REVISION))]
    pub revision: u64,
    pub bytes_completed: Option<u64>,
    pub bytes_total: Option<u64>,
    pub cancel_requested: bool,
    pub can_cancel: bool,
    pub started_at_ms: u64,
    pub updated_at_ms: u64,
    pub error: Option<PluginError>,
}

impl PluginOperationV3 {
    fn validate(&self) -> Result<(), PluginError> {
        if self.schema_version != 3
            || !super::host::types::valid_domain_id(&self.package_id)
            || Uuid::parse_str(&self.operation_id).is_err()
            || self.revision == 0
            || self.revision > super::host::types::MAX_REVISION
            || self.updated_at_ms < self.started_at_ms
            || self
                .bytes_completed
                .zip(self.bytes_total)
                .is_some_and(|(done, total)| done > total)
        {
            return Err(PluginError::InvalidContract);
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum OperationTargetKind {
    #[default]
    Connector,
    OfficialSkill,
}

#[derive(Clone, Debug)]
pub struct OperationTarget {
    pub kind: OperationTargetKind,
    pub release_sequence: u64,
    pub plugin_version: Version,
    pub archive_digest: String,
    pub request_id: Option<String>,
    pub expected_revision: Option<u64>,
    pub software_identity: Option<String>,
}

#[derive(Clone)]
pub struct OperationEntry {
    pub operation: PluginOperationV3,
    pub target: OperationTarget,
    pub cancelled: Arc<AtomicBool>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct PersistedOperationV3 {
    schema_version: u32,
    operation: PluginOperationV3,
    #[serde(default)]
    target_kind: OperationTargetKind,
    target_release_sequence: u64,
    target_plugin_version: String,
    target_archive_digest: String,
    #[serde(default)]
    target_request_id: Option<String>,
    #[serde(default)]
    target_expected_revision: Option<u64>,
    #[serde(default)]
    target_software_identity: Option<String>,
}

pub struct OperationRegistry {
    directory: PathBuf,
    entries: Mutex<BTreeMap<String, OperationEntry>>,
    persist: Mutex<()>,
}

impl OperationRegistry {
    pub fn open(root: &Path) -> Result<Self, PluginError> {
        let directory = root.join("operations");
        fs::create_dir_all(&directory).map_err(|_| PluginError::StorageUnavailable)?;
        let mut entries = BTreeMap::new();
        let mut paths = Vec::new();
        for entry in fs::read_dir(&directory).map_err(|_| PluginError::StorageUnavailable)? {
            let path = entry.map_err(|_| PluginError::StorageUnavailable)?.path();
            if path.extension().and_then(|value| value.to_str()) == Some("json") {
                paths.push(path);
            }
        }
        if paths.len() > MAX_OPERATION_RECORDS * 2 {
            return Err(PluginError::Tampered);
        }
        for path in paths {
            let Some(file_stem) = path.file_stem().and_then(|value| value.to_str()) else {
                return Err(PluginError::Tampered);
            };
            let operation_id = Uuid::parse_str(file_stem).map_err(|_| PluginError::Tampered)?;
            let persisted = read_json_snapshot::<PersistedOperationV3>(
                &path,
                None,
                MAX_OPERATION_BYTES,
                MAX_OPERATION_LOG_BYTES,
            )?
            .ok_or(PluginError::Tampered)?;
            persisted
                .operation
                .validate()
                .map_err(|_| PluginError::Tampered)?;
            if persisted.schema_version != 3
                || persisted.operation.schema_version != 3
                || persisted.schema_version != persisted.operation.schema_version
                || !super::host::types::valid_domain_id(&persisted.operation.package_id)
                || persisted.operation.operation_id != operation_id.to_string()
                || persisted.operation.revision == 0
                || persisted.operation.updated_at_ms < persisted.operation.started_at_ms
            {
                return Err(PluginError::Tampered);
            }
            let plugin_version = Version::parse(&persisted.target_plugin_version)
                .map_err(|_| PluginError::Tampered)?;
            if let Some(request_id) = persisted.target_request_id.as_deref() {
                Uuid::parse_str(request_id).map_err(|_| PluginError::Tampered)?;
            }
            entries.insert(
                persisted.operation.operation_id.clone(),
                OperationEntry {
                    operation: persisted.operation,
                    target: OperationTarget {
                        kind: persisted.target_kind,
                        release_sequence: persisted.target_release_sequence,
                        plugin_version,
                        archive_digest: persisted.target_archive_digest,
                        request_id: persisted.target_request_id,
                        expected_revision: persisted.target_expected_revision,
                        software_identity: persisted.target_software_identity,
                    },
                    cancelled: Arc::new(AtomicBool::new(false)),
                },
            );
        }
        let registry = Self {
            directory,
            entries: Mutex::new(entries),
            persist: Mutex::new(()),
        };
        registry.prune_terminal_records()?;
        Ok(registry)
    }

    pub fn create(
        &self,
        operation: PluginOperationV3,
        target: OperationTarget,
        cancelled: Arc<AtomicBool>,
    ) -> Result<PluginOperationV3, PluginError> {
        operation.validate()?;
        let entry = OperationEntry {
            operation: operation.clone(),
            target,
            cancelled,
        };
        {
            let mut entries = self
                .entries
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?;
            entries.insert(operation.operation_id.clone(), entry);
        }
        self.persist_if_current(&operation)?;
        self.prune_terminal_records()?;
        Ok(operation)
    }

    pub fn get(&self, operation_id: &str) -> Result<PluginOperationV3, PluginError> {
        self.entries
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(operation_id)
            .map(|entry| entry.operation.clone())
            .ok_or(PluginError::InvalidContract)
    }

    pub fn entry(&self, operation_id: &str) -> Result<OperationEntry, PluginError> {
        self.entries
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(operation_id)
            .cloned()
            .ok_or(PluginError::InvalidContract)
    }

    pub fn find_request(
        &self,
        package_id: &str,
        request_id: &str,
        expected_revision: u64,
        software_identity: Option<&str>,
    ) -> Result<Option<PluginOperationV3>, PluginError> {
        let entries = self
            .entries
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        for entry in entries.values() {
            if entry.target.request_id.as_deref() != Some(request_id) {
                continue;
            }
            if entry.operation.package_id.as_str() != package_id
                || entry.target.expected_revision != Some(expected_revision)
                || entry.target.software_identity.as_deref() != software_identity
            {
                return Err(PluginError::RevisionConflict);
            }
            return Ok(Some(entry.operation.clone()));
        }
        Ok(None)
    }

    pub fn skill_operations(&self) -> Result<Vec<PluginOperationV3>, PluginError> {
        let entries = self
            .entries
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut operations: Vec<_> = entries
            .values()
            .filter(|entry| entry.target.kind == OperationTargetKind::OfficialSkill)
            .map(|entry| entry.operation.clone())
            .collect();
        operations.sort_by_key(|op| std::cmp::Reverse(op.updated_at_ms));
        operations.truncate(MAX_OPERATION_RECORDS);
        Ok(operations)
    }

    pub fn active_for_package(&self, package_id: &str) -> Result<bool, PluginError> {
        Ok(self
            .entries
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .values()
            .any(|entry| {
                entry.operation.package_id.as_str() == package_id
                    && matches!(
                        entry.operation.state,
                        PluginOperationStateV2::Queued | PluginOperationStateV2::Running
                    )
            }))
    }

    pub fn latest_for_package(
        &self,
        package_id: &str,
    ) -> Result<Option<PluginOperationV3>, PluginError> {
        Ok(self
            .entries
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .values()
            .filter(|entry| entry.operation.package_id.as_str() == package_id)
            .max_by_key(|entry| {
                let operation = &entry.operation;
                (
                    matches!(
                        operation.state,
                        PluginOperationStateV2::Queued | PluginOperationStateV2::Running
                    ),
                    operation.started_at_ms,
                    operation.updated_at_ms,
                    operation.revision,
                    operation.operation_id.clone(),
                )
            })
            .map(|entry| entry.operation.clone()))
    }

    pub fn update<F>(
        &self,
        operation_id: &str,
        persist: bool,
        update: F,
    ) -> Result<PluginOperationV3, PluginError>
    where
        F: FnOnce(&mut PluginOperationV3),
    {
        let operation = {
            let mut entries = self
                .entries
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?;
            let entry = entries
                .get_mut(operation_id)
                .ok_or(PluginError::InvalidContract)?;
            if entry.operation.revision >= super::host::types::MAX_REVISION {
                return Err(PluginError::RevisionConflict);
            }
            update(&mut entry.operation);
            entry.operation.revision = entry.operation.revision.saturating_add(1);
            entry.operation.updated_at_ms = now_ms()?;
            entry.operation.clone()
        };
        if persist {
            self.persist_if_current(&operation)?;
            self.prune_terminal_records()?;
        }
        Ok(operation)
    }

    pub fn cancel_requested(&self, operation_id: &str) -> Result<PluginOperationV3, PluginError> {
        // The phase check and cancellation flag must share the publication lock.
        // A manager-side snapshot can become stale before this method runs.
        let operation = {
            let mut entries = self
                .entries
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?;
            let entry = entries
                .get_mut(operation_id)
                .ok_or(PluginError::InvalidContract)?;
            if !matches!(
                entry.operation.state,
                PluginOperationStateV2::Queued | PluginOperationStateV2::Running
            ) {
                return Ok(entry.operation.clone());
            }
            if entry.operation.cancel_requested {
                return Ok(entry.operation.clone());
            }
            if !entry.operation.can_cancel {
                return Err(PluginError::UnsupportedOperation);
            }
            if entry.operation.revision >= super::host::types::MAX_REVISION {
                return Err(PluginError::RevisionConflict);
            }
            let updated_at_ms = now_ms()?;
            entry
                .cancelled
                .store(true, std::sync::atomic::Ordering::Release);
            entry.operation.cancel_requested = true;
            entry.operation.can_cancel = false;
            entry.operation.revision += 1;
            entry.operation.updated_at_ms = updated_at_ms;
            entry.operation.clone()
        };
        self.persist_if_current(&operation)?;
        Ok(operation)
    }

    pub fn recover_active<F>(&self, mut committed: F) -> Result<Vec<PluginOperationV3>, PluginError>
    where
        F: FnMut(&OperationEntry) -> bool,
    {
        let ids: Vec<String> = self
            .entries
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .values()
            .filter(|entry| {
                matches!(
                    entry.operation.state,
                    PluginOperationStateV2::Queued | PluginOperationStateV2::Running
                )
            })
            .map(|entry| entry.operation.operation_id.to_string())
            .collect();
        let mut recovered = Vec::new();
        for id in ids {
            let entry = self.entry(&id)?;
            let is_committed = committed(&entry);
            let operation = self.update(&id, true, |operation| {
                operation.state = if is_committed {
                    PluginOperationStateV2::Succeeded
                } else {
                    PluginOperationStateV2::Failed
                };
                operation.stage = if is_committed {
                    PluginOperationStageV2::Completed
                } else {
                    operation.stage
                };
                operation.can_cancel = false;
                operation.cancel_requested = false;
                operation.error = if is_committed {
                    None
                } else {
                    Some(PluginError::OperationInterrupted)
                };
            })?;
            recovered.push(operation);
        }
        Ok(recovered)
    }

    pub fn reconcile_failed_as_succeeded<F>(
        &self,
        mut committed: F,
    ) -> Result<Vec<PluginOperationV3>, PluginError>
    where
        F: FnMut(&OperationEntry) -> bool,
    {
        let ids: Vec<String> = self
            .entries
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .values()
            .filter(|entry| entry.operation.state == PluginOperationStateV2::Failed)
            .map(|entry| entry.operation.operation_id.to_string())
            .collect();
        let mut reconciled = Vec::new();
        for id in ids {
            let entry = self.entry(&id)?;
            if !committed(&entry) {
                continue;
            }
            let operation = self.update(&id, true, |operation| {
                operation.state = PluginOperationStateV2::Succeeded;
                operation.stage = PluginOperationStageV2::Completed;
                operation.can_cancel = false;
                operation.cancel_requested = false;
                operation.error = None;
            })?;
            reconciled.push(operation);
        }
        Ok(reconciled)
    }

    fn persist_if_current(&self, operation: &PluginOperationV3) -> Result<(), PluginError> {
        let _persist_guard = self
            .persist
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let current_revision = self
            .entries
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(&operation.operation_id)
            .map(|entry| entry.operation.revision);
        if current_revision != Some(operation.revision) {
            return Ok(());
        }
        let target = self
            .entries
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .get(&operation.operation_id)
            .cloned()
            .ok_or(PluginError::InvalidContract)?;
        let persisted = PersistedOperationV3 {
            schema_version: 3,
            operation: target.operation,
            target_kind: target.target.kind,
            target_release_sequence: target.target.release_sequence,
            target_plugin_version: target.target.plugin_version.to_string(),
            target_archive_digest: target.target.archive_digest,
            target_request_id: target.target.request_id,
            target_expected_revision: target.target.expected_revision,
            target_software_identity: target.target.software_identity,
        };
        append_json_snapshot(
            &self.path(&operation.operation_id),
            &persisted,
            MAX_OPERATION_BYTES,
            MAX_OPERATION_LOG_BYTES,
        )
    }

    fn prune_terminal_records(&self) -> Result<(), PluginError> {
        let removable: Vec<String> = {
            let entries = self
                .entries
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?;
            let mut terminal: Vec<_> = entries
                .values()
                .filter(|entry| {
                    matches!(
                        entry.operation.state,
                        PluginOperationStateV2::Succeeded
                            | PluginOperationStateV2::Failed
                            | PluginOperationStateV2::Cancelled
                    )
                })
                .map(|entry| {
                    (
                        entry.operation.updated_at_ms,
                        entry.operation.operation_id.clone(),
                    )
                })
                .collect();
            terminal.sort_unstable();
            let remove_count = terminal.len().saturating_sub(MAX_OPERATION_RECORDS);
            terminal
                .into_iter()
                .take(remove_count)
                .map(|(_, id)| id)
                .collect()
        };
        if removable.is_empty() {
            return Ok(());
        }
        let mut entries = self
            .entries
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        for id in removable {
            if let Some(entry) = entries.remove(&id) {
                if matches!(
                    entry.operation.state,
                    PluginOperationStateV2::Queued | PluginOperationStateV2::Running
                ) {
                    entries.insert(id, entry);
                } else {
                    let _ = fs::remove_file(self.path(&id));
                }
            }
        }
        Ok(())
    }

    fn path(&self, operation_id: &str) -> PathBuf {
        self.directory.join(format!("{operation_id}.json"))
    }
}

fn now_ms() -> Result<u64, PluginError> {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|duration| duration.as_millis() as u64)
        .map_err(|_| PluginError::InvalidContract)
}

#[cfg(test)]
mod tests {
    use std::sync::{atomic::AtomicBool, Arc};

    use super::*;

    fn queued(operation_id: &str) -> PluginOperationV3 {
        let now = now_ms().unwrap();
        PluginOperationV3 {
            schema_version: 3,
            operation_id: operation_id.into(),
            package_id: "rhino".into(),
            kind: PluginOperationKindV2::Install,
            state: PluginOperationStateV2::Queued,
            stage: PluginOperationStageV2::Queued,
            revision: 1,
            bytes_completed: None,
            bytes_total: None,
            cancel_requested: false,
            can_cancel: true,
            started_at_ms: now,
            updated_at_ms: now,
            error: None,
        }
    }

    #[test]
    fn removal_operations_reopen_with_generic_identity() {
        for (kind, stage) in [("uninstall", "removing"), ("purge", "purging")] {
            let root = tempfile::tempdir().unwrap();
            let mut value = serde_json::to_value(queued(&Uuid::new_v4().to_string())).unwrap();
            value["schemaVersion"] = 3.into();
            value["kind"] = kind.into();
            value["stage"] = stage.into();
            let operation: PluginOperationV3 = serde_json::from_value(value).unwrap();
            let registry = OperationRegistry::open(root.path()).unwrap();
            registry
                .create(
                    operation.clone(),
                    OperationTarget {
                        kind: OperationTargetKind::Connector,
                        release_sequence: 1,
                        plugin_version: Version::new(1, 0, 0),
                        archive_digest: "a".repeat(64),
                        request_id: None,
                        expected_revision: None,
                        software_identity: None,
                    },
                    Arc::new(AtomicBool::new(false)),
                )
                .unwrap();
            let reopened = OperationRegistry::open(root.path()).unwrap();
            let restored = reopened.get(&operation.operation_id).unwrap();
            let restored_json = serde_json::to_value(&restored).unwrap();
            assert_eq!(restored_json["kind"], kind);
            assert_eq!(restored_json["stage"], stage);
            assert_eq!(restored.schema_version, 3);
        }
    }

    #[test]
    fn cancellation_is_requested_before_terminal_state_and_recovery_is_interrupted() {
        let root = tempfile::tempdir().unwrap();
        let registry = OperationRegistry::open(root.path()).unwrap();
        let operation = queued(&Uuid::new_v4().to_string());
        registry
            .create(
                operation.clone(),
                OperationTarget {
                    kind: OperationTargetKind::Connector,
                    release_sequence: 1,
                    plugin_version: Version::new(1, 0, 0),
                    archive_digest: "a".repeat(64),
                    request_id: None,
                    expected_revision: None,
                    software_identity: None,
                },
                Arc::new(AtomicBool::new(false)),
            )
            .unwrap();

        let requested = registry.cancel_requested(&operation.operation_id).unwrap();
        assert_eq!(requested.state, PluginOperationStateV2::Queued);
        assert!(requested.cancel_requested);
        assert!(!requested.can_cancel);
        assert!(requested.revision > operation.revision);

        let recovered = registry.recover_active(|_| false).unwrap();
        assert_eq!(recovered[0].state, PluginOperationStateV2::Failed);
        assert_eq!(recovered[0].error, Some(PluginError::OperationInterrupted));
    }

    #[test]
    fn corrupted_operation_record_fails_closed() {
        let root = tempfile::tempdir().unwrap();
        let directory = root.path().join("operations");
        std::fs::create_dir_all(&directory).unwrap();
        let id = Uuid::new_v4();
        std::fs::write(directory.join(format!("{id}.json")), b"not-json").unwrap();
        match OperationRegistry::open(root.path()) {
            Err(error) => assert_eq!(error, PluginError::Tampered),
            Ok(_) => panic!("corrupted operation record was accepted"),
        }
    }

    #[test]
    fn request_identity_survives_registry_reopen() {
        let root = tempfile::tempdir().unwrap();
        let request_id = Uuid::new_v4();
        let operation = queued(&Uuid::new_v4().to_string());
        let registry = OperationRegistry::open(root.path()).unwrap();
        registry
            .create(
                operation.clone(),
                OperationTarget {
                    kind: OperationTargetKind::Connector,
                    release_sequence: 1,
                    plugin_version: Version::new(1, 0, 0),
                    archive_digest: "b".repeat(64),
                    request_id: Some(request_id.to_string()),
                    expected_revision: Some(7),
                    software_identity: Some("rhino-8".into()),
                },
                Arc::new(AtomicBool::new(false)),
            )
            .unwrap();

        let reopened = OperationRegistry::open(root.path()).unwrap();
        assert_eq!(
            reopened
                .find_request("rhino", &request_id.to_string(), 7, Some("rhino-8"))
                .unwrap()
                .unwrap()
                .operation_id,
            operation.operation_id
        );
        assert_eq!(
            reopened
                .find_request("rhino", &request_id.to_string(), 8, Some("rhino-8"))
                .unwrap_err(),
            PluginError::RevisionConflict
        );
    }

    #[test]
    fn retired_v2_record_is_rejected_without_migration() {
        let root = tempfile::tempdir().unwrap();
        let mut operation = queued(&Uuid::new_v4().to_string());
        operation.schema_version = 2;
        let record = PersistedOperationV3 {
            schema_version: 2,
            target_kind: OperationTargetKind::Connector,
            operation: operation.clone(),
            target_release_sequence: 1,
            target_plugin_version: "1.0.0".into(),
            target_archive_digest: "a".repeat(64),
            target_request_id: None,
            target_expected_revision: None,
            target_software_identity: None,
        };
        let directory = root.path().join("operations");
        fs::create_dir_all(&directory).unwrap();
        append_json_snapshot(
            &directory.join(format!("{}.json", operation.operation_id)),
            &record,
            MAX_OPERATION_BYTES,
            MAX_OPERATION_LOG_BYTES,
        )
        .unwrap();
        match OperationRegistry::open(root.path()) {
            Err(error) => assert_eq!(error, PluginError::Tampered),
            Ok(_) => panic!("retired operation schema was accepted"),
        }
    }
}
