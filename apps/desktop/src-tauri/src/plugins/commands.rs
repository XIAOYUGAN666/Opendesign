use schemars::JsonSchema;
use serde::Deserialize;
use tauri::Emitter;
use uuid::Uuid;

use super::{
    manager::{PluginLifecycleHintV1, PluginManagerState, PluginOperationV1, PluginViewV1},
    types::{valid_connector_id, PluginError, MAX_REVISION},
};

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct InstallRequest {
    pub request_id: Uuid,
    pub package_id: String,
    pub software_identity: String,
    pub expected_revision: u64,
}
#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConnectorRequest {
    pub request_id: Uuid,
    pub connector_instance_id: String,
    pub expected_revision: u64,
}
#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SecretRequest {
    pub request_id: Uuid,
    pub connector_instance_id: String,
    pub expected_revision: u64,
    pub value: String,
}
#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StopRequest {
    pub request_id: Uuid,
    pub connector_instance_id: String,
    pub expected_revision: u64,
    pub mode: StopMode,
}
#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct UninstallRequest {
    pub request_id: Uuid,
    pub connector_instance_id: String,
    pub expected_revision: u64,
    pub delete_configuration: bool,
}
#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum StopMode {
    Graceful,
    Force,
}

/// Aggregate used only to export the authoritative Host IPC JSON Schema.
#[derive(JsonSchema)]
pub struct HostContractV1 {
    pub install_request: InstallRequest,
    pub connector_request: ConnectorRequest,
    pub secret_request: SecretRequest,
    pub stop_request: StopRequest,
    pub uninstall_request: UninstallRequest,
    pub plugin: PluginViewV1,
    pub operation: PluginOperationV1,
    pub lifecycle_hint: PluginLifecycleHintV1,
}

fn emit(app: &tauri::AppHandle, plugin: &PluginViewV1) {
    let _ = app.emit("plugin-lifecycle", PluginLifecycleHintV1::from(plugin));
}

fn connector(value: &str, revision: u64) -> Result<(), PluginError> {
    if !valid_connector_id(value) || revision == 0 || revision > MAX_REVISION {
        return Err(PluginError::InvalidContract);
    }
    Ok(())
}

#[tauri::command]
pub async fn list_plugins(
    state: tauri::State<'_, PluginManagerState>,
) -> Result<Vec<PluginViewV1>, PluginError> {
    state.manager()?.list()
}
#[tauri::command]
pub async fn get_plugin(
    package_id: String,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<PluginViewV1, PluginError> {
    state.manager()?.get(&package_id)
}
#[tauri::command]
pub async fn install_plugin(
    request: InstallRequest,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<PluginOperationV1, PluginError> {
    let _ = request.request_id;
    let manager = state.manager()?;
    let operation = manager
        .install(
            &request.package_id,
            &request.software_identity,
            request.expected_revision,
        )
        .await?;
    emit(&app, &manager.get(&request.package_id)?);
    Ok(operation)
}
#[tauri::command]
pub async fn cancel_plugin_operation(
    operation_id: Uuid,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<PluginOperationV1, PluginError> {
    state.manager()?.cancel_operation(operation_id)
}
#[tauri::command]
pub async fn get_plugin_operation(
    operation_id: Uuid,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<PluginOperationV1, PluginError> {
    state.manager()?.get_operation(operation_id)
}
#[tauri::command]
pub async fn set_plugin_config(_request: ConnectorRequest) -> Result<PluginViewV1, PluginError> {
    Err(PluginError::InvalidContract)
}
#[tauri::command]
pub async fn set_plugin_secret(
    request: SecretRequest,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<PluginViewV1, PluginError> {
    let _ = request.request_id;
    connector(&request.connector_instance_id, request.expected_revision)?;
    if request.value.is_empty() || request.value.len() > 4096 {
        return Err(PluginError::InvalidContract);
    }
    let plugin = state
        .manager()?
        .set_secret(
            &request.connector_instance_id,
            request.expected_revision,
            request.value,
        )
        .await?;
    emit(&app, &plugin);
    Ok(plugin)
}
#[tauri::command]
pub async fn delete_plugin_secret(
    request: ConnectorRequest,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<PluginViewV1, PluginError> {
    let _ = request.request_id;
    connector(&request.connector_instance_id, request.expected_revision)?;
    let plugin = state
        .manager()?
        .delete_secret(&request.connector_instance_id, request.expected_revision)
        .await?;
    emit(&app, &plugin);
    Ok(plugin)
}
#[tauri::command]
pub async fn start_plugin(
    request: ConnectorRequest,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<PluginViewV1, PluginError> {
    let _ = request.request_id;
    connector(&request.connector_instance_id, request.expected_revision)?;
    let plugin = state
        .manager()?
        .start(&request.connector_instance_id, request.expected_revision)
        .await?;
    emit(&app, &plugin);
    Ok(plugin)
}
#[tauri::command]
pub async fn stop_plugin(
    request: StopRequest,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<PluginViewV1, PluginError> {
    let _ = request.request_id;
    connector(&request.connector_instance_id, request.expected_revision)?;
    let plugin = state
        .manager()?
        .stop(
            &request.connector_instance_id,
            request.expected_revision,
            matches!(request.mode, StopMode::Force),
        )
        .await?;
    emit(&app, &plugin);
    Ok(plugin)
}
#[tauri::command]
pub async fn reassign_plugin_port(
    request: ConnectorRequest,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<PluginViewV1, PluginError> {
    let _ = request.request_id;
    connector(&request.connector_instance_id, request.expected_revision)?;
    let plugin = state
        .manager()?
        .reassign_port(&request.connector_instance_id, request.expected_revision)
        .await?;
    emit(&app, &plugin);
    Ok(plugin)
}
#[tauri::command]
pub async fn activate_plugin_update(
    _request: ConnectorRequest,
) -> Result<PluginViewV1, PluginError> {
    Err(PluginError::InvalidContract)
}
#[tauri::command]
pub async fn uninstall_plugin(
    request: UninstallRequest,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<PluginViewV1, PluginError> {
    let _ = request.request_id;
    connector(&request.connector_instance_id, request.expected_revision)?;
    let plugin = state
        .manager()?
        .uninstall(
            &request.connector_instance_id,
            request.expected_revision,
            request.delete_configuration,
        )
        .await?;
    emit(&app, &plugin);
    Ok(plugin)
}
#[tauri::command]
pub async fn export_plugin_diagnostics(
    connector_instance_id: String,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<String, PluginError> {
    if !valid_connector_id(&connector_instance_id) {
        return Err(PluginError::InvalidContract);
    }
    state.manager()?.export_diagnostics(&connector_instance_id)
}
