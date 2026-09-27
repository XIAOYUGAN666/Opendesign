use schemars::JsonSchema;
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Copy, Serialize, Deserialize, JsonSchema, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub enum SkillSourceV1 {
    Bundled,
    Local,
}

#[derive(Debug, Clone, Copy, Serialize, Deserialize, JsonSchema, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub enum SkillInstallStateV1 {
    Available,
    Installed,
    PendingUninstall,
    RepairRequired,
}

#[derive(Debug, Clone, Copy, Serialize, Deserialize, JsonSchema, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub enum SkillTrustStateV1 {
    NotRequired,
    Unconfirmed,
    Confirmed,
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillFileRefV1 {
    pub id: String,
    pub display_name: String,
    pub kind: String,
    pub size_bytes: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillCatalogEntryV1 {
    pub id: String,
    pub name: String,
    pub description: String,
    pub source: SkillSourceV1,
    pub digest: String,
    pub files: Vec<SkillFileRefV1>,
    pub install_state: SkillInstallStateV1,
    pub trust_state: SkillTrustStateV1,
    pub revision: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PendingSkillImportV1 {
    pub token: String,
    pub entry: SkillCatalogEntryV1,
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillFilePreviewV1 {
    pub kind: String,
    pub size_bytes: u64,
    pub text: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillPublicError {
    pub category: String,
}

impl SkillPublicError {
    pub fn new(category: &str) -> Self {
        Self {
            category: category.to_owned(),
        }
    }
}
