//! Explicit debug-only candidate source. Never production publisher authority.
//!
//! No environment, IPC path or URL can select this source. Original ZIP and
//! Manifest bytes are immutable; only local acceptance receipts are re-signed.
use super::host::{
    catalog::SignedReleaseV1,
    download::ProgressCallback,
    marketplace::{
        marketplace_signing_bytes, safe_view_path, MarketplaceClient, OfficialSourceV1,
        SharedMarketplace, MARKET_PATH, OFFICIAL_REPOSITORY, SNAPSHOT_PATH,
    },
    trust::{
        canonical_bytes, encode_digest, sha256, PublisherScope, PublisherTrust, VerifiedRelease,
    },
    types::{
        PluginError, SignedMarketplaceV1, StableViewFileV1, StableViewInventoryV1, MAX_REVISION,
    },
};
use ed25519_dalek::{Signer, SigningKey};
use serde::Deserialize;
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs::File,
    io::{Cursor, Read},
    path::{Path, PathBuf},
    sync::atomic::{AtomicBool, Ordering},
    time::{SystemTime, UNIX_EPOCH},
};

pub(crate) fn native_credential_backing(
) -> Result<std::sync::Arc<dyn super::host::secrets::PluginSecretStore>, PluginError> {
    #[cfg(windows)]
    {
        Ok(std::sync::Arc::new(
            super::dlubal_rfem::secrets::WindowsCredentialStore::new()?,
        ))
    }
    #[cfg(not(windows))]
    {
        Err(PluginError::SecretStoreUnavailable)
    }
}
fn verify_fixture_ancestors(workspace: &Path, root: &Path) -> Result<(), PluginError> {
    if !workspace.is_absolute() || !no_reparse(workspace)?.is_dir() {
        return Err(PluginError::UnsafeArchive);
    }
    let relative = root
        .strip_prefix(workspace)
        .map_err(|_| PluginError::UnsafeArchive)?;
    let mut current = workspace.to_owned();
    for component in relative.components() {
        let std::path::Component::Normal(name) = component else {
            return Err(PluginError::UnsafeArchive);
        };
        current.push(name);
        if !no_reparse(&current)?.is_dir() {
            return Err(PluginError::UnsafeArchive);
        }
    }
    Ok(())
}

// Physical targets in the backing store must be isolated as well as files.
struct AcceptanceCredentialStore(
    std::sync::Arc<dyn super::host::secrets::PluginSecretStore>,
    FixtureStateProfile,
);
impl AcceptanceCredentialStore {
    fn target(&self, connector: bool, id: &str) -> Result<String, PluginError> {
        let valid = if connector {
            super::host::types::valid_connector_id(id)
        } else {
            super::host::secrets::valid_slot_target(id)
        };
        if !valid {
            return Err(PluginError::InvalidContract);
        }
        let kind = if connector {
            "connector"
        } else {
            "stable-slot"
        };
        let digest = sha256(&canonical_bytes(&serde_json::json!([
            match self.1 {
                FixtureStateProfile::Original => "plugin-acceptance-v1",
                FixtureStateProfile::NativeDispatchV2 => "plugin-acceptance-native-dispatch-v2",
                FixtureStateProfile::NativeRetirementV3 => "plugin-acceptance-native-retirement-v3",
            },
            kind,
            id
        ]))?);
        Ok(format!(
            "plugin-runtime/slot/{}",
            digest.trim_start_matches("sha256:")
        ))
    }
}
impl super::host::secrets::PluginSecretStore for AcceptanceCredentialStore {
    fn read(&self, id: &str) -> Result<Option<super::host::secrets::CredentialValue>, PluginError> {
        self.0.read_target(&self.target(true, id)?)
    }
    fn write(
        &self,
        id: &str,
        value: &super::host::secrets::CredentialValue,
    ) -> Result<(), PluginError> {
        self.0.write_target(&self.target(true, id)?, value)
    }
    fn delete(&self, id: &str) -> Result<(), PluginError> {
        self.0.delete_target(&self.target(true, id)?)
    }
    fn read_target(
        &self,
        target: &str,
    ) -> Result<Option<super::host::secrets::CredentialValue>, PluginError> {
        self.0.read_target(&self.target(false, target)?)
    }
    fn write_target(
        &self,
        target: &str,
        value: &super::host::secrets::CredentialValue,
    ) -> Result<(), PluginError> {
        self.0.write_target(&self.target(false, target)?, value)
    }
    fn delete_target(&self, target: &str) -> Result<(), PluginError> {
        self.0.delete_target(&self.target(false, target)?)
    }
}
const FIXTURE_RELATIVE: &str =
    ".superpowers/sdd/2026-10-13-unified-plugin-system-refactor/native-fixtures";
