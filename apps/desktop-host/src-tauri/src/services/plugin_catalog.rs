use std::{fs, path::Path};

use anyhow::{Context, Result};

use crate::domain::plugin_catalog::PluginCatalogEntry;

pub fn list_plugins_from(package_dir: &Path) -> Result<Vec<PluginCatalogEntry>> {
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
    let installed = package_dir
        .join("dlubal_rfem_mcp")
        .join("__main__.py")
        .is_file();

    Ok(vec![PluginCatalogEntry {
        id: format!("{package_slug}-mcp_server"),
        name,
        version,
        description,
        kind: "mcp".to_string(),
        install_state: if installed {
            "installed"
        } else {
            "not_installed"
        }
        .to_string(),
    }])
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
