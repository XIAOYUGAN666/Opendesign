use std::path::Path;

use anyhow::Result;

use crate::{
    domain::{plugin_catalog::PluginCatalogEntry, provider_manifest::ProviderManifest},
    services::capability_registry_store::CapabilityRegistryStore,
};

pub const RFEM_PROVIDER_ID: &str = "dlubal-rfem-mcp_server";

pub fn list_plugins_from(
    capability_store: &CapabilityRegistryStore,
    package_dir: &Path,
) -> Result<Vec<PluginCatalogEntry>> {
    let manifest = ProviderManifest::from_path(&package_dir.join("manifest.json"))?;
    let registry = capability_store.read_or_default()?;
    let installed = registry
        .capabilities
        .iter()
        .any(|capability| capability.provider_id == manifest.id);

    Ok(vec![PluginCatalogEntry {
        id: manifest.id,
        name: manifest.name,
        version: manifest.version,
        description: manifest.description.unwrap_or_default(),
        kind: manifest.kind,
        install_state: if installed {
            "installed"
        } else {
            "not_installed"
        }
        .to_string(),
    }])
}
