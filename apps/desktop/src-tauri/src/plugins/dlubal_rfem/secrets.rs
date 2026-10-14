//! Dlubal credential policy and current-user secret storage.

use std::sync::{Arc, Mutex};

use crate::plugins::host::{
    installer::Installer,
    types::{valid_connector_id, PluginError, MAX_REVISION},
};

pub use crate::plugins::host::secrets::{CredentialValue as SecretValue, PluginSecretStore};

pub fn credential_target(connector: &str) -> Result<String, PluginError> {
    if !valid_connector_id(connector) {
        return Err(PluginError::InvalidContract);
    }
    Ok(format!(
        "plugin-runtime/connector/{connector}/field/dlubal-api-key"
    ))
}

#[cfg(windows)]
pub struct WindowsCredentialStore(Arc<windows_native_keyring_store::Store>);

#[cfg(windows)]
impl WindowsCredentialStore {
    pub fn new() -> Result<Self, PluginError> {
        windows_native_keyring_store::Store::new()
            .map(Self)
            .map_err(|_| PluginError::SecretStoreUnavailable)
    }

    fn entry(&self, connector: &str) -> Result<keyring_core::Entry, PluginError> {
        use keyring_core::api::CredentialStoreApi;
        let target = credential_target(connector)?;
        self.0
            .build(
                "plugin-runtime",
                connector,
                Some(&std::collections::HashMap::from([
                    ("target", target.as_str()),
                    ("persistence", "Local"),
                ])),
            )
            .map_err(|_| PluginError::SecretStoreUnavailable)
    }

    fn slot_entry(&self, target: &str) -> Result<keyring_core::Entry, PluginError> {
        use keyring_core::api::CredentialStoreApi;
        if !crate::plugins::host::secrets::valid_slot_target(target) {
            return Err(PluginError::InvalidContract);
        }
        self.0
            .build(
                "plugin-runtime",
                target,
                Some(&std::collections::HashMap::from([
                    ("target", target),
                    ("persistence", "Local"),
                ])),
            )
            .map_err(|_| PluginError::SecretStoreUnavailable)
    }
}

#[cfg(windows)]
impl PluginSecretStore for WindowsCredentialStore {
    fn read_target(&self, target: &str) -> Result<Option<SecretValue>, PluginError> {
        match self.slot_entry(target)?.get_secret() {
            Ok(bytes) => SecretValue::new(bytes)
                .map(Some)
                .map_err(|_| PluginError::SecretStateUnknown),
            Err(keyring_core::Error::NoEntry) => Ok(None),
            Err(_) => Err(PluginError::SecretStoreUnavailable),
        }
    }
    fn write_target(&self, target: &str, value: &SecretValue) -> Result<(), PluginError> {
        self.slot_entry(target)?
            .set_secret(value.expose())
            .map_err(|_| PluginError::SecretStoreUnavailable)
    }
    fn delete_target(&self, target: &str) -> Result<(), PluginError> {
        match self.slot_entry(target)?.delete_credential() {
            Ok(()) | Err(keyring_core::Error::NoEntry) => Ok(()),
            Err(_) => Err(PluginError::SecretStoreUnavailable),
        }
    }
    fn read(&self, connector: &str) -> Result<Option<SecretValue>, PluginError> {
        match self.entry(connector)?.get_secret() {
            Ok(bytes) => SecretValue::new(bytes)
                .map(Some)
                .map_err(|_| PluginError::SecretStateUnknown),
            Err(keyring_core::Error::NoEntry) => Ok(None),
            Err(_) => Err(PluginError::SecretStoreUnavailable),
        }
    }

    fn write(&self, connector: &str, value: &SecretValue) -> Result<(), PluginError> {
        self.entry(connector)?
            .set_secret(value.expose())
            .map_err(|_| PluginError::SecretStoreUnavailable)
    }

    fn delete(&self, connector: &str) -> Result<(), PluginError> {
        match self.entry(connector)?.delete_credential() {
            Ok(()) | Err(keyring_core::Error::NoEntry) => Ok(()),
            Err(_) => Err(PluginError::SecretStoreUnavailable),
        }
    }
}

pub struct SecretService {
    installer: Arc<Installer>,
    store: Arc<dyn PluginSecretStore>,
    mutation: Mutex<()>,
}

impl SecretService {
    pub(crate) fn store(&self) -> Arc<dyn PluginSecretStore> {
        self.store.clone()
    }

    pub(crate) fn owned_reference(
        &self,
        connector: &str,
        field_id: &str,
    ) -> Result<Option<crate::plugins::host::secrets::CredentialReference>, PluginError> {
        if field_id != "dlubal-api-key" {
            return Ok(None);
        }
        self.validate_reference(connector)?;
        Ok(Some(
            crate::plugins::host::secrets::CredentialReference::OwnedConnector(connector.into()),
        ))
    }

