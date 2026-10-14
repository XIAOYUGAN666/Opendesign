//! Private package configuration retained by the existing installation snapshot.
use serde::{Deserialize, Serialize};
use serde_json::Value;

use super::types::{valid_domain_id, PluginError, MAX_REVISION};

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConfigurationRecord {
    pub source_identity: String,
    pub package_id: String,
    pub revision: u64,
    pub effective_resource_revision: u64,
    pub values: Value,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub slots: Vec<super::secrets::CredentialSlotRecord>,
}

impl ConfigurationRecord {
    /// Resource credential epoch; every field retains its own independent CAS revision.
    pub fn credential_bundle_revision(&self) -> Result<u64, PluginError> {
        if self
            .slots
            .iter()
            .any(|slot| slot.pending_revision.is_some())
        {
            return Err(PluginError::SecretStateUnknown);
        }
        self.committed_credential_bundle_revision()
    }

    pub(crate) fn committed_credential_bundle_revision(&self) -> Result<u64, PluginError> {
        self.slots.iter().try_fold(0_u64, |sum, slot| {
            sum.checked_add(slot.revision)
                .filter(|revision| *revision <= MAX_REVISION)
                .ok_or(PluginError::InvalidContract)
        })
    }
    pub(crate) fn empty(package_id: &str) -> Self {
        Self {
            source_identity: super::marketplace::OFFICIAL_REPOSITORY.into(),
            package_id: package_id.into(),
            revision: 0,
            effective_resource_revision: 0,
            values: serde_json::json!({}),
            slots: Vec::new(),
        }
    }

    pub(crate) fn validate(&self) -> Result<(), PluginError> {
        if self.source_identity != super::marketplace::OFFICIAL_REPOSITORY
            || !valid_domain_id(&self.package_id)
            || self.revision > MAX_REVISION
            || self.effective_resource_revision > self.revision
            || !self.values.is_object()
        {
            return Err(PluginError::Tampered);
        }
        let mut fields = std::collections::BTreeSet::new();
        if self.slots.len() > 32 {
            return Err(PluginError::Tampered);
        }
        for slot in &self.slots {
            slot.validate(&self.source_identity, &self.package_id)?;
            if !fields.insert(&slot.field_id) {
                return Err(PluginError::Tampered);
            }
        }
        self.committed_credential_bundle_revision()
            .map_err(|_| PluginError::Tampered)?;
        Ok(())
    }
}