const KEY_ID: &str = "acceptance-fixture";
const EXPIRES_AT: u64 = 4_102_444_800;
const MAX_FILE: u64 = 1024 * 1024;
const MAX_TREE: usize = 8 * 1024 * 1024;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FixtureConfiguration {
    #[serde(default, rename = "stateProfile")]
    state_profile: FixtureStateProfile,
    #[serde(
        default = "initial_marketplace_sequence",
        rename = "marketplaceSequence"
    )]
    marketplace_sequence: u64,
    fixtures: Vec<FixtureNames>,
}
fn initial_marketplace_sequence() -> u64 {
    1
}
#[derive(Clone, Copy, Default, Deserialize)]
#[serde(rename_all = "camelCase")]
enum FixtureStateProfile {
    #[default]
    Original,
    NativeDispatchV2,
    NativeRetirementV3,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FixtureNames {
    archive: String,
    receipt: String,
}

struct BoundArchive {
    path: PathBuf,
    byte_length: u64,
}
#[derive(Default)]
pub(crate) struct AcceptanceSource {
    state_profile: FixtureStateProfile,
    root: PathBuf,
    archives: BTreeMap<String, BoundArchive>,
    receipts: BTreeMap<String, SignedReleaseV1>,
    files: BTreeMap<String, Vec<u8>>,
    commit: String,
}

fn now() -> Result<u64, PluginError> {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_secs())
        .map_err(|_| PluginError::InvalidContract)
}
fn no_reparse(path: &Path) -> Result<std::fs::Metadata, PluginError> {
    let metadata = std::fs::symlink_metadata(path).map_err(|_| PluginError::StorageUnavailable)?;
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
    Ok(metadata)
}
fn read_small(path: &Path, maximum: u64) -> Result<Vec<u8>, PluginError> {
    let metadata = no_reparse(path)?;
    if !metadata.is_file() || metadata.len() > maximum {
        return Err(PluginError::UnsafeArchive);
    }
    let mut bytes = Vec::new();
    File::open(path)
        .map_err(|_| PluginError::StorageUnavailable)?
        .take(maximum + 1)
        .read_to_end(&mut bytes)
        .map_err(|_| PluginError::StorageUnavailable)?;
    if bytes.len() as u64 > maximum {
        return Err(PluginError::UnsafeArchive);
    }
    Ok(bytes)
}
fn basename(name: &str) -> Result<&str, PluginError> {
    if name.len() > 128
        || !safe_view_path(name)
        || name.contains('/')
        || name.contains('\\')
        || name.starts_with('.')
    {
        return Err(PluginError::UnsafeArchive);
    }
    Ok(name)
}
fn signature(key: &SigningKey, bytes: &[u8]) -> String {
    key.sign(bytes)
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect()
}

