//! Package-neutral immutable artifact installation and recovery journal.

use std::{
    collections::BTreeSet,
    fs::{self, File, OpenOptions},
    io::Read,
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
use zip::ZipArchive;

use super::{
    snapshot::{append_json_snapshot, read_json_snapshot},
    trust::{canonical_bytes, encode_digest, sha256, VerifiedRelease},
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
        let path = self.root.join("installations.json");
        let records = read_json_state(&path, MAX_RECORD_BYTES, MAX_RECORD_LOG_BYTES)?
            .unwrap_or_else(|| InstallationsV1 {
                schema_version: 1,
                revision: 1,
                installations: vec![],
            });
        let mut ids = BTreeSet::new();
        if records.schema_version != 1
            || records.revision == 0
            || records.revision > super::types::MAX_REVISION
            || records.installations.len() > 64
        {
            return Err(PluginError::Tampered);
        }
        for record in &records.installations {
            record.release.validate()?;
            if !valid_connector_id(&record.connector_instance_id)
                || !ids.insert(&record.connector_instance_id)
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
        }
        Ok(records)
    }

    fn save_records(&self, records: &InstallationsV1) -> Result<(), PluginError> {
        write_json_snapshot(
            &self.root.join("installations.json"),
            records,
            MAX_RECORD_BYTES,
            MAX_RECORD_LOG_BYTES,
        )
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
        release.validate()?;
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
        if ReleaseManifestV1::decode(&read_bounded(
            &directory.join(profile.manifest_file()),
            65536,
        )?)? != *release
        {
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
        let preview: serde_json::Value = serde_json::from_slice(&read_bounded(
            &directory.join(catalog_file),
            4 * 1024 * 1024,
        )?)
        .map_err(|_| PluginError::Tampered)?;
        if preview.get("normalizationVersion") != Some(&serde_json::json!(1))
            || !preview
                .get("tools")
                .is_some_and(serde_json::Value::is_array)
            || sha256(&canonical_bytes(&preview)?) != release.tool_catalog_digest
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
