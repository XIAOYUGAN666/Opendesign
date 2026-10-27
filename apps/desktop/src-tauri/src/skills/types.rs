use schemars::JsonSchema;
use serde::{Deserialize, Serialize};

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