    pub(crate) fn retain_reference(&self, connector: &str) -> Result<(), PluginError> {
        self.validate_reference(connector)?;
        self.installer
            .retain_owned_slot_reference("dlubal-rfem", "dlubal-api-key", connector)
    }
    pub fn new(installer: Arc<Installer>, store: Arc<dyn PluginSecretStore>) -> Self {
        Self {
            installer,
            store,
            mutation: Mutex::new(()),
        }
    }

    pub fn save(
        &self,
        connector: &str,
        expected_revision: u64,
        value: &SecretValue,
    ) -> Result<u64, PluginError> {
        self.change(connector, expected_revision, Some(value))
    }

    pub fn delete(&self, connector: &str, expected_revision: u64) -> Result<u64, PluginError> {
        self.change(connector, expected_revision, None)
    }

    fn change(
        &self,
        connector: &str,
        expected: u64,
        value: Option<&SecretValue>,
    ) -> Result<u64, PluginError> {
        credential_target(connector)?;
        if expected >= MAX_REVISION {
            return Err(PluginError::InvalidContract);
        }
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::SecretStateUnknown)?;
        let next = expected + 1;
        let records = self.installer.records()?;
        let current = records
            .installations
            .iter()
            .find(|record| record.connector_instance_id == connector)
            .ok_or(PluginError::InvalidContract)?;
        if current.secret_revision != expected {
            return Err(PluginError::RevisionConflict);
        }
        let prior_pending = current.pending_secret_revision;
        let previous = self.store.read(connector)?;
        // A durable intent fences startup before the non-transactional native store mutation.
        // A pending intent after a crash requires a fresh manual replacement or deletion.
        self.installer.update_record(connector, |record| {
            if record.secret_revision != expected {
                return Err(PluginError::RevisionConflict);
            }
            record.pending_secret_revision = Some(next);
            record.verified_secret_revision = None;
            Ok(())
        })?;
        let changed = match value {
            Some(value) => self.store.write(connector, value),
            None => self.store.delete(connector),
        };
        if let Err(error) = changed {
            let rollback = match previous {
                Some(ref previous) => self.store.write(connector, previous),
                None => self.store.delete(connector),
            };
            if rollback.is_err() {
                return Err(PluginError::SecretStateUnknown);
            }
            self.installer
                .update_record(connector, |record| {
                    if record.secret_revision != expected
                        || record.pending_secret_revision != Some(next)
                    {
                        return Err(PluginError::SecretStateUnknown);
                    }
                    record.pending_secret_revision = prior_pending;
                    Ok(())
                })
                .map_err(|_| PluginError::SecretStateUnknown)?;
            return Err(error);
        }
        self.installer
            .update_record(connector, |record| {
                if record.secret_revision != expected
                    || record.pending_secret_revision != Some(next)
                {
                    return Err(PluginError::SecretStateUnknown);
                }
                record.secret_revision = next;
                record.pending_secret_revision = None;
                Ok(())
            })
            .map_err(|_| PluginError::SecretStateUnknown)?;
        self.installer
            .retain_owned_slot_reference("dlubal-rfem", "dlubal-api-key", connector)
            .map_err(|_| PluginError::SecretStateUnknown)?;
        Ok(next)
    }

    pub fn read_for_start(&self, connector: &str) -> Result<SecretValue, PluginError> {
        credential_target(connector)?;
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::SecretStateUnknown)?;
        self.validate_reference(connector)?;
        self.store
            .read(connector)?
            .ok_or(PluginError::MissingSecret)
    }

    /// The zeroizing value is dropped in this owner; callers receive presence only.
    pub fn configured(&self, connector: &str) -> Result<bool, PluginError> {
        credential_target(connector)?;
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::SecretStateUnknown)?;
        self.validate_reference(connector)?;
        Ok(self.store.read(connector)?.is_some())
    }

    fn validate_reference(&self, connector: &str) -> Result<(), PluginError> {
        if let Some(record) = self
            .installer
            .records()?
            .installations
            .into_iter()
            .find(|r| r.connector_instance_id == connector)
        {
            if record.release.package_id != "dlubal-rfem" {
                return Err(PluginError::InvalidContract);
            }
            if record.pending_secret_revision.is_some() {
                return Err(PluginError::SecretStateUnknown);
            }
            return Ok(());
        }
        let record = self
            .installer
            .package_records()?
            .into_iter()
            .find(|r| r.connector_instance_id == connector)
            .ok_or(PluginError::InvalidContract)?;
        if record.release.package_id != "dlubal-rfem" {
            return Err(PluginError::InvalidContract);
        }
        if record.pending_secret_revision.is_some() {
            return Err(PluginError::SecretStateUnknown);
        }
        Ok(())
    }
}
