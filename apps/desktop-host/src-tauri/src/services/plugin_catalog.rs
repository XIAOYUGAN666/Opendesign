use std::path::Path;

use anyhow::{anyhow, Result};

use crate::{
    domain::{
        mcp_manifest::McpManifest, plugin_catalog::PluginCatalogEntry,
        tool_manifest::ToolRegistrySnapshot,
    },
    services::{rfem_runtime::RfemInstallRuntime, tool_registry_store::ToolRegistryStore},
};

pub const RFEM_PROVIDER_ID: &str = "dlubal-rfem-mcp_server";

pub fn list_plugins_from(
    store: &ToolRegistryStore,
    package_dir: &Path,
) -> Result<Vec<PluginCatalogEntry>> {
    let manifest = McpManifest::from_path(&package_dir.join("manifest.json"))?;
    let registry = store.read_or_default()?;
    let installed = registry
        .providers
        .iter()
        .any(|provider| provider.id == manifest.id);

    Ok(vec![PluginCatalogEntry {
        id: manifest.id,
        name: manifest.name,
        version: manifest.version,
        description: manifest.description,
        kind: "mcp".to_string(),
        install_state: if installed {
            "installed"
        } else {
            "not_installed"
        }
        .to_string(),
    }])
}

pub async fn install_plugin_with_runtime(
    plugin_id: &str,
    runtime: &RfemInstallRuntime,
    store: &ToolRegistryStore,
    run_preflight: bool,
) -> Result<ToolRegistrySnapshot> {
    if plugin_id != RFEM_PROVIDER_ID {
        return Err(anyhow!("Unsupported plugin: {plugin_id}"));
    }
    if run_preflight {
        runtime.preflight().await?;
    }
    let manifest = McpManifest::from_path(&runtime.manifest_path())?;
    store.register_manifest(&manifest, None, "stopped")
}
