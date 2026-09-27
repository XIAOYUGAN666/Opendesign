use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillSnapshotFileV1 {
    pub relative_path: String,
    pub digest: String,
    pub content_base64: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillSnapshotEntryV1 {
    pub id: String,
    pub digest: String,
    pub source: super::types::SkillSourceV1,
    pub trusted: bool,
    pub files: Vec<SkillSnapshotFileV1>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillHostSnapshotV1 {
    pub schema_version: u32,
    pub host_generation: String,
    pub revision: u64,
    pub skills: Vec<SkillSnapshotEntryV1>,
}