impl AcceptanceSource {
    #[cfg(test)]
    pub(crate) fn load_test_directory(root: &Path) -> Result<Self, PluginError> {
        Self::load_directory(root)
    }
    pub(crate) fn load_fixed() -> Result<Self, PluginError> {
        let workspace = Path::new(env!("CARGO_MANIFEST_DIR"))
            .ancestors()
            .nth(3)
            .ok_or(PluginError::InvalidContract)?;
        let root = workspace.join(FIXTURE_RELATIVE);
        verify_fixture_ancestors(workspace, &root)?;
        Self::load_directory(&root)
    }
    fn load_directory(root: &Path) -> Result<Self, PluginError> {
        if !root.is_absolute() || !no_reparse(root)?.is_dir() {
            return Err(PluginError::UnsafeArchive);
        }
        let config: FixtureConfiguration =
            serde_json::from_slice(&read_small(&root.join("fixtures.json"), 65536)?)
                .map_err(|_| PluginError::InvalidContract)?;
        if config.fixtures.is_empty()
            || config.fixtures.len() > 64
            || config.marketplace_sequence == 0
            || config.marketplace_sequence > MAX_REVISION
        {
            return Err(PluginError::InvalidContract);
        }
        let key = SigningKey::from_bytes(&[9; 32]);
        let mut source = Self {
            state_profile: config.state_profile,
            root: root.to_owned(),
            ..Default::default()
        };
        let mut packages = BTreeSet::new();
        let mut views = Vec::new();
        for item in config.fixtures {
            let archive = root.join(basename(&item.archive)?);
            let receipt = root.join(basename(&item.receipt)?);
            let mut raw: serde_json::Value = serde_json::from_slice(&read_small(&receipt, 65536)?)
                .map_err(|_| PluginError::InvalidContract)?;
            raw.as_object_mut()
                .ok_or(PluginError::InvalidContract)?
                .insert("signature".into(), serde_json::Value::String(String::new()));
            let mut receipt: SignedReleaseV1 =
                serde_json::from_value(raw).map_err(|_| PluginError::InvalidContract)?;
            let package = receipt.release.package_id.clone();
            if !super::host::types::valid_domain_id(&package)
                || receipt.revoked
                || !packages.insert(package.clone())
            {
                return Err(PluginError::InvalidContract);
            }
            receipt.publisher_key_id = KEY_ID.into();
            receipt.not_before = 1;
            receipt.expires_at = EXPIRES_AT;
            // A syntactically approved binding, never contacted by this source.
            receipt.archive.url=format!("https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-{package}-v{}/{}",receipt.release.plugin_version,item.archive);
            receipt.signature = signature(&key, &receipt.signing_bytes()?);
            let digest = receipt.archive.sha256.clone();
            if source
                .archives
                .insert(
                    digest.clone(),
                    BoundArchive {
                        path: archive,
                        byte_length: receipt.archive.byte_length,
                    },
                )
                .is_some()
            {
                return Err(PluginError::ArtifactMismatch);
            }
            let bytes = source.read_archive(
                &digest,
                receipt.archive.byte_length,
                &AtomicBool::new(false),
                None,
            )?;
            let portable = portable_files(&bytes, &receipt)?;
            views.push(StableViewInventoryV1 {
                package_id: package.clone(),
                source_path: format!("./published/{package}"),
                files: portable
                    .iter()
                    .map(|(path, bytes)| StableViewFileV1 {
                        path: path.clone(),
                        byte_length: bytes.len() as u64,
                        sha256: sha256(bytes),
                    })
                    .collect(),
            });
            for (path, bytes) in portable {
                source
                    .files
                    .insert(format!("published/{package}/{path}"), bytes);
            }
            source.receipts.insert(digest, receipt);
        }
        views.sort_by(|a, b| a.package_id.cmp(&b.package_id));
        let entries:Vec<_>=views.iter().map(|view|serde_json::json!({"name":view.package_id,"source":{"source":"local","path":view.source_path},"policy":{"installation":"AVAILABLE","authentication":"ON_USE"},"category":"Engineering Design"})).collect();
        let raw = canonical_bytes(
            &serde_json::json!({"name":"team-stable","interface":{"displayName":"Official stable plugins"},"plugins":entries}),
        )?;
        let mut receipts: Vec<_> = source.receipts.values().cloned().collect();
        receipts.sort_by(|a, b| a.release.package_id.cmp(&b.release.package_id));
        let mut envelope = SignedMarketplaceV1 {
            marketplace_schema_version: 1,
            repository_identity: OFFICIAL_REPOSITORY.into(),
            sequence: config.marketplace_sequence,
            marketplace_sha256: sha256(&raw),
            releases: receipts,
            views,
            publisher_key_id: KEY_ID.into(),
            not_before: 1,
            expires_at: EXPIRES_AT,
            signature: String::new(),
        };
        envelope.signature = signature(&key, &marketplace_signing_bytes(&envelope)?);
        let signed = canonical_bytes(&envelope)?;
        source.commit = sha256(&signed)
            .strip_prefix("sha256:")
            .ok_or(PluginError::InvalidContract)?[..40]
            .to_owned();
        source.files.insert(MARKET_PATH.into(), raw);
        source.files.insert(SNAPSHOT_PATH.into(), signed);
        if source.files.len() > 2048
            || source.files.values().map(Vec::len).sum::<usize>() > MAX_TREE
        {
            return Err(PluginError::UnsafeArchive);
        }
        Ok(source)
    }
    pub(crate) fn state_root(&self) -> PathBuf {
        self.root.join(match self.state_profile {
            FixtureStateProfile::Original => "state",
            FixtureStateProfile::NativeDispatchV2 => "state-native-dispatch-v2",
            FixtureStateProfile::NativeRetirementV3 => "state-native-retirement-v3",
        })
    }
    pub(crate) fn credential_realm(
        &self,
        store: std::sync::Arc<dyn super::host::secrets::PluginSecretStore>,
    ) -> std::sync::Arc<dyn super::host::secrets::PluginSecretStore> {
        std::sync::Arc::new(AcceptanceCredentialStore(store, self.state_profile))
    }
    pub(crate) fn open_market(&self) -> Result<MarketplaceClient, PluginError> {
        let state = self.state_root();
        match std::fs::symlink_metadata(&state) {
            Ok(_) if !no_reparse(&state)?.is_dir() => return Err(PluginError::UnsafeArchive),
            Ok(_) => {}
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                std::fs::create_dir(&state).map_err(|_| PluginError::StorageUnavailable)?
            }
            Err(_) => return Err(PluginError::StorageUnavailable),
        }
        let packages = self
            .receipts
            .values()
            .map(|receipt| receipt.release.package_id.clone())
            .collect();
        let trust = PublisherTrust::with_scopes(
            [(
                KEY_ID.into(),
                SigningKey::from_bytes(&[9; 32]).verifying_key().to_bytes(),
            )],
            [(
                KEY_ID.into(),
                PublisherScope {
                    repository_identity: OFFICIAL_REPOSITORY.into(),
                    release_packages: packages,
                    marketplace_packages: self
                        .receipts
                        .values()
                        .map(|receipt| receipt.release.package_id.clone())
                        .collect(),
                },
            )],
        );
        let mut market = MarketplaceClient::open(&state, trust)?;
        market.refresh_tree(
            &OfficialSourceV1::approved(),
            &self.commit,
            self.files.clone(),
            now()?,
        )?;
        Ok(market)
    }
    pub(crate) fn refresh(&self, market: &SharedMarketplace) -> Result<(), PluginError> {
        market.refresh_tree(
            &OfficialSourceV1::approved(),
            &self.commit,
            self.files.clone(),
            now()?,
        )?;
        Ok(())
    }
    pub(crate) fn read_verified(
        &self,
        verified: &VerifiedRelease,
        cancelled: &AtomicBool,
        progress: Option<&ProgressCallback>,
    ) -> Result<Vec<u8>, PluginError> {
        if self.receipts.get(verified.archive_digest()) != Some(&verified.signed) {
            return Err(PluginError::DownloadRejected);
        }
        self.read_archive(
            verified.archive_digest(),
            verified.archive_length(),
            cancelled,
            progress,
        )
    }
    fn read_archive(
        &self,
        digest: &str,
        length: u64,
        cancelled: &AtomicBool,
        progress: Option<&ProgressCallback>,
    ) -> Result<Vec<u8>, PluginError> {
        if cancelled.load(Ordering::Acquire) {
            return Err(PluginError::OperationCancelled);
        }
        let artifact = self
            .archives
            .get(digest)
            .ok_or(PluginError::DownloadRejected)?;
        if length == 0 || length > 1024 * 1024 * 1024 || artifact.byte_length != length {
            return Err(PluginError::ArtifactMismatch);
        }
        let metadata = no_reparse(&artifact.path)?;
        if !metadata.is_file() || metadata.len() != length {
            return Err(PluginError::ArtifactMismatch);
        }
        let mut file = File::open(&artifact.path).map_err(|_| PluginError::StorageUnavailable)?;
        let mut bytes = Vec::new();
        bytes
            .try_reserve_exact(length as usize)
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut hasher = Sha256::new();
        let mut block = [0u8; 65536];
        loop {
            if cancelled.load(Ordering::Acquire) {
                return Err(PluginError::OperationCancelled);
            }
            let count = file
                .read(&mut block)
                .map_err(|_| PluginError::StorageUnavailable)?;
            if count == 0 {
                break;
            }
            if bytes.len() as u64 + count as u64 > length {
                return Err(PluginError::ArtifactMismatch);
            }
            hasher.update(&block[..count]);
            bytes.extend_from_slice(&block[..count]);
            if let Some(progress) = progress {
                progress(bytes.len() as u64, length);
            }
        }
        if cancelled.load(Ordering::Acquire) {
            return Err(PluginError::OperationCancelled);
        }
        if bytes.len() as u64 != length || encode_digest(&hasher.finalize()) != digest {
            return Err(PluginError::ArtifactMismatch);
        }
        Ok(bytes)
    }
}

