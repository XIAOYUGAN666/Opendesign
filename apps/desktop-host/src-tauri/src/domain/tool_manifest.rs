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
