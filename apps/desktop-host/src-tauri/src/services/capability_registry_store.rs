use std::{fs, io::Write, path::PathBuf};

use anyhow::{anyhow, Context, Result};

use crate::domain::{
    capability_registry::{CapabilityRegistrySnapshot, CapabilitySnapshot},
    provider_manifest::ProviderManifest,
};

#[derive(Debug, Clone)]
pub struct CapabilityRegistryStore {
    path: PathBuf,
}

impl CapabilityRegistryStore {
    pub fn new(path: PathBuf) -> Self {
        Self { path }
    }

    pub fn register_manifest(
        &self,
        manifest: &ProviderManifest,
    ) -> Result<CapabilityRegistrySnapshot> {
        let mut snapshot = self.read_or_empty()?;
        reject_capability_conflicts(&snapshot, manifest)?;

        snapshot
            .capabilities
            .retain(|capability| capability.provider_id != manifest.id);
        snapshot
            .capabilities
            .extend(
                manifest
                    .capabilities
                    .iter()
                    .map(|capability| CapabilitySnapshot {
                        capability_id: capability.capability_id.clone(),
                        provider_id: manifest.id.clone(),
                        domain: capability.domain.clone(),
                        resource_type: capability.resource_type.clone(),
                        actions: capability.actions.clone(),
                        risks: capability.risks.clone(),
                        execution: manifest.execution.clone(),
                        display_name: Some(manifest.name.clone()),
                        description: manifest.description.clone(),
                        source_manifest_id: Some(manifest.id.clone()),
                        source_manifest_version: Some(manifest.version.clone()),
                        profiles: capability.profiles.clone(),
                    }),
            );

        snapshot.capabilities.sort_by(|left, right| {
            left.provider_id
                .cmp(&right.provider_id)
                .then(left.capability_id.cmp(&right.capability_id))
        });
        self.write(&snapshot)
            .context("Failed to persist capability registry")?;
        Ok(snapshot)
    }

    pub fn read_existing(&self) -> Result<CapabilityRegistrySnapshot> {
        let raw = fs::read_to_string(&self.path).with_context(|| {
            format!(
                "Failed to read capability registry: {}",
                self.path.display()
            )
        })?;
        serde_json::from_str(&raw)
            .with_context(|| format!("Invalid capability registry: {}", self.path.display()))
    }

    pub fn read_or_default(&self) -> Result<CapabilityRegistrySnapshot> {
        if self.path.exists() {
            self.read_existing()
        } else {
            Ok(default_capability_registry())
        }
    }

    pub fn write(&self, snapshot: &CapabilityRegistrySnapshot) -> Result<()> {
        let parent = self
            .path
            .parent()
            .ok_or_else(|| anyhow!("Capability registry path has no parent"))?;
        fs::create_dir_all(parent)?;

        let mut temp = tempfile::NamedTempFile::new_in(parent)?;
        temp.write_all(serde_json::to_string_pretty(snapshot)?.as_bytes())?;
        temp.write_all(b"\n")?;
        temp.flush()?;
        temp.as_file().sync_all()?;
        temp.persist(&self.path).map_err(|error| error.error)?;
        Ok(())
    }

    fn read_or_empty(&self) -> Result<CapabilityRegistrySnapshot> {
        if self.path.exists() {
            self.read_existing()
        } else {
            Ok(default_capability_registry())
        }
    }
}

fn reject_capability_conflicts(
    snapshot: &CapabilityRegistrySnapshot,
    manifest: &ProviderManifest,
) -> Result<()> {
    for manifest_capability in &manifest.capabilities {
        if let Some(existing) = snapshot.capabilities.iter().find(|capability| {
            capability.capability_id == manifest_capability.capability_id
                && capability.provider_id != manifest.id
        }) {
            return Err(anyhow!(
                "Capability conflict: {} is already registered by {}",
                manifest_capability.capability_id,
                existing.provider_id
            ));
        }
    }
    Ok(())
}

fn default_capability_registry() -> CapabilityRegistrySnapshot {
    CapabilityRegistrySnapshot {
        version: 1,
        capabilities: vec![
            CapabilitySnapshot {
                capability_id: "system_status".to_string(),
                provider_id: "opendesign-system".to_string(),
                domain: "system".to_string(),
                resource_type: "runtime_status".to_string(),
                actions: vec!["read".to_string()],
                risks: vec!["read".to_string()],
                execution: "server".to_string(),
                display_name: Some("OpenDesign System".to_string()),
                description: Some("Read OpenDesign runtime status.".to_string()),
                source_manifest_id: None,
                source_manifest_version: None,
                profiles: serde_json::json!({}),
            },
            CapabilitySnapshot {
                capability_id: "web_search".to_string(),
                provider_id: "opendesign-system".to_string(),
                domain: "web".to_string(),
                resource_type: "external_web".to_string(),
                actions: vec!["read".to_string(), "search".to_string()],
                risks: vec!["read".to_string(), "external_effect".to_string()],
                execution: "server".to_string(),
                display_name: Some("OpenDesign System".to_string()),
                description: Some("Search current web information.".to_string()),
                source_manifest_id: None,
                source_manifest_version: None,
                profiles: serde_json::json!({}),
            },
        ],
    }
}