fn portable_files(
    bytes: &[u8],
    receipt: &SignedReleaseV1,
) -> Result<BTreeMap<String, Vec<u8>>, PluginError> {
    let mut zip =
        zip::ZipArchive::new(Cursor::new(bytes)).map_err(|_| PluginError::UnsafeArchive)?;
    let names: Vec<_> = zip.file_names().map(str::to_owned).collect();
    let folded: BTreeSet<_> = names.iter().map(|path| path.to_ascii_lowercase()).collect();
    if names.len() != folded.len() {
        return Err(PluginError::UnsafeArchive);
    }
    let mut read = |path: &str| -> Result<Vec<u8>, PluginError> {
        if !safe_view_path(path) {
            return Err(PluginError::UnsafeArchive);
        }
        let mut file = zip
            .by_name(path)
            .map_err(|_| PluginError::ArtifactMismatch)?;
        if file.size() > MAX_FILE
            || file
                .unix_mode()
                .is_some_and(|mode| mode & 0o170000 == 0o120000)
        {
            return Err(PluginError::UnsafeArchive);
        }
        let mut bytes = Vec::new();
        file.by_ref()
            .take(MAX_FILE + 1)
            .read_to_end(&mut bytes)
            .map_err(|_| PluginError::UnsafeArchive)?;
        if bytes.len() as u64 > MAX_FILE {
            return Err(PluginError::UnsafeArchive);
        }
        Ok(bytes)
    };
    let root = read("plugin.json")?;
    let manifest = super::host::manifest::parse_plugin_manifest(&root)?;
    manifest.verify_receipt(&receipt.release)?;
    let schema = manifest
        .native
        .as_ref()
        .ok_or(PluginError::InvalidContract)?
        .configuration_schema_path
        .clone();
    let mut paths = BTreeSet::from([
        "plugin.json".to_owned(),
        "README.md".into(),
        "tool-preview.json".into(),
        schema,
    ]);
    paths.extend(
        names
            .into_iter()
            .filter(|path| path.starts_with("skills/") && !path.ends_with('/')),
    );
    if paths.len() > 1024 {
        return Err(PluginError::UnsafeArchive);
    }
    let mut portable = BTreeMap::new();
    let mut total = 0usize;
    for path in paths {
        let bytes = read(&path)?;
        total = total
            .checked_add(bytes.len())
            .ok_or(PluginError::UnsafeArchive)?;
        if total > MAX_TREE {
            return Err(PluginError::UnsafeArchive);
        }
        portable.insert(path, bytes);
    }
    Ok(portable)
}

#[cfg(test)]
use super::manager::generic_transaction_fixtures as transaction_fixtures;

