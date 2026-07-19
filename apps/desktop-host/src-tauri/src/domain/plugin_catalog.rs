use serde::Serialize;

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct PluginCatalogEntry {
    pub id: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub connector_instance_id: Option<String>,
    pub name: String,
    pub version: String,
    pub description: String,
    pub kind: String,
    pub install_state: String,
}
