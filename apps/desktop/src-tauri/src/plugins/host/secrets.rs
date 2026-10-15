//! Sensitive input in fixed private control transport, never a public response.
use serde::{Deserialize, Deserializer, Serialize, Serializer};
use std::fmt;
use zeroize::Zeroizing;

#[derive(Clone)]
pub struct SecretValue(Zeroizing<String>);

impl fmt::Debug for SecretValue {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("SecretValue([REDACTED])")
    }
}

impl<'de> Deserialize<'de> for SecretValue {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        String::deserialize(deserializer).map(|value| Self(Zeroizing::new(value)))
    }
}

impl Serialize for SecretValue {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        // Generated Agent consumers represent fixed authenticated private HTTP
        // inputs. This wrapper is never included in a public IPC response DTO.
        serializer.serialize_str(self.0.as_str())
    }
}

use super::{
    agent_contract_generated::{MaintenanceDecisionV1, MaintenanceRequestV1},
    installer::Installer,
    types::{PluginError, SecretSlotStatusV1, MAX_REVISION},
};
/// Deliberately has no Debug, Display, Clone, or Serialize implementation.
pub struct CredentialValue(Zeroizing<Vec<u8>>);

impl CredentialValue {
    pub fn new(bytes: Vec<u8>) -> Result<Self, PluginError> {
        let bytes = Zeroizing::new(bytes);
        let text = std::str::from_utf8(&bytes).map_err(|_| PluginError::InvalidContract)?;
        if text.is_empty() || bytes.len() > 4096 || text.chars().any(char::is_control) {
            return Err(PluginError::InvalidContract);
        }
        Ok(Self(bytes))
    }

    pub fn expose(&self) -> &[u8] {
        &self.0
    }

    pub(crate) fn expose_str(&self) -> &str {
        // Construction already validated UTF-8 and the bytes never change.
        std::str::from_utf8(&self.0).expect("validated secret buffer")
    }
}

pub trait PluginSecretStore: Send + Sync {
    fn read(&self, connector: &str) -> Result<Option<CredentialValue>, PluginError>;
    fn write(&self, connector: &str, value: &CredentialValue) -> Result<(), PluginError>;
    fn delete(&self, connector: &str) -> Result<(), PluginError>;
    fn read_target(&self, _target: &str) -> Result<Option<CredentialValue>, PluginError> {
        Err(PluginError::UnsupportedOperation)
    }
    fn write_target(&self, _target: &str, _value: &CredentialValue) -> Result<(), PluginError> {
        Err(PluginError::UnsupportedOperation)
    }
    fn delete_target(&self, _target: &str) -> Result<(), PluginError> {
        Err(PluginError::UnsupportedOperation)
    }
}

pub(crate) fn read_reference(
    store: &dyn PluginSecretStore,
    reference: &CredentialReference,
) -> Result<Option<CredentialValue>, PluginError> {
    match reference {
        CredentialReference::OwnedConnector(id) => store.read(id),
        CredentialReference::StableSlot(target) => store.read_target(target),
    }
}

pub(crate) fn delete_reference(
    store: &dyn PluginSecretStore,
    reference: &CredentialReference,
) -> Result<(), PluginError> {
    match reference {
        CredentialReference::OwnedConnector(id) => store.delete(id),
        CredentialReference::StableSlot(target) => store.delete_target(target),
    }
}

use std::sync::Arc;
use CredentialValue as NativeSecretValue;

/// Private exact ownership; never a public DTO or generated transport input.
#[derive(Clone, Serialize, Deserialize)]
#[serde(
    tag = "kind",
    content = "reference",
    rename_all = "camelCase",
    deny_unknown_fields
)]
pub enum CredentialReference {
    OwnedConnector(String),
    StableSlot(String),
}

pub(crate) fn valid_slot_target(target: &str) -> bool {
    target
        .strip_prefix("plugin-runtime/slot/")
        .is_some_and(|hex| {
            hex.len() == 64
                && hex
                    .bytes()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
        })
}

