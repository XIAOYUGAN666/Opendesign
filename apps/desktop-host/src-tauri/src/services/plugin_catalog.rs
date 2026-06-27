use std::path::Path;

use anyhow::Result;

use crate::domain::{mcp_manifest::McpManifest, plugin_catalog::PluginCatalogEntry};

pub fn list_plugins_from(package_dir: &Path) -> Result<Vec<PluginCatalogEntry>> {
    let manifest = McpManifest::from_path(&package_dir.join("manifest.json"))?;
    let installed = package_dir.join("server.py").is_file();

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
