use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct InterruptPolicy {
    pub required: bool,
    #[serde(default)]
    pub allowed_decisions: Vec<String>,
    #[serde(default)]
    pub description: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ToolSnapshot {
    pub name: String,
    #[serde(default)]
    pub display_name: String,
    pub provider: String,
    pub kind: String,
    #[serde(default)]
    pub category: String,
    pub risk: String,
    pub enabled: bool,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub source: String,
    pub interrupt: InterruptPolicy,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ToolProviderSnapshot {
    pub id: String,
    #[serde(default)]
    pub name: String,
    pub kind: String,
    pub status: String,
    #[serde(default)]
    pub endpoint: Option<String>,
    #[serde(default)]
    pub version: Option<String>,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub error: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ToolRegistrySnapshot {
    pub revision: u64,
    pub updated_at: String,
    pub providers: Vec<ToolProviderSnapshot>,
    pub tools: Vec<ToolSnapshot>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ToolCallHistoryRecord {
    pub id: String,
    pub provider_id: String,
    pub tool_name: String,
    pub status: String,
    pub started_at: String,
    pub duration_ms: u64,
    pub risk: String,
    #[serde(default)]
    pub error: Option<String>,
}
