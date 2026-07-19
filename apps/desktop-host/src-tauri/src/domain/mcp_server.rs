#[derive(Debug, Clone)]
pub struct McpServerProcess {
    pub id: String,
    pub endpoint: String,
}

#[derive(Debug, Clone, serde::Serialize, serde::Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct McpServerSnapshot {
    pub server_id: String,
    pub status: String,
    pub url: Option<String>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, serde::Serialize, serde::Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct McpServerUninstallResult {
    pub server_id: String,
    pub connector_instance_id: String,
}

#[derive(Debug, Clone, serde::Serialize, serde::Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct McpVisibleTool {
    pub key: String,
    pub name: String,
    pub title: Option<String>,
    pub description: Option<String>,
    pub tags: Vec<String>,
    pub enabled: bool,
    #[serde(default)]
    pub annotations: serde_json::Map<String, serde_json::Value>,
}

#[derive(Debug, Clone, serde::Serialize, serde::Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct McpVisibleToolsSnapshot {
    pub server_id: String,
    pub tools: Vec<McpVisibleTool>,
}

#[derive(Debug, Clone, serde::Serialize, serde::Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct McpServerLogEntry {
    pub server_id: String,
    pub timestamp: String,
    pub sequence: u64,
    pub stream: String,
    pub message: String,
}
