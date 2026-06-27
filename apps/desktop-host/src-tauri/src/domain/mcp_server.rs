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