fn slot_reference(source: &str, package: &str, field: &str) -> CredentialReference {
    let bytes = super::trust::canonical_bytes(&serde_json::json!([source, package, field]))
        .expect("fixed scalar encoding");
    CredentialReference::StableSlot(format!(
        "plugin-runtime/slot/{}",
        super::trust::sha256(&bytes).trim_start_matches("sha256:")
    ))
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CredentialSlotRecord {
    pub field_id: String,
    pub reference: CredentialReference,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub owned_package_id: Option<String>,
    pub revision: u64,
    pub pending_revision: Option<u64>,
    pub verified_revision: Option<u64>,
    pub verified_resource_revision: Option<u64>,
    /// Last explicit reconciliation observation, never an authentication/presence authority.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub observed_presence: Option<bool>,
}

impl CredentialSlotRecord {
    pub(crate) fn validate(&self, source: &str, package: &str) -> Result<(), PluginError> {
        if !super::types::valid_domain_id(&self.field_id)
            || self.revision > MAX_REVISION
            || self
                .pending_revision
                .is_some_and(|r| r != self.revision.saturating_add(1) || r > MAX_REVISION)
            || self
                .verified_revision
                .is_some_and(|r| r != self.revision || self.pending_revision.is_some())
            || self
                .verified_resource_revision
                .is_some_and(|r| r == 0 || r > MAX_REVISION)
            || self.verified_revision.is_some() != self.verified_resource_revision.is_some()
        {
            return Err(PluginError::Tampered);
        }
        match &self.reference {
            CredentialReference::OwnedConnector(id)
                if super::types::valid_connector_id(id)
                    && self.owned_package_id.as_deref() == Some(package) =>
            {
                Ok(())
            }
            CredentialReference::StableSlot(target)
                if serde_json::to_value(&self.reference).ok()
                    == serde_json::to_value(slot_reference(source, package, &self.field_id))
                        .ok()
                    && valid_slot_target(target) =>
            {
                Ok(())
            }
            _ => Err(PluginError::Tampered),
        }
    }
}

pub struct SecretStore {
    installer: Arc<Installer>,
    store: Arc<dyn PluginSecretStore>,
}

impl SecretStore {
    pub fn new(installer: Arc<Installer>, store: Arc<dyn PluginSecretStore>) -> Self {
        Self { installer, store }
    }

    pub fn set_slot(
        &self,
        _package_id: &str,
        _field_id: &str,
        _expected_revision: u64,
        _value: NativeSecretValue,
    ) -> Result<SecretSlotStatusV1, PluginError> {
        Err(PluginError::UnsupportedOperation)
    }

    pub fn delete_slot(
        &self,
        _package_id: &str,
        _field_id: &str,
        _expected_revision: u64,
    ) -> Result<SecretSlotStatusV1, PluginError> {
        Err(PluginError::UnsupportedOperation)
    }

    pub fn set_slot_with_decision(
        &self,
        package_id: &str,
        field_id: &str,
        expected_revision: u64,
        request: &MaintenanceRequestV1,
        decision: &MaintenanceDecisionV1,
        value: NativeSecretValue,
    ) -> Result<SecretSlotStatusV1, PluginError> {
        self.change_slot(
            package_id,
            field_id,
            (
                serde_json::to_value(request).map_err(|_| PluginError::InvalidContract)?
                    ["expectedRevision"]
                    .as_u64()
                    .ok_or(PluginError::InvalidContract)?,
                serde_json::to_value(request).map_err(|_| PluginError::InvalidContract)?
                    ["resource"]["configurationRevision"]
                    .as_u64()
                    .ok_or(PluginError::InvalidContract)?,
                expected_revision,
            ),
            request,
            decision,
            Some(&value),
        )
    }

    pub fn delete_slot_with_decision(
        &self,
        package_id: &str,
        field_id: &str,
        expected_revision: u64,
        request: &MaintenanceRequestV1,
        decision: &MaintenanceDecisionV1,
    ) -> Result<SecretSlotStatusV1, PluginError> {
        self.change_slot(
            package_id,
            field_id,
            (
                serde_json::to_value(request).map_err(|_| PluginError::InvalidContract)?
                    ["expectedRevision"]
                    .as_u64()
                    .ok_or(PluginError::InvalidContract)?,
                serde_json::to_value(request).map_err(|_| PluginError::InvalidContract)?
                    ["resource"]["configurationRevision"]
                    .as_u64()
                    .ok_or(PluginError::InvalidContract)?,
                expected_revision,
            ),
            request,
            decision,
            None,
        )
    }

    /// Store and slot CAS revisions are distinct from the Agent snapshot revision in request.
    pub fn set_slot_with_owner_revision(
        &self,
        package_id: &str,
        field_id: &str,
        revisions: (u64, u64, u64),
        request: &MaintenanceRequestV1,
        decision: &MaintenanceDecisionV1,
        value: NativeSecretValue,
    ) -> Result<SecretSlotStatusV1, PluginError> {
        self.change_slot(
            package_id,
            field_id,
            revisions,
            request,
            decision,
            Some(&value),
        )
    }

    pub fn delete_slot_with_owner_revision(
        &self,
        package_id: &str,
        field_id: &str,
        revisions: (u64, u64, u64),
        request: &MaintenanceRequestV1,
        decision: &MaintenanceDecisionV1,
    ) -> Result<SecretSlotStatusV1, PluginError> {
        self.change_slot(package_id, field_id, revisions, request, decision, None)
    }

    /// Borrow plaintext only inside the protected bootstrap, after both owners' CAS checks.
    pub fn read_for_start(
        &self,
        package_id: &str,
        revisions: (u64, u64, u64),
        request: &MaintenanceRequestV1,
        decision: &MaintenanceDecisionV1,
    ) -> Result<std::collections::BTreeMap<String, NativeSecretValue>, PluginError> {
        let request = checked_maintenance(request, decision)?;
        if !matches!(request["action"].as_str(), Some("configure" | "verify"))
            || request["resource"]["identity"]["packageId"] != package_id
            || request["resource"]["secretRevision"].as_u64() != Some(revisions.2)
        {
            return Err(PluginError::AttachmentRejected);
        }
        self.installer.mutate_configuration(
            package_id,
            revisions.0,
            revisions.1,
            |configuration, _persist| {
                self.installer
                    .validate_configuration_resource(package_id, &request["resource"])?;
                if configuration.credential_bundle_revision()? != revisions.2 {
                    return Err(PluginError::RevisionConflict);
                }
                self.read_configuration_slots(package_id, configuration)
            },
        )
    }

    /// Only a configure grant for the old real resource may prepare a separately CAS-checked
    /// desired target. The old grant is never relabeled to the new credential bundle.
    pub fn read_for_prepared_target(
        &self,
        package_id: &str,
        expected_store_revision: u64,
        desired: &super::configuration::ConfigurationRecord,
        request: &MaintenanceRequestV1,
        decision: &MaintenanceDecisionV1,
    ) -> Result<std::collections::BTreeMap<String, NativeSecretValue>, PluginError> {
        let request = checked_maintenance(request, decision)?;
        let resource = &request["resource"];
        if request["action"] != "configure"
            || resource["identity"]["packageId"] != package_id
            || desired.package_id != package_id
            || desired.source_identity != super::marketplace::OFFICIAL_REPOSITORY
            || resource["resourceRevision"]
                .as_u64()
                .is_none_or(|revision| {
                    revision == 0 || revision != desired.effective_resource_revision
                })
            || resource["configurationRevision"]
                .as_u64()
                .is_none_or(|revision| revision == 0 || revision > desired.revision)
        {
            return Err(PluginError::AttachmentRejected);
        }
        self.installer.mutate_configuration(
            package_id,
            expected_store_revision,
            desired.revision,
            |configuration, _persist| {
                self.installer
                    .validate_configuration_resource(package_id, resource)?;
                if serde_json::to_value(&*configuration)
                    .map_err(|_| PluginError::InvalidContract)?
                    != serde_json::to_value(desired).map_err(|_| PluginError::InvalidContract)?
                {
                    return Err(PluginError::RevisionConflict);
                }
                configuration.credential_bundle_revision()?;
                self.read_configuration_slots(package_id, configuration)
            },
        )
    }

    fn read_configuration_slots(
        &self,
        package_id: &str,
        configuration: &super::configuration::ConfigurationRecord,
    ) -> Result<std::collections::BTreeMap<String, NativeSecretValue>, PluginError> {
        let installed = self
            .installer
            .package_records()?
            .into_iter()
            .find(|record| record.release.package_id == package_id)
            .ok_or(PluginError::InvalidContract)?;
        let manifest =
            super::manifest::parse_plugin_manifest(installed.trusted_plugin_root.as_bytes())?;
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        let mut values = std::collections::BTreeMap::new();
        for definition in &native.secret_slots {
            let (_, rules) = self.slot_configuration_rules(package_id, &definition.field_id)?;
            let value = match configuration
                .slots
                .iter()
                .find(|slot| slot.field_id == definition.field_id)
            {
                Some(slot) => {
                    slot.validate(&configuration.source_identity, package_id)?;
                    self.read_reference(&slot.reference)?
                }
                None => None,
            };
            if let Some(value) = value {
                super::manifest::validate_secret_scalar(
                    &rules.configuration_schema["properties"][&definition.field_id],
                    &value,
                )?;
                values.insert(definition.field_id.clone(), value);
            } else if rules.required_secret_fields.contains(&definition.field_id) {
                return Err(PluginError::MissingSecret);
            }
        }
        Ok(values)
    }

    pub fn reconcile_slot(
        &self,
        package_id: &str,
        field_id: &str,
        expected_revision: u64,
        request: &MaintenanceRequestV1,
        decision: &MaintenanceDecisionV1,
    ) -> Result<SecretSlotStatusV1, PluginError> {
        let request = checked_maintenance(request, decision)?;
        let resource = &request["resource"];
        if request["action"] != "configure" || resource["identity"]["packageId"] != package_id {
            return Err(PluginError::InvalidContract);
        }
        self.installer.mutate_configuration(
            package_id,
            request["expectedRevision"]
                .as_u64()
                .ok_or(PluginError::InvalidContract)?,
            resource["configurationRevision"]
                .as_u64()
                .ok_or(PluginError::InvalidContract)?,
            |configuration, persist| {
                self.installer
                    .validate_configuration_resource(package_id, resource)?;
                let bundle = configuration.committed_credential_bundle_revision()?;
                if resource["secretRevision"] != bundle {
                    return Err(PluginError::RevisionConflict);
                }
                bundle
                    .checked_add(1)
                    .filter(|next| *next <= MAX_REVISION)
                    .ok_or(PluginError::InvalidContract)?;
                let (definition, rules) = self.slot_configuration_rules(package_id, field_id)?;
                let record = configuration
                    .slots
                    .iter_mut()
                    .find(|s| s.field_id == field_id)
                    .ok_or(PluginError::InvalidContract)?;
                if record.revision != expected_revision
                    || record.pending_revision != expected_revision.checked_add(1)
                {
                    return Err(PluginError::RevisionConflict);
                }
                // No mutation or key comparison: only the current native presence is observed.
                let configured = self
                    .read_reference(&record.reference)
                    .map_err(|_| PluginError::SecretStateUnknown)?
                    .is_some();
                record.revision = record
                    .pending_revision
                    .ok_or(PluginError::SecretStateUnknown)?;
                record.pending_revision = None;
                record.verified_revision = None;
                record.verified_resource_revision = None;
                record.observed_presence = Some(configured);
                let revision = record.revision;
                persist(configuration).map_err(|_| PluginError::SecretStateUnknown)?;
                let required = rules.required_secret_fields.contains(&definition.field_id);
                Ok(SecretSlotStatusV1 {
                    field_id: field_id.into(),
                    component_id: definition.component_id,
                    required_for_engineering: required,
                    configured,
                    revision,
                    status: if configured {
                        super::types::PluginConnectionStateV1::StoredUnverified
                    } else if required {
                        super::types::PluginConnectionStateV1::MissingSecret
                    } else {
                        super::types::PluginConnectionStateV1::Unverified
                    },
                })
            },
        )
    }

    fn slot_configuration_rules(
        &self,
        package_id: &str,
        field_id: &str,
    ) -> Result<
        (
            super::types::SecretSlotV1,
            super::manifest::ConfigurationRules,
        ),
        PluginError,
    > {
        let installed = self
            .installer
            .package_records()?
            .into_iter()
            .find(|r| r.release.package_id == package_id)
            .ok_or(PluginError::InvalidContract)?;
        let manifest =
            super::manifest::parse_plugin_manifest(installed.trusted_plugin_root.as_bytes())?;
        let native = manifest
            .native
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        let definition = native
            .secret_slots
            .iter()
            .find(|s| s.field_id == field_id)
            .cloned()
            .ok_or(PluginError::InvalidContract)?;
        let path = self
            .installer
            .package_path(&installed.release)?
            .join(&native.configuration_schema_path);
        if std::fs::metadata(&path)
            .map_err(|_| PluginError::StorageUnavailable)?
            .len()
            > 65536
        {
            return Err(PluginError::InvalidContract);
        }
        let schema = serde_json::from_slice(
            &std::fs::read(path).map_err(|_| PluginError::StorageUnavailable)?,
        )
        .map_err(|_| PluginError::InvalidContract)?;
        Ok((
            definition,
            super::manifest::derive_configuration_rules(&schema, &native.secret_slots)?,
        ))
    }

    fn change_slot(
        &self,
        package_id: &str,
        field_id: &str,
        revisions: (u64, u64, u64),
        request: &MaintenanceRequestV1,
        decision: &MaintenanceDecisionV1,
        value: Option<&NativeSecretValue>,
    ) -> Result<SecretSlotStatusV1, PluginError> {
        let (expected_store, expected_configuration, expected_revision) = revisions;
        let request = checked_maintenance(request, decision)?;
        let resource = &request["resource"];
        if !super::types::valid_domain_id(field_id)
            || expected_revision >= MAX_REVISION
            || request["action"] != "configure"
            || resource["identity"]["packageId"] != package_id
            || resource["identity"]["sourceIdentity"] != super::marketplace::OFFICIAL_REPOSITORY
        {
            return Err(PluginError::InvalidContract);
        }
        if resource["configurationRevision"]
            .as_u64()
            .is_none_or(|revision| revision > expected_configuration)
        {
            return Err(PluginError::RevisionConflict);
        }
        self.installer.mutate_configuration(
            package_id,
            expected_store,
            expected_configuration,
            |configuration, persist| {
                let bundle = configuration.credential_bundle_revision()?;
                if resource["secretRevision"] != bundle {
                    return Err(PluginError::RevisionConflict);
                }
                bundle
                    .checked_add(1)
                    .filter(|next| *next <= MAX_REVISION)
                    .ok_or(PluginError::InvalidContract)?;
                let installed = self
                    .installer
                    .package_records()?
                    .into_iter()
                    .find(|r| r.release.package_id == package_id)
                    .ok_or(PluginError::InvalidContract)?;
                let release = &installed.release;
                if resource["pluginVersion"] != release.plugin_version.to_string()
                    || resource["artifactVariantId"] != release.artifact_variant_id
                    || resource["providerBuildId"] != release.provider_build_id
                    || resource["toolCatalogDigest"] != release.tool_catalog_digest
                {
                    return Err(PluginError::AttachmentRejected);
                }
                let manifest = super::manifest::parse_plugin_manifest(
                    installed.trusted_plugin_root.as_bytes(),
                )?;
                let slot = manifest
                    .native
                    .as_ref()
                    .and_then(|n| n.secret_slots.iter().find(|s| s.field_id == field_id))
                    .ok_or(PluginError::InvalidContract)?;
                let native = manifest
                    .native
                    .as_ref()
                    .ok_or(PluginError::InvalidContract)?;
                let schema_path = self
                    .installer
                    .package_path(release)?
                    .join(&native.configuration_schema_path);
                if std::fs::metadata(&schema_path)
                    .map_err(|_| PluginError::StorageUnavailable)?
                    .len()
                    > 65536
                {
                    return Err(PluginError::InvalidContract);
                }
                let full_schema: serde_json::Value = serde_json::from_slice(
                    &std::fs::read(schema_path).map_err(|_| PluginError::StorageUnavailable)?,
                )
                .map_err(|_| PluginError::InvalidContract)?;
                let rules = super::manifest::derive_configuration_rules(
                    &full_schema,
                    &native.secret_slots,
                )?;
                if let Some(value) = value {
                    super::manifest::validate_secret_scalar(
                        &rules.configuration_schema["properties"][field_id],
                        value,
                    )?;
                }
                let original = configuration
                    .slots
                    .iter()
                    .find(|s| s.field_id == field_id)
                    .cloned();
                let mut record = original.clone().unwrap_or_else(|| CredentialSlotRecord {
                    field_id: field_id.into(),
                    reference: slot_reference(&configuration.source_identity, package_id, field_id),
                    owned_package_id: None,
                    revision: 0,
                    pending_revision: None,
                    verified_revision: None,
                    verified_resource_revision: None,
                    observed_presence: None,
                });
                if record.revision != expected_revision {
                    return Err(PluginError::RevisionConflict);
                }
                record.validate(&configuration.source_identity, package_id)?;
                if let CredentialReference::OwnedConnector(id) = &record.reference {
                    // Retired references stay bound to their recorded package; a live foreign owner is never accepted.
                    if self.installer.package_records()?.iter().any(|r| {
                        &r.connector_instance_id == id && r.release.package_id != package_id
                    }) || self.installer.records()?.installations.iter().any(|r| {
                        &r.connector_instance_id == id && r.release.package_id != package_id
                    }) {
                        return Err(PluginError::InvalidContract);
                    }
                }
                let previous = self.read_reference(&record.reference)?;
                for slot in &mut configuration.slots {
                    slot.verified_revision = None;
                    slot.verified_resource_revision = None;
                }
                record.pending_revision = Some(expected_revision + 1);
                record.verified_revision = None;
                record.verified_resource_revision = None;
                record.observed_presence = None;
                configuration.slots.retain(|s| s.field_id != field_id);
                configuration.slots.push(record.clone());
                persist(configuration)?;
                let changed = match value {
                    Some(v) => self.write_reference(&record.reference, v),
                    None => self.delete_reference(&record.reference),
                };
                if let Err(error) = changed {
                    let rollback = match previous.as_ref() {
                        Some(v) => self.write_reference(&record.reference, v),
                        None => self.delete_reference(&record.reference),
                    };
                    if rollback.is_err() {
                        return Err(PluginError::SecretStateUnknown);
                    }
                    configuration.slots.retain(|s| s.field_id != field_id);
                    if let Some(mut original) = original {
                        original.verified_revision = None;
                        original.verified_resource_revision = None;
                        configuration.slots.push(original);
                    }
                    persist(configuration).map_err(|_| PluginError::SecretStateUnknown)?;
                    return Err(error);
                }
                record.revision += 1;
                record.pending_revision = None;
                record.observed_presence = Some(value.is_some());
                configuration.slots.retain(|s| s.field_id != field_id);
                configuration.slots.push(record.clone());
                persist(configuration).map_err(|_| PluginError::SecretStateUnknown)?;
                Ok(SecretSlotStatusV1 {
                    field_id: field_id.into(),
                    component_id: slot.component_id.clone(),
                    required_for_engineering: rules
                        .required_secret_fields
                        .iter()
                        .any(|f| f == field_id),
                    configured: value.is_some(),
                    revision: record.revision,
                    status: if value.is_some() {
                        super::types::PluginConnectionStateV1::StoredUnverified
                    } else if rules.required_secret_fields.iter().any(|f| f == field_id) {
                        super::types::PluginConnectionStateV1::MissingSecret
                    } else {
                        super::types::PluginConnectionStateV1::Unverified
                    },
                })
            },
        )
    }

    fn read_reference(
        &self,
        reference: &CredentialReference,
    ) -> Result<Option<NativeSecretValue>, PluginError> {
        read_reference(self.store.as_ref(), reference)
    }
    fn write_reference(
        &self,
        reference: &CredentialReference,
        value: &NativeSecretValue,
    ) -> Result<(), PluginError> {
        match reference {
            CredentialReference::OwnedConnector(id) => self.store.write(id, value),
            CredentialReference::StableSlot(target) => self.store.write_target(target, value),
        }
    }
    fn delete_reference(&self, reference: &CredentialReference) -> Result<(), PluginError> {
        delete_reference(self.store.as_ref(), reference)
    }

    pub fn status(
        &self,
        package_id: &str,
        field_id: &str,
        component_id: &str,
        required: bool,
    ) -> Result<SecretSlotStatusV1, PluginError> {
        self.status_with_owned_reference(package_id, field_id, component_id, required, None)
    }

    /// Accepts only a bounded exact result from the future read-only verifier owner.
    pub fn record_verification(
        &self,
        field_id: &str,
        request: &MaintenanceRequestV1,
        decision: &MaintenanceDecisionV1,
        completion: &super::agent_contract_generated::MaintenanceCompletionV1,
    ) -> Result<(), PluginError> {
        let value = checked_completion(request, decision, completion, "verify")?;
        let package = value["resource"]["identity"]["packageId"]
            .as_str()
            .ok_or(PluginError::InvalidContract)?;
        let configuration = self.installer.configuration(package)?;
        let slot_revision = configuration
            .slots
            .iter()
            .find(|slot| slot.field_id == field_id)
            .map_or(0, |slot| slot.revision);
        self.record_verification_with_owner_revision(
            field_id,
            (
                value["expectedRevision"]
                    .as_u64()
                    .ok_or(PluginError::InvalidContract)?,
                value["resource"]["configurationRevision"]
                    .as_u64()
                    .ok_or(PluginError::InvalidContract)?,
                slot_revision,
            ),
            request,
            decision,
            completion,
        )
    }

    pub fn record_verification_with_owner_revision(
        &self,
        field_id: &str,
        expected: (u64, u64, u64),
        request: &MaintenanceRequestV1,
        decision: &MaintenanceDecisionV1,
        completion: &super::agent_contract_generated::MaintenanceCompletionV1,
    ) -> Result<(), PluginError> {
        let request = checked_completion(request, decision, completion, "verify")?;
        let resource = &request["resource"];
        let package = resource["identity"]["packageId"]
            .as_str()
            .ok_or(PluginError::InvalidContract)?;
        let expected_bundle = resource["secretRevision"]
            .as_u64()
            .ok_or(PluginError::InvalidContract)?;
        self.installer.mutate_configuration(
            package,
            expected.0,
            expected.1,
            |configuration, persist| {
                if configuration.credential_bundle_revision()? != expected_bundle
                    || resource["configurationRevision"].as_u64() != Some(expected.1)
                {
                    return Err(PluginError::RevisionConflict);
                }
                self.installer
                    .validate_configuration_resource(package, resource)?;
                let slot = configuration
                    .slots
                    .iter_mut()
                    .find(|s| s.field_id == field_id)
                    .ok_or(PluginError::MissingSecret)?;
                if slot.revision != expected.2 || slot.pending_revision.is_some() {
                    return Err(PluginError::RevisionConflict);
                }
                if self.read_reference(&slot.reference)?.is_none() {
                    return Err(PluginError::MissingSecret);
                }
                slot.verified_revision = Some(slot.revision);
                slot.verified_resource_revision = resource["resourceRevision"].as_u64();
                persist(configuration)
            },
        )
    }

    pub(crate) fn status_with_owned_reference(
        &self,
        package_id: &str,
        field_id: &str,
        component_id: &str,
        required: bool,
        owned: Option<(CredentialReference, u64)>,
    ) -> Result<SecretSlotStatusV1, PluginError> {
        let configuration = self.installer.configuration(package_id)?;
        configuration.credential_bundle_revision()?;
        let slot = configuration.slots.iter().find(|s| s.field_id == field_id);
        if slot.is_some_and(|s| s.pending_revision.is_some()) {
            return Err(PluginError::SecretStateUnknown);
        }
        let configured = match slot {
            Some(s) => self.read_reference(&s.reference)?.is_some(),
            None => match owned.as_ref() {
                Some((reference, _)) => self.read_reference(reference)?.is_some(),
                None => false,
            },
        };
        Ok(SecretSlotStatusV1 {
            field_id: field_id.into(),
            component_id: component_id.into(),
            required_for_engineering: required,
            configured,
            revision: slot.map_or_else(
                || owned.as_ref().map_or(0, |(_, revision)| *revision),
                |s| s.revision,
            ),
            status: if configured {
                super::types::PluginConnectionStateV1::StoredUnverified
            } else if required {
                super::types::PluginConnectionStateV1::MissingSecret
            } else {
                super::types::PluginConnectionStateV1::Unverified
            },
        })
    }
}

pub(crate) fn checked_maintenance(
    request: &MaintenanceRequestV1,
    decision: &MaintenanceDecisionV1,
) -> Result<serde_json::Value, PluginError> {
    let request: serde_json::Value = serde_json::from_slice(
        &super::agent_contract_validation::encode_private_control(request)?,
    )
    .map_err(|_| PluginError::InvalidContract)?;
    let decision: serde_json::Value = serde_json::from_slice(
        &super::agent_contract_validation::encode_private_control(decision)?,
    )
    .map_err(|_| PluginError::InvalidContract)?;
    if decision["status"] != "granted" {
        return Err(PluginError::PluginBusy);
    }
    if decision["operationId"] != request["operationId"]
        || decision["resource"] != request["resource"]
        || decision["revision"] != request["expectedRevision"]
        || decision["threadIds"]
            .as_array()
            .is_none_or(|ids| !ids.is_empty())
    {
        return Err(PluginError::AttachmentRejected);
    }
    Ok(request)
}

pub(crate) fn checked_completion(
    request: &MaintenanceRequestV1,
    decision: &MaintenanceDecisionV1,
    completion: &super::agent_contract_generated::MaintenanceCompletionV1,
    action: &str,
) -> Result<serde_json::Value, PluginError> {
    let request = checked_maintenance(request, decision)?;
    let completion: serde_json::Value = serde_json::from_slice(
        &super::agent_contract_validation::encode_private_control(completion)?,
    )
    .map_err(|_| PluginError::InvalidContract)?;
    if request["action"] != action
        || completion["action"] != action
        || completion["observed"] != "completed"
        || completion["operationId"] != request["operationId"]
        || completion["resource"] != request["resource"]
        || completion["expectedRevision"] != request["expectedRevision"]
    {
        return Err(PluginError::AttachmentRejected);
    }
    Ok(request)
}
