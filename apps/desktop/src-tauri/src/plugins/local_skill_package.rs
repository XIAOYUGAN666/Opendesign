//! Capture a bounded, private candidate from a local single- or multi-skill directory.

use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    fs::File,
    io::Write,
    path::{Path, PathBuf},
    sync::Mutex,
};

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use uuid::Uuid;

use super::{
    host::{
        snapshot::{append_json_snapshot, read_json_snapshot},
        types::PluginError,
    },
    skill_preferences::SkillPreferences,
};
use crate::plugins::skill_files::{
    files_in, inspected_skill, sha256_bytes, InspectedSkillV1, SkillFileError,
};

const MAX_STATE: u64 = 16 * 1024 * 1024;
const MAX_LOG: u64 = 256 * 1024 * 1024;

#[derive(Clone, Debug, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PackageSkillReferenceV1 {
    pub id: String,
    pub name: String,
    pub description: String,
    pub digest: String,
}

#[derive(Clone, Debug, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LocalSkillView {
    pub skill_id: String,
    pub name: String,
    pub description: String,
    pub enabled: bool,
}

#[derive(Clone, Debug, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LocalCandidateView {
    pub token: String,
    pub digest: String,
    pub skills: Vec<LocalSkillView>,
}

#[derive(Clone, Debug, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LocalPackageView {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub category: Option<String>,
    pub package_id: String,
    pub revision: u64,
    pub digest: String,
    pub enabled: bool,
    pub uninstall_pending: bool,
    pub revoked: bool,
    pub source: String,
    pub version: Option<String>,
    pub skills: Vec<LocalSkillView>,
}

#[derive(Clone, Debug, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LocalCommitResult {
    pub package: LocalPackageView,
    pub synced: bool,
}

#[derive(Clone, Debug, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LocalUninstallResult {
    pub removed: bool,
    pub package: Option<LocalPackageView>,
}

#[derive(Clone, Debug, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AvailableSkillPackageView {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub category: Option<String>,
    pub package_id: String,
    pub name: String,
    pub description: String,
    pub version: String,
    pub digest: String,
    pub installed: bool,
    pub installable: bool,
    pub skills: Vec<LocalSkillView>,
}

pub fn package_view(record: &LocalPackageRecord) -> LocalPackageView {
    LocalPackageView {
        category: None,
        package_id: record.id.clone(),
        revision: record.revision,
        digest: record.digest.clone(),
        enabled: record.enabled,
        uninstall_pending: record.uninstall_pending,
        revoked: false,
        source: match &record.origin {
            PackageOrigin::Local => "local",
            PackageOrigin::Official { .. } => "official",
        }
        .into(),
        version: match &record.origin {
            PackageOrigin::Local => None,
            PackageOrigin::Official { receipt, .. } => {
                Some(receipt.release.plugin_version.to_string())
            }
        },
        skills: record
            .skills
            .iter()
            .map(|skill| LocalSkillView {
                skill_id: skill.id.clone(),
                name: skill.name.clone(),
                description: skill.description.clone(),
                enabled: record.preferences.is_enabled(&skill.id),
            })
            .collect(),
    }
}

pub fn candidate_view(candidate: &PendingLocalPackage) -> LocalCandidateView {
    LocalCandidateView {
        token: candidate.token.clone(),
        digest: candidate.digest.clone(),
        skills: candidate
            .skills
            .iter()
            .map(|skill| LocalSkillView {
                skill_id: skill.id.clone(),
                name: skill.name.clone(),
                description: skill.description.clone(),
                enabled: true,
            })
            .collect(),
    }
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LocalPackageRecord {
    pub id: String,
    pub revision: u64,
    pub digest: String,
    pub enabled: bool,
    pub uninstall_pending: bool,
    pub skills: Vec<InspectedSkillV1>,
    pub preferences: SkillPreferences,
    pub(crate) origin: PackageOrigin,
    version_token: String,
    version_history: Vec<String>,
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(tag = "kind", rename_all = "camelCase", deny_unknown_fields)]
pub(crate) enum PackageOrigin {
    Local,
    Official {
        receipt: Box<super::host::catalog::SignedSkillReleaseV1>,
        metadata: BTreeMap<String, Vec<u8>>,
        accepted_at: u64,
    },
}

pub struct LocalRuntimeSkill {
    pub package_id: String,
    pub skill: InspectedSkillV1,
    pub files: Vec<(String, Vec<u8>)>,
    pub(crate) origin: PackageOrigin,
}

#[derive(Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct LocalPackageState {
    revision: u64,
    packages: BTreeMap<String, LocalPackageRecord>,
}

