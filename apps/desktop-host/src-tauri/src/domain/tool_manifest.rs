use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct InterruptPolicy {
    pub required: bool,
    pub allowed_decisions: Vec<String>,
    pub description: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ToolSnapshot {
    pub name: String,
    pub provider: String,
    pub kind: String,
    pub risk: String,
    pub enabled: bool,
    pub description: Option<String>,
    pub interrupt: InterruptPolicy,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ToolProviderSnapshot {
    pub id: String,
    pub kind: String,
    pub status: String,
    pub endpoint: Option<String>,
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
