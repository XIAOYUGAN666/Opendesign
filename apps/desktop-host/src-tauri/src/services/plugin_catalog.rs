use std::{fs, path::Path};

use anyhow::{Context, Result};

use crate::{
    domain::plugin_catalog::PluginCatalogEntry,
    services::connector_instance_registry::{
        ensure_connector_instance_id, load_connector_instance_registry,
        mark_connector_bootstrap_completed,
    },
};

pub fn list_plugins_from(package_dir: &Path) -> Result<Vec<PluginCatalogEntry>> {
    list_plugins_with_instance_id(package_dir, None)
}

pub fn list_plugins_from_with_registry(
    package_dir: &Path,
    app_data_dir: &Path,
) -> Result<Vec<PluginCatalogEntry>> {
    let server_id = server_id_from_package_dir(package_dir);
    bootstrap_first_party_connector(app_data_dir, package_dir, &server_id)?;
    let registry = load_connector_instance_registry(app_data_dir)?;
    list_plugins_with_instance_id(package_dir, registry.instances.get(&server_id).cloned())
}

pub fn bootstrap_first_party_connector(
    app_data_dir: &Path,
    package_dir: &Path,
    server_id: &str,
) -> Result<()> {
    let registry = load_connector_instance_registry(app_data_dir)?;
    if registry.bootstrap_completed || !rfem_entrypoint(package_dir).is_file() {
        return Ok(());
    }
    ensure_connector_instance_id(app_data_dir, server_id)?;
    mark_connector_bootstrap_completed(app_data_dir)
}

fn list_plugins_with_instance_id(
    package_dir: &Path,
    connector_instance_id: Option<String>,
) -> Result<Vec<PluginCatalogEntry>> {
    let pyproject = fs::read_to_string(package_dir.join("pyproject.toml")).with_context(|| {
        format!(
            "Failed to read MCP server package metadata: {}",
            package_dir.join("pyproject.toml").display()
        )
    })?;
    let package_slug = package_dir
        .file_name()
        .and_then(|name| name.to_str())
        .unwrap_or("mcp-server");
    let name = project_field(&pyproject, "name").unwrap_or_else(|| package_slug.to_string());
    let version = project_field(&pyproject, "version").unwrap_or_else(|| "local".to_string());
    let description = project_field(&pyproject, "description").unwrap_or_default();
    Ok(vec![PluginCatalogEntry {
        id: server_id_from_package_dir(package_dir),
        connector_instance_id: connector_instance_id.clone(),
        name,
        version,
        description,
        kind: "mcp".to_string(),
        install_state: if connector_instance_id.is_some() {
            "installed"
        } else {
            "not_installed"
        }
        .to_string(),
    }])
}

fn server_id_from_package_dir(package_dir: &Path) -> String {
    let package_slug = package_dir
        .file_name()
        .and_then(|name| name.to_str())
        .unwrap_or("mcp-server");
    format!("{package_slug}-mcp_server")
}

fn rfem_entrypoint(package_dir: &Path) -> std::path::PathBuf {
    package_dir.join("dlubal_rfem_mcp").join("__main__.py")
}

fn project_field(pyproject: &str, field: &str) -> Option<String> {
    let mut in_project = false;
    for line in pyproject.lines() {
        let line = line.trim();
        if line == "[project]" {
            in_project = true;
            continue;
        }
        if in_project && line.starts_with('[') {
            return None;
        }
        if !in_project {
            continue;
        }
        let Some((name, value)) = line.split_once('=') else {
            continue;
        };
        if name.trim() != field {
            continue;
        }
        return Some(value.trim().trim_matches('"').to_string());
    }
    None
}
