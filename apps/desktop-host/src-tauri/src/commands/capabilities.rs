use anyhow::Result;

use crate::{
    domain::capability_registry::CapabilityRegistrySnapshot,
    services::{
        capability_registry_store::CapabilityRegistryStore,
        config_store::default_capability_registry_path,
    },
};

#[tauri::command]
pub async fn get_capability_registry() -> Result<CapabilityRegistrySnapshot, String> {
    CapabilityRegistryStore::new(default_capability_registry_path())
        .read_existing()
        .map_err(|error| error.to_string())
}
