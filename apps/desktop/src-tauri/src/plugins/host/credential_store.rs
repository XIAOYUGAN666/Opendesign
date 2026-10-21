//! Current-user Windows storage for validated generic plugin secret slots.
pub(crate) fn open(
) -> Result<std::sync::Arc<dyn super::secrets::PluginSecretStore>, super::types::PluginError> {
    #[cfg(windows)]
    {
        Ok(std::sync::Arc::new(WindowsCredentialStore::new()?))
    }
    #[cfg(not(windows))]
    {
        Err(super::types::PluginError::SecretStoreUnavailable)
    }
}
#[cfg(windows)]
use super::{
    secrets::{CredentialValue as SecretValue, PluginSecretStore},
    types::PluginError,
};
#[cfg(windows)]
use std::sync::Arc;

#[cfg(windows)]
pub struct WindowsCredentialStore(Arc<windows_native_keyring_store::Store>);

#[cfg(windows)]
impl WindowsCredentialStore {
    pub fn new() -> Result<Self, PluginError> {
        windows_native_keyring_store::Store::new()
            .map(Self)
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
}
