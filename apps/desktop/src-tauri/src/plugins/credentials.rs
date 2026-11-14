//! Current-user credential storage for verified plugin slots.

use keyring_core::api::CredentialStoreApi;
use sha2::{Digest, Sha256};
use windows_native_keyring_store::Store;
use zeroize::Zeroizing;

pub(crate) fn slot_target(source: &str, package: &str, field: &str) -> String {
    let bytes = serde_json::to_vec(&[source, package, field]).expect("serializable strings");
    let checksum: String = Sha256::digest(bytes)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    format!("plugin-runtime/slot/{checksum}")
}

fn entry(target: &str) -> Result<keyring_core::Entry, keyring_core::Error> {
    let store = Store::new()?;
    store.build(
        "plugin-runtime",
        target,
        Some(&std::collections::HashMap::from([
            ("target", target),
            ("persistence", "Local"),
        ])),
    )
}

pub(crate) fn write_slot(
    source: &str,
    package: &str,
    field: &str,
    value: Zeroizing<Vec<u8>>,
) -> Result<(), keyring_core::Error> {
    entry(&slot_target(source, package, field))?.set_secret(&value)
}

pub(crate) fn delete_slot(
    source: &str,
    package: &str,
    field: &str,
) -> Result<(), keyring_core::Error> {
    match entry(&slot_target(source, package, field))?.delete_credential() {
        Ok(()) | Err(keyring_core::Error::NoEntry) => Ok(()),
        Err(error) => Err(error),
    }
}
