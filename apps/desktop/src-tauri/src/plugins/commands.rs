use schemars::JsonSchema;
use serde::Deserialize;
use tauri::Emitter;
use uuid::Uuid;

pub(crate) fn deserialize_package_id<'de, D: serde::Deserializer<'de>>(
    deserializer: D,
) -> Result<String, D::Error> {
    let value = String::deserialize(deserializer)?;
    if !super::host::types::valid_domain_id(&value) {
        return Err(serde::de::Error::custom("invalid package identity"));
    }
    Ok(value)
}

fn deserialize_revision<'de, D: serde::Deserializer<'de>>(
    deserializer: D,
) -> Result<u64, D::Error> {
    let value = u64::deserialize(deserializer)?;
    if !(1..=MAX_REVISION).contains(&value) {
        return Err(serde::de::Error::custom("invalid revision"));
    }
    Ok(value)
}

fn deserialize_request_id<'de, D: serde::Deserializer<'de>>(
    deserializer: D,
) -> Result<Uuid, D::Error> {
    let value = Uuid::deserialize(deserializer)?;
    if value.is_nil() {
        return Err(serde::de::Error::custom("invalid request identity"));
    }
    Ok(value)
}

macro_rules! intent_request {
    ($name:ident $(, $field:ident: $kind:ty)*) => {
        #[derive(Deserialize, JsonSchema)]
        #[serde(rename_all = "camelCase", deny_unknown_fields)]
        pub struct $name {
            #[serde(deserialize_with = "deserialize_package_id")]
            pub package_id: String,
            #[schemars(range(min = 1, max = MAX_REVISION))]
            #[serde(deserialize_with = "deserialize_revision")]
            pub expected_revision: u64,
            #[serde(deserialize_with = "deserialize_request_id")]
            pub request_id: Uuid,
            $(pub $field: $kind,)*
        }
    };
}
intent_request!(InstallPluginRequestV3);
intent_request!(SetPluginEnabledRequestV1, enabled: bool);
intent_request!(SetPluginSecretRequestV1, field_id: String, value: String);
intent_request!(DeletePluginSecretRequestV1, field_id: String);
intent_request!(UpdatePluginRequestV1);
intent_request!(UninstallPluginRequestV2);
intent_request!(PurgePluginRequestV1);
intent_request!(RetryPluginRequestV2);

use super::{
    host::types::{valid_connector_id, PluginError, MAX_REVISION},
    manager::{
        PluginLifecycleHintV1, PluginManagerState, PluginOperationV1, PluginOperationV2,
        PluginViewV1,
    },
};