struct LocalPackageInner {
    state: LocalPackageState,
    pending: BTreeMap<String, (PendingLocalPackage, Option<(String, u64)>)>,
}

pub struct LocalPackageStore {
    root: PathBuf,
    _owner: File,
    inner: Mutex<LocalPackageInner>,
}

impl LocalPackageStore {
    pub(crate) fn stage_official_cancellable(
        &self,
        verified: &super::host::marketplace::VerifiedSkillPackage,
        cancelled: &std::sync::atomic::AtomicBool,
        operation_id: &str,
    ) -> Result<PendingLocalPackage, PluginError> {
        let token = Uuid::parse_str(operation_id)
            .map_err(|_| PluginError::InvalidContract)?
            .to_string();
        let root = self.root.join("versions").join(&token);
        fs::create_dir(&root).map_err(|_| PluginError::StorageUnavailable)?;
        let result = (|| {
            let mut names = BTreeSet::new();
            for (path, bytes) in &verified.files {
                if cancelled.load(std::sync::atomic::Ordering::Acquire) {
                    return Err(PluginError::OperationCancelled);
                }
                let Some(relative) = path.strip_prefix("skills/") else {
                    continue;
                };
                let (skill, subpath) = relative
                    .split_once('/')
                    .ok_or(PluginError::InvalidContract)?;
                if !crate::plugins::skill_files::safe_relative_path(relative) {
                    return Err(PluginError::InvalidContract);
                }
                names.insert(skill.to_owned());
                let target = root
                    .join(skill)
                    .join(subpath.replace('/', std::path::MAIN_SEPARATOR_STR));
                fs::create_dir_all(target.parent().ok_or(PluginError::InvalidContract)?)
                    .map_err(|_| PluginError::StorageUnavailable)?;
                let mut file = fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(target)
                    .map_err(|_| PluginError::StorageUnavailable)?;
                file.write_all(bytes)
                    .and_then(|_| file.sync_all())
                    .map_err(|_| PluginError::StorageUnavailable)?;
            }
            let mut skills = Vec::new();
            for name in names {
                let (skill, _) =
                    inspected_skill(&root.join(&name)).map_err(|_| PluginError::Tampered)?;
                if skill.id != name {
                    return Err(PluginError::InvalidContract);
                }
                skills.push(skill);
            }
            if skills.is_empty() {
                return Err(PluginError::InvalidContract);
            }
            skills.sort_by(|a, b| a.id.cmp(&b.id));
            let digest = sha256_bytes(
                &serde_json::to_vec(&skills).map_err(|_| PluginError::InvalidContract)?,
            );
            let candidate = PendingLocalPackage {
                token,
                digest,
                skills,
                root: root.clone(),
            };
            verify_local_package(&candidate).map_err(|_| PluginError::Tampered)?;
            Ok(candidate)
        })();
        if result.is_err() {
            reject_reparse(&root)?;
            fs::remove_dir_all(&root).map_err(|_| PluginError::StorageUnavailable)?;
        }
        result
    }

    pub(crate) fn cleanup_skill_operation(&self, operation_id: &str) -> Result<(), PluginError> {
        let token = Uuid::parse_str(operation_id)
            .map_err(|_| PluginError::InvalidContract)?
            .to_string();
        let inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if inner
            .state
            .packages
            .values()
            .any(|record| record.version_history.contains(&token))
        {
            return Ok(());
        }
        let root = self.root.join("versions").join(token);
        if root.exists() {
            reject_reparse(&root)?;
            fs::remove_dir_all(root).map_err(|_| PluginError::StorageUnavailable)?;
        }
        Ok(())
    }

    pub(crate) fn discard_official_candidate(
        &self,
        candidate: &PendingLocalPackage,
    ) -> Result<(), PluginError> {
        let inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if inner
            .state
            .packages
            .values()
            .any(|record| record.version_token == candidate.token)
        {
            return Err(PluginError::RevisionConflict);
        }
        let expected = self.root.join("versions").join(&candidate.token);
        if Uuid::parse_str(&candidate.token).is_err() || candidate.root != expected {
            return Err(PluginError::Tampered);
        }
        reject_reparse(&expected)?;
        fs::remove_dir_all(expected).map_err(|_| PluginError::StorageUnavailable)
    }

