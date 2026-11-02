//! Package-neutral immutable artifact installation and recovery journal.

use std::{
    collections::{BTreeMap, BTreeSet},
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
    snapshot::{append_json_snapshot, read_json_snapshot, visit_json_snapshots},
    trust::{
        canonical_bytes, encode_digest, sha256, validate_release_structure, ReleaseAuthority,
        VerifiedRelease,
    },
    types::{valid_connector_id, valid_digest, PluginError, ReleaseManifestV1},
};

const MAX_MEMBER: u64 = 256 * 1024 * 1024;
const MAX_EXPANDED: u64 = 2 * 1024 * 1024 * 1024;
const MAX_RECORD_BYTES: u64 = 1024 * 1024;
const MAX_INVENTORY_BYTES: u64 = 8 * 1024 * 1024;
const MAX_RECORD_LOG_BYTES: u64 = 64 * 1024 * 1024;
const MAX_JOURNAL_BYTES: u64 = 64 * 1024;
const MAX_JOURNAL_LOG_BYTES: u64 = 2 * 1024 * 1024;
// Raw inventory/schema are byte arrays (at most four JSON bytes per source byte).
// Record and configuration are separately bounded to MAX_RECORD_BYTES before capture.
const MAX_UNINSTALL_BYTES: u64 = (MAX_INVENTORY_BYTES + 65536) * 4 + 2 * MAX_RECORD_BYTES + 4096;
const MAX_UNINSTALL_LOG_BYTES: u64 = MAX_UNINSTALL_BYTES * 8;

/// Signed static bytes; never grants permission to execute a skill script.
#[derive(Debug, PartialEq, Eq)]
pub struct InstalledSkillFiles {
    pub id: String,
    pub files: BTreeMap<String, Vec<u8>>,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum ArtifactProfile {
    /// InstallationRecordV2 always uses the common package builder layout.
    UnifiedPackage,
    ConnectorOnly,
    ConnectorWithNative,
}

impl ArtifactProfile {
    fn for_release(release: &ReleaseManifestV1) -> Self {
        if release.native.is_some() {
            Self::ConnectorWithNative
        } else {
            Self::ConnectorOnly
        }
    }

    fn manifest_file(self) -> &'static str {
        match self {
            Self::UnifiedPackage | Self::ConnectorOnly => "release.json",
            Self::ConnectorWithNative => "manifest.json",
        }
    }

