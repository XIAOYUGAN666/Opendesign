//! Package-neutral immutable artifact installation and recovery journal.

use std::{
    collections::BTreeSet,
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, Ordering},
        Mutex,
    },
};

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use uuid::Uuid;
use zeroize::Zeroize;
use zip::ZipArchive;

use super::{
    catalog::SignedReleaseV1,
    marketplace::InstallationAcceptanceV1,
    snapshot::{append_json_snapshot, read_json_snapshot},
    trust::{
        canonical_bytes, encode_digest, sha256, validate_release_structure, PublisherTrust,
        VerifiedRelease,
    },
    types::{valid_connector_id, valid_digest, PluginError, ReleaseManifestV1},
};

const MAX_MEMBER: u64 = 256 * 1024 * 1024;
const MAX_EXPANDED: u64 = 2 * 1024 * 1024 * 1024;
const MAX_RECORD_BYTES: u64 = 1024 * 1024;
const MAX_RECORD_LOG_BYTES: u64 = 64 * 1024 * 1024;
const MAX_JOURNAL_BYTES: u64 = 64 * 1024;
const MAX_JOURNAL_LOG_BYTES: u64 = 2 * 1024 * 1024;

#[derive(Clone, Copy, PartialEq, Eq)]
enum ArtifactProfile {
    ProviderOnly,
    ProviderWithNative,
}

impl ArtifactProfile {
    fn for_release(release: &ReleaseManifestV1) -> Self {
        if release.native.is_some() {
            Self::ProviderWithNative
        } else {
            Self::ProviderOnly
        }
    }

    fn manifest_file(self) -> &'static str {
        match self {
            Self::ProviderOnly => "release.json",
            Self::ProviderWithNative => "manifest.json",
        }
    }

    fn inventory_file(self) -> &'static str {
        match self {
            Self::ProviderOnly => "files.json",
            Self::ProviderWithNative => "file-manifest.json",
        }
    }

    fn sbom_file(self) -> &'static str {
        match self {
            Self::ProviderOnly => "sbom.spdx.json",
            Self::ProviderWithNative => "SBOM.spdx.json",
        }
    }
}

fn io_error(_: std::io::Error) -> PluginError {
    PluginError::StorageUnavailable
}

pub fn safe_member_path(name: &str) -> Result<PathBuf, PluginError> {
    if name.is_empty()
        || name.len() > 240
        || !name.is_ascii()
        || name.contains(['\\', ':'])
        || name.starts_with('/')
    {
        return Err(PluginError::UnsafeArchive);
    }
    for component in name.split('/') {
        let upper = component.to_ascii_uppercase();
        let stem = upper.split('.').next().unwrap_or("");
        let reserved = matches!(stem, "CON" | "PRN" | "AUX" | "NUL" | "CONIN$" | "CONOUT$")
            || (stem.len() == 4
                && (stem.starts_with("COM") || stem.starts_with("LPT"))
                && matches!(stem.as_bytes()[3], b'1'..=b'9'));
        if component.is_empty()
            || matches!(component, "." | "..")
            || component.ends_with(['.', ' '])
            || component
                .bytes()
                .any(|byte| byte < 32 || b"<>\"|?*".contains(&byte))
            || matches!(upper.as_str(), ".ENV" | ".VENV" | "__PYCACHE__")
            || reserved
        {
            return Err(PluginError::UnsafeArchive);
        }
    }
    Ok(PathBuf::from(name))
}

fn no_reparse(path: &Path) -> Result<(), PluginError> {
    let metadata = fs::symlink_metadata(path).map_err(io_error)?;
    if metadata.file_type().is_symlink() {
        return Err(PluginError::UnsafeArchive);
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if metadata.file_attributes() & 0x400 != 0 {
            return Err(PluginError::UnsafeArchive);
        }
    }
    Ok(())
}

fn checked_existing_path(root: &Path, relative: &Path) -> Result<PathBuf, PluginError> {
    no_reparse(root)?;
    let mut current = root.to_path_buf();
    for component in relative.components() {
        if !matches!(component, std::path::Component::Normal(_)) {
            return Err(PluginError::UnsafeArchive);
        }
        current.push(component);
        no_reparse(&current)?;
    }
    Ok(current)
}

fn checked_child_path(root: &Path, candidate: &Path) -> Result<PathBuf, PluginError> {
    let relative = candidate
        .strip_prefix(root)
        .map_err(|_| PluginError::UnsafeArchive)?;
    checked_existing_path(root, relative)
}

fn checked_directory(root: &Path, relative: &Path) -> Result<PathBuf, PluginError> {
    no_reparse(root)?;
    let mut current = root.to_path_buf();
    for component in relative.components() {
        if !matches!(component, std::path::Component::Normal(_)) {
            return Err(PluginError::UnsafeArchive);
        }
        current.push(component);
        if !current.exists() {
            fs::create_dir(&current).map_err(io_error)?;
        }
        no_reparse(&current)?;
        if !current.is_dir() {
            return Err(PluginError::UnsafeArchive);
        }
    }
    Ok(current)
}

fn copy_directory(source: &Path, destination: &Path) -> Result<(), PluginError> {
    no_reparse(source)?;
    fs::create_dir(destination).map_err(io_error)?;
    let copied = (|| {
        for entry in fs::read_dir(source).map_err(io_error)? {
            let path = entry.map_err(io_error)?.path();
            no_reparse(&path)?;
            let target = destination.join(path.file_name().ok_or(PluginError::UnsafeArchive)?);
            if path.is_dir() {
                copy_directory(&path, &target)?;
            } else {
                fs::copy(&path, &target).map_err(io_error)?;
            }
        }
        Ok(())
    })();
    if copied.is_err() {
        // This directory was created by this call; remove only that exact tree. Recovery also
        // handles the process-crash case where this cleanup cannot run.
        if ensure_no_reparse_tree(destination).is_ok() {
            let _ = fs::remove_dir_all(destination);
        }
    }
    copied
}

fn ensure_no_reparse_tree(path: &Path) -> Result<(), PluginError> {
    no_reparse(path)?;
    if path.is_dir() {
        for entry in fs::read_dir(path).map_err(io_error)? {
            ensure_no_reparse_tree(&entry.map_err(io_error)?.path())?;
        }
    }
    Ok(())
}

#[cfg(all(test, windows))]
mod efs_publication_tests {
    use std::{fs, os::windows::fs::MetadataExt, path::PathBuf};

    use super::copy_directory;

    #[test]
    #[ignore = "requires PLUGIN_STORAGE_TEST_PARENT to be the EFS-encrypted plugin data directory"]
    fn copies_a_package_tree_between_the_efs_staging_and_packages_directories() {
        let root = PathBuf::from(
            std::env::var_os("PLUGIN_STORAGE_TEST_PARENT")
                .expect("set PLUGIN_STORAGE_TEST_PARENT to the encrypted plugin data directory"),
        );
        let staging = root.join("staging");
        let packages = root.join("packages");
        assert!(staging.is_dir() && packages.is_dir());
        for directory in [&staging, &packages] {
            assert_ne!(
                fs::metadata(directory).unwrap().file_attributes() & 0x4000,
                0,
                "staging and packages must inherit EFS encryption"
            );
        }

        let suffix = uuid::Uuid::new_v4().to_string();
        let source = staging.join(format!(".storage-probe-{suffix}"));
        let destination = packages.join(format!(".storage-probe-{suffix}"));
        fs::create_dir(&source).unwrap();
        fs::write(source.join("payload.bin"), b"verified package bytes").unwrap();
        let result = copy_directory(&source, &destination);
        let copied = fs::read(destination.join("payload.bin"));
        let destination_encrypted = fs::metadata(&destination)
            .map(|metadata| metadata.file_attributes() & 0x4000 != 0)
            .unwrap_or(false);
        let cleanup_destination = if destination.exists() {
            fs::remove_dir_all(&destination)
        } else {
            Ok(())
        };
        let cleanup_source = fs::remove_dir_all(&source);

        result.unwrap();
        assert_eq!(copied.unwrap(), b"verified package bytes");
        assert!(destination_encrypted);
        cleanup_destination.unwrap();
        cleanup_source.unwrap();
    }
}

fn read_bounded(path: &Path, maximum: u64) -> Result<Vec<u8>, PluginError> {
    no_reparse(path)?;
    if fs::metadata(path).map_err(io_error)?.len() > maximum {
        return Err(PluginError::Tampered);
    }
    let mut bytes = Vec::new();
    File::open(path)
        .map_err(io_error)?
        .take(maximum + 1)
        .read_to_end(&mut bytes)
        .map_err(io_error)?;
    if bytes.len() as u64 > maximum {
        return Err(PluginError::Tampered);
    }
    Ok(bytes)
}

fn file_digest(path: &Path, maximum: u64) -> Result<(u64, String), PluginError> {
    no_reparse(path)?;
    let mut file = File::open(path).map_err(io_error)?;
    let mut digest = Sha256::new();
    let mut buffer = [0_u8; 65536];
    let mut total = 0_u64;
    loop {
        let length = file.read(&mut buffer).map_err(io_error)?;
        if length == 0 {
            break;
        }
        total += length as u64;
        if total > maximum {
            return Err(PluginError::Tampered);
        }
        digest.update(&buffer[..length]);
    }
    Ok((total, encode_digest(&digest.finalize())))
}

fn write_json_snapshot<T>(
    path: &Path,
    value: &T,
    max_snapshot_bytes: u64,
    max_log_bytes: u64,
) -> Result<(), PluginError>
where
    T: Serialize + for<'de> Deserialize<'de>,
{
    append_json_snapshot(
        &path.with_extension("jsonl"),
        value,
        max_snapshot_bytes,
        max_log_bytes,
    )
}