    pub(crate) fn commit_official(
        &self,
        verified: &super::host::marketplace::VerifiedSkillPackage,
        candidate: &PendingLocalPackage,
        expected_revision: Option<u64>,
    ) -> Result<LocalPackageRecord, PluginError> {
        let mut inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let id = verified.package_id();
        let old = inner.state.packages.get(id);
        if old.map(|record| record.revision) != expected_revision {
            return Err(PluginError::RevisionConflict);
        }
        if old.is_some_and(|record| {
            record.uninstall_pending || !matches!(&record.origin, PackageOrigin::Official { .. })
        }) {
            return Err(PluginError::PluginBusy);
        }
        if let Some(LocalPackageRecord {
            origin: PackageOrigin::Official { receipt, .. },
            ..
        }) = old
        {
            let incoming = &verified.receipt;
            if incoming.release.release_sequence < receipt.release.release_sequence {
                return Err(PluginError::DowngradeRejected);
            }
            if incoming.release.release_sequence == receipt.release.release_sequence
                && (incoming.release != receipt.release || incoming.archive != receipt.archive)
            {
                return Err(PluginError::ArtifactMismatch);
            }
        }
        verify_local_package(candidate).map_err(|_| PluginError::Tampered)?;
        let mut next = inner.state.clone();
        next.revision = next
            .revision
            .checked_add(1)
            .ok_or(PluginError::RevisionConflict)?;
        let mut preferences = old
            .map(|record| record.preferences.clone())
            .unwrap_or_default();
        preferences.reconcile(candidate.skills.iter().map(|skill| skill.id.as_str()));
        let metadata = verified
            .files
            .iter()
            .filter(|(path, _)| !path.starts_with("skills/"))
            .map(|(path, bytes)| (path.clone(), bytes.clone()))
            .collect();
        let record = LocalPackageRecord {
            id: id.into(),
            revision: next.revision,
            digest: candidate.digest.clone(),
            enabled: old.map(|record| record.enabled).unwrap_or(false),
            uninstall_pending: false,
            skills: candidate.skills.clone(),
            preferences,
            origin: PackageOrigin::Official {
                receipt: Box::new(verified.receipt.clone()),
                metadata,
                accepted_at: verified.accepted_at,
            },
            version_token: candidate.token.clone(),
            version_history: old
                .map(|record| {
                    record
                        .version_history
                        .iter()
                        .cloned()
                        .chain(std::iter::once(candidate.token.clone()))
                        .collect()
                })
                .unwrap_or_else(|| vec![candidate.token.clone()]),
        };
        self.verify_record(&record)?;
        next.packages.insert(id.into(), record.clone());
        self.persist(&mut inner, next)?;
        Ok(record)
    }

    pub fn open(root: PathBuf) -> Result<Self, PluginError> {
        fs::create_dir_all(&root).map_err(|_| PluginError::StorageUnavailable)?;
        reject_reparse(&root)?;
        let root = fs::canonicalize(root).map_err(|_| PluginError::StorageUnavailable)?;
        let versions = root.join("versions");
        fs::create_dir_all(&versions).map_err(|_| PluginError::StorageUnavailable)?;
        reject_reparse(&versions)?;
        if fs::canonicalize(&versions).map_err(|_| PluginError::StorageUnavailable)? != versions {
            return Err(PluginError::Tampered);
        }
        let lock_path = root.join("owner.lock");
        if lock_path.exists() {
            reject_reparse(&lock_path)?;
        }
        let owner = fs::OpenOptions::new()
            .create(true)
            .truncate(false)
            .read(true)
            .write(true)
            .open(lock_path)
            .map_err(|_| PluginError::StorageUnavailable)?;
        fs4::FileExt::try_lock(&owner).map_err(|_| PluginError::HostAlreadyRunning)?;
        let state = read_json_snapshot(&root.join("packages.jsonl"), None, MAX_STATE, MAX_LOG)?
            .unwrap_or_default();
        Ok(Self {
            root,
            _owner: owner,
            inner: Mutex::new(LocalPackageInner {
                state,
                pending: BTreeMap::new(),
            }),
        })
    }

    pub fn list(&self) -> Result<Vec<LocalPackageRecord>, PluginError> {
        let inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        for record in inner.state.packages.values() {
            if !record.uninstall_pending {
                self.verify_record(record)?;
            }
        }
        Ok(inner.state.packages.values().cloned().collect())
    }

    /// Read back an exact committed candidate; absence does not imply it never committed.
    pub fn reconcile_confirmation(
        &self,
        token: &str,
        digest: &str,
    ) -> Result<Option<LocalPackageRecord>, PluginError> {
        let inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let found = inner
            .state
            .packages
            .values()
            .find(|record| record.version_token == token && record.digest == digest);
        if let Some(record) = found {
            self.verify_record(record)?;
        }
        Ok(found.cloned())
    }

