use serde::{Deserialize, Serialize};

fn default_session_mode() -> String {
    "stateless".to_string()
}

fn default_reload_policy() -> String {
    "graph_rebuild".to_string()
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct InterruptPolicy {
    pub required: bool,
    #[serde(default)]
    pub allowed_decisions: Vec<String>,
    #[serde(default)]
    pub description: String,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ProviderUi {
    #[serde(default)]
    pub icon: Option<String>,
    #[serde(default)]
    pub order: Option<i64>,
    #[serde(default)]
    pub group: Option<String>,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ToolRequirements {
    #[serde(default)]
    pub env: Vec<String>,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ToolUi {
    #[serde(default)]
    pub icon: Option<String>,
    #[serde(default)]
    pub order: Option<i64>,
    #[serde(default)]
    pub placement: Option<String>,
    #[serde(default)]
    pub group: Option<String>,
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
    #[serde(default)]
    pub domain: Option<String>,
    #[serde(default)]
    pub capability: Option<String>,
    #[serde(default)]
    pub origin: Option<String>,
    #[serde(default)]
    pub execution: Option<String>,
    #[serde(default)]
    pub requirements: ToolRequirements,
    #[serde(default)]
    pub ui: ToolUi,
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
    #[serde(default = "default_session_mode")]
    pub session_mode: String,
    #[serde(default = "default_reload_policy")]
    pub reload_policy: String,
    #[serde(default)]
    pub ui: ProviderUi,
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