#[cfg(test)]
mod tests {
    use super::super::host::trust::sha256;
    use super::*;
    fn source(bytes: &[u8]) -> (tempfile::TempDir, AcceptanceSource, String) {
        let root = tempfile::tempdir().unwrap();
        let path = root.path().join("candidate.zip");
        std::fs::write(&path, bytes).unwrap();
        let digest = sha256(bytes);
        let source = AcceptanceSource {
            archives: BTreeMap::from([(
                digest.clone(),
                BoundArchive {
                    path,
                    byte_length: bytes.len() as u64,
                },
            )]),
            ..Default::default()
        };
        (root, source, digest)
    }
    #[test]
    fn candidate_source_rejects_wrong_zip_even_with_matching_length() {
        let (root, source, digest) = source(b"signed candidate ZIP bytes");
        std::fs::write(
            root.path().join("candidate.zip"),
            b"WRONG! candidate ZIP bytes",
        )
        .unwrap();
        assert!(matches!(
            source.read_archive(
                &digest,
                source.archives[&digest].byte_length,
                &AtomicBool::new(false),
                None
            ),
            Err(PluginError::ArtifactMismatch)
        ));
    }
    #[test]
    fn candidate_source_rejects_length_change_and_cancellation() {
        let (root, source, digest) = source(b"candidate");
        std::fs::write(root.path().join("candidate.zip"), b"candidate-extra").unwrap();
        assert!(matches!(
            source.read_archive(&digest, 9, &AtomicBool::new(false), None),
            Err(PluginError::ArtifactMismatch)
        ));
        std::fs::write(root.path().join("candidate.zip"), b"candidate").unwrap();
        assert!(matches!(
            source.read_archive(&digest, 9, &AtomicBool::new(true), None),
            Err(PluginError::OperationCancelled)
        ));
    }
    #[test]
    fn candidate_source_denies_unmapped_digest_and_preserves_verified_bytes_progress() {
        let (_root, source, digest) = source(b"candidate");
        assert!(matches!(
            source.read_archive(&sha256(b"other ZIP"), 9, &AtomicBool::new(false), None),
            Err(PluginError::DownloadRejected)
        ));
        let observed = std::sync::Arc::new(std::sync::Mutex::new(Vec::new()));
        let sink = observed.clone();
        let progress = move |done, total| sink.lock().unwrap().push((done, total));
        assert_eq!(
            source
                .read_archive(&digest, 9, &AtomicBool::new(false), Some(&progress))
                .unwrap(),
            b"candidate"
        );
        assert_eq!(observed.lock().unwrap().last(), Some(&(9, 9)));
    }
    fn configured_fixture() -> (tempfile::TempDir, Vec<u8>, Vec<u8>) {
        let root = tempfile::tempdir().unwrap();
        let (_, bytes, manifest, _, receipt) = super::transaction_fixtures::signed_package(
            false,
            false,
            "dlubal-rfem",
            false,
            "0.1.0",
        );
        let mut raw = serde_json::to_value(receipt).unwrap();
        raw.as_object_mut().unwrap().remove("signature");
        std::fs::write(root.path().join("candidate.zip"), &bytes).unwrap();
        std::fs::write(
            root.path().join("candidate.receipt.json"),
            serde_json::to_vec(&raw).unwrap(),
        )
        .unwrap();
        std::fs::write(
            root.path().join("fixtures.json"),
            br#"{"fixtures":[{"archive":"candidate.zip","receipt":"candidate.receipt.json"}]}"#,
        )
        .unwrap();
        (root, bytes, manifest)
    }
    #[test]
    fn retirement_retest_profile_preserves_v2_evidence_and_has_distinct_secret_targets() {
        let (root, _, _) = configured_fixture();
        let config = root.path().join("fixtures.json");
        let mut document: serde_json::Value =
            serde_json::from_slice(&std::fs::read(&config).unwrap()).unwrap();
        document["stateProfile"] = serde_json::json!("nativeDispatchV2");
        std::fs::write(&config, serde_json::to_vec(&document).unwrap()).unwrap();
        let previous = AcceptanceSource::load_directory(root.path()).unwrap();
        drop(previous.open_market().unwrap());
        let evidence = previous.state_root().join("unsettled-operation.txt");
        std::fs::write(&evidence, b"original failed operation is not acknowledged").unwrap();
        document["stateProfile"] = serde_json::json!("nativeRetirementV3");
        std::fs::write(&config, serde_json::to_vec(&document).unwrap()).unwrap();
        let next = AcceptanceSource::load_directory(root.path())
            .expect("explicit isolated retirement retest");
        assert_ne!(previous.state_root(), next.state_root());
        assert!(next.state_root().starts_with(root.path()));
        drop(next.open_market().unwrap());
        let backend = std::sync::Arc::new(MemoryCredentials::default());
        let old = AcceptanceCredentialStore(backend.clone(), previous.state_profile);
        let new = AcceptanceCredentialStore(backend, next.state_profile);
        let id = format!("plugin-runtime/slot/{}", "a".repeat(64));
        assert_ne!(
            old.target(false, &id).unwrap(),
            new.target(false, &id).unwrap()
        );
        assert_eq!(
            std::fs::read(evidence).unwrap(),
            b"original failed operation is not acknowledged"
        );
    }