fn read_json_state<T>(
    legacy_path: &Path,
    max_snapshot_bytes: u64,
    max_log_bytes: u64,
) -> Result<Option<T>, PluginError>
where
    T: for<'de> Deserialize<'de>,
{
    read_json_snapshot(
        &legacy_path.with_extension("jsonl"),
        Some(legacy_path),
        max_snapshot_bytes,
        max_log_bytes,
    )
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PackageFileV1 {
    pub path: String,
    pub byte_length: u64,
    pub sha256: String,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct FilesManifestV1 {
    pub schema_version: u32,
    pub files: Vec<PackageFileV1>,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct InstallationRecordV1 {
    pub connector_instance_id: String,
    pub release: ReleaseManifestV1,
    pub archive_digest: String,
    pub preferred_port: u16,
    pub generation: u64,
    pub secret_revision: u64,
    pub pending_secret_revision: Option<u64>,
    pub verified_secret_revision: Option<u64>,
    pub software_identity: String,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum NativeActivationStateV2 {
    NotRequired,
    PendingSoftware,
    PendingStart,
    Active,
    Repair,
}

/// Host-owned installed-package fact. A legacy record never supplies these trust facts.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct InstallationRecordV2 {
    pub connector_instance_id: String,
    pub release: ReleaseManifestV1,
    pub archive_digest: String,
    pub preferred_port: u16,
    pub generation: u64,
    pub secret_revision: u64,
    pub pending_secret_revision: Option<u64>,
    pub verified_secret_revision: Option<u64>,
    pub enabled: bool,
    pub software_identity: Option<super::types::SoftwareIdentityV1>,
    pub native_activation: NativeActivationStateV2,
    pub native_error: Option<PluginError>,
    pub original_receipt: SignedReleaseV1,
    pub acceptance: InstallationAcceptanceV1,
    pub trusted_plugin_root: String,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(
    tag = "kind",
    content = "record",
    rename_all = "camelCase",
    deny_unknown_fields
)]
enum StoredInstallation {
    Legacy(Box<InstallationRecordV1>),
    Package(Box<InstallationRecordV2>),
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct InstallationsV2 {
    schema_version: u32,
    revision: u64,
    installations: Vec<StoredInstallation>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    configurations: Vec<super::configuration::ConfigurationRecord>,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct InstallJournalV2 {
    schema_version: u32,
    operation_id: Uuid,
    phase: String,
    record: InstallationRecordV2,
}

pub struct PackageInstallOperationContext<'a, Stage> {
    pub cancelled: &'a AtomicBool,
    pub operation_id: Uuid,
    pub connector_id: &'a str,
    pub expected_revision: u64,
    pub accepted_at: u64,
    pub trusted_plugin_root: &'a [u8],
    pub report_stage: Stage,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum InstallProgressStage {
    Extracting,
    Verifying,
    Publishing,
    Activating,
}

pub struct InstallOperationContext<'a, Stage> {
    pub cancelled: &'a AtomicBool,
    pub operation_id: Uuid,
    pub report_stage: Stage,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct InstallationsV1 {
    pub schema_version: u32,
    pub revision: u64,
    pub installations: Vec<InstallationRecordV1>,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct InstallJournalV1 {
    schema_version: u32,
    operation_id: Uuid,
    phase: String,
    record: InstallationRecordV1,
}

fn journal_paths(directory: &Path) -> Result<Vec<PathBuf>, PluginError> {
    let mut paths = Vec::new();
    for entry in fs::read_dir(directory).map_err(io_error)? {
        let path = entry.map_err(io_error)?.path();
        match path.extension().and_then(|extension| extension.to_str()) {
            Some("jsonl") => paths.push(path.with_extension("json")),
            Some("json") if !path.with_extension("jsonl").exists() => paths.push(path),
            _ => {}
        }
        if paths.len() > 1024 {
            return Err(PluginError::Tampered);
        }
    }
    Ok(paths)
}

pub struct Installer {
    root: PathBuf,
    _owner_lock: File,
    mutation: Mutex<()>,
}

impl Installer {
    pub fn open(root: &Path) -> Result<Self, PluginError> {
        fs::create_dir_all(root).map_err(io_error)?;
        no_reparse(root)?;
        let root = root.canonicalize().map_err(io_error)?;
        let owner_lock = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(root.join("host.lock"))
            .map_err(io_error)?;
        fs4::FileExt::try_lock(&owner_lock).map_err(|_| PluginError::HostAlreadyRunning)?;
        checked_directory(&root, Path::new("staging"))?;
        checked_directory(&root, Path::new("journals"))?;
        checked_directory(&root, Path::new("packages"))?;
        let installer = Self {
            root,
            _owner_lock: owner_lock,
            mutation: Mutex::new(()),
        };
        installer.migrate_legacy_packages()?;
        Ok(installer)
    }

    pub fn records(&self) -> Result<InstallationsV1, PluginError> {
        let stored = self.stored_records()?;
        Ok(InstallationsV1 {
            schema_version: 1,
            revision: stored.revision,
            installations: stored
                .installations
                .into_iter()
                .filter_map(|item| match item {
                    StoredInstallation::Legacy(record) => Some(*record),
                    StoredInstallation::Package(_) => None,
                })
                .collect(),
        })
    }

    pub fn package_records(&self) -> Result<Vec<InstallationRecordV2>, PluginError> {
        Ok(self
            .stored_records()?
            .installations
            .into_iter()
            .filter_map(|item| match item {
                StoredInstallation::Package(record) => Some(*record),
                StoredInstallation::Legacy(_) => None,
            })
            .collect())
    }

    fn legacy_native_record(record: &InstallationRecordV2, identity: &str) -> InstallationRecordV1 {
        InstallationRecordV1 {
            connector_instance_id: record.connector_instance_id.clone(),
            release: record.release.clone(),
            archive_digest: record.archive_digest.clone(),
            preferred_port: record.preferred_port,
            generation: record.generation,
            secret_revision: record.secret_revision,
            pending_secret_revision: record.pending_secret_revision,
            verified_secret_revision: record.verified_secret_revision,
            software_identity: identity.into(),
        }
    }

    pub(crate) fn observed_native_record(
        record: &InstallationRecordV2,
    ) -> Option<InstallationRecordV1> {
        record
            .software_identity
            .as_ref()
            .map(|software| Self::legacy_native_record(record, &software.safe_identity))
    }

    pub(crate) fn record_native_state(
        &self,
        connector: &str,
        state: NativeActivationStateV2,
        error: impl Into<Option<PluginError>>,
    ) -> Result<(), PluginError> {
        let error = error.into();
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut store = self.stored_records()?;
        let record = store
            .installations
            .iter_mut()
            .find_map(|item| match item {
                StoredInstallation::Package(record)
                    if record.connector_instance_id == connector =>
                {
                    Some(record)
                }
                _ => None,
            })
            .ok_or(PluginError::InvalidContract)?;
        if record.release.native.is_none()
            || !matches!(
                state,
                NativeActivationStateV2::PendingSoftware | NativeActivationStateV2::Repair
            )
        {
            return Err(PluginError::InvalidContract);
        }
        if state == NativeActivationStateV2::Repair && error.is_none() {
            return Err(PluginError::InvalidContract);
        }
        if record.native_activation == state && record.native_error == error {
            return Ok(());
        }
        record.native_activation = state;
        record.native_error = error;
        store.revision = store
            .revision
            .checked_add(1)
            .filter(|r| *r <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        self.save_stored_records(&store)
    }

    /// A read-only peer observation changes only the native loading phase. It does not
    /// establish a Provider resource, advance generation, or apply desired configuration.
    pub(crate) fn observe_native_loading(
        &self,
        expected: &InstallationRecordV2,
        alive: bool,
    ) -> Result<(), PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut store = self.stored_records()?;
        let record = store
            .installations
            .iter_mut()
            .find_map(|item| match item {
                StoredInstallation::Package(record)
                    if record.connector_instance_id == expected.connector_instance_id =>
                {
                    Some(record)
                }
                _ => None,
            })
            .ok_or(PluginError::RevisionConflict)?;
        if record.release != expected.release
            || record.archive_digest != expected.archive_digest
            || serde_json::to_value(&record.software_identity)
                .map_err(|_| PluginError::InvalidContract)?
                != serde_json::to_value(&expected.software_identity)
                    .map_err(|_| PluginError::InvalidContract)?
            || record.generation != expected.generation
            || record.release.native.is_none()
            || record.software_identity.is_none()
            || !matches!(
                record.native_activation,
                NativeActivationStateV2::PendingStart | NativeActivationStateV2::Active
            )
        {
            return Err(PluginError::RevisionConflict);
        }
        let phase = if alive {
            NativeActivationStateV2::Active
        } else {
            NativeActivationStateV2::PendingStart
        };
        if record.native_activation == phase {
            return Ok(());
        }
        record.native_activation = phase;
        store.revision = store
            .revision
            .checked_add(1)
            .filter(|revision| *revision <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        self.save_stored_records(&store)
    }

    fn validate_package_record(record: &InstallationRecordV2) -> Result<(), PluginError> {
        validate_release_structure(&record.release)?;
        if record.original_receipt.release != record.release
            || record.original_receipt.archive.sha256 != record.archive_digest
        {
            return Err(PluginError::ArtifactMismatch);
        }
        record.acceptance.verify_binding(&record.original_receipt)?;
        record
            .acceptance
            .verify_root(record.trusted_plugin_root.as_bytes())?;
        super::manifest::parse_plugin_manifest(record.trusted_plugin_root.as_bytes())?
            .verify_receipt(&record.release)?;
        if let Some(software) = &record.software_identity {
            if software.product != record.release.software.product
                || software.architecture != record.release.platform.architecture
                || software.compatibility != super::types::Compatibility::Compatible
                || software.safe_identity.is_empty()
            {
                return Err(PluginError::InvalidContract);
            }
            record.acceptance.verify_compatibility(
                &record.original_receipt,
                1,
                1,
                record.release.startup_envelope_version,
                &software.exact_build,
            )?;
        }
        if (record.release.native.is_none()
            && record.native_activation != NativeActivationStateV2::NotRequired)
            || (record.release.native.is_some()
                && record.native_activation == NativeActivationStateV2::NotRequired)
            || (matches!(
                record.native_activation,
                NativeActivationStateV2::PendingStart | NativeActivationStateV2::Active
            ) && record.software_identity.is_none())
        {
            return Err(PluginError::InvalidContract);
        }
        Ok(())
    }

    /// The original signature and install-time authority survive catalog expiry.
    /// Current runtime software compatibility remains a separate activation check.
    pub fn verify_package_record(
        &self,
        record: &InstallationRecordV2,
        trust: &PublisherTrust,
    ) -> Result<(), PluginError> {
        Self::validate_package_record(record)?;
        trust.verify_installed(&record.original_receipt, &record.acceptance)?;
        self.verify_package_directory(&self.package_path(&record.release)?, record)
    }

    /// Original signature and historical acceptance are replacement metadata,
    /// independently of the old directory's current execution eligibility.
    pub(crate) fn verify_package_history(
        &self,
        record: &InstallationRecordV2,
        trust: &PublisherTrust,
    ) -> Result<(), PluginError> {
        Self::validate_package_record(record)?;
        trust.authenticate_receipt(&record.original_receipt)
    }

    fn verify_package_directory(
        &self,
        directory: &Path,
        record: &InstallationRecordV2,
    ) -> Result<(), PluginError> {
        self.verify_directory(directory, &record.release)?;
        let root = read_bounded(&directory.join("plugin.json"), 65536)?;
        if root != record.trusted_plugin_root.as_bytes() {
            return Err(PluginError::ArtifactMismatch);
        }
        record.acceptance.verify_root(&root)?;
        let manifest = super::manifest::parse_plugin_manifest(&root)?;
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        let schema = serde_json::from_slice(&read_bounded(
            &directory.join(&native.configuration_schema_path),
            65536,
        )?)
        .map_err(|_| PluginError::InvalidContract)?;
        super::manifest::derive_configuration_rules(&schema, &native.secret_slots)?;
        Ok(())
    }

    pub fn install_package(
        &self,
        verified: &VerifiedRelease,
        bytes: &[u8],
        context: &PackageInstallOperationContext<'_, impl Fn(InstallProgressStage) + Send + Sync>,
    ) -> Result<InstallationRecordV2, PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if !valid_connector_id(context.connector_id) || context.operation_id.is_nil() {
            return Err(PluginError::InvalidContract);
        }
        if context.cancelled.load(Ordering::Acquire) {
            return Err(PluginError::OperationCancelled);
        }
        if bytes.len() as u64 != verified.archive_length()
            || sha256(bytes) != verified.archive_digest()
        {
            return Err(PluginError::ArtifactMismatch);
        }
        let mut store = self.stored_records()?;
        if store.revision != context.expected_revision {
            return Err(PluginError::RevisionConflict);
        }
        let mut previous = None;
        let mut enabled = true;
        for item in &store.installations {
            let old = match item {
                StoredInstallation::Legacy(old) => old.as_ref().clone(),
                StoredInstallation::Package(old) => {
                    if old.release.package_id == verified.manifest().package_id {
                        enabled = old.enabled;
                    }
                    Self::legacy_native_record(old, "")
                }
            };
            if old.connector_instance_id == context.connector_id
                && old.release.package_id != verified.manifest().package_id
            {
                return Err(PluginError::InvalidContract);
            }
            if old.release.package_id == verified.manifest().package_id {
                if old.connector_instance_id != context.connector_id {
                    return Err(PluginError::RevisionConflict);
                }
                if verified.manifest().plugin_version < old.release.plugin_version
                    || verified.manifest().release_sequence < old.release.release_sequence
                {
                    return Err(PluginError::DowngradeRejected);
                }
                if verified.manifest().plugin_version == old.release.plugin_version
                    && verified.archive_digest() != old.archive_digest
                {
                    return Err(PluginError::ArtifactMismatch);
                }
                previous = Some(old);
            }
        }
        if store.installations.len() >= 64 && previous.is_none() {
            return Err(PluginError::InvalidContract);
        }
        let acceptance = InstallationAcceptanceV1::accept_package(
            verified,
            context.accepted_at,
            context.trusted_plugin_root,
        )?;
        let record = InstallationRecordV2 {
            connector_instance_id: context.connector_id.into(),
            release: verified.manifest().clone(),
            archive_digest: verified.archive_digest().into(),
            preferred_port: previous.as_ref().map_or(8765, |r| r.preferred_port),
            generation: previous.as_ref().map_or(0, |r| r.generation),
            secret_revision: previous.as_ref().map_or(0, |r| r.secret_revision),
            pending_secret_revision: previous.as_ref().and_then(|r| r.pending_secret_revision),
            verified_secret_revision: None,
            enabled,
            software_identity: None,
            native_activation: if verified.manifest().native.is_some() {
                NativeActivationStateV2::PendingSoftware
            } else {
                NativeActivationStateV2::NotRequired
            },
            native_error: None,
            original_receipt: verified.signed.clone(),
            acceptance,
            trusted_plugin_root: std::str::from_utf8(context.trusted_plugin_root)
                .map_err(|_| PluginError::InvalidContract)?
                .into(),
        };
        let operation = context.operation_id;
        let staging = self.root.join("staging").join(operation.to_string());
        let archive = self.root.join("staging").join(format!("{operation}.zip"));
        let journal_path = self.root.join("journals").join(format!("{operation}.json"));
        let mut journal = InstallJournalV2 {
            schema_version: 2,
            operation_id: operation,
            phase: "created".into(),
            record: record.clone(),
        };
        write_json_snapshot(
            &journal_path,
            &journal,
            MAX_JOURNAL_BYTES,
            MAX_JOURNAL_LOG_BYTES,
        )?;
        OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&archive)
            .map_err(io_error)?
            .write_all(bytes)
            .map_err(io_error)?;
        fs::create_dir(&staging).map_err(io_error)?;
        let result = (|| {
            journal.phase = "extracting".into();
            write_json_snapshot(
                &journal_path,
                &journal,
                MAX_JOURNAL_BYTES,
                MAX_JOURNAL_LOG_BYTES,
            )?;
            (context.report_stage)(InstallProgressStage::Extracting);
            self.extract(&archive, &staging, context.cancelled)?;
            (context.report_stage)(InstallProgressStage::Verifying);
            self.verify_package_directory(&staging, &record)?;
            journal.phase = "publishing".into();
            write_json_snapshot(
                &journal_path,
                &journal,
                MAX_JOURNAL_BYTES,
                MAX_JOURNAL_LOG_BYTES,
            )?;
            (context.report_stage)(InstallProgressStage::Publishing);
            if context.cancelled.load(Ordering::Acquire) {
                return Err(PluginError::OperationCancelled);
            }
            let destination = self.package_path(&record.release)?;
            if destination.exists() {
                self.verify_package_directory(&destination, &record)?;
            } else {
                copy_directory(&staging, &destination)?;
                if let Err(error) = self.verify_package_directory(&destination, &record) {
                    self.remove_unreferenced_package(&destination)?;
                    return Err(error);
                }
            }
            // Publication crossed the asset boundary. Cancellation can no longer erase this fact.
            store.schema_version = 2;
            store.installations.retain(|item| match item {
                StoredInstallation::Legacy(old) => {
                    old.release.package_id != record.release.package_id
                }
                StoredInstallation::Package(old) => {
                    old.release.package_id != record.release.package_id
                }
            });
            store
                .installations
                .push(StoredInstallation::Package(Box::new(record.clone())));
            store.revision = store
                .revision
                .checked_add(1)
                .filter(|r| *r <= super::types::MAX_REVISION)
                .ok_or(PluginError::RevisionConflict)?;
            self.save_stored_records(&store)?;
            // Read back the committed record and every asset before reporting package success.
            let committed = self
                .package_records()?
                .into_iter()
                .find(|r| {
                    r.connector_instance_id == record.connector_instance_id
                        && r.archive_digest == record.archive_digest
                })
                .ok_or(PluginError::StorageUnavailable)?;
            self.verify_package_directory(&destination, &committed)?;
            journal.phase = "complete".into();
            write_json_snapshot(
                &journal_path,
                &journal,
                MAX_JOURNAL_BYTES,
                MAX_JOURNAL_LOG_BYTES,
            )?;
            (context.report_stage)(InstallProgressStage::Activating);
            Ok(committed)
        })();
        if staging.exists() {
            checked_child_path(&self.root, &staging)?;
            fs::remove_dir_all(&staging).map_err(io_error)?;
        }
        if archive.exists() {
            checked_child_path(&self.root, &archive)?;
            fs::remove_file(&archive).map_err(io_error)?;
        }
        result
    }

    /// Native failure is a separate result; the trusted package record is retained.
    pub fn activate_package(
        &self,
        connector: &str,
        software: super::types::SoftwareIdentityV1,
        trust: &PublisherTrust,
        cancelled: &AtomicBool,
        activate: impl FnOnce(&InstallationRecordV1, &Path) -> Result<(), PluginError>,
    ) -> Result<InstallationRecordV2, PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut store = self.stored_records()?;
        let item = store
            .installations
            .iter_mut()
            .find_map(|item| match item {
                StoredInstallation::Package(record)
                    if record.connector_instance_id == connector =>
                {
                    Some(record)
                }
                _ => None,
            })
            .ok_or(PluginError::InvalidContract)?;
        self.verify_package_record(item, trust)?;
        if item.release.native.is_none() {
            return Err(PluginError::UnsupportedOperation);
        }
        item.acceptance.verify_compatibility(
            &item.original_receipt,
            1,
            1,
            item.release.startup_envelope_version,
            &software.exact_build,
        )?;
        if software.product != item.release.software.product
            || software.architecture != item.release.platform.architecture
            || software.compatibility != super::types::Compatibility::Compatible
        {
            return Err(PluginError::InvalidContract);
        }
        if cancelled.load(Ordering::Acquire) {
            return Ok(item.as_ref().clone());
        }
        item.software_identity = Some(software.clone());
        let native_record = Self::legacy_native_record(item, &software.safe_identity);
        let result = activate(&native_record, &self.package_path(&item.release)?);
        item.native_activation = if result.is_ok() {
            NativeActivationStateV2::PendingStart
        } else {
            NativeActivationStateV2::Repair
        };
        item.native_error = result.err();
        let updated = item.as_ref().clone();
        store.revision = store
            .revision
            .checked_add(1)
            .filter(|r| *r <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        self.save_stored_records(&store)?;
        Ok(updated)
    }

    fn stored_records(&self) -> Result<InstallationsV2, PluginError> {
        let path = self.root.join("installations.json");
        let raw: serde_json::Value =
            read_json_state(&path, MAX_RECORD_BYTES, MAX_RECORD_LOG_BYTES)?.unwrap_or_else(
                || serde_json::json!({"schemaVersion":1,"revision":1,"installations":[]}),
            );
        let records = match raw.get("schemaVersion").and_then(serde_json::Value::as_u64) {
            Some(1) => {
                let legacy: InstallationsV1 =
                    serde_json::from_value(raw).map_err(|_| PluginError::Tampered)?;
                InstallationsV2 {
                    schema_version: 1,
                    configurations: Vec::new(),
                    revision: legacy.revision,
                    installations: legacy
                        .installations
                        .into_iter()
                        .map(|record| StoredInstallation::Legacy(Box::new(record)))
                        .collect(),
                }
            }
            Some(2) => serde_json::from_value(raw).map_err(|_| PluginError::Tampered)?,
            _ => return Err(PluginError::Tampered),
        };
        let mut ids = BTreeSet::new();
        let mut configuration_ids = BTreeSet::new();
        if records.configurations.len() > 64 {
            return Err(PluginError::Tampered);
        }
        for configuration in &records.configurations {
            configuration.validate()?;
            if !configuration_ids.insert(configuration.package_id.clone()) {
                return Err(PluginError::Tampered);
            }
        }
        let mut package_ids = BTreeSet::new();
        if records.revision == 0
            || records.revision > super::types::MAX_REVISION
            || records.installations.len() > 64
        {
            return Err(PluginError::Tampered);
        }
        for item in &records.installations {
            let record = match item {
                StoredInstallation::Legacy(record) => {
                    record.release.validate()?;
                    record.as_ref().clone()
                }
                StoredInstallation::Package(record) => {
                    Self::validate_package_record(record)?;
                    Self::legacy_native_record(record, "")
                }
            };
            if !valid_connector_id(&record.connector_instance_id)
                || !ids.insert(record.connector_instance_id.clone())
                || !valid_digest(&record.archive_digest)
                || record.preferred_port < 1024
                || record.generation > super::types::MAX_REVISION
                || record.secret_revision > super::types::MAX_REVISION
                || record.pending_secret_revision.is_some_and(|pending| {
                    pending != record.secret_revision + 1 || pending > super::types::MAX_REVISION
                })
                || record.verified_secret_revision.is_some_and(|verified| {
                    verified != record.secret_revision || record.pending_secret_revision.is_some()
                })
            {
                return Err(PluginError::Tampered);
            }
            if records.schema_version == 2 && !package_ids.insert(record.release.package_id.clone())
            {
                return Err(PluginError::Tampered);
            }
        }
        Ok(records)
    }

    fn save_records(&self, records: &InstallationsV1) -> Result<(), PluginError> {
        let mut stored = self.stored_records()?;
        let packages: Vec<_> = stored
            .installations
            .into_iter()
            .filter(|item| matches!(item, StoredInstallation::Package(_)))
            .collect();
        if records.installations.iter().any(|legacy| packages.iter().any(|item| {
            matches!(item, StoredInstallation::Package(package) if package.release.package_id == legacy.release.package_id || package.connector_instance_id == legacy.connector_instance_id)
        })) {
            return Err(PluginError::RevisionConflict);
        }
        if stored.schema_version == 1 && stored.configurations.is_empty() {
            return write_json_snapshot(
                &self.root.join("installations.json"),
                records,
                MAX_RECORD_BYTES,
                MAX_RECORD_LOG_BYTES,
            );
        }
        stored.revision = records.revision;
        stored.installations = records
            .installations
            .iter()
            .cloned()
            .map(|record| StoredInstallation::Legacy(Box::new(record)))
            .chain(packages)
            .collect();
        self.save_stored_records(&stored)
    }

    fn save_stored_records(&self, records: &InstallationsV2) -> Result<(), PluginError> {
        if records.configurations.len() > 64 {
            return Err(PluginError::InvalidContract);
        }
        // A single journal retains strict V1 entries before its first V2 snapshot.
        // Its snapshot transport must decode both versions while checking every line digest.
        let records = serde_json::to_value(records).map_err(|_| PluginError::InvalidContract)?;
        write_json_snapshot(
            &self.root.join("installations.json"),
            &records,
            MAX_RECORD_BYTES,
            MAX_RECORD_LOG_BYTES,
        )
    }

    pub fn configuration(
        &self,
        package_id: &str,
    ) -> Result<super::configuration::ConfigurationRecord, PluginError> {
        if !super::types::valid_domain_id(package_id) {
            return Err(PluginError::InvalidContract);
        }
        Ok(self
            .stored_records()?
            .configurations
            .into_iter()
            .find(|record| record.package_id == package_id)
            .unwrap_or_else(|| super::configuration::ConfigurationRecord::empty(package_id)))
    }

    /// Records an existing business-adapter-owned reference, without touching native credentials.
    pub(crate) fn retain_owned_slot_reference(
        &self,
        package_id: &str,
        field_id: &str,
        connector: &str,
    ) -> Result<(), PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut stored = self.stored_records()?;
        let revision = stored
            .installations
            .iter()
            .find_map(|item| match item {
                StoredInstallation::Legacy(r)
                    if r.release.package_id == package_id
                        && r.connector_instance_id == connector =>
                {
                    Some((r.secret_revision, r.pending_secret_revision))
                }
                StoredInstallation::Package(r)
                    if r.release.package_id == package_id
                        && r.connector_instance_id == connector =>
                {
                    Some((r.secret_revision, r.pending_secret_revision))
                }
                _ => None,
            })
            .ok_or(PluginError::InvalidContract)?;
        if revision.1.is_some() {
            return Err(PluginError::SecretStateUnknown);
        }
        let mut configuration = stored
            .configurations
            .iter()
            .find(|r| r.package_id == package_id)
            .cloned()
            .unwrap_or_else(|| super::configuration::ConfigurationRecord::empty(package_id));
        if let Some(slot) = configuration
            .slots
            .iter_mut()
            .find(|s| s.field_id == field_id)
        {
            match &slot.reference {
                super::secrets::CredentialReference::StableSlot(_) => return Ok(()),
                super::secrets::CredentialReference::OwnedConnector(id)
                    if id == connector && slot.owned_package_id.as_deref() == Some(package_id) =>
                {
                    if slot.revision == revision.0 {
                        return Ok(());
                    }
                    slot.revision = revision.0;
                    slot.pending_revision = None;
                    slot.verified_revision = None;
                    slot.verified_resource_revision = None;
                }
                _ => return Ok(()), // A retained target must never follow a new connector generation.
            }
        } else {
            configuration
                .slots
                .push(super::secrets::CredentialSlotRecord {
                    field_id: field_id.into(),
                    reference: super::secrets::CredentialReference::OwnedConnector(
                        connector.into(),
                    ),
                    owned_package_id: Some(package_id.into()),
                    revision: revision.0,
                    pending_revision: None,
                    verified_revision: None,
                    verified_resource_revision: None,
                    observed_presence: None,
                });
        }
        configuration.validate()?;
        stored.configurations.retain(|r| r.package_id != package_id);
        stored.configurations.push(configuration);
        stored.schema_version = 2;
        // This is a representation of an already committed fact, not a new desired/secret revision.
        self.save_stored_records(&stored)
    }

    pub(crate) fn mutate_configuration<T>(
        &self,
        package_id: &str,
        expected_store_revision: u64,
        expected_revision: u64,
        update: impl FnOnce(
            &mut super::configuration::ConfigurationRecord,
            &mut dyn FnMut(&super::configuration::ConfigurationRecord) -> Result<(), PluginError>,
        ) -> Result<T, PluginError>,
    ) -> Result<T, PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut stored = self.stored_records()?;
        if stored.revision != expected_store_revision {
            return Err(PluginError::RevisionConflict);
        }
        if !stored.installations.iter().any(|item| match item {
            StoredInstallation::Legacy(record) => record.release.package_id == package_id,
            StoredInstallation::Package(record) => record.release.package_id == package_id,
        }) {
            return Err(PluginError::InvalidContract);
        }
        for item in &stored.installations {
            if let StoredInstallation::Package(record) = item {
                if record.release.package_id == package_id {
                    self.verify_package_directory(&self.package_path(&record.release)?, record)?;
                }
            }
        }
        let mut configuration = stored
            .configurations
            .iter()
            .find(|r| r.package_id == package_id)
            .cloned()
            .unwrap_or_else(|| super::configuration::ConfigurationRecord::empty(package_id));
        if configuration.revision != expected_revision {
            return Err(PluginError::RevisionConflict);
        }
        let mut persist = |configuration: &super::configuration::ConfigurationRecord| {
            configuration.validate()?;
            stored.configurations.retain(|r| r.package_id != package_id);
            stored.configurations.push(configuration.clone());
            stored.schema_version = 2;
            stored.revision = stored
                .revision
                .checked_add(1)
                .filter(|r| *r <= super::types::MAX_REVISION)
                .ok_or(PluginError::RevisionConflict)?;
            self.save_stored_records(&stored)
        };
        update(&mut configuration, &mut persist)
    }

    /// Called by the resource owner only after its exact configuration apply completes.
    /// No production caller exists until the maintenance/resource owner is integrated.
    pub fn acknowledge_configuration(
        &self,
        request: &super::agent_contract_generated::MaintenanceRequestV1,
        decision: &super::agent_contract_generated::MaintenanceDecisionV1,
        completion: &super::agent_contract_generated::MaintenanceCompletionV1,
    ) -> Result<(), PluginError> {
        let request =
            super::secrets::checked_completion(request, decision, completion, "configure")?;
        let resource = &request["resource"];
        let package = resource["identity"]["packageId"]
            .as_str()
            .ok_or(PluginError::InvalidContract)?;
        let revision = resource["configurationRevision"]
            .as_u64()
            .ok_or(PluginError::InvalidContract)?;
        self.mutate_configuration(
            package,
            request["expectedRevision"]
                .as_u64()
                .ok_or(PluginError::InvalidContract)?,
            revision,
            |configuration, persist| {
                self.validate_configuration_resource(package, resource)?;
                if Some(configuration.credential_bundle_revision()?)
                    != resource["secretRevision"].as_u64()
                {
                    return Err(PluginError::RevisionConflict);
                }
                configuration.effective_resource_revision = revision;
                persist(configuration)
            },
        )
    }

    pub(crate) fn validate_configuration_resource(
        &self,
        package: &str,
        resource: &serde_json::Value,
    ) -> Result<(), PluginError> {
        let installed = self
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == package)
            .ok_or(PluginError::InvalidContract)?;
        let release = installed.release;
        if resource["identity"]["sourceIdentity"] != super::marketplace::OFFICIAL_REPOSITORY
            || resource["identity"]["packageId"] != package
            || resource["pluginVersion"] != release.plugin_version.to_string()
            || resource["artifactVariantId"] != release.artifact_variant_id
            || resource["providerBuildId"] != release.provider_build_id
            || resource["toolCatalogDigest"] != release.tool_catalog_digest
        {
            return Err(PluginError::AttachmentRejected);
        }
        Ok(())
    }

    /// Commit only the real ready resource. Agent revision and Installer CAS remain distinct.
    pub(crate) fn commit_prepared_resource(
        &self,
        request: &super::agent_contract_generated::MaintenanceRequestV1,
        decision: &super::agent_contract_generated::MaintenanceDecisionV1,
        completion: &super::agent_contract_generated::MaintenanceCompletionV1,
        expected: (u64, &super::configuration::ConfigurationRecord),
        target: (
            &super::agent_contract_generated::ConnectorDescriptorV2,
            &super::types::SoftwareIdentityV1,
        ),
    ) -> Result<(), PluginError> {
        self.apply_prepared_resource(request, decision, completion, expected, target, true)
    }

    pub(crate) fn validate_prepared_resource(
        &self,
        request: &super::agent_contract_generated::MaintenanceRequestV1,
        decision: &super::agent_contract_generated::MaintenanceDecisionV1,
        completion: &super::agent_contract_generated::MaintenanceCompletionV1,
        expected: (u64, &super::configuration::ConfigurationRecord),
        target: (
            &super::agent_contract_generated::ConnectorDescriptorV2,
            &super::types::SoftwareIdentityV1,
        ),
    ) -> Result<(), PluginError> {
        self.apply_prepared_resource(request, decision, completion, expected, target, false)
    }

    fn apply_prepared_resource(
        &self,
        request: &super::agent_contract_generated::MaintenanceRequestV1,
        decision: &super::agent_contract_generated::MaintenanceDecisionV1,
        completion: &super::agent_contract_generated::MaintenanceCompletionV1,
        expected: (u64, &super::configuration::ConfigurationRecord),
        target: (
            &super::agent_contract_generated::ConnectorDescriptorV2,
            &super::types::SoftwareIdentityV1,
        ),
        commit: bool,
    ) -> Result<(), PluginError> {
        let request =
            super::secrets::checked_completion(request, decision, completion, "configure")?;
        let software = target.1;
        let ordinary = serde_json::to_value(&target.0.ordinary_configuration)
            .map_err(|_| PluginError::InvalidContract)?;
        let mut target =
            serde_json::to_value(target.0).map_err(|_| PluginError::InvalidContract)?;
        if let Some(serde_json::Value::String(token)) = target.get_mut("bearerToken") {
            token.zeroize();
        }
        let package = expected.1.package_id.as_str();
        if request["resource"]["identity"]["packageId"] != package {
            return Err(PluginError::AttachmentRejected);
        }
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut stored = self.stored_records()?;
        if stored.revision != expected.0 {
            return Err(PluginError::RevisionConflict);
        }
        let configuration = stored
            .configurations
            .iter_mut()
            .find(|record| record.package_id == package)
            .ok_or(PluginError::InvalidContract)?;
        if configuration.revision != expected.1.revision
            || configuration.values != expected.1.values
            || configuration.credential_bundle_revision()?
                != expected.1.credential_bundle_revision()?
            || target["configurationRevision"].as_u64() != Some(configuration.revision)
            || target["resourceRevision"].as_u64() != Some(configuration.revision)
            || target["secretRevision"].as_u64()
                != Some(configuration.credential_bundle_revision()?)
            || ordinary != configuration.values
        {
            return Err(PluginError::RevisionConflict);
        }
        configuration.effective_resource_revision = configuration.revision;
        let installed = stored
            .installations
            .iter_mut()
            .find_map(|entry| match entry {
                StoredInstallation::Package(record) if record.release.package_id == package => {
                    Some(record)
                }
                _ => None,
            })
            .ok_or(PluginError::InvalidContract)?;
        if software.compatibility != super::types::Compatibility::Compatible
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
        for field in [
            "identity",
            "pluginVersion",
            "artifactVariantId",
            "providerBuildId",
            "toolCatalogDigest",
        ] {
            if target[field] != request["resource"][field] {
                return Err(PluginError::AttachmentRejected);
            }
        }
        if target["connectorInstanceId"] != installed.connector_instance_id
            || target["softwareIdentity"] != software.safe_identity
            || target["generation"].as_u64() != installed.generation.checked_add(1)
        {
            return Err(PluginError::AttachmentRejected);
        }
        installed.generation = target["generation"]
            .as_u64()
            .ok_or(PluginError::InvalidContract)?;
        installed.software_identity = Some(software.clone());
        if !commit {
            return Ok(());
        }
        stored.revision = stored
            .revision
            .checked_add(1)
            .filter(|revision| *revision <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        self.save_stored_records(&stored)
    }

    pub(crate) fn prepare_resource_data_directory(
        &self,
        connector: &str,
    ) -> Result<PathBuf, PluginError> {
        if !valid_connector_id(connector) {
            return Err(PluginError::InvalidContract);
        }
        let mut path = self.root.clone();
        for component in ["runtime-state", connector] {
            no_reparse(&path)?;
            path.push(component);
            if !path.exists() {
                fs::create_dir(&path).map_err(io_error)?;
            }
            no_reparse(&path)?;
        }
        Ok(path)
    }

    pub(crate) fn package_schema(
        &self,
        record: &InstallationRecordV2,
        name: &str,
    ) -> Result<serde_json::Value, PluginError> {
        if !matches!(
            name,
            "startup-envelope.schema.json" | "lifecycle.schema.json"
        ) {
            return Err(PluginError::InvalidContract);
        }
        serde_json::from_slice(&self.package_file(record, name, 65536)?)
            .map_err(|_| PluginError::InvalidContract)
    }

    pub(crate) fn package_file(
        &self,
        record: &InstallationRecordV2,
        name: &str,
        max_bytes: u64,
    ) -> Result<Vec<u8>, PluginError> {
        let relative = safe_member_path(name)?;
        let directory = self.package_path(&record.release)?;
        let inventory_bytes = read_bounded(
            &directory.join(if record.release.native.is_some() {
                "file-manifest.json"
            } else {
                "files.json"
            }),
            MAX_RECORD_BYTES,
        )?;
        if sha256(&inventory_bytes) != record.release.files_digest {
            return Err(PluginError::Tampered);
        }
        let inventory: serde_json::Value =
            serde_json::from_slice(&inventory_bytes).map_err(|_| PluginError::Tampered)?;
        let expected = inventory["files"]
            .as_array()
            .and_then(|files| files.iter().find(|file| file["path"] == name))
            .ok_or(PluginError::InvalidContract)?;
        let bytes = read_bounded(&checked_existing_path(&directory, &relative)?, max_bytes)?;
        if expected["byteLength"].as_u64() != Some(bytes.len() as u64)
            || expected["sha256"] != sha256(&bytes)
        {
            return Err(PluginError::Tampered);
        }
        Ok(bytes)
    }

    /// Both public installation CAS and private configuration CAS share this owner lock.
    pub fn save_configuration(
        &self,
        package_id: &str,
        expected_store_revision: u64,
        expected_revision: u64,
        ordinary_schema: &serde_json::Value,
        values: serde_json::Value,
    ) -> Result<super::configuration::ConfigurationRecord, PluginError> {
        if !super::types::valid_domain_id(package_id) {
            return Err(PluginError::InvalidContract);
        }
        super::manifest::validate_configuration(ordinary_schema, &values)?;
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut stored = self.stored_records()?;
        if stored.revision != expected_store_revision {
            return Err(PluginError::RevisionConflict);
        }
        let package = stored
            .installations
            .iter()
            .find_map(|item| match item {
                StoredInstallation::Package(record) if record.release.package_id == package_id => {
                    Some(record)
                }
                _ => None,
            })
            .ok_or(PluginError::UnsupportedOperation)?;
        self.verify_package_directory(&self.package_path(&package.release)?, package)?;
        let manifest =
            super::manifest::parse_plugin_manifest(package.trusted_plugin_root.as_bytes())?;
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::UnsupportedOperation)?;
        let path = self
            .package_path(&package.release)?
            .join(&native.configuration_schema_path);
        if fs::metadata(&path).map_err(io_error)?.len() > 65536 {
            return Err(PluginError::InvalidContract);
        }
        let schema: serde_json::Value = serde_json::from_slice(&fs::read(path).map_err(io_error)?)
            .map_err(|_| PluginError::InvalidContract)?;
        let rules = super::manifest::derive_configuration_rules(&schema, &native.secret_slots)?;
        if &rules.ordinary_schema != ordinary_schema {
            return Err(PluginError::InvalidContract);
        }
        super::manifest::validate_configuration(&rules.ordinary_schema, &values)?;
        let mut configuration = stored
            .configurations
            .iter()
            .find(|record| record.package_id == package_id)
            .cloned()
            .unwrap_or_else(|| super::configuration::ConfigurationRecord::empty(package_id));
        if configuration.revision != expected_revision {
            return Err(PluginError::RevisionConflict);
        }
        configuration.revision = expected_revision
            .checked_add(1)
            .filter(|revision| *revision <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        configuration.values = values;
        configuration.validate()?;
        stored
            .configurations
            .retain(|record| record.package_id != package_id);
        stored.configurations.push(configuration.clone());
        stored.schema_version = 2;
        stored.revision = stored
            .revision
            .checked_add(1)
            .filter(|revision| *revision <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        self.save_stored_records(&stored)?;
        Ok(configuration)
    }

    pub fn update_record(
        &self,
        connector_id: &str,
        update: impl FnOnce(&mut InstallationRecordV1) -> Result<(), PluginError>,
    ) -> Result<(), PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut records = self.records()?;
        let record = records
            .installations
            .iter_mut()
            .find(|item| item.connector_instance_id == connector_id)
            .ok_or(PluginError::InvalidContract)?;
        update(record)?;
        record.release.validate()?;
        records.revision += 1;
        self.save_records(&records)
    }

    pub fn package_path(&self, release: &ReleaseManifestV1) -> Result<PathBuf, PluginError> {
        validate_release_structure(release)?;
        let digest = release
            .files_digest
            .strip_prefix("sha256:")
            .ok_or(PluginError::InvalidContract)?;
        Ok(self.root.join("packages").join(&digest[..32]))
    }

    fn remove_unreferenced_package(&self, destination: &Path) -> Result<(), PluginError> {
        let packages = checked_existing_path(&self.root, Path::new("packages"))?;
        if destination.parent() != Some(packages.as_path()) {
            return Err(PluginError::UnsafeArchive);
        }
        if !destination.exists() {
            return Ok(());
        }
        checked_child_path(&packages, destination)?;
        ensure_no_reparse_tree(destination)?;
        if destination.is_dir() {
            fs::remove_dir_all(destination).map_err(io_error)
        } else {
            fs::remove_file(destination).map_err(io_error)
        }
    }

    fn discard_incomplete_package_publish(
        &self,
        journal: &InstallJournalV1,
        records: &InstallationsV1,
    ) -> Result<bool, PluginError> {
        if journal.phase != "publishing" {
            return Ok(false);
        }
        let destination = self.package_path(&journal.record.release)?;
        if records.installations.iter().any(|record| {
            self.package_path(&record.release)
                .is_ok_and(|path| path == destination)
        }) {
            return Ok(false);
        }
        if !destination.exists() {
            return Ok(true);
        }
        if self
            .verify_directory(&destination, &journal.record.release)
            .is_ok()
        {
            return Ok(false);
        }
        self.remove_unreferenced_package(&destination)?;
        Ok(true)
    }

    /// Finds a Host-verified candidate left inactive by a package-specific activation crash.
    /// The caller must independently revalidate its signed catalog entry before committing it.
    pub fn find_recoverable_installation(
        &self,
        package_id: &str,
        version: &semver::Version,
        archive_digest: &str,
    ) -> Result<Option<InstallationRecordV1>, PluginError> {
        if !super::types::valid_domain_id(package_id)
            || !version.pre.is_empty()
            || !version.build.is_empty()
            || !valid_digest(archive_digest)
        {
            return Err(PluginError::InvalidContract);
        }
        let active = self.records()?;
        let journals = checked_existing_path(&self.root, Path::new("journals"))?;
        let mut candidate = None;
        for path in journal_paths(&journals)? {
            let raw: serde_json::Value =
                read_json_state(&path, MAX_JOURNAL_BYTES, MAX_JOURNAL_LOG_BYTES)?
                    .ok_or(PluginError::Tampered)?;
            if raw.get("schemaVersion") == Some(&serde_json::json!(2)) {
                let package: InstallJournalV2 =
                    serde_json::from_value(raw).map_err(|_| PluginError::Tampered)?;
                Self::validate_package_record(&package.record)?;
                if path.file_stem().and_then(|value| value.to_str())
                    != Some(&package.operation_id.to_string())
                {
                    return Err(PluginError::Tampered);
                }
                continue;
            }
            let journal: InstallJournalV1 =
                read_json_state(&path, MAX_JOURNAL_BYTES, MAX_JOURNAL_LOG_BYTES)?
                    .ok_or(PluginError::Tampered)?;
            if journal.schema_version != 1
                || path.file_stem().and_then(|value| value.to_str())
                    != Some(&journal.operation_id.to_string())
            {
                return Err(PluginError::Tampered);
            }
            let record = &journal.record;
            if journal.phase != "aborted"
                || record.release.package_id != package_id
                || &record.release.plugin_version != version
                || record.archive_digest != archive_digest
            {
                continue;
            }
            if active.installations.iter().any(|current| {
                current.connector_instance_id == record.connector_instance_id
                    && current.release == record.release
                    && current.archive_digest == record.archive_digest
            }) {
                continue;
            }
            if candidate.is_some() {
                return Err(PluginError::Tampered);
            }
            if !valid_connector_id(&record.connector_instance_id)
                || !valid_digest(&record.archive_digest)
                || record.preferred_port < 1024
                || record.generation > super::types::MAX_REVISION
                || record.secret_revision > super::types::MAX_REVISION
                || record.pending_secret_revision.is_some_and(|pending| {
                    pending != record.secret_revision + 1 || pending > super::types::MAX_REVISION
                })
                || record.verified_secret_revision.is_some_and(|verified| {
                    verified != record.secret_revision || record.pending_secret_revision.is_some()
                })
            {
                return Err(PluginError::Tampered);
            }
            record.release.validate()?;
            let directory = self.package_path(&record.release)?;
            self.verify_directory(&directory, &record.release)?;
            candidate = Some(record.clone());
        }
        Ok(candidate)
    }

    /// Commits a recoverable candidate only after the package owner has checked current external
    /// state and the manager has reverified its signed catalog metadata.
    pub fn commit_recovered_installation(
        &self,
        candidate: &InstallationRecordV1,
        expected_revision: u64,
    ) -> Result<InstallationRecordV1, PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        candidate.release.validate()?;
        if !valid_connector_id(&candidate.connector_instance_id)
            || !valid_digest(&candidate.archive_digest)
            || candidate.preferred_port < 1024
            || candidate.generation > super::types::MAX_REVISION
            || candidate.secret_revision > super::types::MAX_REVISION
            || candidate.pending_secret_revision.is_some_and(|pending| {
                pending != candidate.secret_revision + 1 || pending > super::types::MAX_REVISION
            })
            || candidate.verified_secret_revision.is_some_and(|verified| {
                verified != candidate.secret_revision || candidate.pending_secret_revision.is_some()
            })
        {
            return Err(PluginError::InvalidContract);
        }
        let directory = self.package_path(&candidate.release)?;
        self.verify_directory(&directory, &candidate.release)?;
        let mut records = self.records()?;
        if let Some(current) = records
            .installations
            .iter()
            .find(|record| record.connector_instance_id == candidate.connector_instance_id)
        {
            if current.release == candidate.release
                && current.archive_digest == candidate.archive_digest
            {
                return Ok(current.clone());
            }
        }
        if records.revision != expected_revision
            || records.installations.iter().any(|record| {
                record.release.package_id == candidate.release.package_id
                    && record.connector_instance_id != candidate.connector_instance_id
            })
            || (records.installations.len() >= 64
                && !records
                    .installations
                    .iter()
                    .any(|record| record.connector_instance_id == candidate.connector_instance_id))
        {
            return Err(PluginError::RevisionConflict);
        }
        records
            .installations
            .retain(|record| record.connector_instance_id != candidate.connector_instance_id);
        records.installations.push(candidate.clone());
        records.revision = records
            .revision
            .checked_add(1)
            .filter(|revision| *revision <= super::types::MAX_REVISION)
            .ok_or(PluginError::InvalidContract)?;
        self.save_records(&records)?;
        Ok(candidate.clone())
    }

    fn legacy_package_path(&self, release: &ReleaseManifestV1) -> PathBuf {
        self.root
            .join("packages")
            .join(&release.package_id)
            .join(release.plugin_version.to_string())
            .join(&release.artifact_variant_id)
    }

    fn migrate_legacy_packages(&self) -> Result<(), PluginError> {
        let packages_root = checked_existing_path(&self.root, Path::new("packages"))?;
        for record in self.records()?.installations {
            let legacy = self.legacy_package_path(&record.release);
            if !legacy.exists() {
                continue;
            }
            checked_child_path(&packages_root, &legacy)?;
            let destination = self.package_path(&record.release)?;
            if destination.exists() {
                if self.verify_directory(&destination, &record.release).is_ok() {
                    checked_child_path(&packages_root, &legacy)?;
                    let _ = fs::remove_dir_all(&legacy);
                    continue;
                }
                checked_child_path(&packages_root, &destination)?;
                fs::remove_dir_all(&destination).map_err(io_error)?;
            }
            self.verify_directory(&legacy, &record.release)?;
            if let Err(error) = copy_directory(&legacy, &destination) {
                if destination.exists() {
                    let _ = fs::remove_dir_all(&destination);
                }
                return Err(error);
            }
            if let Err(error) = self.verify_directory(&destination, &record.release) {
                let _ = fs::remove_dir_all(&destination);
                return Err(error);
            }
            checked_child_path(&packages_root, &legacy)?;
            let _ = fs::remove_dir_all(&legacy);
        }
        Ok(())
    }

    pub fn uninstall(
        &self,
        connector_id: &str,
        expected_revision: u64,
        retain_record: bool,
    ) -> Result<(), PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut records = self.records()?;
        if records.revision != expected_revision {
            return Err(PluginError::RevisionConflict);
        }
        let index = records
            .installations
            .iter()
            .position(|record| record.connector_instance_id == connector_id)
            .ok_or(PluginError::InvalidContract)?;
        let package = self.package_path(&records.installations[index].release)?;
        if package.exists() {
            let packages = checked_existing_path(&self.root, Path::new("packages"))?;
            checked_child_path(&packages, &package)?;
            fs::remove_dir_all(package).map_err(io_error)?;
        }
        if !retain_record {
            records.installations.remove(index);
        }
        records.revision += 1;
        self.save_records(&records)
    }

    pub fn extract(
        &self,
        archive: &Path,
        staging: &Path,
        cancelled: &AtomicBool,
    ) -> Result<(), PluginError> {
        if cancelled.load(Ordering::Acquire) {
            return Err(PluginError::OperationCancelled);
        }
        checked_child_path(&self.root, staging)?;
        let file = File::open(archive).map_err(io_error)?;
        let mut zip = ZipArchive::new(file).map_err(|_| PluginError::UnsafeArchive)?;
        if zip.len() > 20_000 {
            return Err(PluginError::UnsafeArchive);
        }
        let mut names = BTreeSet::new();
        let mut expanded = 0_u64;
        for index in 0..zip.len() {
            if cancelled.load(Ordering::Acquire) {
                return Err(PluginError::OperationCancelled);
            }
            let mut member = zip
                .by_index(index)
                .map_err(|_| PluginError::UnsafeArchive)?;
            let name = member.name().trim_end_matches('/');
            let relative = safe_member_path(name)?;
            if !names.insert(name.to_ascii_lowercase()) {
                return Err(PluginError::UnsafeArchive);
            }
            let mode = member.unix_mode().unwrap_or(0) & 0o170000;
            if !matches!(mode, 0 | 0o100000 | 0o040000) {
                return Err(PluginError::UnsafeArchive);
            }
            if member.is_dir() {
                checked_directory(staging, &relative)?;
                continue;
            }
            expanded = expanded
                .checked_add(member.size())
                .ok_or(PluginError::UnsafeArchive)?;
            if member.size() > MAX_MEMBER || expanded > MAX_EXPANDED {
                return Err(PluginError::UnsafeArchive);
            }
            if let Some(parent) = relative.parent() {
                checked_directory(staging, parent)?;
            }
            let mut output = OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(staging.join(relative))
                .map_err(|_| PluginError::UnsafeArchive)?;
            let expected = member.size();
            let copied = std::io::copy(&mut member.by_ref().take(expected + 1), &mut output)
                .map_err(|_| PluginError::UnsafeArchive)?;
            if copied != expected {
                return Err(PluginError::UnsafeArchive);
            }
            output.sync_all().map_err(io_error)?;
        }
        Ok(())
    }

    pub fn verify_directory(
        &self,
        directory: &Path,
        release: &ReleaseManifestV1,
    ) -> Result<(), PluginError> {
        let profile = ArtifactProfile::for_release(release);
        checked_existing_path(
            &self.root,
            directory
                .strip_prefix(&self.root)
                .map_err(|_| PluginError::UnsafeArchive)?,
        )?;
        let asset_release: ReleaseManifestV1 = serde_json::from_slice(&read_bounded(
            &directory.join(profile.manifest_file()),
            65536,
        )?)
        .map_err(|_| PluginError::InvalidContract)?;
        validate_release_structure(&asset_release)?;
        if asset_release != *release {
            return Err(PluginError::Tampered);
        }
        let inventory = read_bounded(&directory.join(profile.inventory_file()), 8 * 1024 * 1024)?;
        if sha256(&inventory) != release.files_digest {
            return Err(PluginError::Tampered);
        }
        let manifest: FilesManifestV1 =
            serde_json::from_slice(&inventory).map_err(|_| PluginError::Tampered)?;
        if manifest.schema_version != 1 || manifest.files.len() > 20_000 {
            return Err(PluginError::Tampered);
        }
        let mut expected = BTreeSet::from([
            String::from(profile.inventory_file()),
            String::from(profile.manifest_file()),
        ]);
        let mut folded = BTreeSet::new();
        for entry in &manifest.files {
            let path = safe_member_path(&entry.path)?;
            if !expected.insert(entry.path.clone())
                || !folded.insert(entry.path.to_ascii_lowercase())
                || entry.byte_length > MAX_MEMBER
                || !valid_digest(&entry.sha256)
            {
                return Err(PluginError::Tampered);
            }
            let extension = path
                .extension()
                .and_then(|value| value.to_str())
                .unwrap_or("")
                .to_ascii_lowercase();
            if (extension == "exe" && entry.path != release.entrypoint)
                || matches!(extension.as_str(), "com" | "bat" | "cmd" | "ps1")
            {
                return Err(PluginError::Tampered);
            }
            let (length, digest) =
                file_digest(&checked_existing_path(directory, &path)?, entry.byte_length)?;
            if length != entry.byte_length || digest != entry.sha256 {
                return Err(PluginError::Tampered);
            }
        }
        let mut actual = BTreeSet::new();
        fn walk(
            root: &Path,
            current: &Path,
            files: &mut BTreeSet<String>,
        ) -> Result<(), PluginError> {
            for entry in fs::read_dir(current).map_err(io_error)? {
                let path = entry.map_err(io_error)?.path();
                no_reparse(&path)?;
                if path.is_dir() {
                    walk(root, &path, files)?;
                } else {
                    files.insert(
                        path.strip_prefix(root)
                            .map_err(|_| PluginError::Tampered)?
                            .to_string_lossy()
                            .replace('\\', "/"),
                    );
                }
            }
            Ok(())
        }
        walk(directory, directory, &mut actual)?;
        if actual != expected
            || !expected.contains(&release.entrypoint)
            || !expected.contains(profile.sbom_file())
        {
            return Err(PluginError::Tampered);
        }
        if sha256(&read_bounded(
            &directory.join(profile.sbom_file()),
            MAX_MEMBER,
        )?) != release.sbom_digest
        {
            return Err(PluginError::Tampered);
        }
        let catalog_file = match profile {
            ArtifactProfile::ProviderOnly => "tool-preview.json",
            ArtifactProfile::ProviderWithNative => "contracts/tool-catalog.json",
        };
        if !expected.contains(catalog_file) {
            return Err(PluginError::Tampered);
        }
        let preview_bytes = read_bounded(&directory.join(catalog_file), 4 * 1024 * 1024)?;
        let preview: serde_json::Value =
            serde_json::from_slice(&preview_bytes).map_err(|_| PluginError::Tampered)?;
        if canonical_bytes(&preview)? != preview_bytes
            || preview.get("normalizationVersion") != Some(&serde_json::json!(1))
            || !preview
                .get("tools")
                .is_some_and(serde_json::Value::is_array)
            || sha256(&preview_bytes) != release.tool_catalog_digest
        {
            return Err(PluginError::Tampered);
        }
        match profile {
            ArtifactProfile::ProviderOnly => {
                for required in ["configuration.schema.json", "NOTICES.txt"] {
                    if !expected.contains(required) {
                        return Err(PluginError::Tampered);
                    }
                }
                let configuration: serde_json::Value = serde_json::from_slice(&read_bounded(
                    &directory.join("configuration.schema.json"),
                    65536,
                )?)
                .map_err(|_| PluginError::Tampered)?;
                if configuration["type"] != "object"
                    || configuration["additionalProperties"] != false
                    || configuration["properties"]
                        .as_object()
                        .is_none_or(|fields| {
                            fields.len() > 128
                                || fields.keys().any(|name| {
                                    name.is_empty()
                                        || name.len() > 128
                                        || !name.bytes().all(|byte| {
                                            byte.is_ascii_alphanumeric()
                                                || matches!(byte, b'_' | b'-' | b'.')
                                        })
                                })
                        })
                {
                    return Err(PluginError::Tampered);
                }
            }
            ArtifactProfile::ProviderWithNative => {
                let native = release
                    .native
                    .as_ref()
                    .ok_or(PluginError::InvalidContract)?;
                for required in [
                    native.relative_path.as_str(),
                    "contracts/protocol.json",
                    "contracts/provider-build.json",
                ] {
                    if !expected.contains(required) {
                        return Err(PluginError::Tampered);
                    }
                }
                let (_, native_digest) = file_digest(
                    &checked_existing_path(directory, &safe_member_path(&native.relative_path)?)?,
                    MAX_MEMBER,
                )?;
                if native_digest != native.sha256
                    || sha256(&read_bounded(
                        &directory.join("contracts/protocol.json"),
                        MAX_MEMBER,
                    )?) != native.contract_digest
                    || sha256(&read_bounded(
                        &directory.join("contracts/provider-build.json"),
                        MAX_MEMBER,
                    )?) != release.provider_build_id
                {
                    return Err(PluginError::Tampered);
                }
            }
        }
        Ok(())
    }

    /// Recovery never activates a package from an incomplete journal. Only a record
    /// already durably committed before Host loss remains active, subject to start-time trust checks.
    pub fn recover(&self) -> Result<(), PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let records = self.records()?;
        let journals = checked_existing_path(&self.root, Path::new("journals"))?;
        let staging_root = checked_existing_path(&self.root, Path::new("staging"))?;
        for path in journal_paths(&journals)? {
            let raw: serde_json::Value =
                read_json_state(&path, MAX_JOURNAL_BYTES, MAX_JOURNAL_LOG_BYTES)?
                    .ok_or(PluginError::Tampered)?;
            if raw.get("schemaVersion") == Some(&serde_json::json!(2)) {
                let mut journal: InstallJournalV2 =
                    serde_json::from_value(raw).map_err(|_| PluginError::Tampered)?;
                Self::validate_package_record(&journal.record)?;
                if path.file_stem().and_then(|value| value.to_str())
                    != Some(&journal.operation_id.to_string())
                    || !matches!(
                        journal.phase.as_str(),
                        "created"
                            | "extracting"
                            | "publishing"
                            | "complete"
                            | "aborted"
                            | "discarded"
                    )
                {
                    return Err(PluginError::Tampered);
                }
                let staging = staging_root.join(journal.operation_id.to_string());
                if staging.exists() {
                    checked_child_path(&staging_root, &staging)?;
                    fs::remove_dir_all(&staging).map_err(io_error)?;
                }
                let archive = staging_root.join(format!("{}.zip", journal.operation_id));
                if archive.exists() {
                    checked_child_path(&staging_root, &archive)?;
                    fs::remove_file(&archive).map_err(io_error)?;
                }
                // Terminal journals describe historical transactions, not the acceptance
                // timestamp of a later identical reinstall. Their own binding is validated
                // above; current execution always revalidates its authoritative record/assets.
                if matches!(journal.phase.as_str(), "complete" | "aborted" | "discarded") {
                    continue;
                }
                let committed = self.package_records()?.into_iter().find(|record| {
                    record.connector_instance_id == journal.record.connector_instance_id
                        && record.archive_digest == journal.record.archive_digest
                        && record.release == journal.record.release
                });
                if let Some(record) = committed {
                    if record.original_receipt != journal.record.original_receipt
                        || record.trusted_plugin_root != journal.record.trusted_plugin_root
                        || canonical_bytes(&record.acceptance)?
                            != canonical_bytes(&journal.record.acceptance)?
                    {
                        return Err(PluginError::ArtifactMismatch);
                    }
                    self.verify_package_directory(&self.package_path(&record.release)?, &record)?;
                    journal.phase = "complete".into();
                } else {
                    let destination = self.package_path(&journal.record.release)?;
                    let referenced = self.stored_records()?.installations.iter().any(|item| {
                        let release = match item {
                            StoredInstallation::Legacy(record) => &record.release,
                            StoredInstallation::Package(record) => &record.release,
                        };
                        self.package_path(release)
                            .is_ok_and(|path| path == destination)
                    });
                    if destination.exists()
                        && !referenced
                        && self
                            .verify_package_directory(&destination, &journal.record)
                            .is_err()
                    {
                        self.remove_unreferenced_package(&destination)?;
                        journal.phase = "discarded".into();
                    } else {
                        journal.phase = "aborted".into();
                    }
                }
                write_json_snapshot(&path, &journal, MAX_JOURNAL_BYTES, MAX_JOURNAL_LOG_BYTES)?;
                continue;
            }
            let mut journal: InstallJournalV1 =
                read_json_state(&path, MAX_JOURNAL_BYTES, MAX_JOURNAL_LOG_BYTES)?
                    .ok_or(PluginError::Tampered)?;
            if journal.schema_version != 1
                || path.file_stem().and_then(|value| value.to_str())
                    != Some(&journal.operation_id.to_string())
                || !matches!(
                    journal.phase.as_str(),
                    "created"
                        | "extracting"
                        | "publishing"
                        | "activating"
                        | "complete"
                        | "aborted"
                        | "discarded"
                )
            {
                return Err(PluginError::Tampered);
            }
            if matches!(journal.phase.as_str(), "complete" | "aborted" | "discarded") {
                continue;
            }
            let staging = checked_existing_path(&self.root, Path::new("staging"))?
                .join(journal.operation_id.to_string());
            if staging.exists() {
                checked_child_path(&staging_root, &staging)?;
                fs::remove_dir_all(&staging).map_err(io_error)?;
            }
            let already_committed = records.installations.iter().any(|record| {
                record.connector_instance_id == journal.record.connector_instance_id
                    && record.archive_digest == journal.record.archive_digest
                    && record.release == journal.record.release
            });
            journal.phase = if already_committed {
                "complete"
            } else if self.discard_incomplete_package_publish(&journal, &records)? {
                "discarded"
            } else {
                "aborted"
            }
            .into();
            write_json_snapshot(&path, &journal, MAX_JOURNAL_BYTES, MAX_JOURNAL_LOG_BYTES)?;
        }
        Ok(())
    }

    pub fn install(
        &self,
        archive: &Path,
        verified: &VerifiedRelease,
        connector_id: &str,
        software_identity: &str,
        cancelled: &AtomicBool,
    ) -> Result<InstallationRecordV1, PluginError> {
        self.install_with_activation(
            archive,
            verified,
            connector_id,
            software_identity,
            cancelled,
            |_, _| Ok(()),
        )
    }

    /// Verifies and publishes an immutable release, invokes a package-owned external activation
    /// step, then commits the Host record. The callback runs after Host verification and before
    /// the active record changes; a failure therefore leaves the prior release active.
    pub fn install_with_activation(
        &self,
        archive: &Path,
        verified: &VerifiedRelease,
        connector_id: &str,
        software_identity: &str,
        cancelled: &AtomicBool,
        activate_native: impl FnOnce(&InstallationRecordV1, &Path) -> Result<(), PluginError>,
    ) -> Result<InstallationRecordV1, PluginError> {
        self.install_with_activation_progress(
            archive,
            verified,
            connector_id,
            software_identity,
            InstallOperationContext {
                cancelled,
                operation_id: Uuid::new_v4(),
                report_stage: |_| {},
            },
            activate_native,
        )
    }

    pub fn install_with_activation_progress(
        &self,
        archive: &Path,
        verified: &VerifiedRelease,
        connector_id: &str,
        software_identity: &str,
        context: InstallOperationContext<'_, impl Fn(InstallProgressStage) + Send + Sync>,
        activate_native: impl FnOnce(&InstallationRecordV1, &Path) -> Result<(), PluginError>,
    ) -> Result<InstallationRecordV1, PluginError> {
        let cancelled = context.cancelled;
        let operation = context.operation_id;
        let on_stage = context.report_stage;
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if !valid_connector_id(connector_id) {
            return Err(PluginError::InvalidContract);
        }
        if self.package_records()?.iter().any(|r| {
            r.release.package_id == verified.manifest().package_id
                || r.connector_instance_id == connector_id
        }) {
            return Err(PluginError::RevisionConflict);
        }
        verified.manifest().validate()?;
        let existing = self
            .records()?
            .installations
            .into_iter()
            .find(|record| record.connector_instance_id == connector_id);
        if let Some(old) = &existing {
            if old.release.package_id != verified.manifest().package_id {
                return Err(PluginError::InvalidContract);
            }
            if verified.manifest().plugin_version < old.release.plugin_version
                || verified.manifest().release_sequence < old.release.release_sequence
            {
                return Err(PluginError::DowngradeRejected);
            }
            if verified.manifest().plugin_version == old.release.plugin_version
                && old.archive_digest != verified.archive_digest()
            {
                return Err(PluginError::ArtifactMismatch);
            }
        }
        let (length, digest) = file_digest(archive, verified.archive_length())?;
        if length != verified.archive_length() || digest != verified.archive_digest() {
            return Err(PluginError::ArtifactMismatch);
        }
        let staging = self.root.join("staging").join(operation.to_string());
        let journal_path = self.root.join("journals").join(format!("{operation}.json"));
        let record = InstallationRecordV1 {
            connector_instance_id: connector_id.into(),
            release: verified.manifest().clone(),
            archive_digest: verified.archive_digest().into(),
            preferred_port: existing
                .as_ref()
                .map_or(8765, |record| record.preferred_port),
            generation: existing.as_ref().map_or(0, |record| record.generation),
            secret_revision: existing.as_ref().map_or(0, |record| record.secret_revision),
            pending_secret_revision: existing
                .as_ref()
                .and_then(|record| record.pending_secret_revision),
            verified_secret_revision: None,
            software_identity: software_identity.into(),
        };
        let mut journal = InstallJournalV1 {
            schema_version: 1,
            operation_id: operation,
            phase: "created".into(),
            record: record.clone(),
        };
        write_json_snapshot(
            &journal_path,
            &journal,
            MAX_JOURNAL_BYTES,
            MAX_JOURNAL_LOG_BYTES,
        )?;
        fs::create_dir(&staging).map_err(io_error)?;
        let result = (|| {
            journal.phase = "extracting".into();
            on_stage(InstallProgressStage::Extracting);
            write_json_snapshot(
                &journal_path,
                &journal,
                MAX_JOURNAL_BYTES,
                MAX_JOURNAL_LOG_BYTES,
            )?;
            self.extract(archive, &staging, cancelled)?;
            on_stage(InstallProgressStage::Verifying);
            self.verify_directory(&staging, verified.manifest())?;
            journal.phase = "publishing".into();
            on_stage(InstallProgressStage::Publishing);
            write_json_snapshot(
                &journal_path,
                &journal,
                MAX_JOURNAL_BYTES,
                MAX_JOURNAL_LOG_BYTES,
            )?;
            if cancelled.load(Ordering::Acquire) {
                return Err(PluginError::OperationCancelled);
            }
            let destination = self.package_path(verified.manifest())?;
            if destination.exists() {
                self.verify_directory(&destination, verified.manifest())?;
            } else {
                let parent = destination.parent().ok_or(PluginError::InvalidContract)?;
                checked_directory(
                    &self.root,
                    parent
                        .strip_prefix(&self.root)
                        .map_err(|_| PluginError::UnsafeArchive)?,
                )?;
                copy_directory(&staging, &destination)?;
                if let Err(error) = self.verify_directory(&destination, verified.manifest()) {
                    self.remove_unreferenced_package(&destination)?;
                    return Err(error);
                }
            }
            journal.phase = "activating".into();
            on_stage(InstallProgressStage::Activating);
            activate_native(&record, &destination)?;
            write_json_snapshot(
                &journal_path,
                &journal,
                MAX_JOURNAL_BYTES,
                MAX_JOURNAL_LOG_BYTES,
            )?;
            let mut records = self.records()?;
            records
                .installations
                .retain(|old| old.connector_instance_id != connector_id);
            records.installations.push(record.clone());
            records.revision += 1;
            self.save_records(&records)?;
            journal.phase = "complete".into();
            write_json_snapshot(
                &journal_path,
                &journal,
                MAX_JOURNAL_BYTES,
                MAX_JOURNAL_LOG_BYTES,
            )?;
            Ok(record)
        })();
        if staging.exists() {
            // The UUID was generated by this operation; validate the managed path before cleanup.
            checked_child_path(&self.root, &staging)?;
            fs::remove_dir_all(&staging).map_err(io_error)?;
        }
        result
    }
}
