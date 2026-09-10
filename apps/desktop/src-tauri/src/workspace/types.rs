use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct WorkspaceFolderIntentSummary {
    pub id: String,
    pub display_name: String,
    pub display_path: String,
    pub expires_at: String,
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(tag = "outcome", rename_all = "camelCase")]
pub enum WorkspaceFolderSelectionOutcome {
    Cancelled,
    Selected {
        intent: WorkspaceFolderIntentSummary,
    },
}

#[derive(Debug, Clone, Copy, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub enum WorkspaceErrorCategory {
    ApiUnavailable,
    RequestTimeout,
    ContractViolation,
    IntentRejected,
    DialogFailure,
}

#[derive(Debug, Clone, Serialize, thiserror::Error, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
#[error("Workspace folder selection failed")]
pub struct WorkspacePublicError {
    pub category: WorkspaceErrorCategory,
    pub retryable: bool,
}

impl WorkspacePublicError {
    pub(crate) fn for_category(category: WorkspaceErrorCategory) -> Self {
        Self {
            retryable: matches!(
                category,
                WorkspaceErrorCategory::ApiUnavailable | WorkspaceErrorCategory::RequestTimeout
            ),
            category,
        }
    }
}
