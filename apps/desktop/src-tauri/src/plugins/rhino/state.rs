//! Safe public Rhino state and crash-recoverable Yak installation journal.

use crate::plugins::host::{
    trust::canonical_bytes,
    types::{valid_digest, valid_domain_id, PluginError},
};
use schemars::JsonSchema;
use semver::Version;
use serde::{Deserialize, Serialize};
use std::{
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    path::Path,
    sync::Mutex,
};
use uuid::Uuid;

const JOURNAL_SCHEMA_VERSION: u32 = 1;
const MAX_JOURNAL_BYTES: u64 = 64 * 1024;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum SoftwareStateV1 {
    #[default]
    NotDetected,
    Compatible,
    Unsupported,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum InstallationStateV1 {
    #[default]
    NotInstalled,
    ActivationPending,
    Installed,
    RepairRequired,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum ConnectionStateV1 {
    #[default]
    WaitingForRhino,
    Connecting,
    Connected,
    Reconnecting,
    Error,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum AttachmentStateV1 {
    #[default]
    Detached,
    Discovering,
    Attached,
    Error,
}

#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RhinoPublicStateV1 {
    pub software_state: SoftwareStateV1,
    pub installation_state: InstallationStateV1,
    pub connection_state: ConnectionStateV1,
    pub attachment_state: AttachmentStateV1,
}

/// The only release information retained by the Rhino-native transaction journal. It contains
/// identifiers and digests, never a filesystem path, executable command, or secret.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ReleaseIdentityV1 {
    pub package_id: String,
    #[schemars(with = "String")]
    pub version: Version,
    pub sha256: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NativeIdentityV1 {
    pub package_id: String,
    #[schemars(with = "String")]
    pub version: Version,
    pub sha256: String,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum JournalPhase {
    Verified,
    NativeInstalling,
    NativeInstalled,
    Committed,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NativeInstallJournalV1 {
    pub schema_version: u32,
    pub phase: JournalPhase,
    pub target_release: ReleaseIdentityV1,
    pub previous_release: Option<ReleaseIdentityV1>,
    pub expected_native: NativeIdentityV1,
}

impl NativeInstallJournalV1 {
    pub fn new(
        target_release: ReleaseIdentityV1,
        previous_release: Option<ReleaseIdentityV1>,
        expected_native: NativeIdentityV1,
        phase: JournalPhase,
    ) -> Self {
        Self {
            schema_version: JOURNAL_SCHEMA_VERSION,
            phase,
            target_release,
            previous_release,
            expected_native,
        }
    }

    pub fn validate(&self) -> Result<(), PluginError> {
        let valid_identity = |identity: &ReleaseIdentityV1| {
            valid_domain_id(&identity.package_id)
                && identity.package_id == "rhino"
                && identity.version.pre.is_empty()
                && identity.version.build.is_empty()
                && valid_digest(&identity.sha256)
        };
        let native = &self.expected_native;
        if self.schema_version != JOURNAL_SCHEMA_VERSION
            || !valid_identity(&self.target_release)
            || self
                .previous_release
                .as_ref()
                .is_some_and(|identity| !valid_identity(identity))
            || self
                .previous_release
                .as_ref()
                .is_some_and(|identity| identity == &self.target_release)
            || !valid_domain_id(&native.package_id)
            || native.package_id != super::yak::RHINO_BRIDGE_PACKAGE_ID
            || native.version != self.target_release.version
            || !native.version.pre.is_empty()
            || !native.version.build.is_empty()
            || !valid_digest(&native.sha256)
        {
            return Err(PluginError::InvalidContract);
        }
        Ok(())
    }

    pub fn write_atomic(&self, path: &Path) -> Result<(), PluginError> {
        self.validate()?;
        let parent = path.parent().ok_or(PluginError::StorageUnavailable)?;
        ensure_no_reparse_components(parent)?;
        fs::create_dir_all(parent).map_err(|_| PluginError::StorageUnavailable)?;
        reject_reparse_file(path)?;
        let bytes = canonical_bytes(self)?;
        let temporary = path.with_extension(format!("{}.tmp", Uuid::new_v4()));
        let result = (|| {
            let mut file = OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&temporary)
                .map_err(|_| PluginError::StorageUnavailable)?;
            file.write_all(&bytes)
                .map_err(|_| PluginError::StorageUnavailable)?;
            file.sync_all()
                .map_err(|_| PluginError::StorageUnavailable)?;
            fs::rename(&temporary, path).map_err(|_| PluginError::StorageUnavailable)
        })();
        if temporary.is_file() {
            let _ = fs::remove_file(&temporary);
        }
        result
    }

    pub fn read(path: &Path) -> Result<Option<Self>, PluginError> {
        if let Some(parent) = path.parent() {
            ensure_no_reparse_components(parent)?;
        }
        if !path.exists() {
            return Ok(None);
        }
        let metadata = fs::symlink_metadata(path).map_err(|_| PluginError::StorageUnavailable)?;
        if metadata.file_type().is_symlink() || metadata.len() > MAX_JOURNAL_BYTES {
            return Err(PluginError::Tampered);
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if metadata.file_attributes() & 0x400 != 0 {
                return Err(PluginError::Tampered);
            }
        }
        let mut file = File::open(path).map_err(|_| PluginError::StorageUnavailable)?;
        let mut bytes = Vec::new();
        Read::by_ref(&mut file)
            .take(MAX_JOURNAL_BYTES + 1)
            .read_to_end(&mut bytes)
            .map_err(|_| PluginError::StorageUnavailable)?;
        if bytes.len() as u64 > MAX_JOURNAL_BYTES {
            return Err(PluginError::Tampered);
        }
        let journal: Self = serde_json::from_slice(&bytes).map_err(|_| PluginError::Tampered)?;
        journal.validate().map_err(|_| PluginError::Tampered)?;
        Ok(Some(journal))
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CommittedNativeIdentity {
    pub release: ReleaseIdentityV1,
    pub native: NativeIdentityV1,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum NativeRecoveryAction {
    Consistent,
    CommitTarget,
    MarkCommitted,
    AbortKeepPrevious,
    RepairRequired,
}

pub fn recover_native_install(
    journal: Option<&NativeInstallJournalV1>,
    committed: Option<&CommittedNativeIdentity>,
    installed: &[super::yak::YakPackageV1],
) -> NativeRecoveryAction {
    if let Some(journal) = journal {
        if journal.validate().is_err() {
            return NativeRecoveryAction::RepairRequired;
        }
    }
    let native_matches = |expected: &NativeIdentityV1| {
        let matches: Vec<_> = installed
            .iter()
            .filter(|item| item.package_id == expected.package_id)
            .collect();
        match matches.as_slice() {
            [] => Some(false),
            [only]
                if only.version == expected.version
                    && only.version.pre.is_empty()
                    && only.version.build.is_empty() =>
            {
                Some(true)
            }
            _ => None,
        }
    };

    let Some(journal) = journal else {
        return match committed {
            None if installed
                .iter()
                .all(|item| item.package_id != super::yak::RHINO_BRIDGE_PACKAGE_ID) =>
            {
                NativeRecoveryAction::Consistent
            }
            Some(committed)
                if committed.release.package_id == "rhino"
                    && committed.release.version.pre.is_empty()
                    && committed.release.version.build.is_empty()
                    && valid_digest(&committed.release.sha256)
                    && committed.native.package_id == super::yak::RHINO_BRIDGE_PACKAGE_ID
                    && committed.native.version.pre.is_empty()
                    && committed.native.version.build.is_empty()
                    && valid_digest(&committed.native.sha256)
                    && native_matches(&committed.native) == Some(true) =>
            {
                NativeRecoveryAction::Consistent
            }
            _ => NativeRecoveryAction::RepairRequired,
        };
    };

    let installed_target = match native_matches(&journal.expected_native) {
        Some(value) => value,
        None => return NativeRecoveryAction::RepairRequired,
    };
    let current_release = committed.map(|value| &value.release);
    let current_is_target = current_release == Some(&journal.target_release);
    let current_is_previous = current_release == journal.previous_release.as_ref();
    let current_native_is_target =
        committed.is_some_and(|value| value.native == journal.expected_native);

    match (journal.phase, installed_target) {
        (JournalPhase::Committed, true) if current_is_target && current_native_is_target => {
            NativeRecoveryAction::MarkCommitted
        }
        (JournalPhase::Committed, _) => NativeRecoveryAction::RepairRequired,
        (_, true) if current_is_target && current_native_is_target => {
            NativeRecoveryAction::MarkCommitted
        }
        (_, true) if current_is_previous => NativeRecoveryAction::CommitTarget,
        (_, false) if current_is_previous => NativeRecoveryAction::AbortKeepPrevious,
        (_, false) if current_release.is_none() && journal.previous_release.is_none() => {
            NativeRecoveryAction::AbortKeepPrevious
        }
        _ => NativeRecoveryAction::RepairRequired,
    }
}

pub struct RhinoPackageState {
    state_root: std::path::PathBuf,
    journal_path: std::path::PathBuf,
    public: Mutex<RhinoPublicStateV1>,
}

impl RhinoPackageState {
    pub fn open(root: &Path) -> Result<Self, PluginError> {
        ensure_no_reparse_components(root.parent().unwrap_or(root))?;
        fs::create_dir_all(root).map_err(|_| PluginError::StorageUnavailable)?;
        ensure_no_reparse_components(root)?;
        let state_root = root
            .canonicalize()
            .map_err(|_| PluginError::StorageUnavailable)?;
        Ok(Self {
            journal_path: state_root.join("rhino-native-install.json"),
            state_root,
            public: Mutex::new(RhinoPublicStateV1::default()),
        })
    }

    pub fn storage_root(&self) -> &Path {
        &self.state_root
    }

    pub fn snapshot(&self) -> Result<RhinoPublicStateV1, PluginError> {
        self.public
            .lock()
            .map(|state| state.clone())
            .map_err(|_| PluginError::StorageUnavailable)
    }

    pub fn set_software(&self, state: SoftwareStateV1) -> Result<(), PluginError> {
        self.public
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .software_state = state;
        Ok(())
    }

    pub fn set_connection_and_attachment(
        &self,
        connection: ConnectionStateV1,
        attachment: AttachmentStateV1,
    ) -> Result<(), PluginError> {
        let mut state = self
            .public
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        state.connection_state = connection;
        state.attachment_state = attachment;
        Ok(())
    }

    pub fn write_journal(&self, journal: &NativeInstallJournalV1) -> Result<(), PluginError> {
        journal.write_atomic(&self.journal_path)
    }

    pub fn read_journal(&self) -> Result<Option<NativeInstallJournalV1>, PluginError> {
        NativeInstallJournalV1::read(&self.journal_path)
    }

    pub fn remove_journal(&self) -> Result<(), PluginError> {
        reject_reparse_file(&self.journal_path)?;
        match fs::remove_file(&self.journal_path) {
            Ok(()) => Ok(()),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
            Err(_) => Err(PluginError::StorageUnavailable),
        }
    }

    pub fn set_installation(&self, state: InstallationStateV1) -> Result<(), PluginError> {
        self.public
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .installation_state = state;
        Ok(())
    }
}

fn ensure_no_reparse_components(path: &Path) -> Result<(), PluginError> {
    for component in path.ancestors() {
        let metadata = match fs::symlink_metadata(component) {
            Ok(metadata) => metadata,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => continue,
            Err(_) => return Err(PluginError::StorageUnavailable),
        };
        if metadata.file_type().is_symlink() {
            return Err(PluginError::Tampered);
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if metadata.file_attributes() & 0x400 != 0 {
                return Err(PluginError::Tampered);
            }
        }
    }
    Ok(())
}

fn reject_reparse_file(path: &Path) -> Result<(), PluginError> {
    match fs::symlink_metadata(path) {
        Ok(metadata) => {
            if metadata.file_type().is_symlink() {
                return Err(PluginError::Tampered);
            }
            #[cfg(windows)]
            {
                use std::os::windows::fs::MetadataExt;
                if metadata.file_attributes() & 0x400 != 0 {
                    return Err(PluginError::Tampered);
                }
            }
            Ok(())
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
        Err(_) => Err(PluginError::StorageUnavailable),
    }
}
