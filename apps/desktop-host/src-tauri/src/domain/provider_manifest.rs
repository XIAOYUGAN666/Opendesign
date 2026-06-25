use std::{fs, path::Path};

use anyhow::{Context, Result};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "camelCase")]
pub struct ProviderManifest {
    pub id: String,
    pub name: String,
    pub version: String,
    #[serde(default)]
    pub description: Option<String>,
    pub kind: String,
    pub execution: String,
    pub session_mode: String,
    pub discovery_mode: String,
    pub transport: ProviderTransportManifest,
    pub capabilities: Vec<ProviderManifestCapability>,
    pub tools: Vec<ProviderManifestTool>,
}

impl ProviderManifest {
    pub fn from_path(path: &Path) -> Result<Self> {
        let raw = fs::read_to_string(path)
            .with_context(|| format!("Failed to read provider manifest: {}", path.display()))?;
        serde_json::from_str(&raw)
            .with_context(|| format!("Invalid provider manifest: {}", path.display()))
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ProviderTransportManifest {
    pub r#type: String,
    pub endpoint_mode: String,
    #[serde(default)]
    pub host: Option<String>,
    #[serde(default)]
    pub port_env: Option<String>,
    #[serde(default)]
    pub path: Option<String>,
    #[serde(default)]
    pub url: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "camelCase")]
pub struct ProviderManifestCapability {
    pub capability_id: String,
    pub domain: String,
    pub resource_type: String,
    pub actions: Vec<String>,
    pub risks: Vec<String>,
    #[serde(default)]
    pub profiles: serde_json::Value,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ProviderManifestTool {
    pub name: String,
    pub capability_id: String,
    pub action: String,
    pub risk: String,
    #[serde(default)]
    pub display_name: Option<String>,
    #[serde(default)]
    pub category: Option<String>,
    #[serde(default)]
    pub enabled_by_default: Option<bool>,
    pub description: String,
    #[serde(default)]
    pub interrupt: Option<ProviderManifestInterrupt>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ProviderManifestInterrupt {
    pub required: bool,
    #[serde(default)]
    pub allowed_decisions: Vec<String>,
    #[serde(default)]
    pub description: Option<String>,
}
