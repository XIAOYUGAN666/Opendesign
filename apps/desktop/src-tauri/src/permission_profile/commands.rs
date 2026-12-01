use super::{
    client::PermissionProfileClient, ApplicationPermissionProfileSnapshot, PermissionProfile,
    PermissionProfilePublicError,
};
use crate::backend::agent::AgentServerLifecycleState;

#[tauri::command]
pub(crate) async fn get_application_permission_profile(
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<ApplicationPermissionProfileSnapshot, PermissionProfilePublicError> {
    let connection = state.control_connection().await.map_err(|error| {
        PermissionProfilePublicError::from_agent_lifecycle_error(error.retryable)
    })?;
    PermissionProfileClient::new()?.get(&connection).await
}

#[tauri::command]
pub(crate) async fn set_application_permission_profile(
    profile: PermissionProfile,
    expected_revision: u64,
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<ApplicationPermissionProfileSnapshot, PermissionProfilePublicError> {
    let connection = state.control_connection().await.map_err(|error| {
        PermissionProfilePublicError::from_agent_lifecycle_error(error.retryable)
    })?;
    PermissionProfileClient::new()?
        .set(&connection, profile, expected_revision)
        .await
}

#[tauri::command]
pub(crate) async fn reset_application_permission_profile(
    expected_revision: u64,
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<ApplicationPermissionProfileSnapshot, PermissionProfilePublicError> {
    let connection = state.control_connection().await.map_err(|error| {
        PermissionProfilePublicError::from_agent_lifecycle_error(error.retryable)
    })?;
    PermissionProfileClient::new()?
        .reset(&connection, expected_revision)
        .await
}