    pub fn active_skills(&self) -> Result<Vec<LocalRuntimeSkill>, PluginError> {
        let inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut result = Vec::new();
        for record in inner
            .state
            .packages
            .values()
            .filter(|record| record.enabled && !record.uninstall_pending)
        {
            self.verify_record(record)?;
            for skill in record
                .skills
                .iter()
                .filter(|skill| record.preferences.is_enabled(&skill.id))
            {
                let path = self
                    .root
                    .join("versions")
                    .join(&record.version_token)
                    .join(&skill.id);
                let (actual, files) = inspected_skill(&path).map_err(|_| PluginError::Tampered)?;
                if &actual != skill {
                    return Err(PluginError::Tampered);
                }
                result.push(LocalRuntimeSkill {
                    package_id: record.id.clone(),
                    skill: actual,
                    files,
                    origin: record.origin.clone(),
                });
            }
        }
        Ok(result)
    }

    fn verify_record(&self, record: &LocalPackageRecord) -> Result<(), PluginError> {
        if Uuid::parse_str(&record.version_token).is_err()
            || !record.version_history.contains(&record.version_token)
            || match &record.origin {
                PackageOrigin::Local => record
                    .id
                    .strip_prefix("local-")
                    .and_then(|value| Uuid::parse_str(value).ok())
                    .is_none(),
                PackageOrigin::Official { receipt, .. } => record.id != receipt.release.package_id,
            }
        {
            return Err(PluginError::Tampered);
        }
        let root = self.root.join("versions").join(&record.version_token);
        let candidate = PendingLocalPackage {
            token: record.version_token.clone(),
            digest: record.digest.clone(),
            skills: record.skills.clone(),
            root,
        };
        verify_local_package(&candidate).map_err(|_| PluginError::Tampered)?;
        if let PackageOrigin::Official {
            receipt, metadata, ..
        } = &record.origin
        {
            let root = metadata.get("plugin.json").ok_or(PluginError::Tampered)?;
            super::host::manifest::parse_plugin_manifest(root)?
                .verify_skill_receipt(&receipt.release)?;
            let mut inventory: Vec<super::host::types::StableViewFileV1> = metadata
                .iter()
                .map(|(path, bytes)| super::host::types::StableViewFileV1 {
                    path: path.clone(),
                    byte_length: bytes.len() as u64,
                    sha256: sha256_bytes(bytes),
                })
                .collect();
            for skill in &record.skills {
                for file in &skill.files {
                    inventory.push(super::host::types::StableViewFileV1 {
                        path: format!("skills/{}/{}", skill.id, file.relative_path),
                        byte_length: file.size_bytes,
                        sha256: file.sha256.clone(),
                    });
                }
            }
            inventory.sort_by(|a, b| a.path.cmp(&b.path));
            if sha256_bytes(&super::host::trust::canonical_bytes(&inventory)?)
                != receipt.release.files_digest
            {
                return Err(PluginError::Tampered);
            }
        }
        Ok(())
    }

    pub fn read_skill(
        &self,
        id: &str,
        revision: u64,
        skill_id: &str,
    ) -> Result<String, PluginError> {
        let inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let record = inner
            .state
            .packages
            .get(id)
            .ok_or(PluginError::InvalidContract)?;
        if record.revision != revision {
            return Err(PluginError::RevisionConflict);
        }
        self.verify_record(record)?;
        let candidate = PendingLocalPackage {
            token: record.version_token.clone(),
            digest: record.digest.clone(),
            skills: record.skills.clone(),
            root: self.root.join("versions").join(&record.version_token),
        };
        read_local_skill_markdown(&candidate, skill_id).map_err(|_| PluginError::Tampered)
    }

    pub fn capture(
        &self,
        source: &Path,
        target: Option<&str>,
    ) -> Result<PendingLocalPackage, PluginError> {
        let mut inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let target = target
            .map(|id| {
                inner
                    .state
                    .packages
                    .get(id)
                    .filter(|record| {
                        !record.uninstall_pending && matches!(&record.origin, PackageOrigin::Local)
                    })
                    .map(|record| (id.to_owned(), record.revision))
                    .ok_or(PluginError::InvalidContract)
            })
            .transpose()?;
        let candidate = capture_local_package(source, &self.root.join("versions"))
            .map_err(|_| PluginError::InvalidContract)?;
        let public = PendingLocalPackage {
            token: candidate.token.clone(),
            digest: candidate.digest.clone(),
            skills: candidate.skills.clone(),
            root: candidate.root.clone(),
        };
        inner
            .pending
            .insert(candidate.token.clone(), (candidate, target));
        Ok(public)
    }

    pub fn preview(&self, token: &str, skill_id: &str) -> Result<String, PluginError> {
        let inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let (candidate, _) = inner
            .pending
            .get(token)
            .ok_or(PluginError::InvalidContract)?;
        read_local_skill_markdown(candidate, skill_id).map_err(|_| PluginError::Tampered)
    }

