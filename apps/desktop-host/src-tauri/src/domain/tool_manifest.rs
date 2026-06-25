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