#[derive(Deserialize, JsonSchema)]
#[serde(
    tag = "packageId",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum InstallRequest {
    #[serde(rename = "dlubal-rfem")]
    DlubalRfem {
        request_id: Uuid,
        expected_revision: u64,
        software_identity: String,
    },
    #[serde(rename = "rhino")]
    Rhino {
        request_id: Uuid,
        expected_revision: u64,
    },
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RefreshPluginRequestV1 {
    pub package_id: String,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RetryPluginRequestV1 {
    pub request_id: Uuid,
    pub package_id: String,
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
    pub refresh_plugin_request: RefreshPluginRequestV1,
    pub retry_plugin_request: RetryPluginRequestV1,
    pub connector_request: ConnectorRequest,
    pub secret_request: SecretRequest,
    pub stop_request: StopRequest,
    pub uninstall_request: UninstallRequest,
    pub plugin: PluginViewV1,
    pub operation: PluginOperationV1,
    pub lifecycle_hint: PluginLifecycleHintV1,
}

/// Aggregate used only to export the current Host IPC JSON Schema.
#[derive(JsonSchema)]
pub struct HostContractV2 {
    pub install_request: InstallRequest,
    pub refresh_plugin_request: RefreshPluginRequestV1,
    pub retry_plugin_request: RetryPluginRequestV1,
    pub connector_request: ConnectorRequest,
    pub secret_request: SecretRequest,
    pub stop_request: StopRequest,
    pub uninstall_request: UninstallRequest,
    pub plugin: PluginViewV1,
    pub operation: PluginOperationV2,
    pub lifecycle_hint: PluginLifecycleHintV1,
}

/// Narrow connection intent; actual verification is integrated by its runtime owner.
#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct VerifyPluginConnectionRequestV1 {
    #[serde(deserialize_with = "deserialize_package_id")]
    pub package_id: String,
    #[serde(deserialize_with = "deserialize_revision")]
    #[schemars(range(min = 1, max = MAX_REVISION))]
    pub expected_revision: u64,
    #[serde(deserialize_with = "deserialize_request_id")]
    pub request_id: Uuid,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SetPluginConfigurationRequestV1 {
    #[serde(deserialize_with = "deserialize_package_id")]
    pub package_id: String,
    #[serde(deserialize_with = "deserialize_revision")]
    #[schemars(range(min = 1, max = MAX_REVISION))]
    pub expected_revision: u64,
    #[serde(deserialize_with = "deserialize_request_id")]
    pub request_id: Uuid,
    pub values: serde_json::Value,
}

/// Aggregate used only to export the new authoritative Host contract.
/// Legacy V2 views and operations remain behind their explicit facade during cutover.
#[derive(JsonSchema)]
pub struct HostContractV3 {
    pub previous: HostContractV2,
    pub standard_manifest: super::host::manifest::StandardPluginManifest,
    pub native_extension: super::host::types::NativeExtensionV1,
    pub plugin_configuration: super::host::types::PluginConfigurationV1,
    pub plugin: super::host::types::PluginViewV2,
    pub verify_plugin_connection_request: VerifyPluginConnectionRequestV1,
    pub set_plugin_configuration_request: SetPluginConfigurationRequestV1,
    pub signed_marketplace: super::host::types::SignedMarketplaceV1,
    pub install_request: InstallPluginRequestV3,
    pub enabled_request: SetPluginEnabledRequestV1,
    pub set_secret_request: SetPluginSecretRequestV1,
    pub delete_secret_request: DeletePluginSecretRequestV1,
    pub update_request: UpdatePluginRequestV1,
    pub uninstall_request: UninstallPluginRequestV2,
    pub purge_request: PurgePluginRequestV1,
    pub retry_request: RetryPluginRequestV2,
    pub operation: super::operation::PluginOperationV3,
    pub lifecycle_hint: super::host::types::PluginLifecycleHintV2,
}

fn emit(app: &tauri::AppHandle, plugin: &PluginViewV1) {
    let _ = app.emit(
        "plugin-lifecycle",
        super::host::types::PluginLifecycleHintV2 {
            package_id: plugin.package_id.clone(),
            revision: plugin.revision,
            operation_id: plugin.operation_id.clone(),
        },
    );
}

fn emit_generic(app: &tauri::AppHandle, plugin: &super::host::types::PluginViewV2) {
    let _ = app.emit(
        "plugin-lifecycle",
        super::host::types::PluginLifecycleHintV2 {
            package_id: plugin.package_id.clone(),
            revision: plugin.revision,
            operation_id: plugin.operation_id.clone(),
        },
    );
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
) -> Result<Vec<super::host::types::PluginViewV2>, PluginError> {
    state.manager()?.list()
}
/// Refresh the protected official source; callers cannot supply a URL or trust root.
#[tauri::command]
pub async fn refresh_plugin_marketplace(
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<Vec<super::host::types::PluginViewV2>, PluginError> {
    let manager = state.manager()?;
    let result = manager.refresh_marketplace().await;
    // A failed tree can still authenticate a revocation. Notify the UI to reread
    // the same owner even when the usable catalog must remain cached.
    if let Ok(plugins) = manager.list() {
        for plugin in plugins {
            emit_generic(&app, &plugin);
        }
    }
    result
}
#[tauri::command]
pub async fn get_plugin(
    package_id: String,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginViewV2, PluginError> {
    state.manager()?.get(&package_id)
}
#[tauri::command]
pub async fn install_plugin(
    request: InstallPluginRequestV3,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::operation::PluginOperationV3, PluginError> {
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|_| PluginError::InvalidContract)?
        .as_secs();
    state.manager()?.install_generic(&request, now).await
}

#[tauri::command]
pub async fn set_plugin_enabled(
    request: SetPluginEnabledRequestV1,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<super::host::types::PluginViewV2, PluginError> {
    let plugin = state.manager()?.set_enabled(request).await?;
    emit_generic(&app, &plugin);
    Ok(plugin)
}

#[tauri::command]
pub async fn update_plugin_generic(
    request: UpdatePluginRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::operation::PluginOperationV3, PluginError> {
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|_| PluginError::InvalidContract)?
        .as_secs();
    state.manager()?.update_generic(request, now).await
}

#[tauri::command]
pub async fn uninstall_plugin_generic(
    request: UninstallPluginRequestV2,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::operation::PluginOperationV3, PluginError> {
    state.manager()?.uninstall_generic(request).await
}

#[tauri::command]
pub async fn purge_plugin(
    request: PurgePluginRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::operation::PluginOperationV3, PluginError> {
    state.manager()?.purge_generic(request).await
}

#[tauri::command]
pub async fn refresh_plugin(
    request: RefreshPluginRequestV1,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<PluginViewV1, PluginError> {
    let plugin = state.manager()?.refresh(&request.package_id).await?;
    emit(&app, &plugin);
    Ok(plugin)
}

#[tauri::command]
pub async fn retry_plugin(
    request: RetryPluginRequestV2,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<super::host::types::PluginViewV2, PluginError> {
    let plugin = state.manager()?.retry_generic(request).await?;
    emit_generic(&app, &plugin);
    Ok(plugin)
}
#[tauri::command]
pub async fn cancel_plugin_operation(
    operation_id: Uuid,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::operation::PluginOperationV3, PluginError> {
    state.manager()?.cancel_operation(operation_id)
}
#[tauri::command]
pub async fn get_plugin_operation(
    operation_id: Uuid,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::operation::PluginOperationV3, PluginError> {
    state.manager()?.get_operation(operation_id)
}
#[tauri::command]
pub async fn set_plugin_config(
    request: SetPluginConfigurationRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginViewV2, PluginError> {
    state.manager()?.set_configuration(request).await
}
#[tauri::command]
pub async fn get_plugin_configuration(
    package_id: String,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginConfigurationV1, PluginError> {
    state.manager()?.get_configuration(&package_id)
}
#[tauri::command]
pub async fn verify_plugin_connection(
    request: VerifyPluginConnectionRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginViewV2, PluginError> {
    state.manager()?.verify_connection(request).await
}
#[tauri::command]
pub async fn set_plugin_secret(
    request: SetPluginSecretRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginViewV2, PluginError> {
    state.manager()?.set_secret_generic(request).await
}
#[tauri::command]
pub async fn delete_plugin_secret(
    request: DeletePluginSecretRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginViewV2, PluginError> {
    state.manager()?.delete_secret_generic(request).await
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
    request: UninstallPluginRequestV2,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::operation::PluginOperationV3, PluginError> {
    state.manager()?.uninstall_generic(request).await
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