    fn inventory_file(self) -> &'static str {
        match self {
            Self::UnifiedPackage | Self::ConnectorOnly => "files.json",
            Self::ConnectorWithNative => "file-manifest.json",
        }
    }

    fn sbom_file(self) -> &'static str {
        match self {
            Self::UnifiedPackage | Self::ConnectorOnly => "sbom.spdx.json",
            Self::ConnectorWithNative => "SBOM.spdx.json",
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

#[cfg(windows)]
fn locked_storage_root(owner_lock: &File) -> Result<PathBuf, PluginError> {
    use std::os::windows::{ffi::OsStringExt, io::AsRawHandle};
    use windows_sys::Win32::Storage::FileSystem::GetFinalPathNameByHandleW;

    let mut buffer = vec![0_u16; 32768];
    // SAFETY: the owned handle is live, the bounded UTF-16 buffer is writable,
    // and the API retains neither the handle nor the buffer.
    let length = unsafe {
        GetFinalPathNameByHandleW(
            owner_lock.as_raw_handle(),
            buffer.as_mut_ptr(),
            buffer.len() as u32,
            0,
        )
    } as usize;
    if length == 0 || length >= buffer.len() {
        return Err(PluginError::StorageUnavailable);
    }
    let path = PathBuf::from(std::ffi::OsString::from_wide(&buffer[..length]));
    if !path
        .file_name()
        .and_then(|name| name.to_str())
        .is_some_and(|name| name.eq_ignore_ascii_case("host.lock"))
    {
        return Err(PluginError::UnsafeArchive);
    }
    path.parent()
        .map(Path::to_path_buf)
        .ok_or(PluginError::UnsafeArchive)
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
mod redirected_storage_tests {
    use super::*;

    #[test]
    #[ignore = "requires an explicitly selected redirected development plugin storage root"]
    fn redirected_storage_is_bound_to_the_exclusive_owner_lock_directory() {
        let logical = PathBuf::from(std::env::var_os("PLUGIN_STORAGE_TEST_PARENT").unwrap());
        let physical = logical
            .join("host.lock")
            .canonicalize()
            .unwrap()
            .parent()
            .unwrap()
            .to_path_buf();
        let installer = Installer::open(&logical).unwrap();
        assert_eq!(installer.root, physical);
        assert_eq!(
            Installer::open(&physical).err(),
            Some(PluginError::HostAlreadyRunning)
        );
    }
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

fn verify_inventory_files(root: &Path, entries: &[PackageFileV1]) -> Result<(), PluginError> {
    // Hash independent files concurrently, while retaining the same path and
    // digest checks for every entry. The bounded pool avoids a thread per file.
    let chunk_size = entries.len().div_ceil(4).max(1);
    std::thread::scope(|scope| {
        let workers: Vec<_> = entries
            .chunks(chunk_size)
            .map(|chunk| {
                scope.spawn(move || {
                    for entry in chunk {
                        let path = safe_member_path(&entry.path)?;
                        let (length, digest) =
                            file_digest(&checked_existing_path(root, &path)?, entry.byte_length)?;
                        if length != entry.byte_length || digest != entry.sha256 {
                            return Err(PluginError::Tampered);
                        }
                    }
                    Ok(())
                })
            })
            .collect();
        for worker in workers {
            worker
                .join()
                .map_err(|_| PluginError::StorageUnavailable)??;
        }
        Ok(())
    })
}

#[cfg(test)]
mod inventory_verification_tests {
    use super::*;

    #[test]
    fn inventory_checks_every_file_and_rejects_changed_bytes() {
        let root = tempfile::tempdir().unwrap();
        let mut entries = Vec::new();
        for i in 0..12 {
            let name = format!("file-{i}.txt");
            let bytes = format!("content-{i}");
            std::fs::write(root.path().join(&name), bytes.as_bytes()).unwrap();
            entries.push(PackageFileV1 {
                path: name,
                byte_length: bytes.len() as u64,
                sha256: sha256(bytes.as_bytes()),
            });
        }
        assert!(verify_inventory_files(root.path(), &entries).is_ok());
        std::fs::write(root.path().join("file-10.txt"), b"corruption").unwrap();
        assert!(matches!(
            verify_inventory_files(root.path(), &entries),
            Err(PluginError::Tampered)
        ));
    }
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
    #[serde(
        default,
        skip_serializing_if = "crate::plugins::skill_preferences::SkillPreferences::is_empty"
    )]
    pub skill_preferences: crate::plugins::skill_preferences::SkillPreferences,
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

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum PackageUninstallPhase {
    Prepared,
    RemovingAssets,
    AssetsRemoved,
    Uninstalled,
}

/// Trusted Host metadata only: opaque credential references, never credential values.
/// Fields cannot be used by external consumers to forge transaction progress.
#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PackageUninstallJournal {
    kind: String,
    schema_version: u32,
    pub(crate) operation_id: Uuid,
    pub(crate) phase: PackageUninstallPhase,
    pub(crate) record: InstallationRecordV2,
    pub(crate) configuration: super::configuration::ConfigurationRecord,
    pub(crate) expected_store_revision: u64,
    committed_store_digest: String,
    inventory_bytes: Vec<u8>,
    schema_bytes: Vec<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    settlement: Option<serde_json::Value>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    purge: Option<RetainedPurgeProgress>,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct RetainedPurgeProgress {
    expected_store_revision: u64,
    original_store_digest: String,
    target_store_digest: String,
    slots: Vec<PurgeSlotProgress>,
    completed: bool,
}

#[derive(Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
enum PurgeSlotProgress {
    Pending,
    Intent,
    Absent,
}

impl PackageUninstallJournal {
    pub fn maintenance_acknowledged(&self) -> bool {
        self.settlement.is_some()
    }

    pub fn purge_completed(&self) -> bool {
        self.purge.as_ref().is_some_and(|p| p.completed)
    }
    pub fn operation_id(&self) -> Uuid {
        self.operation_id
    }

    pub fn phase(&self) -> PackageUninstallPhase {
        self.phase
    }

    pub fn record(&self) -> &InstallationRecordV2 {
        &self.record
    }

    pub fn configuration(&self) -> &super::configuration::ConfigurationRecord {
        &self.configuration
    }

    pub fn expected_store_revision(&self) -> u64 {
        self.expected_store_revision
    }
}

fn read_journal_value(path: &Path) -> Result<serde_json::Value, PluginError> {
    let raw: serde_json::Value =
        read_json_state(path, MAX_UNINSTALL_BYTES, MAX_UNINSTALL_LOG_BYTES)?
            .ok_or(PluginError::Tampered)?;
    if raw.get("kind") == Some(&serde_json::json!("packageUninstall")) {
        return Ok(raw);
    }
    // Existing install journals retain their original, smaller limits.
    read_json_state(path, MAX_JOURNAL_BYTES, MAX_JOURNAL_LOG_BYTES)?.ok_or(PluginError::Tampered)
}

fn migrate_legacy_uninstall_settlement_build_identity(
    settlement: &mut Option<serde_json::Value>,
    startup_envelope_version: u32,
    connector_build_id: &str,
) -> Result<bool, PluginError> {
    let Some(resource) = settlement
        .as_mut()
        .and_then(|request| request.get_mut("resource"))
        .and_then(serde_json::Value::as_object_mut)
    else {
        return Ok(false);
    };
    let Some(legacy_build_id) = resource.remove("providerBuildId") else {
        return Ok(false);
    };
    if startup_envelope_version != 2
        || resource.contains_key("connectorBuildId")
        || legacy_build_id.as_str() != Some(connector_build_id)
    {
        return Err(PluginError::Tampered);
    }
    resource.insert("connectorBuildId".into(), legacy_build_id);
    Ok(true)
}

/// A rejected publication is compensatable only after this Installer proves
/// exact original Store state and persists cleanup plus an aborted journal.
pub enum PackageCommitOutcome {
    Committed(Box<InstallationRecordV2>),
    SafelyUnpublished(PluginError),
}

/// Opaque, single-use package installation preparation.
pub struct PreparedPackageInstall {
    installer_root: PathBuf,
    journal: InstallJournalV2,
    verified: VerifiedRelease,
    expected_store_digest: String,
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
    #[cfg(test)]
    pub(crate) inventory_scans: std::sync::atomic::AtomicU64,
}

impl Installer {
    pub fn open(root: &Path) -> Result<Self, PluginError> {
        fs::create_dir_all(root).map_err(io_error)?;
        no_reparse(root)?;
        let root = root.canonicalize().map_err(io_error)?;
        let lock_path = root.join("host.lock");
        let mut options = OpenOptions::new();
        options.read(true).write(true).create(true).truncate(false);
        #[cfg(windows)]
        {
            use std::os::windows::fs::OpenOptionsExt;
            options.custom_flags(
                windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT,
            );
        }
        let owner_lock = options.open(&lock_path).map_err(io_error)?;
        no_reparse(&lock_path)?;
        let metadata = owner_lock.metadata().map_err(io_error)?;
        if !metadata.is_file() {
            return Err(PluginError::UnsafeArchive);
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if metadata.file_attributes() & 0x400 != 0 {
                return Err(PluginError::UnsafeArchive);
            }
        }
        fs4::FileExt::try_lock(&owner_lock).map_err(|_| PluginError::HostAlreadyRunning)?;
        // A redirected Windows AppData directory can resolve differently from
        // its newly created files. The already locked file identifies our one
        // physical storage owner; every later confinement check uses that root.
        #[cfg(windows)]
        let root = locked_storage_root(&owner_lock)?;
        no_reparse(&root)?;
        checked_directory(&root, Path::new("staging"))?;
        checked_directory(&root, Path::new("journals"))?;
        checked_directory(&root, Path::new("packages"))?;
        let installer = Self {
            root,
            _owner_lock: owner_lock,
            mutation: Mutex::new(()),
            #[cfg(test)]
            inventory_scans: std::sync::atomic::AtomicU64::new(0),
        };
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

    pub(crate) fn previous_package_for_committed_update(
        &self,
        package_id: &str,
        operation_id: Uuid,
        previous_revision: u64,
        target_digest: &str,
        trust: &dyn ReleaseAuthority,
    ) -> Result<InstallationRecordV2, PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if !super::types::valid_domain_id(package_id)
            || operation_id.is_nil()
            || !valid_digest(target_digest)
        {
            return Err(PluginError::InvalidContract);
        }
        let committed_revision = previous_revision
            .checked_add(1)
            .filter(|revision| *revision <= super::types::MAX_REVISION)
            .ok_or(PluginError::InvalidContract)?;
        let before = self
            .stored_records_at_revision(previous_revision)?
            .ok_or(PluginError::ResultUnknown)?;
        let committed = self
            .stored_records_at_revision(committed_revision)?
            .ok_or(PluginError::ResultUnknown)?;
        let current = self.stored_records()?;
        let package = |store: &InstallationsV2| {
            store
                .installations
                .iter()
                .find_map(|item| match item {
                    StoredInstallation::Package(record)
                        if record.release.package_id == package_id =>
                    {
                        Some(record.as_ref().clone())
                    }
                    _ => None,
                })
                .ok_or(PluginError::ResultUnknown)
        };
        let previous = package(&before)?;
        let published = package(&committed)?;
        let actual = package(&current)?;
        // Native reconciliation may advance only these observation fields after
        // the immutable package commit. No configuration, generation, enabled
        // flag, receipt or asset identity change is covered by this transaction.
        let mut comparable = actual.clone();
        comparable.software_identity = published.software_identity.clone();
        comparable.native_activation = published.native_activation;
        comparable.native_error = published.native_error;
        let journal: InstallJournalV2 = read_json_state(
            &self
                .root
                .join("journals")
                .join(format!("{operation_id}.json")),
            MAX_JOURNAL_BYTES,
            MAX_JOURNAL_LOG_BYTES,
        )?
        .ok_or(PluginError::ResultUnknown)?;
        if journal.schema_version != 2
            || journal.operation_id != operation_id
            || journal.phase != "complete"
            || published.archive_digest != target_digest
            || previous.connector_instance_id != published.connector_instance_id
            || previous.generation != published.generation
            || previous.archive_digest == published.archive_digest
            || canonical_bytes(&journal.record)? != canonical_bytes(&published)?
            || canonical_bytes(&comparable)? != canonical_bytes(&published)?
        {
            return Err(PluginError::RevisionConflict);
        }
        let configuration = |store: &InstallationsV2| {
            canonical_bytes(
                &store
                    .configurations
                    .iter()
                    .find(|configuration| configuration.package_id == package_id),
            )
        };
        if configuration(&before)? != configuration(&committed)?
            || configuration(&current)? != configuration(&committed)?
        {
            return Err(PluginError::RevisionConflict);
        }
        // History identifies a predecessor; only current trust plus intact
        // immutable assets allow it to enter an observation-only recovery path.
        // This does not restore an execution scope, grant or idle observation.
        for record in [&previous, &actual] {
            self.verify_package_history(record, trust)?;
            trust.verify_installed(&record.original_receipt, &record.acceptance)?;
            self.verify_package_directory(&self.package_path(&record.release)?, record)?;
            trust.verify_installed(&record.original_receipt, &record.acceptance)?;
        }
        Ok(previous)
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
    /// establish a Connector resource, advance generation, or apply desired configuration.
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
        trust: &dyn ReleaseAuthority,
    ) -> Result<(), PluginError> {
        Self::validate_package_record(record)?;
        trust.verify_installed(&record.original_receipt, &record.acceptance)?;
        self.verify_package_directory(&self.package_path(&record.release)?, record)?;
        trust.verify_installed(&record.original_receipt, &record.acceptance)?;
        Ok(())
    }

    /// Original signature and historical acceptance are replacement metadata,
    /// independently of the old directory's current execution eligibility.
    pub(crate) fn verify_package_history(
        &self,
        record: &InstallationRecordV2,
        trust: &dyn ReleaseAuthority,
    ) -> Result<(), PluginError> {
        Self::validate_package_record(record)?;
        trust.authenticate_receipt(&record.original_receipt)
    }

    pub(crate) fn verify_package_directory(
        &self,
        directory: &Path,
        record: &InstallationRecordV2,
    ) -> Result<(), PluginError> {
        self.verify_directory_with_profile(
            directory,
            &record.release,
            ArtifactProfile::UnifiedPackage,
        )?;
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

    fn validate_uninstall_settlement(
        journal: &PackageUninstallJournal,
        request: &serde_json::Value,
    ) -> Result<(), PluginError> {
        let release = &journal.record.release;
        let resource = &request["resource"];
        let latest_secret_revision = journal.configuration.credential_bundle_revision()?;
        if request["operationId"] != journal.operation_id.to_string()
            || request["action"] != "uninstall"
            || resource["identity"]["sourceIdentity"] != journal.configuration.source_identity
            || resource["identity"]["packageId"] != release.package_id
            || resource["pluginVersion"] != release.plugin_version.to_string()
            || resource["artifactVariantId"] != release.artifact_variant_id
            || resource["connectorBuildId"] != release.connector_build_id
            || resource["toolCatalogDigest"] != release.tool_catalog_digest
            || resource["configurationRevision"]
                .as_u64()
                .is_none_or(|r| r > journal.configuration.revision)
            || resource["resourceRevision"].as_u64()
                != Some(journal.configuration.effective_resource_revision)
            || resource["secretRevision"]
                .as_u64()
                .is_none_or(|revision| revision > latest_secret_revision)
        {
            return Err(PluginError::AttachmentRejected);
        }
        Ok(())
    }

    pub fn stage_package(
        &self,
        verified: &VerifiedRelease,
        bytes: &[u8],
        context: &PackageInstallOperationContext<'_, impl Fn(InstallProgressStage) + Send + Sync>,
    ) -> Result<PreparedPackageInstall, PluginError> {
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
        let store = self.stored_records()?;
        if store.revision != context.expected_revision {
            return Err(PluginError::RevisionConflict);
        }
        // A crash during credential cleanup must not reuse partially deleted slots.
        let journals = checked_existing_path(&self.root, Path::new("journals"))?;
        for path in journal_paths(&journals)? {
            let raw = read_journal_value(&path)?;
            if raw.get("kind") == Some(&serde_json::json!("packageUninstall")) {
                let journal: PackageUninstallJournal =
                    serde_json::from_value(raw).map_err(|_| PluginError::Tampered)?;
                Self::validate_uninstall_journal(&journal)?;
                if journal.record.release.package_id == verified.manifest().package_id
                    && journal.purge.as_ref().is_some_and(|p| !p.completed)
                {
                    return Err(PluginError::SecretStateUnknown);
                }
            }
        }
        let mut previous = None;
        let mut enabled = false;
        let mut skill_preferences = crate::plugins::skill_preferences::SkillPreferences::default();
        for item in &store.installations {
            let old = match item {
                StoredInstallation::Legacy(old) => old.as_ref().clone(),
                StoredInstallation::Package(old) => {
                    if old.release.package_id == verified.manifest().package_id {
                        enabled = old.enabled;
                        skill_preferences = old.skill_preferences.clone();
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
            skill_preferences,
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
        if staging.exists()
            || archive.exists()
            || journal_path.exists()
            || journal_path.with_extension("jsonl").exists()
        {
            return Err(PluginError::RevisionConflict);
        }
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
        let prepared = PreparedPackageInstall {
            installer_root: self.root.clone(),
            journal: journal.clone(),
            verified: verified.clone(),
            expected_store_digest: sha256(&canonical_bytes(&store)?),
        };
        let result = (|| {
            OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&archive)
                .map_err(io_error)?
                .write_all(bytes)
                .map_err(io_error)?;
            fs::create_dir(&staging).map_err(io_error)?;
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
            let skills_root = staging.join("skills");
            let mut skill_ids = Vec::new();
            if skills_root.exists() {
                for entry in fs::read_dir(&skills_root).map_err(io_error)? {
                    let entry = entry.map_err(io_error)?;
                    let name = entry
                        .file_name()
                        .into_string()
                        .map_err(|_| PluginError::InvalidContract)?;
                    let (skill, _) = crate::plugins::skill_files::inspected_skill(&entry.path())
                        .map_err(|_| PluginError::InvalidContract)?;
                    if skill.id != name {
                        return Err(PluginError::InvalidContract);
                    }
                    skill_ids.push(skill.id);
                }
            }
            journal
                .record
                .skill_preferences
                .reconcile(skill_ids.iter().map(String::as_str));
            write_json_snapshot(
                &journal_path,
                &journal,
                MAX_JOURNAL_BYTES,
                MAX_JOURNAL_LOG_BYTES,
            )?;
            if context.cancelled.load(Ordering::Acquire) {
                return Err(PluginError::OperationCancelled);
            }
            Ok(())
        })();
        if let Err(error) = result {
            self.cleanup_prepared_paths(&prepared)?;
            self.abort_prepared_journal(&prepared)?;
            return Err(error);
        }
        Ok(PreparedPackageInstall {
            journal,
            ..prepared
        })
    }

    /// Publish only after the caller has acquired its external maintenance grant.
    pub fn commit_staged_package(
        &self,
        prepared: PreparedPackageInstall,
        cancelled: &AtomicBool,
        report_stage: impl Fn(InstallProgressStage) + Send + Sync,
    ) -> Result<InstallationRecordV2, PluginError> {
        match self.commit_staged_package_with_publication(
            prepared,
            cancelled,
            report_stage,
            |save| save(),
        )? {
            PackageCommitOutcome::Committed(record) => Ok(*record),
            PackageCommitOutcome::SafelyUnpublished(error) => Err(error),
        }
    }

    pub fn commit_staged_package_with_publication(
        &self,
        prepared: PreparedPackageInstall,
        cancelled: &AtomicBool,
        report_stage: impl Fn(InstallProgressStage) + Send + Sync,
        final_publish: impl FnOnce(
            &mut dyn FnMut() -> Result<(), PluginError>,
        ) -> Result<(), PluginError>,
    ) -> Result<PackageCommitOutcome, PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if prepared.installer_root != self.root {
            return Err(PluginError::InvalidContract);
        }
        let operation = prepared.journal.operation_id;
        let staging = self.root.join("staging").join(operation.to_string());
        let archive = self.root.join("staging").join(format!("{operation}.zip"));
        let journal_path = self.root.join("journals").join(format!("{operation}.json"));
        let record = &prepared.journal.record;
        let mut journal = prepared.journal.clone();
        let destination = self.package_path(&record.release)?;
        let destination_preexisting = match fs::symlink_metadata(&destination) {
            Ok(_) => true,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => false,
            Err(error) => return Err(io_error(error)),
        };
        let mut created_destination = false;
        let result = (|| {
            let mut store = self.stored_records()?;
            if sha256(&canonical_bytes(&store)?) != prepared.expected_store_digest {
                return Err(PluginError::RevisionConflict);
            }
            let persisted: InstallJournalV2 =
                read_json_state(&journal_path, MAX_JOURNAL_BYTES, MAX_JOURNAL_LOG_BYTES)?
                    .ok_or(PluginError::Tampered)?;
            if canonical_bytes(&persisted)? != canonical_bytes(&prepared.journal)?
                || record.original_receipt != prepared.verified.signed
            {
                return Err(PluginError::Tampered);
            }
            Self::validate_package_record(record)?;
            if file_digest(&archive, prepared.verified.archive_length())?
                != (
                    prepared.verified.archive_length(),
                    prepared.verified.archive_digest().to_owned(),
                )
            {
                return Err(PluginError::ArtifactMismatch);
            }
            self.verify_package_directory(&staging, record)?;
            journal.phase = "publishing".into();
            write_json_snapshot(
                &journal_path,
                &journal,
                MAX_JOURNAL_BYTES,
                MAX_JOURNAL_LOG_BYTES,
            )?;
            report_stage(InstallProgressStage::Publishing);
            if cancelled.load(Ordering::Acquire) {
                return Err(PluginError::OperationCancelled);
            }
            if destination_preexisting {
                self.verify_package_directory(&destination, record)?;
            } else {
                copy_directory(&staging, &destination)?;
                created_destination = true;
                self.verify_package_directory(&destination, record)?;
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
            // This is the sole final market critical section. The caller may
            // authorize and invoke this save, but cannot wrap hashing/copying,
            // progress callbacks or readback while holding market authority.
            let mut save_invoked = false;
            final_publish(&mut || {
                if save_invoked {
                    return Err(PluginError::InvalidContract);
                }
                save_invoked = true;
                self.save_stored_records(&store)
            })?;
            if !save_invoked {
                return Err(PluginError::ResultUnknown);
            }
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
            report_stage(InstallProgressStage::Activating);
            Ok(committed)
        })();
        match result {
            Ok(committed) => {
                self.cleanup_prepared_paths(&prepared)?;
                Ok(PackageCommitOutcome::Committed(Box::new(committed)))
            }
            Err(error) => {
                // A save error can follow a real commit. Exact canonical
                // readback, under this mutation owner, is the only absence proof.
                let current = self.stored_records()?;
                if sha256(&canonical_bytes(&current)?) != prepared.expected_store_digest {
                    self.cleanup_prepared_paths(&prepared)?;
                    return Err(error);
                }
                if created_destination {
                    for item in &current.installations {
                        let release = match item {
                            StoredInstallation::Legacy(record) => &record.release,
                            StoredInstallation::Package(record) => &record.release,
                        };
                        if self.package_path(release)? == destination {
                            return Err(PluginError::ResultUnknown);
                        }
                    }
                    self.remove_unreferenced_package(&destination)?;
                } else if !destination_preexisting
                    && !matches!(fs::symlink_metadata(&destination), Err(error)
                        if error.kind() == std::io::ErrorKind::NotFound)
                {
                    // A failed copy without positive ownership/absence proof
                    // must retain its journal and maintenance grant.
                    return Err(PluginError::ResultUnknown);
                }
                self.cleanup_prepared_paths(&prepared)?;
                self.abort_prepared_journal(&prepared)?;
                Ok(PackageCommitOutcome::SafelyUnpublished(error))
            }
        }
    }

    /// Explicitly discard only this operation's private staging tree and archive.
    pub fn discard_prepared_package(
        &self,
        prepared: PreparedPackageInstall,
    ) -> Result<(), PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        self.cleanup_prepared_paths(&prepared)?;
        self.abort_prepared_journal(&prepared)
    }

    fn abort_prepared_journal(&self, prepared: &PreparedPackageInstall) -> Result<(), PluginError> {
        let mut journal = prepared.journal.clone();
        journal.phase = "aborted".into();
        write_json_snapshot(
            &self
                .root
                .join("journals")
                .join(format!("{}.json", journal.operation_id)),
            &journal,
            MAX_JOURNAL_BYTES,
            MAX_JOURNAL_LOG_BYTES,
        )
    }

    fn cleanup_prepared_paths(&self, prepared: &PreparedPackageInstall) -> Result<(), PluginError> {
        if prepared.installer_root != self.root {
            return Err(PluginError::InvalidContract);
        }
        let operation = prepared.journal.operation_id;
        let staging = self.root.join("staging").join(operation.to_string());
        let archive = self.root.join("staging").join(format!("{operation}.zip"));
        if staging.exists() {
            checked_child_path(&self.root, &staging)?;
            ensure_no_reparse_tree(&staging)?;
            fs::remove_dir_all(&staging).map_err(io_error)?;
        }
        if archive.exists() {
            checked_child_path(&self.root, &archive)?;
            fs::remove_file(&archive).map_err(io_error)?;
        }
        Ok(())
    }

    pub fn install_package(
        &self,
        verified: &VerifiedRelease,
        bytes: &[u8],
        context: &PackageInstallOperationContext<'_, impl Fn(InstallProgressStage) + Send + Sync>,
    ) -> Result<InstallationRecordV2, PluginError> {
        let prepared = self.stage_package(verified, bytes, context)?;
        self.commit_staged_package(prepared, context.cancelled, &context.report_stage)
    }

    /// Native failure is a separate result; the trusted package record is retained.
    pub fn activate_package(
        &self,
        connector: &str,
        software: super::types::SoftwareIdentityV1,
        trust: &dyn ReleaseAuthority,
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
        let result = activate(&native_record, &self.package_path(&item.release)?).and_then(|()| {
            trust
                .verify_installed(&item.original_receipt, &item.acceptance)
                .map(|_| ())
        });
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

    fn stored_records_at_revision(
        &self,
        revision: u64,
    ) -> Result<Option<InstallationsV2>, PluginError> {
        if revision == 0 || revision > super::types::MAX_REVISION {
            return Err(PluginError::InvalidContract);
        }
        let mut previous_revision = 0;
        let mut selected = None;
        visit_json_snapshots::<serde_json::Value>(
            &self.root.join("installations.jsonl"),
            MAX_RECORD_BYTES,
            MAX_RECORD_LOG_BYTES,
            |raw| {
                let records = Self::decode_stored_records(raw)?;
                if records.revision <= previous_revision {
                    return Err(PluginError::Tampered);
                }
                previous_revision = records.revision;
                if records.revision == revision {
                    selected = Some(records);
                }
                Ok(())
            },
        )?;
        Ok(selected)
    }

    fn stored_records(&self) -> Result<InstallationsV2, PluginError> {
        let path = self.root.join("installations.json");
        let raw: serde_json::Value =
            read_json_state(&path, MAX_RECORD_BYTES, MAX_RECORD_LOG_BYTES)?.unwrap_or_else(
                || serde_json::json!({"schemaVersion":1,"revision":1,"installations":[]}),
            );
        Self::decode_stored_records(raw)
    }

    fn decode_stored_records(raw: serde_json::Value) -> Result<InstallationsV2, PluginError> {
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

    /// Commit a previously verified owned connector without depending on Agent attachment.
    pub(crate) fn commit_connector_bootstrap(
        &self,
        expected_store_revision: u64,
        binding: &super::connector_control::ConnectionBindingV1,
    ) -> Result<u64, PluginError> {
        if !binding.valid() {
            return Err(PluginError::InvalidContract);
        }
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut stored = self.stored_records()?;
        if stored.revision != expected_store_revision {
            return Err(PluginError::RevisionConflict);
        }
        let configuration = stored
            .configurations
            .iter_mut()
            .find(|record| record.package_id == binding.package_id)
            .ok_or(PluginError::RevisionConflict)?;
        if configuration.revision != binding.configuration_revision
            || configuration.credential_bundle_revision()? != binding.secret_revision
        {
            return Err(PluginError::RevisionConflict);
        }
        let installed = stored
            .installations
            .iter_mut()
            .find_map(|entry| match entry {
                StoredInstallation::Package(record)
                    if record.release.package_id == binding.package_id =>
                {
                    Some(record)
                }
                _ => None,
            })
            .ok_or(PluginError::InvalidContract)?;
        if installed.release.startup_envelope_version != 3 {
            return Err(PluginError::UnsupportedOperation);
        }
        if installed.connector_instance_id != binding.connector_instance_id
            || installed.archive_digest != binding.release_digest
            || installed.generation.checked_add(1) != Some(binding.generation)
            || installed.pending_secret_revision.is_some()
        {
            return Err(PluginError::RevisionConflict);
        }
        self.verify_package_directory(&self.package_path(&installed.release)?, installed)?;
        installed.generation = binding.generation;
        configuration.effective_resource_revision = configuration.revision;
        stored.revision = stored
            .revision
            .checked_add(1)
            .filter(|value| *value <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        self.save_stored_records(&stored)?;
        Ok(stored.revision)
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

    /// Initializes the effective baseline only for a signed connector with no
    /// configurable fields, values, or credentials. There is no resource change
    /// for an Agent maintenance operation to apply in this case.
    pub(crate) fn initialize_empty_configuration(
        &self,
        package_id: &str,
        expected_store_revision: u64,
        expected_revision: u64,
    ) -> Result<super::configuration::ConfigurationRecord, PluginError> {
        if !super::types::valid_domain_id(package_id) {
            return Err(PluginError::InvalidContract);
        }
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
                    Some(record.clone())
                }
                _ => None,
            })
            .ok_or(PluginError::UnsupportedOperation)?;
        self.verify_package_directory(&self.package_path(&package.release)?, &package)?;
        let manifest =
            super::manifest::parse_plugin_manifest(package.trusted_plugin_root.as_bytes())?;
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::UnsupportedOperation)?;
        if !native.secret_slots.is_empty() {
            return Err(PluginError::UnsupportedOperation);
        }
        let schema_path = self
            .package_path(&package.release)?
            .join(&native.configuration_schema_path);
        if fs::metadata(&schema_path).map_err(io_error)?.len() > 65536 {
            return Err(PluginError::InvalidContract);
        }
        let schema: serde_json::Value =
            serde_json::from_slice(&fs::read(schema_path).map_err(io_error)?)
                .map_err(|_| PluginError::InvalidContract)?;
        let rules = super::manifest::derive_configuration_rules(&schema, &native.secret_slots)?;
        if !rules
            .configuration_schema
            .get("properties")
            .and_then(serde_json::Value::as_object)
            .is_some_and(serde_json::Map::is_empty)
        {
            return Err(PluginError::UnsupportedOperation);
        }

        let mut configuration = stored
            .configurations
            .iter()
            .find(|record| record.package_id == package_id)
            .cloned()
            .unwrap_or_else(|| super::configuration::ConfigurationRecord::empty(package_id));
        if configuration.revision != expected_revision {
            return Err(PluginError::RevisionConflict);
        }
        if !configuration
            .values
            .as_object()
            .is_some_and(serde_json::Map::is_empty)
            || !configuration.slots.is_empty()
        {
            return Err(PluginError::UnsupportedOperation);
        }
        if configuration.revision == configuration.effective_resource_revision
            && configuration.revision != 0
        {
            return Ok(configuration);
        }
        if configuration.revision == 0 {
            configuration.revision = 1;
        }
        configuration.effective_resource_revision = configuration.revision;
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
            || resource["connectorBuildId"] != release.connector_build_id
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
            "connectorBuildId",
            "toolCatalogDigest",
        ] {
            if target[field] != request["resource"][field] {
                return Err(PluginError::AttachmentRejected);
            }
        }
        if target["connectorInstanceId"] != installed.connector_instance_id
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

    pub(crate) fn existing_resource_data_directory(
        &self,
        connector: &str,
    ) -> Result<PathBuf, PluginError> {
        if !valid_connector_id(connector) {
            return Err(PluginError::InvalidContract);
        }
        let path = checked_existing_path(&self.root, &Path::new("runtime-state").join(connector))?;
        if !path.is_dir() {
            return Err(PluginError::StorageUnavailable);
        }
        Ok(path)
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
            "startup-envelope.schema.json" | "execution-status.schema.json"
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
            &directory.join(ArtifactProfile::UnifiedPackage.inventory_file()),
            MAX_INVENTORY_BYTES,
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

    pub fn package_skill_files(
        &self,
        record: &InstallationRecordV2,
        trust: &dyn ReleaseAuthority,
    ) -> Result<Vec<InstalledSkillFiles>, PluginError> {
        self.package_skill_files_inner(record, trust, false)
    }

    pub fn package_skill_files_for_display(
        &self,
        record: &InstallationRecordV2,
        trust: &dyn ReleaseAuthority,
    ) -> Result<Vec<InstalledSkillFiles>, PluginError> {
        self.package_skill_files_inner(record, trust, true)
    }

    fn package_skill_files_inner(
        &self,
        record: &InstallationRecordV2,
        trust: &dyn ReleaseAuthority,
        include_disabled: bool,
    ) -> Result<Vec<InstalledSkillFiles>, PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let current = self
            .package_records()?
            .into_iter()
            .find(|item| item.connector_instance_id == record.connector_instance_id)
            .ok_or(PluginError::RevisionConflict)?;
        if current.release != record.release
            || current.archive_digest != record.archive_digest
            || current.enabled != record.enabled
        {
            return Err(PluginError::RevisionConflict);
        }
        if !current.enabled && !include_disabled {
            return Ok(Vec::new());
        }
        Self::validate_package_record(&current)?;
        trust.verify_installed(&current.original_receipt, &current.acceptance)?;
        let directory = self.package_path(&current.release)?;
        let inventory_path = checked_existing_path(
            &directory,
            Path::new(ArtifactProfile::UnifiedPackage.inventory_file()),
        )?;
        let bytes = read_bounded(&inventory_path, MAX_INVENTORY_BYTES)?;
        if sha256(&bytes) != current.release.files_digest {
            return Err(PluginError::Tampered);
        }
        let inventory: FilesManifestV1 =
            serde_json::from_slice(&bytes).map_err(|_| PluginError::Tampered)?;
        if inventory.schema_version != 1 {
            return Err(PluginError::Tampered);
        }
        let mut skills: BTreeMap<String, BTreeMap<String, Vec<u8>>> = BTreeMap::new();
        let mut total = 0u64;
        let mut count = 0usize;
        for file in inventory.files {
            let Some(path) = file.path.strip_prefix("skills/") else {
                continue;
            };
            let (id, relative) = path.split_once('/').ok_or(PluginError::InvalidContract)?;
            if !super::types::valid_domain_id(id) {
                return Err(PluginError::InvalidContract);
            }
            safe_member_path(&file.path)?;
            count += 1;
            total = total
                .checked_add(file.byte_length)
                .ok_or(PluginError::UnsafeArchive)?;
            let limit = if relative == "SKILL.md" {
                512 * 1024
            } else {
                8 * 1024 * 1024
            };
            if count > 256 || total > 8 * 1024 * 1024 || file.byte_length > limit {
                return Err(PluginError::UnsafeArchive);
            }
            let content = self.package_file(&current, &file.path, limit)?;
            if skills
                .entry(id.into())
                .or_default()
                .insert(relative.into(), content)
                .is_some()
            {
                return Err(PluginError::Tampered);
            }
        }
        let files = skills
            .into_iter()
            .map(|(id, files)| {
                if !files.contains_key("SKILL.md") {
                    return Err(PluginError::InvalidContract);
                }
                Ok(InstalledSkillFiles { id, files })
            })
            .collect::<Result<Vec<_>, PluginError>>()?;
        trust.verify_installed(&current.original_receipt, &current.acceptance)?;
        Ok(files)
    }

    pub fn set_package_skill_enabled(
        &self,
        package_id: &str,
        skill_id: &str,
        expected_revision: u64,
        enabled: bool,
        trust: &dyn ReleaseAuthority,
    ) -> Result<(), PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut stored = self.stored_records()?;
        if stored.revision != expected_revision {
            return Err(PluginError::RevisionConflict);
        }
        let record = stored
            .installations
            .iter_mut()
            .find_map(|entry| match entry {
                StoredInstallation::Package(record) if record.release.package_id == package_id => {
                    Some(record)
                }
                _ => None,
            })
            .ok_or(PluginError::UnsupportedOperation)?;
        Self::validate_package_record(record)?;
        trust.verify_installed(&record.original_receipt, &record.acceptance)?;
        if !record.skill_preferences.contains(skill_id) {
            if !super::types::valid_domain_id(skill_id) {
                return Err(PluginError::InvalidContract);
            }
            let directory = self.package_path(&record.release)?;
            self.verify_package_directory(&directory, record)?;
            let inventory_bytes = read_bounded(&directory.join("files.json"), MAX_INVENTORY_BYTES)?;
            if sha256(&inventory_bytes) != record.release.files_digest {
                return Err(PluginError::Tampered);
            }
            let inventory: FilesManifestV1 =
                serde_json::from_slice(&inventory_bytes).map_err(|_| PluginError::Tampered)?;
            let expected_path = format!("skills/{skill_id}/SKILL.md");
            if !inventory
                .files
                .iter()
                .any(|file| file.path == expected_path)
            {
                return Err(PluginError::InvalidContract);
            }
            let (skill, _) = crate::plugins::skill_files::inspected_skill(
                &directory.join("skills").join(skill_id),
            )
            .map_err(|_| PluginError::InvalidContract)?;
            if skill.id != skill_id {
                return Err(PluginError::InvalidContract);
            }
            record.skill_preferences.ensure_verified(skill_id);
        }
        if enabled {
            self.verify_package_directory(&self.package_path(&record.release)?, record)?;
        }
        trust.verify_installed(&record.original_receipt, &record.acceptance)?;
        if record.skill_preferences.is_enabled(skill_id) == enabled {
            return Ok(());
        }
        record.skill_preferences.set_enabled(skill_id, enabled);
        stored.revision = stored
            .revision
            .checked_add(1)
            .filter(|revision| *revision <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        self.save_stored_records(&stored)
    }

    pub(crate) fn set_package_enabled(
        &self,
        package_id: &str,
        expected_revision: u64,
        enabled: bool,
        trust: &dyn ReleaseAuthority,
    ) -> Result<(), PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut stored = self.stored_records()?;
        if stored.revision != expected_revision {
            return Err(PluginError::RevisionConflict);
        }
        let record = stored
            .installations
            .iter_mut()
            .find_map(|entry| match entry {
                StoredInstallation::Package(record) if record.release.package_id == package_id => {
                    Some(record)
                }
                _ => None,
            })
            .ok_or(PluginError::UnsupportedOperation)?;
        Self::validate_package_record(record)?;
        trust.verify_installed(&record.original_receipt, &record.acceptance)?;
        if enabled {
            self.verify_package_directory(&self.package_path(&record.release)?, record)?;
        }
        trust.verify_installed(&record.original_receipt, &record.acceptance)?;
        if record.enabled == enabled {
            return Ok(());
        }
        record.enabled = enabled;
        stored.revision = stored
            .revision
            .checked_add(1)
            .filter(|revision| *revision <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        self.save_stored_records(&stored)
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
            let raw = read_journal_value(&path)?;
            if raw.get("kind") == Some(&serde_json::json!("packageUninstall")) {
                let journal: PackageUninstallJournal =
                    serde_json::from_value(raw).map_err(|_| PluginError::Tampered)?;
                Self::validate_uninstall_journal(&journal)?;
                if path.file_stem().and_then(|value| value.to_str())
                    != Some(&journal.operation_id.to_string())
                {
                    return Err(PluginError::Tampered);
                }
                // No PublisherTrust or current Manager/native grant is available here.
                // Preserve the exact resumable cleanup fact; never replay destructive work.
                continue;
            }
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

    fn validate_uninstall_journal(journal: &PackageUninstallJournal) -> Result<(), PluginError> {
        if journal.kind != "packageUninstall"
            || journal.schema_version != 1
            || journal.operation_id.is_nil()
            || journal.expected_store_revision == 0
            || journal.expected_store_revision > super::types::MAX_REVISION
            || !valid_digest(&journal.committed_store_digest)
            || journal.inventory_bytes.len() as u64 > MAX_INVENTORY_BYTES
            || journal.schema_bytes.len() > 65536
            || canonical_bytes(&journal.record)?.len() as u64 > MAX_RECORD_BYTES
            || canonical_bytes(&journal.configuration)?.len() as u64 > MAX_RECORD_BYTES
        {
            return Err(PluginError::Tampered);
        }
        Self::validate_package_record(&journal.record)?;
        journal.configuration.validate()?;
        if journal.configuration.package_id != journal.record.release.package_id
            || sha256(&journal.inventory_bytes) != journal.record.release.files_digest
        {
            return Err(PluginError::Tampered);
        }
        let root =
            super::manifest::parse_plugin_manifest(journal.record.trusted_plugin_root.as_bytes())?;
        let native = root.native.as_ref().ok_or(PluginError::Tampered)?;
        let inventory: FilesManifestV1 =
            serde_json::from_slice(&journal.inventory_bytes).map_err(|_| PluginError::Tampered)?;
        if inventory.schema_version != 1 || inventory.files.len() > 20_000 {
            return Err(PluginError::Tampered);
        }
        let mut names = BTreeSet::new();
        let mut schema_entry = None;
        for entry in &inventory.files {
            safe_member_path(&entry.path)?;
            if !names.insert(entry.path.to_ascii_lowercase())
                || !valid_digest(&entry.sha256)
                || entry.byte_length > MAX_MEMBER
            {
                return Err(PluginError::Tampered);
            }
            if entry.path == native.configuration_schema_path {
                schema_entry = Some(entry);
            }
        }
        let entry = schema_entry.ok_or(PluginError::Tampered)?;
        if entry.byte_length != journal.schema_bytes.len() as u64
            || entry.sha256 != sha256(&journal.schema_bytes)
        {
            return Err(PluginError::Tampered);
        }
        let schema =
            serde_json::from_slice(&journal.schema_bytes).map_err(|_| PluginError::Tampered)?;
        super::manifest::derive_configuration_rules(&schema, &native.secret_slots)?;
        if let Some(request) = &journal.settlement {
            if journal.phase != PackageUninstallPhase::Uninstalled {
                return Err(PluginError::Tampered);
            }
            Self::validate_uninstall_settlement(journal, request)?;
        }
        if let Some(purge) = &journal.purge {
            if journal.settlement.is_none()
                || purge.expected_store_revision < journal.expected_store_revision
                || purge.expected_store_revision > super::types::MAX_REVISION
                || !valid_digest(&purge.original_store_digest)
                || !valid_digest(&purge.target_store_digest)
                || purge.slots.len() != journal.configuration.slots.len()
                || (purge.completed && purge.slots.iter().any(|p| *p != PurgeSlotProgress::Absent))
            {
                return Err(PluginError::Tampered);
            }
        }
        Ok(())
    }

    fn uninstall_path(&self, operation_id: Uuid) -> Result<PathBuf, PluginError> {
        if operation_id.is_nil() {
            return Err(PluginError::InvalidContract);
        }
        let journals = checked_existing_path(&self.root, Path::new("journals"))?;
        Ok(journals.join(format!("{operation_id}.json")))
    }

    fn read_uninstall_journal(
        &self,
        operation_id: Uuid,
        trust: &dyn ReleaseAuthority,
    ) -> Result<PackageUninstallJournal, PluginError> {
        let raw = read_journal_value(&self.uninstall_path(operation_id)?)?;
        let journal: PackageUninstallJournal =
            serde_json::from_value(raw).map_err(|_| PluginError::Tampered)?;
        if journal.operation_id != operation_id {
            return Err(PluginError::Tampered);
        }
        Self::validate_uninstall_journal(&journal)?;
        self.verify_package_history(&journal.record, trust)?;
        Ok(journal)
    }

    fn save_uninstall_journal(&self, journal: &PackageUninstallJournal) -> Result<(), PluginError> {
        Self::validate_uninstall_journal(journal)?;
        write_json_snapshot(
            &self.uninstall_path(journal.operation_id)?,
            journal,
            MAX_UNINSTALL_BYTES,
            MAX_UNINSTALL_LOG_BYTES,
        )
    }

    fn uninstall_configuration_matches(
        store: &InstallationsV2,
        journal: &PackageUninstallJournal,
    ) -> Result<bool, PluginError> {
        let current = store
            .configurations
            .iter()
            .find(|configuration| configuration.package_id == journal.record.release.package_id);
        let empty =
            super::configuration::ConfigurationRecord::empty(&journal.record.release.package_id);
        Ok(canonical_bytes(current.unwrap_or(&empty))? == canonical_bytes(&journal.configuration)?)
    }

    fn uninstall_store_matches(
        store: &InstallationsV2,
        journal: &PackageUninstallJournal,
    ) -> Result<bool, PluginError> {
        if store.revision != journal.expected_store_revision
            || !Self::uninstall_configuration_matches(store, journal)?
        {
            return Ok(false);
        }
        for item in &store.installations {
            if let StoredInstallation::Package(record) = item {
                if record.release.package_id == journal.record.release.package_id {
                    return Ok(
                        canonical_bytes(record.as_ref())? == canonical_bytes(&journal.record)?
                    );
                }
            }
        }
        Ok(false)
    }

    fn uninstall_target_store(
        store: &InstallationsV2,
        journal: &PackageUninstallJournal,
    ) -> Result<InstallationsV2, PluginError> {
        if !Self::uninstall_store_matches(store, journal)? {
            return Err(PluginError::RevisionConflict);
        }
        let mut target = store.clone();
        target.installations.retain(|item| {
            !matches!(item, StoredInstallation::Package(record)
                if record.release.package_id == journal.record.release.package_id)
        });
        target.revision = target
            .revision
            .checked_add(1)
            .filter(|revision| *revision <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        Ok(target)
    }

    fn observe_uninstalled_assets(
        &self,
        journal: &PackageUninstallJournal,
    ) -> Result<(), PluginError> {
        let packages = checked_existing_path(&self.root, Path::new("packages"))?;
        let destination = self.package_path(&journal.record.release)?;
        if destination.parent() != Some(packages.as_path()) {
            return Err(PluginError::UnsafeArchive);
        }
        match fs::symlink_metadata(destination) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
            Err(error) => Err(io_error(error)),
            Ok(_) => Err(PluginError::RevisionConflict),
        }
    }

    fn verify_remaining_uninstall_assets(
        directory: &Path,
        journal: &PackageUninstallJournal,
    ) -> Result<(), PluginError> {
        let inventory: FilesManifestV1 =
            serde_json::from_slice(&journal.inventory_bytes).map_err(|_| PluginError::Tampered)?;
        let files: BTreeMap<_, _> = inventory
            .files
            .iter()
            .map(|entry| (entry.path.as_str(), entry))
            .collect();
        let profile = ArtifactProfile::UnifiedPackage;
        fn walk(
            root: &Path,
            current: &Path,
            files: &BTreeMap<&str, &PackageFileV1>,
            profile: ArtifactProfile,
            journal: &PackageUninstallJournal,
        ) -> Result<(), PluginError> {
            no_reparse(current)?;
            for entry in fs::read_dir(current).map_err(io_error)? {
                let path = entry.map_err(io_error)?.path();
                no_reparse(&path)?;
                if path.is_dir() {
                    walk(root, &path, files, profile, journal)?;
                    continue;
                }
                if !path.is_file() {
                    return Err(PluginError::UnsafeArchive);
                }
                let relative = path
                    .strip_prefix(root)
                    .map_err(|_| PluginError::UnsafeArchive)?
                    .to_str()
                    .ok_or(PluginError::UnsafeArchive)?
                    .replace('\\', "/");
                if relative == profile.inventory_file() {
                    if read_bounded(&path, MAX_INVENTORY_BYTES)? != journal.inventory_bytes {
                        return Err(PluginError::Tampered);
                    }
                } else if relative == profile.manifest_file() {
                    let release: ReleaseManifestV1 =
                        serde_json::from_slice(&read_bounded(&path, 65536)?)
                            .map_err(|_| PluginError::Tampered)?;
                    if release != journal.record.release {
                        return Err(PluginError::Tampered);
                    }
                } else {
                    let expected = files.get(relative.as_str()).ok_or(PluginError::Tampered)?;
                    let (length, digest) = file_digest(&path, expected.byte_length)?;
                    if length != expected.byte_length || digest != expected.sha256 {
                        return Err(PluginError::Tampered);
                    }
                }
            }
            Ok(())
        }
        // Missing previously removed files are allowed; every remaining byte still needs
        // signed ownership. A retry cannot authorize new files added after preparation.
        walk(directory, directory, &files, profile, journal)
    }

    /// Captures signed cleanup authority while all package bytes still exist.
    /// Manager owns dependency/native coordination before invoking commit.
    pub fn prepare_package_uninstall(
        &self,
        package_id: &str,
        expected_store_revision: u64,
        operation_id: Uuid,
        trust: &dyn ReleaseAuthority,
    ) -> Result<PackageUninstallJournal, PluginError> {
        if !super::types::valid_domain_id(package_id) {
            return Err(PluginError::InvalidContract);
        }
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let path = self.uninstall_path(operation_id)?;
        let store = self.stored_records()?;
        if path.try_exists().map_err(io_error)?
            || path
                .with_extension("jsonl")
                .try_exists()
                .map_err(io_error)?
        {
            let journal = self.read_uninstall_journal(operation_id, trust)?;
            if journal.record.release.package_id != package_id
                || expected_store_revision != journal.expected_store_revision
                || !Self::uninstall_store_matches(&store, &journal)?
            {
                return Err(PluginError::RevisionConflict);
            }
            return Ok(journal);
        }
        if store.revision != expected_store_revision {
            return Err(PluginError::RevisionConflict);
        }
        let record = store
            .installations
            .iter()
            .find_map(|item| match item {
                StoredInstallation::Package(record) if record.release.package_id == package_id => {
                    Some(record.as_ref())
                }
                _ => None,
            })
            .ok_or(PluginError::InvalidContract)?
            .clone();
        self.verify_package_record(&record, trust)?;
        let directory = self.package_path(&record.release)?;
        let manifest =
            super::manifest::parse_plugin_manifest(record.trusted_plugin_root.as_bytes())?;
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        let configuration = store
            .configurations
            .iter()
            .find(|record| record.package_id == package_id)
            .cloned()
            .unwrap_or_else(|| super::configuration::ConfigurationRecord::empty(package_id));
        configuration.credential_bundle_revision()?;
        let mut journal = PackageUninstallJournal {
            kind: "packageUninstall".into(),
            schema_version: 1,
            operation_id,
            phase: PackageUninstallPhase::Prepared,
            record: record.clone(),
            configuration,
            expected_store_revision,
            committed_store_digest: sha256(b"pending"),
            inventory_bytes: read_bounded(
                &checked_existing_path(
                    &directory,
                    Path::new(ArtifactProfile::UnifiedPackage.inventory_file()),
                )?,
                MAX_INVENTORY_BYTES,
            )?,
            schema_bytes: read_bounded(
                &checked_existing_path(
                    &directory,
                    &safe_member_path(&native.configuration_schema_path)?,
                )?,
                65536,
            )?,
            settlement: None,
            purge: None,
        };
        let target = Self::uninstall_target_store(&store, &journal)?;
        journal.committed_store_digest = sha256(&canonical_bytes(&target)?);
        self.save_uninstall_journal(&journal)?;
        Ok(journal)
    }

    /// Reconcile only the native-loading projection produced by this removal's
    /// peer teardown. The original request identity remains immutable in OperationStore.
    /// Every other byte of the prepared target Store/configuration must match.
    pub(crate) fn reconcile_uninstall_native_observation(
        &self,
        operation_id: Uuid,
        original_revision: u64,
        trust: &dyn ReleaseAuthority,
    ) -> Result<PackageUninstallJournal, PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let journal = self.read_uninstall_journal(operation_id, trust)?;
        if !matches!(
            journal.phase,
            PackageUninstallPhase::Prepared | PackageUninstallPhase::RemovingAssets
        ) {
            return Ok(journal);
        }
        let original_store_revision = journal.expected_store_revision;
        let journal = Self::checked_uninstall_native_observation(
            journal,
            &self.stored_records()?,
            original_revision,
        )?;
        if journal.expected_store_revision != original_store_revision {
            // A changed native projection requires intact signed assets. An
            // unchanged original transaction may already have removed files:
            // its retained grant continues through remaining-asset validation.
            if journal.phase == PackageUninstallPhase::RemovingAssets {
                self.verify_package_record(&journal.record, trust)?;
            }
            self.save_uninstall_journal(&journal)?;
        }
        Ok(journal)
    }

    /// Read-only eligibility before asking the CURRENT Agent for new authority.
    /// A retained journal alone is never a maintenance grant.
    pub(crate) fn inspect_intact_uninstall_retry(
        &self,
        package_id: &str,
        operation_id: Uuid,
        original_revision: u64,
        archive_digest: &str,
        trust: &dyn ReleaseAuthority,
    ) -> Result<(), PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let journal = self.read_uninstall_journal(operation_id, trust)?;
        if !matches!(
            journal.phase,
            PackageUninstallPhase::Prepared | PackageUninstallPhase::RemovingAssets
        ) {
            return Err(PluginError::ResultUnknown);
        }
        if journal.record.release.package_id != package_id
            || journal.record.archive_digest != archive_digest
        {
            return Err(PluginError::RevisionConflict);
        }
        let journal = Self::checked_uninstall_native_observation(
            journal,
            &self.stored_records()?,
            original_revision,
        )?;
        // Even if the phase advanced before a path/I/O guard refused removal,
        // reacquiring authority requires the COMPLETE signed package. Partial
        // removal cannot be inferred safe from a retained journal.
        self.verify_package_record(&journal.record, trust)
    }

    fn checked_uninstall_native_observation(
        mut journal: PackageUninstallJournal,
        store: &InstallationsV2,
        original_revision: u64,
    ) -> Result<PackageUninstallJournal, PluginError> {
        let next_revision = original_revision
            .checked_add(1)
            .ok_or(PluginError::RevisionConflict)?;
        if journal.expected_store_revision != original_revision
            && journal.expected_store_revision != next_revision
        {
            return Err(PluginError::RevisionConflict);
        }
        if Self::uninstall_store_matches(store, &journal)? {
            return Ok(journal);
        }
        if journal.expected_store_revision != original_revision
            || store.revision != next_revision
            || journal.record.native_activation != NativeActivationStateV2::Active
        {
            return Err(PluginError::RevisionConflict);
        }
        let mut normalized = store.clone();
        normalized.revision = original_revision;
        let current = normalized
            .installations
            .iter_mut()
            .find_map(|item| match item {
                StoredInstallation::Package(record)
                    if record.connector_instance_id == journal.record.connector_instance_id =>
                {
                    Some(record)
                }
                _ => None,
            })
            .ok_or(PluginError::RevisionConflict)?;
        if current.native_activation != NativeActivationStateV2::PendingStart {
            return Err(PluginError::RevisionConflict);
        }
        let observed = current.as_ref().clone();
        current.native_activation = NativeActivationStateV2::Active;
        // Also binds all OTHER installations/configurations, not only this plugin.
        let target = Self::uninstall_target_store(&normalized, &journal)?;
        if sha256(&canonical_bytes(&target)?) != journal.committed_store_digest {
            return Err(PluginError::RevisionConflict);
        }
        journal.record = observed;
        journal.expected_store_revision = store.revision;
        journal.committed_store_digest = sha256(&canonical_bytes(&Self::uninstall_target_store(
            store, &journal,
        )?)?);
        Ok(journal)
    }

    /// Trusted Manager calls this only after native removal/absence and execution drain
    /// have been observed under its current maintenance grant. Recovery never calls it.
    pub fn commit_package_uninstall(
        &self,
        operation_id: Uuid,
        expected_store_revision: u64,
        trust: &dyn ReleaseAuthority,
    ) -> Result<PackageUninstallJournal, PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut journal = self.read_uninstall_journal(operation_id, trust)?;
        if journal.expected_store_revision != expected_store_revision {
            return Err(PluginError::RevisionConflict);
        }
        let store = self.stored_records()?;
        // Exact target digest closes the store-commit/terminal-journal crash window.
        // The revision inside that digest prevents an identical later reinstall matching.
        if sha256(&canonical_bytes(&store)?) == journal.committed_store_digest {
            if !Self::uninstall_configuration_matches(&store, &journal)? {
                return Err(PluginError::RevisionConflict);
            }
            self.observe_uninstalled_assets(&journal)?;
            if journal.phase == PackageUninstallPhase::Uninstalled {
                return Ok(journal);
            }
            if journal.phase != PackageUninstallPhase::AssetsRemoved {
                return Err(PluginError::RevisionConflict);
            }
            journal.expected_store_revision = store.revision;
            journal.phase = PackageUninstallPhase::Uninstalled;
            self.save_uninstall_journal(&journal)?;
            return Ok(journal);
        }
        let target = Self::uninstall_target_store(&store, &journal)?;
        if sha256(&canonical_bytes(&target)?) != journal.committed_store_digest {
            return Err(PluginError::RevisionConflict);
        }
        if journal.phase == PackageUninstallPhase::Uninstalled {
            return Err(PluginError::RevisionConflict);
        }
        let destination = self.package_path(&journal.record.release)?;
        let packages = checked_existing_path(&self.root, Path::new("packages"))?;
        if destination.parent() != Some(packages.as_path()) {
            return Err(PluginError::UnsafeArchive);
        }
        if journal.phase == PackageUninstallPhase::Prepared {
            // No mutation was authorized before this point: first entry still requires intact assets.
            self.verify_package_record(&journal.record, trust)?;
            journal.phase = PackageUninstallPhase::RemovingAssets;
            self.save_uninstall_journal(&journal)?;
        }
        // Inspect symlink_metadata rather than exists(), which follows dangling symlinks.
        match fs::symlink_metadata(&destination) {
            Ok(_) => {
                checked_child_path(&self.root, &destination)?;
                ensure_no_reparse_tree(&destination)?;
                Self::verify_remaining_uninstall_assets(&destination, &journal)?;
                let canonical_packages = packages.canonicalize().map_err(io_error)?;
                let canonical_destination = destination.canonicalize().map_err(io_error)?;
                if canonical_destination.parent() != Some(canonical_packages.as_path())
                    || !canonical_packages.starts_with(&self.root)
                    || canonical_packages == self.root
                    || !destination.is_dir()
                {
                    return Err(PluginError::UnsafeArchive);
                }
                // Reject references from any other current installation before removing the tree.
                for item in &store.installations {
                    let (release, connector) = match item {
                        StoredInstallation::Legacy(record) => {
                            (&record.release, &record.connector_instance_id)
                        }
                        StoredInstallation::Package(record) => {
                            (&record.release, &record.connector_instance_id)
                        }
                    };
                    if self.package_path(release)? == destination
                        && connector != &journal.record.connector_instance_id
                    {
                        return Err(PluginError::RevisionConflict);
                    }
                }
                if !Self::uninstall_store_matches(&self.stored_records()?, &journal)? {
                    return Err(PluginError::RevisionConflict);
                }
                fs::remove_dir_all(&canonical_destination).map_err(io_error)?;
            }
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(io_error(error)),
        }
        self.observe_uninstalled_assets(&journal)?;
        if journal.phase != PackageUninstallPhase::AssetsRemoved {
            journal.phase = PackageUninstallPhase::AssetsRemoved;
            self.save_uninstall_journal(&journal)?;
        }
        if !Self::uninstall_store_matches(&self.stored_records()?, &journal)? {
            return Err(PluginError::RevisionConflict);
        }
        self.save_stored_records(&target)?;
        journal.expected_store_revision = target.revision;
        journal.phase = PackageUninstallPhase::Uninstalled;
        self.save_uninstall_journal(&journal)?;
        Ok(journal)
    }

    pub fn acknowledge_package_uninstall(
        &self,
        operation_id: Uuid,
        request: &super::agent_contract_generated::MaintenanceRequestV1,
        checked_finish_decision: &super::agent_contract_generated::MaintenanceDecisionV1,
        trust: &dyn ReleaseAuthority,
    ) -> Result<PackageUninstallJournal, PluginError> {
        // Trusted Manager supplies the actual complete-maintenance ACK after absence publication.
        // A begin grant has the same wire shape and is not itself proof of settlement.
        let request = super::secrets::checked_maintenance(request, checked_finish_decision)?;
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut journal = self.read_uninstall_journal(operation_id, trust)?;
        Self::validate_uninstall_settlement(&journal, &request)?;
        if journal.phase != PackageUninstallPhase::Uninstalled {
            return Err(PluginError::RevisionConflict);
        }
        self.observe_uninstalled_assets(&journal)?;
        let store = self.stored_records()?;
        if sha256(&canonical_bytes(&store)?) != journal.committed_store_digest
            || !Self::uninstall_configuration_matches(&store, &journal)?
        {
            return Err(PluginError::RevisionConflict);
        }
        if let Some(previous) = &journal.settlement {
            if previous != &request {
                return Err(PluginError::RevisionConflict);
            }
        } else {
            journal.settlement = Some(request);
            self.save_uninstall_journal(&journal)?;
        }
        Ok(journal)
    }

    pub fn purge_retained_package(
        &self,
        operation_id: Uuid,
        expected_store_revision: u64,
        trust: &dyn ReleaseAuthority,
        native_store: &dyn super::secrets::PluginSecretStore,
    ) -> Result<PackageUninstallJournal, PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut journal = self.read_uninstall_journal(operation_id, trust)?;
        if !journal.maintenance_acknowledged()
            || journal.phase != PackageUninstallPhase::Uninstalled
        {
            return Err(PluginError::AttachmentRejected);
        }
        self.observe_uninstalled_assets(&journal)?;
        let store = self.stored_records()?;
        // Never use an old journal to address an installed connector, even after exact reinstall.
        for item in &store.installations {
            let (release, connector) = match item {
                StoredInstallation::Legacy(r) => (&r.release, &r.connector_instance_id),
                StoredInstallation::Package(r) => (&r.release, &r.connector_instance_id),
            };
            if release.package_id == journal.record.release.package_id
                || connector == &journal.record.connector_instance_id
            {
                return Err(PluginError::RevisionConflict);
            }
        }
        let digest = sha256(&canonical_bytes(&store)?);
        if let Some(progress) = &journal.purge {
            if expected_store_revision != progress.expected_store_revision {
                return Err(PluginError::RevisionConflict);
            }
            if digest == progress.target_store_digest {
                if progress
                    .slots
                    .iter()
                    .any(|p| *p != PurgeSlotProgress::Absent)
                {
                    return Err(PluginError::Tampered);
                }
                if !progress.completed {
                    journal.purge.as_mut().unwrap().completed = true;
                    self.save_uninstall_journal(&journal)?;
                }
                return Ok(journal);
            }
            if progress.completed || digest != progress.original_store_digest {
                return Err(PluginError::RevisionConflict);
            }
        } else if store.revision != expected_store_revision
            || store.revision < journal.expected_store_revision
        {
            return Err(PluginError::RevisionConflict);
        }
        if !Self::uninstall_configuration_matches(&store, &journal)? {
            return Err(PluginError::RevisionConflict);
        }
        let manifest =
            super::manifest::parse_plugin_manifest(journal.record.trusted_plugin_root.as_bytes())?;
        let native = manifest.native.as_ref().ok_or(PluginError::Tampered)?;
        let mut references = BTreeSet::new();
        for slot in &journal.configuration.slots {
            slot.validate(
                &journal.configuration.source_identity,
                &journal.record.release.package_id,
            )?;
            if !native
                .secret_slots
                .iter()
                .any(|s| s.field_id == slot.field_id)
                || !references.insert(canonical_bytes(&slot.reference)?)
                || store
                    .configurations
                    .iter()
                    .filter(|c| c.package_id != journal.configuration.package_id)
                    .flat_map(|c| &c.slots)
                    .any(|other| {
                        canonical_bytes(&other.reference).ok()
                            == canonical_bytes(&slot.reference).ok()
                    })
            {
                return Err(PluginError::Tampered);
            }
        }
        let mut target = store.clone();
        target
            .configurations
            .retain(|c| c.package_id != journal.configuration.package_id);
        target.revision = target
            .revision
            .checked_add(1)
            .filter(|r| *r <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        if journal.purge.is_none() {
            journal.purge = Some(RetainedPurgeProgress {
                expected_store_revision,
                original_store_digest: digest,
                target_store_digest: sha256(&canonical_bytes(&target)?),
                slots: vec![PurgeSlotProgress::Pending; journal.configuration.slots.len()],
                completed: false,
            });
            self.save_uninstall_journal(&journal)?;
        }
        for index in 0..journal.configuration.slots.len() {
            if sha256(&canonical_bytes(&self.stored_records()?)?)
                != journal.purge.as_ref().unwrap().original_store_digest
            {
                return Err(PluginError::RevisionConflict);
            }
            let state = journal.purge.as_ref().unwrap().slots[index];
            let reference = journal.configuration.slots[index].reference.clone();
            let present = super::secrets::read_reference(native_store, &reference)
                .map_err(|_| PluginError::SecretStateUnknown)?
                .is_some();
            if state == PurgeSlotProgress::Absent && present {
                return Err(PluginError::SecretStateUnknown);
            }
            if state != PurgeSlotProgress::Absent && present {
                journal.purge.as_mut().unwrap().slots[index] = PurgeSlotProgress::Intent;
                self.save_uninstall_journal(&journal)?;
                super::secrets::delete_reference(native_store, &reference)
                    .map_err(|_| PluginError::SecretStateUnknown)?;
            }
            // Each explicit call may retry this idempotent native delete once after exact CAS.
            if super::secrets::read_reference(native_store, &reference)
                .map_err(|_| PluginError::SecretStateUnknown)?
                .is_some()
            {
                return Err(PluginError::SecretStateUnknown);
            }
            if state != PurgeSlotProgress::Absent {
                journal.purge.as_mut().unwrap().slots[index] = PurgeSlotProgress::Absent;
                self.save_uninstall_journal(&journal)?;
            }
        }
        if sha256(&canonical_bytes(&self.stored_records()?)?)
            != journal.purge.as_ref().unwrap().original_store_digest
        {
            return Err(PluginError::RevisionConflict);
        }
        self.save_stored_records(&target)?;
        journal.purge.as_mut().unwrap().completed = true;
        self.save_uninstall_journal(&journal)?;
        Ok(journal)
    }

    /// Returns retained cleanup authority without treating it as an installed package.
    pub fn retained_package_uninstall(
        &self,
        package_id: &str,
        trust: &dyn ReleaseAuthority,
    ) -> Result<Option<PackageUninstallJournal>, PluginError> {
        if !super::types::valid_domain_id(package_id) {
            return Err(PluginError::InvalidContract);
        }
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        let journals = checked_existing_path(&self.root, Path::new("journals"))?;
        let mut retained: Option<PackageUninstallJournal> = None;
        for path in journal_paths(&journals)? {
            let raw = read_journal_value(&path)?;
            if raw.get("kind") != Some(&serde_json::json!("packageUninstall")) {
                continue;
            }
            let candidate: PackageUninstallJournal =
                serde_json::from_value(raw).map_err(|_| PluginError::Tampered)?;
            Self::validate_uninstall_journal(&candidate)?;
            if path.file_stem().and_then(|value| value.to_str())
                != Some(&candidate.operation_id.to_string())
            {
                return Err(PluginError::Tampered);
            }
            if candidate.record.release.package_id != package_id {
                continue;
            }
            self.verify_package_history(&candidate.record, trust)?;
            if retained
                .as_ref()
                .is_none_or(|old| candidate.expected_store_revision > old.expected_store_revision)
            {
                retained = Some(candidate);
            } else if retained
                .as_ref()
                .is_some_and(|old| candidate.expected_store_revision == old.expected_store_revision)
            {
                return Err(PluginError::RevisionConflict);
            }
        }
        Ok(retained)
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
        self.verify_directory_with_profile(
            directory,
            release,
            ArtifactProfile::for_release(release),
        )
    }

    fn verify_directory_with_profile(
        &self,
        directory: &Path,
        release: &ReleaseManifestV1,
        profile: ArtifactProfile,
    ) -> Result<(), PluginError> {
        #[cfg(test)]
        self.inventory_scans.fetch_add(1, Ordering::Relaxed);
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
        let inventory = read_bounded(
            &directory.join(profile.inventory_file()),
            MAX_INVENTORY_BYTES,
        )?;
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
        }
        verify_inventory_files(directory, &manifest.files)?;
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
            ArtifactProfile::UnifiedPackage | ArtifactProfile::ConnectorOnly => "tool-preview.json",
            ArtifactProfile::ConnectorWithNative => "contracts/tool-catalog.json",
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
        if matches!(
            profile,
            ArtifactProfile::UnifiedPackage | ArtifactProfile::ConnectorOnly
        ) {
            if !expected.contains("configuration.schema.json")
                || ((profile == ArtifactProfile::ConnectorOnly || release.native.is_none())
                    && !expected.contains("NOTICES.txt"))
            {
                return Err(PluginError::Tampered);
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
        if let Some(native) = release.native.as_ref() {
            let build_identity_file = if release.startup_envelope_version >= 3 {
                "contracts/connector-build.json"
            } else {
                // Immutable published packages used this filename before startup v3.
                "contracts/provider-build.json"
            };
            for required in [
                native.relative_path.as_str(),
                "contracts/protocol.json",
                build_identity_file,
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
                    &directory.join(build_identity_file),
                    MAX_MEMBER,
                )?) != release.connector_build_id
            {
                return Err(PluginError::Tampered);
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
            let raw = read_journal_value(&path)?;
            if raw.get("kind") == Some(&serde_json::json!("packageUninstall")) {
                let mut journal: PackageUninstallJournal =
                    serde_json::from_value(raw).map_err(|_| PluginError::Tampered)?;
                let migrated = migrate_legacy_uninstall_settlement_build_identity(
                    &mut journal.settlement,
                    journal.record.release.startup_envelope_version,
                    &journal.record.release.connector_build_id,
                )?;
                Self::validate_uninstall_journal(&journal)?;
                if migrated {
                    // Migrate the durable Host-owned receipt once, so every later
                    // recovery reads only the canonical connector field.
                    self.save_uninstall_journal(&journal)?;
                }
                if path.file_stem().and_then(|value| value.to_str())
                    != Some(&journal.operation_id.to_string())
                {
                    return Err(PluginError::Tampered);
                }
                // No PublisherTrust or current Manager/native grant is available here.
                // Preserve the exact resumable cleanup fact; never replay destructive work.
                continue;
            }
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

#[cfg(test)]
mod installation_history_tests {
    use super::*;

    #[test]
    fn legacy_uninstall_settlement_build_identity_is_migrated_once() {
        let build_id = format!("sha256:{}", "a".repeat(64));
        let mut settlement = Some(serde_json::json!({
            "operationId": Uuid::new_v4().to_string(),
            "action": "uninstall",
            "resource": {"providerBuildId": build_id}
        }));

        let migrated = migrate_legacy_uninstall_settlement_build_identity(
            &mut settlement,
            2,
            "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        )
        .unwrap();

        assert!(migrated);
        let resource = &settlement.unwrap()["resource"];
        assert_eq!(
            resource["connectorBuildId"],
            "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        );
        assert!(resource.get("providerBuildId").is_none());
    }

    #[test]
    fn current_uninstall_settlement_build_identity_needs_no_migration() {
        let build_id = format!("sha256:{}", "a".repeat(64));
        let mut settlement = Some(serde_json::json!({
            "resource": {"connectorBuildId": build_id}
        }));

        assert!(!migrate_legacy_uninstall_settlement_build_identity(
            &mut settlement,
            3,
            "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        )
        .unwrap());
        assert_eq!(
            settlement.unwrap()["resource"]["connectorBuildId"],
            "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        );
    }

    #[test]
    fn legacy_uninstall_settlement_migration_rejects_ambiguous_or_new_protocol_fields() {
        let build_id = format!("sha256:{}", "a".repeat(64));
        for (protocol, resource) in [
            (
                2,
                serde_json::json!({"providerBuildId":build_id,"connectorBuildId":build_id}),
            ),
            (3, serde_json::json!({"providerBuildId":build_id})),
        ] {
            let mut settlement = Some(serde_json::json!({"resource":resource}));
            assert_eq!(
                migrate_legacy_uninstall_settlement_build_identity(
                    &mut settlement,
                    protocol,
                    "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                ),
                Err(PluginError::Tampered),
            );
        }
    }

    #[test]
    fn recovery_persists_legacy_uninstall_settlement_in_connector_format_once() {
        let directory = tempfile::tempdir().unwrap();
        let installer = Installer::open(directory.path()).unwrap();
        let (verified, bytes, root, trust, _) =
            crate::plugins::manager::generic_transaction_fixtures::signed_package(
                false,
                false,
                "fixture-engineering",
                true,
                "0.1.0",
            );
        let record = installer
            .install_package(
                &verified,
                &bytes,
                &PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "8".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        installer
            .save_configuration(
                "fixture-engineering",
                installer.records().unwrap().revision,
                0,
                &serde_json::json!({"type":"object","additionalProperties":false,"properties":{}}),
                serde_json::json!({}),
            )
            .unwrap();
        let operation_id = Uuid::new_v4();
        let prepared = installer
            .prepare_package_uninstall(
                "fixture-engineering",
                installer.records().unwrap().revision,
                operation_id,
                &trust,
            )
            .unwrap();
        installer
            .commit_package_uninstall(operation_id, prepared.expected_store_revision(), &trust)
            .unwrap();

        let journal_path = installer.uninstall_path(operation_id).unwrap();
        let mut journal = installer
            .read_uninstall_journal(operation_id, &trust)
            .unwrap();
        journal.phase = PackageUninstallPhase::Uninstalled;
        let mut manifest: serde_json::Value =
            serde_json::from_str(&journal.record.trusted_plugin_root).unwrap();
        manifest["extensions"]["io.github.xiaoyugan666.native"]["startupEnvelopeVersion"] =
            serde_json::json!(2);
        let manifest_bytes = serde_json::to_vec(&manifest).unwrap();
        journal.record.trusted_plugin_root = String::from_utf8(manifest_bytes.clone()).unwrap();

        let mut release = serde_json::to_value(&journal.record.release).unwrap();
        release["startupEnvelopeVersion"] = serde_json::json!(2);
        journal.record.release = serde_json::from_value(release).unwrap();
        let mut receipt = serde_json::to_value(&journal.record.original_receipt).unwrap();
        receipt["release"]["startupEnvelopeVersion"] = serde_json::json!(2);
        journal.record.original_receipt = serde_json::from_value(receipt).unwrap();
        let mut acceptance = serde_json::to_value(&journal.record.acceptance).unwrap();
        acceptance["startupEnvelopeVersion"] = serde_json::json!(2);
        acceptance["pluginRootDigest"] = serde_json::json!(sha256(&manifest_bytes));
        acceptance["receiptSha256"] = serde_json::json!(sha256(
            &journal.record.original_receipt.receipt_bytes().unwrap()
        ));
        journal.record.acceptance = serde_json::from_value(acceptance).unwrap();
        let configuration = journal.configuration();
        let resource = serde_json::json!({
            "identity":{"sourceIdentity":configuration.source_identity,"packageId":"fixture-engineering"},
            "pluginVersion":"0.1.0",
            "artifactVariantId":record.release.artifact_variant_id,
            "providerBuildId":record.release.connector_build_id,
            "toolCatalogDigest":record.release.tool_catalog_digest,
            "configurationRevision":configuration.revision,
            "resourceRevision":configuration.effective_resource_revision,
            "secretRevision":configuration.credential_bundle_revision().unwrap()
        });
        journal.settlement = Some(serde_json::json!({
            "operationId":operation_id.to_string(),
            "action":"uninstall",
            "expectedRevision":installer.records().unwrap().revision,
            "resource":resource
        }));
        write_json_snapshot(
            &journal_path,
            &journal,
            MAX_UNINSTALL_BYTES,
            MAX_UNINSTALL_LOG_BYTES,
        )
        .unwrap();

        installer.recover().unwrap();

        let migrated: PackageUninstallJournal =
            read_json_state(&journal_path, MAX_UNINSTALL_BYTES, MAX_UNINSTALL_LOG_BYTES)
                .unwrap()
                .unwrap();
        let resource = &migrated.settlement.unwrap()["resource"];
        assert_eq!(
            resource["connectorBuildId"],
            record.release.connector_build_id
        );
        assert!(resource.get("providerBuildId").is_none());
        let migrated_bytes = fs::read(journal_path.with_extension("jsonl")).unwrap();

        installer.recover().unwrap();

        assert_eq!(
            fs::read(journal_path.with_extension("jsonl")).unwrap(),
            migrated_bytes,
            "a second recovery must not repeat the migration"
        );
    }

    #[test]
    fn signed_package_without_prior_skill_choices_can_disable_verified_skill() {
        let directory = tempfile::tempdir().unwrap();
        let installer = Installer::open(directory.path()).unwrap();
        let (verified, bytes, root, trust, _) =
            crate::plugins::manager::generic_transaction_fixtures::signed_package(
                false,
                false,
                "fixture-engineering",
                false,
                "0.1.0",
            );
        installer
            .install_package(
                &verified,
                &bytes,
                &PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "4".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let mut stored = installer.stored_records().unwrap();
        if let StoredInstallation::Package(record) = &mut stored.installations[0] {
            record.skill_preferences = Default::default();
        } else {
            panic!("expected package record");
        }
        stored.revision += 1;
        installer.save_stored_records(&stored).unwrap();
        installer
            .set_package_skill_enabled(
                "fixture-engineering",
                "fixture",
                stored.revision,
                false,
                &trust,
            )
            .unwrap();
        assert!(!installer.package_records().unwrap()[0]
            .skill_preferences
            .is_enabled("fixture"));
    }

    fn append_history(installer: &Installer, revision: u64) {
        write_json_snapshot(
            &installer.root.join("installations.json"),
            &InstallationsV2 {
                schema_version: 2,
                revision,
                installations: Vec::new(),
                configurations: Vec::new(),
            },
            MAX_RECORD_BYTES,
            MAX_RECORD_LOG_BYTES,
        )
        .unwrap();
    }

    #[test]
    fn installation_history_reads_only_the_unique_verified_revision() {
        let directory = tempfile::tempdir().unwrap();
        let installer = Installer::open(directory.path()).unwrap();
        append_history(&installer, 44);
        append_history(&installer, 45);
        let path = installer.root.join("installations.jsonl");
        let before = fs::read(&path).unwrap();
        let previous = installer.stored_records_at_revision(44).unwrap().unwrap();
        assert_eq!(previous.revision, 44);
        assert_eq!(installer.records().unwrap().revision, 45);
        assert!(installer.stored_records_at_revision(46).unwrap().is_none());
        assert_eq!(fs::read(&path).unwrap(), before);
    }

    #[test]
    fn installation_history_rejects_ambiguous_or_invalid_revision_chains() {
        for revisions in [[44, 44, 45], [44, 43, 45], [44, 0, 45]] {
            let directory = tempfile::tempdir().unwrap();
            let installer = Installer::open(directory.path()).unwrap();
            for revision in revisions {
                append_history(&installer, revision);
            }
            let path = installer.root.join("installations.jsonl");
            let before = fs::read(&path).unwrap();
            assert!(matches!(
                installer.stored_records_at_revision(44),
                Err(PluginError::Tampered)
            ));
            assert_eq!(fs::read(&path).unwrap(), before);
        }
    }
}
