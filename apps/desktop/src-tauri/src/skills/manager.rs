use std::{
    collections::BTreeMap,
    fs,
    io::Write,
    path::{Path, PathBuf},
    sync::Mutex,
};

use base64::{engine::general_purpose::STANDARD, Engine as _};
use serde::{Deserialize, Serialize};
use uuid::Uuid;

use super::{
    catalog::{
        files_in, inspected_skill, sha256_bytes, verify_catalog, BundledSkillV1, SkillCatalogTrust,
    },
    import::{capture_local_import, PendingLocalSkill},
    snapshot::{SkillHostSnapshotV1, SkillSnapshotEntryV1, SkillSnapshotFileV1},
    types::{
        PendingSkillImportV1, SkillCatalogEntryV1, SkillFilePreviewV1, SkillFileRefV1,
        SkillInstallStateV1, SkillPublicError, SkillSourceV1, SkillTrustStateV1,
    },
};

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct InstalledRecord {
    skill: BundledSkillV1,
    source: SkillSourceV1,
    install_state: SkillInstallStateV1,
    trust_state: SkillTrustStateV1,
    revision: u64,
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct PersistedState {
    schema_version: u32,
    revision: u64,
    installed: BTreeMap<String, InstalledRecord>,
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct PersistedEnvelope {
    state: PersistedState,
    digest: String,
}

impl Default for PersistedState {
    fn default() -> Self {
        Self {
            schema_version: 1,
            revision: 0,
            installed: BTreeMap::new(),
        }
    }
}

struct State {
    pending: BTreeMap<String, PendingLocalSkill>,
    persisted: PersistedState,
}

pub struct SkillManager {
    bundle_root: PathBuf,
    data_root: PathBuf,
    bundled: Vec<BundledSkillV1>,
    state: Mutex<State>,
    host_generation: String,
    plugins: Mutex<std::sync::Weak<crate::plugins::manager::PluginManager>>,
    snapshot_revision: Mutex<(String, u64)>,
    snapshot_publish: tokio::sync::Mutex<()>,
    agent: Mutex<Option<std::sync::Arc<super::agent_connection::AgentSkillClient>>>,
}

fn file_id(skill: &BundledSkillV1, relative: &str) -> String {
    let input = format!("{}\0{}\0{}", skill.id, skill.digest, relative);
    format!("sf_{}", &sha256_bytes(input.as_bytes())[7..39])
}

fn digest_dir(digest: &str) -> Result<&str, SkillPublicError> {
    let hex = digest
        .strip_prefix("sha256:")
        .ok_or_else(|| SkillPublicError::new("digestMismatch"))?;
    if hex.len() != 64
        || !hex
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(SkillPublicError::new("digestMismatch"));
    }
    Ok(hex)
}

fn installed_path(root: &Path, skill: &BundledSkillV1) -> Result<PathBuf, SkillPublicError> {
    Ok(root
        .join("installed")
        .join(&skill.id)
        .join(digest_dir(&skill.digest)?))
}

fn save_state(root: &Path, state: &PersistedState) -> Result<(), SkillPublicError> {
    fs::create_dir_all(root).map_err(|_| SkillPublicError::new("unavailable"))?;
    let state_bytes =
        serde_json::to_vec(state).map_err(|_| SkillPublicError::new("unavailable"))?;
    let digest = sha256_bytes(&state_bytes);
    let bytes = serde_json::to_vec(&PersistedEnvelope {
        state: state.clone(),
        digest: digest.clone(),
    })
    .map_err(|_| SkillPublicError::new("unavailable"))?;
    let data_path = root.join(format!("state-{:020}.json", state.revision));
    let commit_path = root.join(format!("commit-{:020}.sha256", state.revision));
    if commit_path.exists() {
        if fs::read_to_string(&commit_path).ok().as_deref() == Some(digest.as_str()) {
            return Ok(());
        }
        return Err(SkillPublicError::new("invalidState"));
    }
    if data_path.exists() {
        // A previous process may have written data but stopped before the commit marker.
        fs::remove_file(&data_path).map_err(|_| SkillPublicError::new("unavailable"))?;
    }
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&data_path)
        .map_err(|_| SkillPublicError::new("unavailable"))?;
    file.write_all(&bytes)
        .and_then(|_| file.sync_all())
        .map_err(|_| SkillPublicError::new("unavailable"))?;
    let mut commit = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&commit_path)
        .map_err(|_| SkillPublicError::new("unavailable"))?;
    commit
        .write_all(digest.as_bytes())
        .and_then(|_| commit.sync_all())
        .map_err(|_| SkillPublicError::new("unavailable"))
}

