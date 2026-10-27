//! Publishes package-owned skills without reading any standalone skill state.
use super::{
    agent_connection::AgentSkillClient, snapshot::SkillHostSnapshotV1, types::SkillPublicError,
};
use crate::plugins::{
    local_skill_package::PackageOrigin,
    manager::PluginManager,
    skill_files::{sha256_bytes, SkillFileV1},
};
use base64::{engine::general_purpose::STANDARD, Engine as _};
use std::sync::{Arc, Mutex, Weak};
use uuid::Uuid;

pub struct PackageSkillPublisher {
    plugins: Mutex<Weak<PluginManager>>,
    host_generation: String,
    snapshot_revision: Mutex<(String, u64)>,
    publication: tokio::sync::Mutex<()>,
    agent: Mutex<Option<Arc<AgentSkillClient>>>,
}

#[derive(Default)]
pub struct PackagePublisherState(Arc<PackageSkillPublisher>);

impl PackagePublisherState {
    pub(crate) fn manager(&self) -> Arc<PackageSkillPublisher> {
        self.0.clone()
    }
}

impl Default for PackageSkillPublisher {
    fn default() -> Self {
        Self {
            plugins: Mutex::new(Weak::new()),
            host_generation: Uuid::new_v4().to_string(),
            snapshot_revision: Mutex::new((String::new(), 0)),
            publication: tokio::sync::Mutex::new(()),
            agent: Mutex::new(None),
        }
    }
}

