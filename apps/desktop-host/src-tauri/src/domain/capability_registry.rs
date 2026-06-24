use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "camelCase")]
pub struct CapabilityRegistrySnapshot {
    pub version: u64,
    pub capabilities: Vec<CapabilitySnapshot>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "camelCase")]
pub struct CapabilitySnapshot {
    pub capability_id: String,
    pub provider_id: String,
    pub domain: String,
    pub resource_type: String,
    pub actions: Vec<String>,
    pub risks: Vec<String>,
    pub execution: String,
    #[serde(default)]
    pub display_name: Option<String>,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub source_manifest_id: Option<String>,
    #[serde(default)]
    pub source_manifest_version: Option<String>,
    #[serde(default)]
    pub profiles: serde_json::Value,
}