fn load_state(root: &Path) -> Result<PersistedState, SkillPublicError> {
    let legacy = root.join("state.v1.json");
    let mut latest = if legacy.exists() {
        let bytes = fs::read(legacy).map_err(|_| SkillPublicError::new("unavailable"))?;
        serde_json::from_slice::<PersistedState>(&bytes)
            .map_err(|_| SkillPublicError::new("invalidState"))?
    } else {
        PersistedState::default()
    };
    if !root.exists() {
        return Ok(latest);
    }
    for item in fs::read_dir(root).map_err(|_| SkillPublicError::new("unavailable"))? {
        let item = item.map_err(|_| SkillPublicError::new("unavailable"))?;
        let name = item.file_name().to_string_lossy().into_owned();
        let Some(revision) = name
            .strip_prefix("commit-")
            .and_then(|value| value.strip_suffix(".sha256"))
            .filter(|value| value.len() == 20 && value.bytes().all(|byte| byte.is_ascii_digit()))
            .and_then(|value| value.parse::<u64>().ok())
        else {
            continue;
        };
        if revision <= latest.revision {
            continue;
        }
        let digest =
            fs::read_to_string(item.path()).map_err(|_| SkillPublicError::new("invalidState"))?;
        let bytes = fs::read(root.join(format!("state-{revision:020}.json")))
            .map_err(|_| SkillPublicError::new("invalidState"))?;
        let envelope: PersistedEnvelope =
            serde_json::from_slice(&bytes).map_err(|_| SkillPublicError::new("invalidState"))?;
        let state_bytes = serde_json::to_vec(&envelope.state)
            .map_err(|_| SkillPublicError::new("invalidState"))?;
        if envelope.state.revision != revision
            || envelope.digest != digest
            || sha256_bytes(&state_bytes) != digest
        {
            return Err(SkillPublicError::new("invalidState"));
        }
        latest = envelope.state;
    }
    if latest.schema_version != 1 {
        return Err(SkillPublicError::new("invalidState"));
    }
    Ok(latest)
}

fn copy_snapshot(source: &Path, dest: &Path) -> Result<(), SkillPublicError> {
    let files = files_in(source).map_err(|_| SkillPublicError::new("digestMismatch"))?;
    fs::create_dir(dest).map_err(|_| SkillPublicError::new("unavailable"))?;
    for (relative, bytes) in files {
        let target = dest.join(relative.replace('/', std::path::MAIN_SEPARATOR_STR));
        fs::create_dir_all(
            target
                .parent()
                .ok_or_else(|| SkillPublicError::new("unavailable"))?,
        )
        .map_err(|_| SkillPublicError::new("unavailable"))?;
        let mut file =
            fs::File::create(target).map_err(|_| SkillPublicError::new("unavailable"))?;
        file.write_all(&bytes)
            .and_then(|_| file.sync_all())
            .map_err(|_| SkillPublicError::new("unavailable"))?;
    }
    Ok(())
}

fn view(
    skill: &BundledSkillV1,
    source: SkillSourceV1,
    install_state: SkillInstallStateV1,
    trust_state: SkillTrustStateV1,
    revision: u64,
) -> SkillCatalogEntryV1 {
    SkillCatalogEntryV1 {
        id: skill.id.clone(),
        name: skill.name.clone(),
        description: skill.description.clone(),
        source,
        digest: skill.digest.clone(),
        files: skill
            .files
            .iter()
            .map(|file| SkillFileRefV1 {
                id: file_id(skill, &file.relative_path),
                display_name: file.relative_path.clone(),
                kind: if file.relative_path.ends_with(".md") {
                    "markdown"
                } else if file.relative_path.ends_with(".json") {
                    "json"
                } else {
                    "text"
                }
                .into(),
                size_bytes: file.size_bytes,
            })
            .collect(),
        install_state,
        trust_state,
        revision,
    }
}