    pub fn cancel(&self, token: &str) -> Result<(), PluginError> {
        let mut inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if inner
            .state
            .packages
            .values()
            .any(|record| record.version_token == token)
        {
            return Err(PluginError::RevisionConflict);
        }
        let (candidate, _) = inner
            .pending
            .get(token)
            .ok_or(PluginError::InvalidContract)?;
        let parent = fs::canonicalize(self.root.join("versions"))
            .map_err(|_| PluginError::StorageUnavailable)?;
        reject_reparse(&candidate.root)?;
        let target =
            fs::canonicalize(&candidate.root).map_err(|_| PluginError::StorageUnavailable)?;
        if Uuid::parse_str(token).is_err()
            || target.parent() != Some(parent.as_path())
            || target.file_name() != Some(std::ffi::OsStr::new(token))
        {
            return Err(PluginError::Tampered);
        }
        fs::remove_dir_all(target).map_err(|_| PluginError::StorageUnavailable)?;
        inner.pending.remove(token);
        Ok(())
    }

    pub fn confirm(
        &self,
        token: &str,
        digest: &str,
        expected_revision: Option<u64>,
    ) -> Result<LocalPackageRecord, PluginError> {
        let mut inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if inner
            .state
            .packages
            .values()
            .any(|record| record.version_token == token)
        {
            return Err(PluginError::ResultUnknown);
        }
        let (candidate, target) = inner
            .pending
            .get(token)
            .ok_or(PluginError::InvalidContract)?;
        if candidate.digest != digest {
            return Err(PluginError::Tampered);
        }
        verify_local_package(candidate).map_err(|_| PluginError::Tampered)?;
        let old = target
            .as_ref()
            .and_then(|(id, _)| inner.state.packages.get(id));
        if old.map(|record| record.revision) != expected_revision
            || target.as_ref().map(|(_, revision)| *revision) != expected_revision
        {
            return Err(PluginError::RevisionConflict);
        }
        let mut next = inner.state.clone();
        next.revision = next
            .revision
            .checked_add(1)
            .ok_or(PluginError::RevisionConflict)?;
        let mut preferences = old
            .map(|record| record.preferences.clone())
            .unwrap_or_default();
        preferences.reconcile(candidate.skills.iter().map(|skill| skill.id.as_str()));
        let record = LocalPackageRecord {
            id: target
                .as_ref()
                .map(|(id, _)| id.clone())
                .unwrap_or_else(|| format!("local-{}", Uuid::new_v4())),
            revision: next.revision,
            digest: candidate.digest.clone(),
            enabled: old.map(|record| record.enabled).unwrap_or(false),
            uninstall_pending: false,
            skills: candidate.skills.clone(),
            preferences,
            origin: PackageOrigin::Local,
            version_token: candidate.token.clone(),
            version_history: old
                .map(|record| {
                    record
                        .version_history
                        .iter()
                        .cloned()
                        .chain(std::iter::once(candidate.token.clone()))
                        .collect()
                })
                .unwrap_or_else(|| vec![candidate.token.clone()]),
        };
        next.packages.insert(record.id.clone(), record.clone());
        if let Err(error) = self.persist(&mut inner, next) {
            inner.pending.remove(token);
            return Err(error);
        }
        inner.pending.remove(token);
        Ok(record)
    }

    pub fn set_skill_enabled(
        &self,
        id: &str,
        revision: u64,
        skill_id: &str,
        enabled: bool,
    ) -> Result<LocalPackageRecord, PluginError> {
        let mut inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut next = inner.state.clone();
        let record = next
            .packages
            .get_mut(id)
            .ok_or(PluginError::InvalidContract)?;
        if record.revision != revision {
            return Err(PluginError::RevisionConflict);
        }
        if record.uninstall_pending {
            return Err(PluginError::PluginBusy);
        }
        if !record.preferences.set_enabled(skill_id, enabled) {
            return Err(PluginError::InvalidContract);
        }
        next.revision = next
            .revision
            .checked_add(1)
            .ok_or(PluginError::RevisionConflict)?;
        record.revision = next.revision;
        let result = record.clone();
        self.persist(&mut inner, next)?;
        Ok(result)
    }

