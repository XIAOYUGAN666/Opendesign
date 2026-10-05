use super::{
    ApiServerConnection, ApiServerLifecycleSnapshot, ApiServerLifecycleState, ApiServerPublicError,
};

pub const API_SERVER_LIFECYCLE_EVENT: &str = "api-server-lifecycle";

#[tauri::command]
pub async fn retry_api_server(
    app: tauri::AppHandle,
    state: tauri::State<'_, ApiServerLifecycleState>,
) -> Result<ApiServerConnection, ApiServerPublicError> {
    state.retry(app).await
}

#[tauri::command]
pub async fn get_api_server_status(
    state: tauri::State<'_, ApiServerLifecycleState>,
) -> Result<ApiServerLifecycleSnapshot, ApiServerPublicError> {
    Ok(state.snapshot().await)
}
