use serde::{Deserialize, Serialize};

#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct WorkspaceDisplay {
    pub workspace_id: uuid::Uuid,
    pub workspace_binding_version: u64,
    pub display_path: String,
}

impl WorkspaceDisplay {
    pub(crate) fn validate(&self, expected_id: uuid::Uuid) -> Result<(), WorkspacePublicError> {
        if self.workspace_id != expected_id
            || self.workspace_binding_version == 0
            || self.display_path.is_empty()
            || self.display_path.len() > 131068
            || self.display_path.chars().any(char::is_control)
            || !std::path::Path::new(&self.display_path).is_absolute()
        {
            return Err(WorkspacePublicError::for_category(
                WorkspaceErrorCategory::ContractViolation,
            ));
        }
        Ok(())
    }
}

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
    BindingChanged,
    FolderUnavailable,
}

#[derive(Debug, Clone, Serialize, thiserror::Error, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
#[error("Workspace folder operation failed")]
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