    pub fn set_enabled(
        &self,
        id: &str,
        revision: u64,
        enabled: bool,
    ) -> Result<LocalPackageRecord, PluginError> {
        let mut inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut next = inner.state.clone();
        let record = next
            .packages
            .get_mut(id)
            .ok_or(PluginError::InvalidContract)?;
        if record.revision != revision {
            return Err(PluginError::RevisionConflict);
        }
        if record.uninstall_pending {
            return Err(PluginError::PluginBusy);
        }
        record.enabled = enabled;
        next.revision = next
            .revision
            .checked_add(1)
            .ok_or(PluginError::RevisionConflict)?;
        record.revision = next.revision;
        let result = record.clone();
        self.persist(&mut inner, next)?;
        Ok(result)
    }

    pub fn prepare_uninstall(
        &self,
        id: &str,
        revision: u64,
    ) -> Result<LocalPackageRecord, PluginError> {
        let mut inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut next = inner.state.clone();
        let record = next
            .packages
            .get_mut(id)
            .ok_or(PluginError::InvalidContract)?;
        if record.revision != revision {
            return Err(PluginError::RevisionConflict);
        }
        if record.uninstall_pending {
            return Ok(record.clone());
        }
        record.enabled = false;
        record.uninstall_pending = true;
        next.revision = next
            .revision
            .checked_add(1)
            .ok_or(PluginError::RevisionConflict)?;
        record.revision = next.revision;
        let result = record.clone();
        self.persist(&mut inner, next)?;
        Ok(result)
    }

    /// Caller must first obtain an Agent acknowledgment for the disabled snapshot.
    pub fn finish_uninstall(&self, id: &str, revision: u64) -> Result<(), PluginError> {
        let mut inner = self
            .inner
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let record = inner
            .state
            .packages
            .get(id)
            .ok_or(PluginError::InvalidContract)?
            .clone();
        if record.revision != revision || !record.uninstall_pending {
            return Err(PluginError::RevisionConflict);
        }
        let parent = fs::canonicalize(self.root.join("versions"))
            .map_err(|_| PluginError::StorageUnavailable)?;
        for token in &record.version_history {
            if inner
                .state
                .packages
                .values()
                .any(|other| other.id != id && other.version_history.contains(token))
            {
                return Err(PluginError::Tampered);
            }
            if Uuid::parse_str(token)
                .ok()
                .map(|id| id.to_string())
                .as_deref()
                != Some(token)
            {
                return Err(PluginError::Tampered);
            }
            let path = parent.join(token);
            match fs::symlink_metadata(&path) {
                Ok(_) => {
                    reject_reparse(&path)?;
                    let resolved =
                        fs::canonicalize(&path).map_err(|_| PluginError::StorageUnavailable)?;
                    if resolved.parent() != Some(parent.as_path())
                        || resolved.file_name() != Some(std::ffi::OsStr::new(token))
                    {
                        return Err(PluginError::Tampered);
                    }
                    fs::remove_dir_all(resolved).map_err(|_| PluginError::StorageUnavailable)?;
                }
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
                Err(_) => return Err(PluginError::StorageUnavailable),
            }
        }
        let mut next = inner.state.clone();
        next.packages.remove(id);
        next.revision = next
            .revision
            .checked_add(1)
            .ok_or(PluginError::RevisionConflict)?;
        self.persist(&mut inner, next)
    }

    fn persist(
        &self,
        inner: &mut LocalPackageInner,
        next: LocalPackageState,
    ) -> Result<(), PluginError> {
        let path = self.root.join("packages.jsonl");
        if append_json_snapshot(&path, &next, MAX_STATE, MAX_LOG).is_err() {
            inner.state = read_json_snapshot(&path, None, MAX_STATE, MAX_LOG)?.unwrap_or_default();
            return Err(PluginError::ResultUnknown);
        }
        inner.state = next;
        Ok(())
    }
}

fn reject_reparse(path: &Path) -> Result<(), PluginError> {
    let metadata = fs::symlink_metadata(path).map_err(|_| PluginError::StorageUnavailable)?;
    #[cfg(windows)]
    let reparse = {
        use std::os::windows::fs::MetadataExt;
        metadata.file_attributes() & 0x400 != 0
    };
    #[cfg(not(windows))]
    let reparse = metadata.file_type().is_symlink();
    if reparse {
        Err(PluginError::Tampered)
    } else {
        Ok(())
    }
}

#[derive(Debug)]
pub struct PendingLocalPackage {
    pub token: String,
    pub digest: String,
    pub skills: Vec<InspectedSkillV1>,
    pub root: PathBuf,
}