impl PackageSkillPublisher {
    pub(crate) fn bind_plugins(
        &self,
        plugins: &Arc<PluginManager>,
    ) -> Result<(), SkillPublicError> {
        *self
            .plugins
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))? = Arc::downgrade(plugins);
        Ok(())
    }
    #[cfg(test)]
    pub(crate) fn bootstrap_snapshot(&self) -> Result<SkillHostSnapshotV1, SkillPublicError> {
        self.build_snapshot(false)
    }
    pub(crate) fn host_snapshot(&self) -> Result<SkillHostSnapshotV1, SkillPublicError> {
        self.build_snapshot(true)
    }
    fn build_snapshot(
        &self,
        include_plugins: bool,
    ) -> Result<SkillHostSnapshotV1, SkillPublicError> {
        let plugins = self
            .plugins
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?
            .upgrade()
            .ok_or_else(|| SkillPublicError::new("unavailable"))?;
        let mut skills = Vec::new();
        for item in plugins
            .local_skills()
            .map_err(|_| SkillPublicError::new("digestMismatch"))?
        {
            let kind = match &item.origin {
                PackageOrigin::Local => "local",
                PackageOrigin::Official { .. } => "official",
            };
            let source_id = format!(
                "package-{}",
                &sha256_bytes(format!("{kind}\0{}", item.package_id).as_bytes())[7..23]
            );
            let files: Vec<_> = item.files.into_iter().map(|(path, bytes)| serde_json::json!({"relativePath": path, "digest": sha256_bytes(&bytes), "contentBase64": STANDARD.encode(bytes)})).collect();
            skills.push(serde_json::from_value(serde_json::json!({"id": format!("{source_id}--{}", item.skill.id), "digest": item.skill.digest, "source": "package", "trusted": true, "files": files,
                "sourceIdentity": {"kind": "package", "sourceId": source_id, "skillId": item.skill.id, "packageIdentity": {"kind": kind, "packageId": item.package_id}, "contentDigest": item.skill.digest}})).map_err(|_| SkillPublicError::new("invalidRequest"))?);
        }
        if include_plugins {
            for item in plugins.installed_skills().map_err(|error| {
                use crate::plugins::host::types::PluginError;
                SkillPublicError::new(match error {
                    PluginError::RevisionConflict => "revisionConflict",
                    PluginError::UntrustedRelease | PluginError::ReleaseRevoked => "trustRequired",
                    PluginError::StorageUnavailable => "unavailable",
                    PluginError::InvalidContract | PluginError::UnsafeArchive => "invalidRequest",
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
                    .map(|(path, bytes)| SkillFileV1 {
                        relative_path: path.clone(),
                        sha256: sha256_bytes(bytes),
                        size_bytes: bytes.len() as u64,
                    })
                    .collect();
                let digest = sha256_bytes(
                    &serde_json::to_vec(&inventory)
                        .map_err(|_| SkillPublicError::new("invalidRequest"))?,
                );
                let files: Vec<_> = item.skill.files.into_iter().map(|(path, bytes)| serde_json::json!({"relativePath": path, "digest": sha256_bytes(&bytes), "contentBase64": STANDARD.encode(bytes)})).collect();
                skills.push(serde_json::from_value(serde_json::json!({"id": format!("{source_id}--{}", item.skill.id), "digest": digest, "source": "plugin", "trusted": true, "files": files,
                    "sourceIdentity": {"kind": "plugin", "sourceId": source_id, "skillId": item.skill.id, "pluginIdentity": {"sourceIdentity": source, "packageId": item.package_id}, "packageVersion": item.package_version, "contentDigest": digest}})).map_err(|_| SkillPublicError::new("invalidRequest"))?);
            }
        }
        if skills.len() > 256 {
            return Err(SkillPublicError::new("requestTooLarge"));
        }
        let fingerprint = sha256_bytes(
            &serde_json::to_vec(&skills).map_err(|_| SkillPublicError::new("invalidRequest"))?,
        );
        let mut revision = self
            .snapshot_revision
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?;
        if revision.0 != fingerprint {
            revision.1 = revision
                .1
                .checked_add(1)
                .ok_or_else(|| SkillPublicError::new("revisionConflict"))?;
            revision.0 = fingerprint;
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
            revision: revision.1,
            skills,
        })
    }
    async fn publish_stable(
        &self,
        client: &AgentSkillClient,
        include_plugins: bool,
    ) -> Result<(), SkillPublicError> {
        for _ in 0..3 {
            let snapshot = self.build_snapshot(include_plugins)?;
            client.publish(&snapshot).await?;
            if self.build_snapshot(include_plugins)?.revision == snapshot.revision {
                return Ok(());
            }
        }
        Err(SkillPublicError::new("revisionConflict"))
    }
    async fn synchronize_snapshot(
        &self,
        client: AgentSkillClient,
        include_plugins: bool,
    ) -> Result<(), SkillPublicError> {
        let _guard = self.publication.lock().await;
        *self
            .agent
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))? = Some(Arc::new(client.clone()));
        self.publish_stable(&client, include_plugins).await
    }
    #[cfg(test)]
    pub(crate) async fn synchronize(
        &self,
        client: AgentSkillClient,
    ) -> Result<(), SkillPublicError> {
        self.synchronize_snapshot(client, true).await
    }
    pub(crate) async fn synchronize_bootstrap(
        &self,
        client: AgentSkillClient,
    ) -> Result<(), SkillPublicError> {
        self.synchronize_snapshot(client, false).await
    }
    pub(crate) async fn synchronize_current(&self) -> Result<(), SkillPublicError> {
        let _guard = self.publication.lock().await;
        let client = self
            .agent
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?
            .clone();
        if let Some(client) = client {
            self.reconcile_or_publish(&client).await?;
        }
        Ok(())
    }
    pub(crate) async fn synchronize_required(&self) -> Result<(), SkillPublicError> {
        let _guard = self.publication.lock().await;
        let client = self
            .agent
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?
            .clone()
            .ok_or_else(|| SkillPublicError::new("agentUnavailable"))?;
        self.reconcile_or_publish(&client).await
    }
    async fn reconcile_or_publish(
        &self,
        client: &AgentSkillClient,
    ) -> Result<(), SkillPublicError> {
        let snapshot = self.host_snapshot()?;
        if client.is_acknowledged(&snapshot).await? {
            if self.host_snapshot()?.revision == snapshot.revision {
                return Ok(());
            }
            return Err(SkillPublicError::new("revisionConflict"));
        }
        self.publish_stable(client, true).await
    }
}