impl SkillManager {
    pub(crate) fn bind_plugins(
        &self,
        plugins: &std::sync::Arc<crate::plugins::manager::PluginManager>,
    ) -> Result<(), SkillPublicError> {
        *self
            .plugins
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))? =
            std::sync::Arc::downgrade(plugins);
        Ok(())
    }

    pub(crate) async fn synchronize(
        &self,
        client: super::agent_connection::AgentSkillClient,
    ) -> Result<(), SkillPublicError> {
        self.synchronize_snapshot(client, true).await
    }

    pub(crate) async fn synchronize_bootstrap(
        &self,
        client: super::agent_connection::AgentSkillClient,
    ) -> Result<(), SkillPublicError> {
        self.synchronize_snapshot(client, false).await
    }

    async fn synchronize_snapshot(
        &self,
        client: super::agent_connection::AgentSkillClient,
        include_plugins: bool,
    ) -> Result<(), SkillPublicError> {
        let _guard = self.snapshot_publish.lock().await;
        *self
            .agent
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))? =
            Some(std::sync::Arc::new(client.clone()));
        self.publish_stable(&client, include_plugins).await
    }

    pub(crate) async fn synchronize_current(&self) -> Result<(), SkillPublicError> {
        let _guard = self.snapshot_publish.lock().await;
        let client = self
            .agent
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?
            .clone();
        if let Some(client) = client {
            self.publish_stable(&client, true).await?;
        }
        Ok(())
    }

    async fn publish_stable(
        &self,
        client: &super::agent_connection::AgentSkillClient,
        include_plugins: bool,
    ) -> Result<(), SkillPublicError> {
        for _ in 0..3 {
            let snapshot = if include_plugins {
                self.host_snapshot()?
            } else {
                self.bootstrap_snapshot()?
            };
            client.publish(&snapshot).await?;
            if self.build_host_snapshot(include_plugins)?.revision == snapshot.revision {
                return Ok(());
            }
        }
        Err(SkillPublicError::new("revisionConflict"))
    }
    fn record_view(&self, record: &InstalledRecord) -> SkillCatalogEntryV1 {
        let valid = installed_path(&self.data_root, &record.skill)
            .ok()
            .and_then(|path| inspected_skill(&path).ok())
            .is_some_and(|(actual, _)| actual == record.skill);
        view(
            &record.skill,
            record.source,
            if valid {
                record.install_state
            } else {
                SkillInstallStateV1::RepairRequired
            },
            record.trust_state,
            record.revision,
        )
    }

    pub fn new(bundle_root: PathBuf, data_root: PathBuf) -> Result<Self, SkillPublicError> {
        let bundled = verify_catalog(&bundle_root, &SkillCatalogTrust::production())
            .map_err(|_| SkillPublicError::new("untrustedCatalog"))?;
        let persisted = load_state(&data_root)?;
        Ok(Self {
            bundle_root,
            data_root,
            bundled,
            state: Mutex::new(State {
                pending: BTreeMap::new(),
                persisted,
            }),
            host_generation: Uuid::new_v4().to_string(),
            plugins: Mutex::new(std::sync::Weak::new()),
            snapshot_revision: Mutex::new((String::new(), 0)),
            snapshot_publish: tokio::sync::Mutex::new(()),
            agent: Mutex::new(None),
        })
    }

    pub fn host_snapshot(&self) -> Result<SkillHostSnapshotV1, SkillPublicError> {
        self.build_host_snapshot(true)
    }

    pub(crate) fn bootstrap_snapshot(&self) -> Result<SkillHostSnapshotV1, SkillPublicError> {
        self.build_host_snapshot(false)
    }

    fn build_host_snapshot(
        &self,
        include_plugins: bool,
    ) -> Result<SkillHostSnapshotV1, SkillPublicError> {
        let state = self
            .state
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?;
        let mut skills = Vec::new();
        for record in state.persisted.installed.values() {
            if record.install_state != SkillInstallStateV1::Installed {
                continue;
            }
            let root = installed_path(&self.data_root, &record.skill)?;
            let (verified, files) =
                inspected_skill(&root).map_err(|_| SkillPublicError::new("digestMismatch"))?;
            if verified != record.skill {
                return Err(SkillPublicError::new("digestMismatch"));
            }
            skills.push(SkillSnapshotEntryV1 {
                id: record
                    .skill
                    .id
                    .clone()
                    .try_into()
                    .map_err(|_| SkillPublicError::new("invalidRequest"))?,
                digest: record
                    .skill
                    .digest
                    .clone()
                    .try_into()
                    .map_err(|_| SkillPublicError::new("digestMismatch"))?,
                source: match record.source {
                    SkillSourceV1::Bundled => {
                        super::agent_contract_generated::HostSkillV1Source::Bundled
                    }
                    SkillSourceV1::Local => {
                        super::agent_contract_generated::HostSkillV1Source::Local
                    }
                },
                source_identity: None,
                trusted: record.source == SkillSourceV1::Bundled
                    || record.trust_state == SkillTrustStateV1::Confirmed,
                files: files
                    .into_iter()
                    .map(|(relative_path, bytes)| {
                        Ok(SkillSnapshotFileV1 {
                            relative_path: relative_path
                                .try_into()
                                .map_err(|_| SkillPublicError::new("invalidRequest"))?,
                            digest: sha256_bytes(&bytes)
                                .try_into()
                                .map_err(|_| SkillPublicError::new("digestMismatch"))?,
                            content_base64: STANDARD.encode(bytes),
                        })
                    })
                    .collect::<Result<_, SkillPublicError>>()?,
            });
        }
        let imported_revision = state.persisted.revision;
        drop(state);
        let plugins = self
            .plugins
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?
            .upgrade();
        if let Some(plugins) = plugins.filter(|_| include_plugins) {
            for item in plugins.installed_skills().map_err(|error| {
                SkillPublicError::new(match error {
                    crate::plugins::host::types::PluginError::RevisionConflict => {
                        "revisionConflict"
                    }
                    crate::plugins::host::types::PluginError::UntrustedRelease
                    | crate::plugins::host::types::PluginError::ReleaseRevoked => "trustRequired",
                    crate::plugins::host::types::PluginError::StorageUnavailable => "unavailable",
                    crate::plugins::host::types::PluginError::InvalidContract
                    | crate::plugins::host::types::PluginError::UnsafeArchive => "invalidRequest",
                    _ => "digestMismatch",
                })
            })? {
                let source = crate::plugins::host::marketplace::OFFICIAL_REPOSITORY;
                let source_id = format!(
                    "plugin-{}",
                    &sha256_bytes(format!("{source}\0{}", item.package_id).as_bytes())[7..23]
                );
                let inventory: Vec<_> = item
                    .skill
                    .files
                    .iter()
                    .map(|(path, bytes)| super::catalog::SkillFileV1 {
                        relative_path: path.clone(),
                        sha256: sha256_bytes(bytes),
                        size_bytes: bytes.len() as u64,
                    })
                    .collect();
                let digest = sha256_bytes(
                    &serde_json::to_vec(&inventory)
                        .map_err(|_| SkillPublicError::new("invalidRequest"))?,
                );
                let files: Vec<_> = item.skill.files.into_iter().map(|(path, bytes)| serde_json::json!({
                    "relativePath": path, "digest": sha256_bytes(&bytes), "contentBase64": STANDARD.encode(bytes),
                })).collect();
                skills.push(serde_json::from_value(serde_json::json!({
                    "id": format!("{source_id}--{}", item.skill.id), "digest": digest,
                    "source": "plugin", "trusted": true, "files": files,
                    "sourceIdentity": { "kind": "plugin", "sourceId": source_id, "skillId": item.skill.id,
                        "pluginIdentity": { "sourceIdentity": source, "packageId": item.package_id },
                        "packageVersion": item.package_version, "contentDigest": digest },
                })).map_err(|_| SkillPublicError::new("invalidRequest"))?);
            }
        }
        if skills.len() > 256 {
            return Err(SkillPublicError::new("requestTooLarge"));
        }
        let fingerprint = sha256_bytes(
            &serde_json::to_vec(&skills).map_err(|_| SkillPublicError::new("invalidRequest"))?,
        );
        let mut owner = self
            .snapshot_revision
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?;
        if owner.0 != fingerprint {
            owner.1 = if owner.0.is_empty() {
                imported_revision
            } else {
                owner
                    .1
                    .checked_add(1)
                    .ok_or_else(|| SkillPublicError::new("revisionConflict"))?
                    .max(imported_revision)
            };
            owner.0 = fingerprint;
        }
        Ok(SkillHostSnapshotV1 {
            schema_version: 1
                .try_into()
                .map_err(|_| SkillPublicError::new("invalidRequest"))?,
            host_generation: self
                .host_generation
                .clone()
                .try_into()
                .map_err(|_| SkillPublicError::new("invalidRequest"))?,
            revision: owner.1,
            skills,
        })
    }

    pub fn pending_uninstalls(&self) -> Result<Vec<(String, u64)>, SkillPublicError> {
        let state = self
            .state
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?;
        Ok(state
            .persisted
            .installed
            .iter()
            .filter(|(_, record)| record.install_state == SkillInstallStateV1::PendingUninstall)
            .map(|(id, record)| (id.clone(), record.revision))
            .collect())
    }

    pub fn list(&self) -> Result<Vec<SkillCatalogEntryV1>, SkillPublicError> {
        let state = self
            .state
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?;
        let mut entries = Vec::new();
        for skill in &self.bundled {
            if let Some(record) = state.persisted.installed.get(&skill.id) {
                entries.push(self.record_view(record));
            } else {
                entries.push(view(
                    skill,
                    SkillSourceV1::Bundled,
                    SkillInstallStateV1::Available,
                    SkillTrustStateV1::NotRequired,
                    0,
                ));
            }
        }
        for (id, record) in &state.persisted.installed {
            if !self.bundled.iter().any(|skill| &skill.id == id) {
                entries.push(self.record_view(record));
            }
        }
        Ok(entries)
    }

    pub fn import_local(
        &self,
        folder: &std::path::Path,
    ) -> Result<PendingSkillImportV1, SkillPublicError> {
        let (candidate, _) =
            inspected_skill(folder).map_err(|_| SkillPublicError::new("invalidImport"))?;
        let mut state = self
            .state
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?;
        if self.bundled.iter().any(|skill| skill.id == candidate.id)
            || state.persisted.installed.contains_key(&candidate.id)
            || state
                .pending
                .values()
                .any(|pending| pending.skill.id == candidate.id)
        {
            return Err(SkillPublicError::new("nameConflict"));
        }
        let pending = capture_local_import(folder, &self.data_root.join("pending"))
            .map_err(|_| SkillPublicError::new("invalidImport"))?;
        let result = PendingSkillImportV1 {
            token: pending.token.clone(),
            entry: view(
                &pending.skill,
                SkillSourceV1::Local,
                SkillInstallStateV1::Available,
                SkillTrustStateV1::Unconfirmed,
                0,
            ),
        };
        state.pending.insert(pending.token.clone(), pending);
        Ok(result)
    }

    pub fn install(
        &self,
        id: &str,
        expected_digest: &str,
        pending_token: Option<&str>,
    ) -> Result<SkillCatalogEntryV1, SkillPublicError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?;
        if let Some(record) = state.persisted.installed.get(id) {
            if record.skill.digest == expected_digest
                && record.install_state == SkillInstallStateV1::Installed
            {
                return Ok(self.record_view(record));
            }
            return Err(SkillPublicError::new("nameConflict"));
        }
        let (skill, source, source_kind) = if let Some(token) = pending_token {
            let pending = state
                .pending
                .get(token)
                .ok_or_else(|| SkillPublicError::new("unknownSkill"))?;
            (
                pending.skill.clone(),
                pending.root.clone(),
                SkillSourceV1::Local,
            )
        } else {
            let bundled = self
                .bundled
                .iter()
                .find(|item| item.id == id)
                .ok_or_else(|| SkillPublicError::new("unknownSkill"))?;
            (
                bundled.clone(),
                self.bundle_root.join(id),
                SkillSourceV1::Bundled,
            )
        };
        if skill.id != id || skill.digest != expected_digest {
            return Err(SkillPublicError::new("digestMismatch"));
        }
        let (verified, _) =
            inspected_skill(&source).map_err(|_| SkillPublicError::new("digestMismatch"))?;
        if verified != skill {
            return Err(SkillPublicError::new("digestMismatch"));
        }
        let target = installed_path(&self.data_root, &skill)?;
        if target.exists() {
            let (existing, _) =
                inspected_skill(&target).map_err(|_| SkillPublicError::new("digestMismatch"))?;
            if existing != skill {
                return Err(SkillPublicError::new("digestMismatch"));
            }
        } else {
            let target_parent = target
                .parent()
                .ok_or_else(|| SkillPublicError::new("unavailable"))?;
            fs::create_dir_all(target_parent).map_err(|error| {
                eprintln!(
                    "[skills][install] target parent: {:?} {:?}",
                    error.kind(),
                    error.raw_os_error()
                );
                SkillPublicError::new("unavailable")
            })?;
            let staging = target_parent.join(format!(".staging-{}", Uuid::new_v4()));
            copy_snapshot(&source, &staging).inspect_err(|error| {
                eprintln!("[skills][install] staging copy: {}", error.category);
            })?;
            let (staged, _) =
                inspected_skill(&staging).map_err(|_| SkillPublicError::new("digestMismatch"))?;
            if staged != skill {
                return Err(SkillPublicError::new("digestMismatch"));
            }
            if let Err(error) = fs::rename(&staging, &target) {
                if error.kind() != std::io::ErrorKind::CrossesDevices {
                    eprintln!(
                        "[skills][install] publish failed: {:?} {:?}",
                        error.kind(),
                        error.raw_os_error()
                    );
                    return Err(SkillPublicError::new("unavailable"));
                }
                // Some Windows encrypted/profile directories reject directory moves even
                // between sibling paths. The durable state is written only after copy+verify.
                copy_snapshot(&staging, &target).inspect_err(|error| {
                    eprintln!("[skills][install] fallback copy: {}", error.category);
                })?;
                let (copied, _) = inspected_skill(&target)
                    .map_err(|_| SkillPublicError::new("digestMismatch"))?;
                if copied != skill {
                    return Err(SkillPublicError::new("digestMismatch"));
                }
                fs::remove_dir_all(&staging).map_err(|error| {
                    eprintln!(
                        "[skills][install] staging cleanup: {:?} {:?}",
                        error.kind(),
                        error.raw_os_error()
                    );
                    SkillPublicError::new("unavailable")
                })?;
            }
        }
        let mut next = state.persisted.clone();
        next.revision = next
            .revision
            .checked_add(1)
            .ok_or_else(|| SkillPublicError::new("revisionConflict"))?;
        let record = InstalledRecord {
            skill,
            source: source_kind,
            install_state: SkillInstallStateV1::Installed,
            trust_state: if source_kind == SkillSourceV1::Bundled {
                SkillTrustStateV1::NotRequired
            } else {
                SkillTrustStateV1::Unconfirmed
            },
            revision: next.revision,
        };
        next.installed.insert(id.into(), record.clone());
        save_state(&self.data_root, &next).inspect_err(|error| {
            eprintln!("[skills][install] state commit: {}", error.category);
        })?;
        state.persisted = next;
        if let Some(token) = pending_token {
            state.pending.remove(token);
        }
        Ok(self.record_view(&record))
    }

    pub fn confirm_local_trust(
        &self,
        id: &str,
        digest: &str,
        expected_revision: u64,
    ) -> Result<SkillCatalogEntryV1, SkillPublicError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?;
        let mut next = state.persisted.clone();
        let record = next
            .installed
            .get_mut(id)
            .ok_or_else(|| SkillPublicError::new("unknownSkill"))?;
        if record.revision != expected_revision {
            return Err(SkillPublicError::new("revisionConflict"));
        }
        if record.source != SkillSourceV1::Local
            || record.skill.digest != digest
            || record.install_state != SkillInstallStateV1::Installed
        {
            return Err(SkillPublicError::new("trustRequired"));
        }
        if self.record_view(record).install_state == SkillInstallStateV1::RepairRequired {
            return Err(SkillPublicError::new("digestMismatch"));
        }
        next.revision = next
            .revision
            .checked_add(1)
            .ok_or_else(|| SkillPublicError::new("revisionConflict"))?;
        record.trust_state = SkillTrustStateV1::Confirmed;
        record.revision = next.revision;
        let result = self.record_view(record);
        save_state(&self.data_root, &next)?;
        state.persisted = next;
        Ok(result)
    }

    pub fn uninstall(
        &self,
        id: &str,
        expected_revision: u64,
    ) -> Result<SkillCatalogEntryV1, SkillPublicError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?;
        let mut next = state.persisted.clone();
        let record = next
            .installed
            .get_mut(id)
            .ok_or_else(|| SkillPublicError::new("unknownSkill"))?;
        if record.revision != expected_revision {
            return Err(SkillPublicError::new("revisionConflict"));
        }
        next.revision = next
            .revision
            .checked_add(1)
            .ok_or_else(|| SkillPublicError::new("revisionConflict"))?;
        record.install_state = SkillInstallStateV1::PendingUninstall;
        record.revision = next.revision;
        let result = self.record_view(record);
        save_state(&self.data_root, &next)?;
        state.persisted = next;
        Ok(result)
    }

    pub fn ack_uninstall(
        &self,
        id: &str,
        expected_revision: u64,
    ) -> Result<SkillCatalogEntryV1, SkillPublicError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?;
        let mut next = state.persisted.clone();
        let record = next
            .installed
            .get(id)
            .ok_or_else(|| SkillPublicError::new("unknownSkill"))?
            .clone();
        if record.revision != expected_revision
            || record.install_state != SkillInstallStateV1::PendingUninstall
        {
            return Err(SkillPublicError::new("revisionConflict"));
        }
        let target = installed_path(&self.data_root, &record.skill)?;
        let target_exists = match fs::symlink_metadata(&target) {
            Ok(_) => {
                let managed_root = fs::canonicalize(self.data_root.join("installed"))
                    .map_err(|_| SkillPublicError::new("unavailable"))?;
                let resolved =
                    fs::canonicalize(&target).map_err(|_| SkillPublicError::new("invalidState"))?;
                if !resolved.starts_with(&managed_root) || resolved == managed_root {
                    return Err(SkillPublicError::new("invalidState"));
                }
                true
            }
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => false,
            Err(_) => return Err(SkillPublicError::new("unavailable")),
        };
        next.revision = next
            .revision
            .checked_add(1)
            .ok_or_else(|| SkillPublicError::new("revisionConflict"))?;
        next.installed.remove(id);
        save_state(&self.data_root, &next)?;
        state.persisted = next;
        if target_exists {
            fs::remove_dir_all(&target).map_err(|_| SkillPublicError::new("unavailable"))?;
        }
        Ok(view(
            &record.skill,
            record.source,
            SkillInstallStateV1::Available,
            record.trust_state,
            state.persisted.revision,
        ))
    }

    pub fn read_file(
        &self,
        id: &str,
        file_id_value: &str,
        pending_token: Option<&str>,
    ) -> Result<SkillFilePreviewV1, SkillPublicError> {
        let state = self
            .state
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?;
        let (skill, root) = if let Some(token) = pending_token {
            let pending = state
                .pending
                .get(token)
                .ok_or_else(|| SkillPublicError::new("unknownFile"))?;
            if pending.skill.id != id {
                return Err(SkillPublicError::new("unknownFile"));
            }
            (&pending.skill, pending.root.clone())
        } else {
            if let Some(record) = state.persisted.installed.get(id) {
                (
                    &record.skill,
                    installed_path(&self.data_root, &record.skill)?,
                )
            } else {
                let skill = self
                    .bundled
                    .iter()
                    .find(|item| item.id == id)
                    .ok_or_else(|| SkillPublicError::new("unknownSkill"))?;
                (skill, self.bundle_root.join(id))
            }
        };
        let file = skill
            .files
            .iter()
            .find(|file| file_id(skill, &file.relative_path) == file_id_value)
            .ok_or_else(|| SkillPublicError::new("unknownFile"))?;
        let path = root.join(
            file.relative_path
                .replace('/', std::path::MAIN_SEPARATOR_STR),
        );
        let metadata =
            fs::symlink_metadata(&path).map_err(|_| SkillPublicError::new("unavailable"))?;
        if !metadata.file_type().is_file()
            || metadata.len() != file.size_bytes
            || metadata.len() > 8 * 1024 * 1024
        {
            return Err(SkillPublicError::new("digestMismatch"));
        }
        let bytes = fs::read(path).map_err(|_| SkillPublicError::new("unavailable"))?;
        if bytes.len() as u64 != file.size_bytes || sha256_bytes(&bytes) != file.sha256 {
            return Err(SkillPublicError::new("digestMismatch"));
        }
        let text = if bytes.len() <= 512 * 1024 {
            String::from_utf8(bytes).ok()
        } else {
            None
        };
        Ok(SkillFilePreviewV1 {
            kind: if text.is_none() {
                "binary"
            } else if file.relative_path.ends_with(".md") {
                "markdown"
            } else if file.relative_path.ends_with(".json") {
                "json"
            } else {
                "text"
            }
            .into(),
            size_bytes: file.size_bytes,
            text,
        })
    }
}
