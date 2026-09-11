use serde::{Deserialize, Serialize};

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

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum PermissionProfileTransitionState {
    Ready,
    Transitioning,
    RecoveryRequired,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PermissionProfileTransition {
    pub schema_version: u64,
    pub state: PermissionProfileTransitionState,
    pub target_profile: Option<PermissionProfile>,
    pub error_category: Option<PermissionProfileErrorCategory>,
}

impl PermissionProfileTransition {
    fn is_valid(&self) -> bool {
        if self.schema_version != 1 {
            return false;
        }
        match self.state {
            PermissionProfileTransitionState::Ready => {
                self.target_profile.is_none() && self.error_category.is_none()
            }
            PermissionProfileTransitionState::Transitioning => self.error_category.is_none(),
            PermissionProfileTransitionState::RecoveryRequired => self.error_category.is_some(),
        }
    }
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ApplicationPermissionProfileSnapshot {
    pub record: ApplicationPermissionProfile,
    pub transition: PermissionProfileTransition,
}

impl ApplicationPermissionProfileSnapshot {
    pub(crate) fn is_valid(&self) -> bool {
        self.record.is_valid() && self.transition.is_valid()
    }
}

impl ApplicationPermissionProfile {
    pub(crate) fn is_valid(&self) -> bool {
        self.revision >= 1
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
    PermissionProfileBusy,
    SandboxCleanupRequired,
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