/// Recheck the private candidate immediately before it can be trusted or committed.
pub fn verify_local_package(candidate: &PendingLocalPackage) -> Result<(), SkillFileError> {
    let first_scan = files_in(&candidate.root)?;
    let mut actual = Vec::new();
    for entry in fs::read_dir(&candidate.root).map_err(|_| SkillFileError::Io)? {
        let entry = entry.map_err(|_| SkillFileError::Io)?;
        if !entry.file_type().map_err(|_| SkillFileError::Io)?.is_dir() {
            return Err(SkillFileError::InvalidResource);
        }
        let name = entry
            .file_name()
            .into_string()
            .map_err(|_| SkillFileError::InvalidResource)?;
        let prefix = format!("{name}/");
        let expected: Vec<_> = first_scan
            .iter()
            .filter_map(|(path, bytes)| {
                path.strip_prefix(&prefix)
                    .map(|relative| (relative.to_owned(), bytes.clone()))
            })
            .collect();
        let (skill, contents) = inspected_skill(&entry.path())?;
        if skill.id != name || contents != expected {
            return Err(SkillFileError::InvalidResource);
        }
        actual.push(skill);
    }
    actual.sort_by(|a, b| a.id.cmp(&b.id));
    if actual != candidate.skills || first_scan != files_in(&candidate.root)? {
        return Err(SkillFileError::DigestMismatch);
    }
    let digest =
        sha256_bytes(&serde_json::to_vec(&actual).map_err(|_| SkillFileError::InvalidResource)?);
    if digest != candidate.digest {
        return Err(SkillFileError::DigestMismatch);
    }
    Ok(())
}

pub fn read_local_skill_markdown(
    candidate: &PendingLocalPackage,
    skill_id: &str,
) -> Result<String, SkillFileError> {
    let expected = candidate
        .skills
        .iter()
        .find(|skill| skill.id == skill_id)
        .ok_or(SkillFileError::InvalidResource)?;
    verify_local_package(candidate)?;
    let (actual, files) = inspected_skill(&candidate.root.join(&expected.id))?;
    if &actual != expected {
        return Err(SkillFileError::DigestMismatch);
    }
    let bytes = files
        .into_iter()
        .find(|(path, _)| path == "SKILL.md")
        .ok_or(SkillFileError::InvalidResource)?
        .1;
    String::from_utf8(bytes).map_err(|_| SkillFileError::InvalidResource)
}

pub fn capture_local_package(
    source: &Path,
    staging: &Path,
) -> Result<PendingLocalPackage, SkillFileError> {
    let first_scan = files_in(source)?;
    let mut candidates = Vec::new();
    if first_scan.iter().any(|(path, _)| path == "SKILL.md") {
        let candidate = inspected_skill(source)?;
        if candidate.1 != first_scan {
            return Err(SkillFileError::InvalidResource);
        }
        candidates.push(candidate);
    } else {
        for entry in fs::read_dir(source).map_err(|_| SkillFileError::Io)? {
            let entry = entry.map_err(|_| SkillFileError::Io)?;
            if !entry.file_type().map_err(|_| SkillFileError::Io)?.is_dir() {
                return Err(SkillFileError::InvalidResource);
            }
            let name = entry
                .file_name()
                .into_string()
                .map_err(|_| SkillFileError::InvalidResource)?;
            let prefix = format!("{name}/");
            let expected: Vec<_> = first_scan
                .iter()
                .filter_map(|(path, bytes)| {
                    path.strip_prefix(&prefix)
                        .map(|relative| (relative.to_owned(), bytes.clone()))
                })
                .collect();
            let candidate = inspected_skill(&entry.path())?;
            if candidate.1 != expected {
                return Err(SkillFileError::InvalidResource);
            }
            candidates.push(candidate);
        }
    }
    if candidates.is_empty() || first_scan != files_in(source)? {
        return Err(SkillFileError::InvalidResource);
    }
    candidates.sort_by(|a, b| a.0.id.cmp(&b.0.id));
    let mut ids = BTreeSet::new();
    if candidates
        .iter()
        .any(|(skill, _)| !ids.insert(skill.id.clone()))
    {
        return Err(SkillFileError::InvalidResource);
    }
    let skills: Vec<_> = candidates.iter().map(|(skill, _)| skill.clone()).collect();
    let digest =
        sha256_bytes(&serde_json::to_vec(&skills).map_err(|_| SkillFileError::InvalidResource)?);
    fs::create_dir_all(staging).map_err(|_| SkillFileError::Io)?;
    let token = Uuid::new_v4().to_string();
    let root = staging.join(&token);
    fs::create_dir(&root).map_err(|_| SkillFileError::Io)?;
    let write_result = (|| {
        for (skill, contents) in candidates {
            for (relative, bytes) in contents {
                let path = root
                    .join(&skill.id)
                    .join(relative.replace('/', std::path::MAIN_SEPARATOR_STR));
                fs::create_dir_all(path.parent().ok_or(SkillFileError::InvalidResource)?)
                    .map_err(|_| SkillFileError::Io)?;
                let mut file = fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(path)
                    .map_err(|_| SkillFileError::Io)?;
                file.write_all(&bytes).map_err(|_| SkillFileError::Io)?;
                file.sync_all().map_err(|_| SkillFileError::Io)?;
            }
        }
        Ok(())
    })();
    if let Err(error) = write_result {
        // Only remove the exact directory created by this capture, under the resolved staging root.
        if let (Ok(parent), Ok(target), Ok(metadata)) = (
            fs::canonicalize(staging),
            fs::canonicalize(&root),
            fs::symlink_metadata(&root),
        ) {
            #[cfg(windows)]
            let reparse = {
                use std::os::windows::fs::MetadataExt;
                metadata.file_attributes() & 0x400 != 0
            };
            #[cfg(not(windows))]
            let reparse = metadata.file_type().is_symlink();
            if !reparse
                && target.parent() == Some(parent.as_path())
                && target.file_name() == root.file_name()
            {
                let _ = fs::remove_dir_all(&target);
            }
        }
        return Err(error);
    }
    Ok(PendingLocalPackage {
        token,
        digest,
        skills,
        root,
    })
}

