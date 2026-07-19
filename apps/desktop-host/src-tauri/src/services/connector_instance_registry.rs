use std::{
    collections::BTreeMap,
    fs,
    path::{Path, PathBuf},
};

use anyhow::{anyhow, Context, Result};
use serde::{Deserialize, Serialize};

const REGISTRY_FILE_NAME: &str = "connector-instance-registry.json";
const SCHEMA_VERSION: u32 = 1;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ConnectorInstanceRegistry {
    pub schema_version: u32,
    #[serde(default)]
    pub bootstrap_completed: bool,
    #[serde(default)]
    pub instances: BTreeMap<String, String>,
}

impl Default for ConnectorInstanceRegistry {
    fn default() -> Self {
        Self {
            schema_version: SCHEMA_VERSION,
            bootstrap_completed: false,
            instances: BTreeMap::new(),
        }
    }
}

pub fn connector_instance_registry_path(app_data_dir: &Path) -> PathBuf {
    app_data_dir.join(REGISTRY_FILE_NAME)
}

pub fn load_connector_instance_registry(app_data_dir: &Path) -> Result<ConnectorInstanceRegistry> {
    let path = connector_instance_registry_path(app_data_dir);
    if !path.is_file() {
        return Ok(ConnectorInstanceRegistry::default());
    }
    let registry: ConnectorInstanceRegistry =
        serde_json::from_str(&fs::read_to_string(&path).with_context(|| {
            format!(
                "Failed to read connector instance registry: {}",
                path.display()
            )
        })?)
        .with_context(|| {
            format!(
                "Failed to parse connector instance registry: {}",
                path.display()
            )
        })?;
    if registry.schema_version != SCHEMA_VERSION {
        return Err(anyhow!(
            "Unsupported connector instance registry schema version"
        ));
    }
    for instance_id in registry.instances.values() {
        validate_connector_instance_id(instance_id)?;
    }
    Ok(registry)
}

pub fn ensure_connector_instance_id(app_data_dir: &Path, server_id: &str) -> Result<String> {
    let mut registry = load_connector_instance_registry(app_data_dir)?;
    if let Some(instance_id) = registry.instances.get(server_id) {
        return Ok(instance_id.clone());
    }
    let instance_id = new_connector_instance_id()?;
    registry
        .instances
        .insert(server_id.to_string(), instance_id.clone());
    save_connector_instance_registry(app_data_dir, &registry)?;
    Ok(instance_id)
}

pub fn remove_connector_instance_id(
    app_data_dir: &Path,
    server_id: &str,
) -> Result<Option<String>> {
    let mut registry = load_connector_instance_registry(app_data_dir)?;
    let removed = registry.instances.remove(server_id);
    if removed.is_some() {
        save_connector_instance_registry(app_data_dir, &registry)?;
    }
    Ok(removed)
}

pub fn mark_connector_bootstrap_completed(app_data_dir: &Path) -> Result<()> {
    let mut registry = load_connector_instance_registry(app_data_dir)?;
    registry.bootstrap_completed = true;
    save_connector_instance_registry(app_data_dir, &registry)
}

pub fn validate_connector_instance_id(instance_id: &str) -> Result<()> {
    let valid = instance_id.len() == 35
        && instance_id.starts_with("ci_")
        && instance_id[3..]
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase());
    if valid {
        Ok(())
    } else {
        Err(anyhow!("Connector instance ID is malformed"))
    }
}

fn new_connector_instance_id() -> Result<String> {
    let mut bytes = [0_u8; 16];
    getrandom::fill(&mut bytes)
        .map_err(|error| anyhow!("Failed to generate connector instance ID: {error}"))?;
    Ok(format!(
        "ci_{}",
        bytes
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>()
    ))
}

fn save_connector_instance_registry(
    app_data_dir: &Path,
    registry: &ConnectorInstanceRegistry,
) -> Result<()> {
    let content = serde_json::to_string_pretty(registry)?;
    atomic_write(&connector_instance_registry_path(app_data_dir), &content)
}

pub(crate) fn atomic_write(path: &Path, content: &str) -> Result<()> {
    let parent = path
        .parent()
        .ok_or_else(|| anyhow!("Target path has no parent"))?;
    fs::create_dir_all(parent)
        .with_context(|| format!("Failed to create directory: {}", parent.display()))?;
    let temporary_path = parent.join(format!(
        ".{}.tmp-{}",
        path.file_name()
            .and_then(|name| name.to_str())
            .unwrap_or("config"),
        new_connector_instance_id()?
    ));
    fs::write(&temporary_path, content).with_context(|| {
        format!(
            "Failed to write temporary file: {}",
            temporary_path.display()
        )
    })?;
    fs::rename(&temporary_path, path)
        .with_context(|| format!("Failed to atomically replace: {}", path.display()))
}