    #[test]
    fn explicit_native_retest_profile_preserves_original_state_without_clearing_it() {
        let (root, _, _) = configured_fixture();
        let original = AcceptanceSource::load_directory(root.path()).unwrap();
        let original_market = original.open_market().unwrap();
        drop(original_market);
        let evidence = original.state_root().join("preserved-evidence.txt");
        std::fs::write(&evidence, b"old unknown evidence remains unresolved").unwrap();
        let config = root.path().join("fixtures.json");
        let mut document: serde_json::Value =
            serde_json::from_slice(&std::fs::read(&config).unwrap()).unwrap();
        document["stateProfile"] = serde_json::json!("nativeDispatchV2");
        std::fs::write(&config, serde_json::to_vec(&document).unwrap()).unwrap();
        let retest =
            AcceptanceSource::load_directory(root.path()).expect("explicit debug retest profile");
        assert_ne!(original.state_root(), retest.state_root());
        assert!(retest.state_root().starts_with(root.path()));
        let retest_market = retest.open_market().unwrap();
        drop(retest_market);
        assert_eq!(
            std::fs::read(evidence).unwrap(),
            b"old unknown evidence remains unresolved"
        );
        for invalid in [
            serde_json::json!("../state"),
            serde_json::json!("elsewhere"),
            serde_json::json!("C:\\state"),
            serde_json::json!("state/native"),
            serde_json::Value::Null,
            serde_json::json!(42),
        ] {
            document["stateProfile"] = invalid;
            std::fs::write(&config, serde_json::to_vec(&document).unwrap()).unwrap();
            assert!(matches!(
                AcceptanceSource::load_directory(root.path()),
                Err(PluginError::InvalidContract)
            ));
        }
    }
    #[test]
    fn native_retest_profile_cannot_adopt_replace_or_delete_original_credentials() {
        use super::super::host::secrets::{
            delete_reference, read_reference, CredentialReference, CredentialValue,
        };
        let (root, _, _) = configured_fixture();
        let original = AcceptanceSource::load_directory(root.path()).unwrap();
        let config = root.path().join("fixtures.json");
        let mut document: serde_json::Value =
            serde_json::from_slice(&std::fs::read(&config).unwrap()).unwrap();
        document["stateProfile"] = serde_json::json!("nativeDispatchV2");
        std::fs::write(&config, serde_json::to_vec(&document).unwrap()).unwrap();
        let native = AcceptanceSource::load_directory(root.path()).unwrap();
        let backend = std::sync::Arc::new(MemoryCredentials::default());
        let baseline = original.credential_realm(backend.clone());
        let retest = native.credential_realm(backend.clone());
        for reference in [
            CredentialReference::StableSlot(format!("plugin-runtime/slot/{}", "a".repeat(64))),
            CredentialReference::OwnedConnector(format!("ci_{}", "a".repeat(32))),
        ] {
            let write = |store: &dyn super::super::host::secrets::PluginSecretStore,
                         value: &[u8]| {
                let value = CredentialValue::new(value.to_vec()).unwrap();
                match &reference {
                    CredentialReference::StableSlot(target) => {
                        store.write_target(target, &value).unwrap()
                    }
                    CredentialReference::OwnedConnector(id) => store.write(id, &value).unwrap(),
                }
            };
            write(baseline.as_ref(), b"original-fixture-sentinel");
            assert!(
                read_reference(retest.as_ref(), &reference)
                    .unwrap()
                    .is_none(),
                "new debug profile cannot adopt the original Key"
            );
            write(retest.as_ref(), b"native-fixture-sentinel");
            assert_eq!(
                read_reference(baseline.as_ref(), &reference)
                    .unwrap()
                    .unwrap()
                    .expose(),
                b"original-fixture-sentinel"
            );
            let restarted = native.credential_realm(backend.clone());
            assert_eq!(
                read_reference(restarted.as_ref(), &reference)
                    .unwrap()
                    .unwrap()
                    .expose(),
                b"native-fixture-sentinel"
            );
            delete_reference(restarted.as_ref(), &reference).unwrap();
            assert!(read_reference(restarted.as_ref(), &reference)
                .unwrap()
                .is_none());
            assert_eq!(
                read_reference(baseline.as_ref(), &reference)
                    .unwrap()
                    .unwrap()
                    .expose(),
                b"original-fixture-sentinel"
            );
        }
    }
    #[test]
    fn candidate_source_uses_real_manifest_preview_and_stable_restart_binding() {
        let (root, bytes, manifest) = configured_fixture();
        let source = AcceptanceSource::load_directory(root.path()).unwrap();
        let market = source.open_market().unwrap();
        let snapshot = market.cached().unwrap();
        assert_eq!(
            snapshot.plugin_root_bytes("dlubal-rfem"),
            Some(manifest.as_slice())
        );
        assert!(snapshot
            .portable_file_bytes("dlubal-rfem", "skills/fixture/SKILL.md")
            .is_some());
        let receipt = snapshot.releases().next().unwrap();
        let verified = market
            .trust()
            .verify(receipt, now().unwrap(), None)
            .unwrap();
        assert_eq!(
            source
                .read_verified(&verified, &AtomicBool::new(false), None)
                .unwrap(),
            bytes
        );
        let repeated = AcceptanceSource::load_directory(root.path()).unwrap();
        assert_eq!(source.files, repeated.files);
        assert_eq!(source.commit, repeated.commit);
        assert_eq!(
            repeated.open_market().unwrap().cached().unwrap().digest,
            snapshot.digest
        );
        assert_eq!(
            std::fs::read(root.path().join("candidate.zip")).unwrap(),
            bytes
        );
    }
    #[test]
    fn candidate_source_rejects_config_paths_unknown_fields_and_replaced_archives() {
        for name in [
            "../candidate.zip",
            "folder/candidate.zip",
            r"C:\candidate.zip",
            "CON",
            ".",
        ] {
            assert!(basename(name).is_err());
        }
        assert!(basename("dlubal-rfem.receipt.json").is_ok());
        let (root, _, _) = configured_fixture();
        std::fs::write(
            root.path().join("fixtures.json"),
            br#"{"fixtures":[],"path":"elsewhere"}"#,
        )
        .unwrap();
        assert!(matches!(
            AcceptanceSource::load_directory(root.path()),
            Err(PluginError::InvalidContract)
        ));
        let (root, bytes, _) = configured_fixture();
        let mut changed = bytes;
        changed[0] ^= 1;
        std::fs::write(root.path().join("candidate.zip"), changed).unwrap();
        assert!(matches!(
            AcceptanceSource::load_directory(root.path()),
            Err(PluginError::ArtifactMismatch)
        ));
    }
    #[test]
    fn candidate_marketplace_sequence_advances_without_resetting_the_cache() {
        let (root, bytes, _) = configured_fixture();
        let original = AcceptanceSource::load_directory(root.path()).unwrap();
        let first: SignedMarketplaceV1 =
            serde_json::from_slice(&original.files[SNAPSHOT_PATH]).unwrap();
        assert_eq!(first.sequence, 1);
        let first_digest = original
            .open_market()
            .unwrap()
            .cached()
            .unwrap()
            .digest
            .clone();
        let first_commit = original.commit.clone();
        let config = root.path().join("fixtures.json");
        let mut document: serde_json::Value =
            serde_json::from_slice(&std::fs::read(&config).unwrap()).unwrap();
        document["marketplaceSequence"] = serde_json::json!(2);
        std::fs::write(&config, serde_json::to_vec(&document).unwrap()).unwrap();
        let advanced = AcceptanceSource::load_directory(root.path()).unwrap();
        let next: SignedMarketplaceV1 =
            serde_json::from_slice(&advanced.files[SNAPSHOT_PATH]).unwrap();
        assert_eq!(next.sequence, 2);
        // Only the signed snapshot sequence changes; discovery JSON stays exact.
        assert_eq!(
            advanced.open_market().unwrap().cached().unwrap().digest,
            first_digest
        );
        assert_ne!(advanced.commit, first_commit);
        assert!(matches!(
            original.open_market(),
            Err(PluginError::DowngradeRejected)
        ));
        assert_eq!(
            std::fs::read(root.path().join("candidate.zip")).unwrap(),
            bytes
        );
    }
    #[test]
    fn candidate_marketplace_sequence_rejects_zero_and_unsafe_json_integers() {
        let (root, _, _) = configured_fixture();
        let config = root.path().join("fixtures.json");
        let mut document: serde_json::Value =
            serde_json::from_slice(&std::fs::read(&config).unwrap()).unwrap();
        for sequence in [0, super::super::host::types::MAX_REVISION + 1] {
            document["marketplaceSequence"] = serde_json::json!(sequence);
            std::fs::write(&config, serde_json::to_vec(&document).unwrap()).unwrap();
            assert!(matches!(
                AcceptanceSource::load_directory(root.path()),
                Err(PluginError::InvalidContract)
            ));
        }
    }
    #[test]
    #[ignore = "reads fixed local candidate ZIPs only; no software, credentials or engineering API"]
    fn candidate_source_accepts_exact_fixed_candidate_archives_without_touching_runtime() {
        let source = AcceptanceSource::load_fixed().unwrap();
        let market = source.open_market().unwrap();
        let snapshot = market.cached().unwrap();
        let packages: BTreeSet<_> = snapshot
            .releases()
            .map(|receipt| receipt.release.package_id.as_str())
            .collect();
        assert_eq!(packages, BTreeSet::from(["dlubal-rfem", "rhino"]));
        assert_eq!(source.receipts.len(), 2);
        for receipt in source.receipts.values() {
            let root = source
                .files
                .get(&format!(
                    "published/{}/plugin.json",
                    receipt.release.package_id
                ))
                .unwrap();
            super::super::host::manifest::parse_plugin_manifest(root)
                .unwrap()
                .verify_receipt(&receipt.release)
                .unwrap();
            assert_eq!(
                sha256(
                    &source.files
                        [&format!("published/{}/tool-preview.json", receipt.release.package_id)]
                ),
                receipt.release.tool_catalog_digest
            );
        }
    }
    #[derive(Default)]
    struct MemoryCredentials(std::sync::Mutex<BTreeMap<String, Vec<u8>>>);
    impl super::super::host::secrets::PluginSecretStore for MemoryCredentials {
        fn read(
            &self,
            id: &str,
        ) -> Result<Option<super::super::host::secrets::CredentialValue>, PluginError> {
            self.read_target(&format!("legacy:{id}"))
        }
        fn write(
            &self,
            id: &str,
            value: &super::super::host::secrets::CredentialValue,
        ) -> Result<(), PluginError> {
            self.write_target(&format!("legacy:{id}"), value)
        }
        fn delete(&self, id: &str) -> Result<(), PluginError> {
            self.delete_target(&format!("legacy:{id}"))
        }
        fn read_target(
            &self,
            target: &str,
        ) -> Result<Option<super::super::host::secrets::CredentialValue>, PluginError> {
            self.0
                .lock()
                .unwrap()
                .get(target)
                .cloned()
                .map(super::super::host::secrets::CredentialValue::new)
                .transpose()
        }
        fn write_target(
            &self,
            target: &str,
            value: &super::super::host::secrets::CredentialValue,
        ) -> Result<(), PluginError> {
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
    fn assert_acceptance_realm_isolation(connector: bool) {
        use super::super::host::secrets::{
            delete_reference, read_reference, CredentialReference, CredentialValue,
            PluginSecretStore,
        };
        let backend = std::sync::Arc::new(MemoryCredentials::default());
        let id = if connector {
            format!("ci_{}", "a".repeat(32))
        } else {
            format!("plugin-runtime/slot/{}", "b".repeat(64))
        };
        let reference = if connector {
            CredentialReference::OwnedConnector(id.clone())
        } else {
            CredentialReference::StableSlot(id.clone())
        };
        let production = CredentialValue::new(b"production-fixture-sentinel".to_vec()).unwrap();
        let candidate = CredentialValue::new(b"acceptance-fixture-sentinel".to_vec()).unwrap();
        if connector {
            backend.write(&id, &production).unwrap();
        } else {
            backend.write_target(&id, &production).unwrap();
        }
        let acceptance = AcceptanceCredentialStore(backend.clone(), FixtureStateProfile::Original);
        assert!(
            read_reference(&acceptance, &reference).unwrap().is_none(),
            "a fresh acceptance realm must not read production credentials"
        );
        if connector {
            acceptance.write(&id, &candidate).unwrap();
        } else {
            acceptance.write_target(&id, &candidate).unwrap();
        }
        let restarted = AcceptanceCredentialStore(backend.clone(), FixtureStateProfile::Original);
        assert!(
            read_reference(&restarted, &reference)
                .unwrap()
                .unwrap()
                .expose()
                == candidate.expose()
        );
        let current = if connector {
            backend.read(&id).unwrap()
        } else {
            backend.read_target(&id).unwrap()
        };
        assert!(
            current.unwrap().expose() == production.expose(),
            "acceptance write must leave production unchanged"
        );
        delete_reference(&restarted, &reference).unwrap();
        assert!(read_reference(&restarted, &reference).unwrap().is_none());
        let current = if connector {
            backend.read(&id).unwrap()
        } else {
            backend.read_target(&id).unwrap()
        };
        assert!(
            current.unwrap().expose() == production.expose(),
            "acceptance delete must leave production unchanged"
        );
    }
    #[test]
    fn acceptance_secret_stable_target_realm_isolates_all_operations_and_restart_consumer() {
        assert_acceptance_realm_isolation(false);
    }
    #[test]
    fn acceptance_secret_connector_realm_isolates_all_operations_and_restart_consumer() {
        assert_acceptance_realm_isolation(true);
    }

    #[cfg(windows)]
    #[test]
    fn native_retest_profile_rejects_junction_state_leaf() {
        let (root, _, _) = configured_fixture();
        let external = tempfile::tempdir().unwrap();
        let config = root.path().join("fixtures.json");
        let mut document: serde_json::Value =
            serde_json::from_slice(&std::fs::read(&config).unwrap()).unwrap();
        document["stateProfile"] = serde_json::json!("nativeDispatchV2");
        std::fs::write(&config, serde_json::to_vec(&document).unwrap()).unwrap();
        let source = AcceptanceSource::load_directory(root.path()).unwrap();
        let link = source.state_root();
        std::fs::write(external.path().join("keep.txt"), b"test-owned-external").unwrap();
        let output = std::process::Command::new("powershell.exe")
            .args(["-NoProfile", "-NonInteractive", "-Command", "New-Item -ItemType Junction -Path $env:ACCEPTANCE_TEST_LINK -Target $env:ACCEPTANCE_TEST_TARGET -ErrorAction Stop | Out-Null"])
            .env("ACCEPTANCE_TEST_LINK", &link).env("ACCEPTANCE_TEST_TARGET", external.path()).output().unwrap();
        assert!(
            output.status.success(),
            "controlled junction fixture must be created"
        );
        let result = source.open_market();
        std::fs::remove_dir(&link).unwrap();
        assert_eq!(
            std::fs::read(external.path().join("keep.txt")).unwrap(),
            b"test-owned-external"
        );
        assert!(matches!(result, Err(PluginError::UnsafeArchive)));
    }
    #[cfg(windows)]
    #[test]
    fn acceptance_source_rejects_junction_ancestor_inside_workspace_boundary() {
        let workspace = tempfile::tempdir().unwrap();
        let external = tempfile::tempdir().unwrap();
        std::fs::create_dir(external.path().join("fixtures")).unwrap();
        std::fs::write(external.path().join("keep.txt"), b"test-owned-external").unwrap();
        let link = workspace.path().join("intermediate");
        let output=std::process::Command::new("powershell.exe")
            .args(["-NoProfile","-NonInteractive","-Command","New-Item -ItemType Junction -Path $env:ACCEPTANCE_TEST_LINK -Target $env:ACCEPTANCE_TEST_TARGET -ErrorAction Stop | Out-Null"])
            .env("ACCEPTANCE_TEST_LINK",&link).env("ACCEPTANCE_TEST_TARGET",external.path()).output().unwrap();
        assert!(
            output.status.success(),
            "controlled junction fixture must be created"
        );
        let result = verify_fixture_ancestors(workspace.path(), &link.join("fixtures"));
        std::fs::remove_dir(&link).unwrap();
        assert_eq!(
            std::fs::read(external.path().join("keep.txt")).unwrap(),
            b"test-owned-external"
        );
        assert!(
            matches!(result, Err(PluginError::UnsafeArchive)),
            "a normal final directory cannot hide a junction ancestor"
        );
    }
}