#[cfg(test)]
mod operation_tests {
    use super::*;
    use std::sync::atomic::AtomicBool;

    fn staged_fixture() -> super::super::host::marketplace::VerifiedSkillPackage {
        use super::super::host::{
            catalog::{ArchiveV1, SignedSkillReleaseV1, SkillReleaseV1},
            types::StableViewInventoryV1,
        };
        super::super::host::marketplace::VerifiedSkillPackage {
            receipt: SignedSkillReleaseV1 {
                release: SkillReleaseV1 {
                    package_id: "fixture-skill".into(),
                    plugin_version: "1.0.0".parse().unwrap(),
                    release_sequence: 1,
                    files_digest: format!("sha256:{}", "a".repeat(64)),
                },
                archive: ArchiveV1 {
                    url: "https://example.invalid/test-only.zip".into(),
                    byte_length: 1,
                    sha256: format!("sha256:{}", "b".repeat(64)),
                },
                publisher_key_id: "test-only".into(),
                not_before: 1,
                expires_at: 2,
                revoked: false,
                signature: "test-only".into(),
            },
            inventory: StableViewInventoryV1 {
                package_id: "fixture-skill".into(),
                source_path: "published/fixture-skill".into(),
                files: vec![],
            },
            files: BTreeMap::from([(
                "skills/test/SKILL.md".into(),
                b"---\nname: test\ndescription: fixture\n---\nTest".to_vec(),
            )]),
            accepted_at: 1,
        }
    }

    #[test]
    fn cancelled_skill_staging_removes_only_operation_owned_candidate() {
        let root = tempfile::tempdir().unwrap();
        let store = LocalPackageStore::open(root.path().join("store")).unwrap();
        let operation = Uuid::new_v4().to_string();
        let unrelated = store.root.join("versions").join(Uuid::new_v4().to_string());
        fs::create_dir(&unrelated).unwrap();
        fs::write(unrelated.join("preserve"), b"other-operation").unwrap();
        let result =
            store.stage_official_cancellable(&staged_fixture(), &AtomicBool::new(true), &operation);
        assert!(matches!(result, Err(PluginError::OperationCancelled)));
        assert!(!store.root.join("versions").join(operation).exists());
        assert_eq!(
            fs::read(unrelated.join("preserve")).unwrap(),
            b"other-operation"
        );
    }

    #[test]
    fn failed_skill_staging_keeps_previous_package_digest_and_enabled_preference() {
        let root = tempfile::tempdir().unwrap();
        let source = root.path().join("source");
        fs::create_dir(&source).unwrap();
        fs::write(
            source.join("SKILL.md"),
            b"---\nname: original\ndescription: fixture\n---\nOriginal",
        )
        .unwrap();
        let store = LocalPackageStore::open(root.path().join("store")).unwrap();
        let candidate = store.capture(&source, None).unwrap();
        let old = store
            .confirm(&candidate.token, &candidate.digest, None)
            .unwrap();
        let old = store.set_enabled(&old.id, old.revision, true).unwrap();
        let result = store.stage_official_cancellable(
            &staged_fixture(),
            &AtomicBool::new(true),
            &Uuid::new_v4().to_string(),
        );
        assert!(matches!(result, Err(PluginError::OperationCancelled)));
        let retained = store.list().unwrap().pop().unwrap();
        assert_eq!(retained.digest, old.digest);
        assert_eq!(retained.enabled, old.enabled);
        assert_eq!(retained.revision, old.revision);
    }
}
