use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ProviderRuntimeSnapshot {
    pub provider_id: String,
    pub status: String,
    #[serde(default)]
    pub endpoint: Option<String>,
    #[serde(default)]
    pub session_mode: Option<String>,
    #[serde(default)]
    pub message: Option<String>,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ToolRuntimeUi {
    #[serde(default)]
    pub placement: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ToolRuntimeSnapshot {
    pub tool_name: String,
    pub capability_id: String,
    pub provider_id: String,
    pub action: String,
    pub risks: Vec<String>,
    pub enabled: bool,
    pub execution: String,
    #[serde(default)]
    pub ui: ToolRuntimeUi,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ToolRuntimeStateSnapshot {
    pub version: u64,
    pub revision: u64,
    pub providers: Vec<ProviderRuntimeSnapshot>,
    pub tools: Vec<ToolRuntimeSnapshot>,
}
