use serde::{Deserialize, Serialize};
use uuid::Uuid;

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum RuleDecision {
    Allow,
    NeedsHumanApproval,
    Forbidden,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "camelCase", deny_unknown_fields)]
pub enum RuleDefinition {
    Command {
        prefix: Vec<String>,
        decision: RuleDecision,
    },
    Read {
        path: String,
        decision: RuleDecision,
    },
    Write {
        path: String,
        decision: RuleDecision,
    },
    Network {
        protocol: RuleProtocol,
        host: String,
        port: u16,
        decision: RuleDecision,
    },
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum RuleProtocol {
    Http,
    Https,
    Socks5,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct WorkspaceRule {
    id: Uuid,
    rule: RuleDefinition,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct WorkspaceRules {
    pub workspace_id: Uuid,
    pub binding_version: u32,
    pub revision: u64,
    pub rules: Vec<WorkspaceRule>,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(
    tag = "action",
    rename_all = "camelCase",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum WorkspaceRulesAction {
    List,
    Save {
        expected_revision: u64,
        rule: RuleDefinition,
    },
    Remove {
        expected_revision: u64,
        rule_id: Uuid,
    },
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum PermissionProfile {
    AskUser,
    AutoReview,
    FullAccess,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ApplicationPermissionProfile {
    pub profile: PermissionProfile,
    pub revision: u64,
    pub schema_version: u64,
    pub updated_at: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ApplicationPermissionProfileSnapshot {
    pub record: ApplicationPermissionProfile,
}

impl ApplicationPermissionProfileSnapshot {
    pub(crate) fn is_valid(&self, minimum_revision: u64) -> bool {
        self.record.is_valid(minimum_revision)
    }
}

impl ApplicationPermissionProfile {
    pub(crate) fn is_valid(&self, minimum_revision: u64) -> bool {
        self.revision >= minimum_revision
            && self.schema_version == 1
            && self.updated_at.ends_with('Z')
            && self.updated_at.contains('T')
    }
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SetApplicationPermissionProfileRequest {
    pub profile: PermissionProfile,
    pub expected_revision: u64,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ResetApplicationPermissionProfileRequest {
    pub expected_revision: u64,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum PermissionProfileErrorCategory {
    PermissionProfileUnavailable,
    PermissionProfileConflict,
}

#[derive(Debug, Clone, Deserialize, Serialize, thiserror::Error, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
#[error("Application permission profile request failed")]
pub struct PermissionProfilePublicError {
    pub category: PermissionProfileErrorCategory,
    pub retryable: bool,
}

impl PermissionProfilePublicError {
    pub fn unavailable(retryable: bool) -> Self {
        Self {
            category: PermissionProfileErrorCategory::PermissionProfileUnavailable,
            retryable,
        }
    }

    pub(crate) fn from_agent_lifecycle_error(retryable: bool) -> Self {
        Self::unavailable(retryable)
    }
}
