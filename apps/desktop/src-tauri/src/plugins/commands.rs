use schemars::JsonSchema;
use serde::Deserialize;
use tauri::Emitter;
use tauri_plugin_dialog::DialogExt;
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
#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SetPluginSkillEnabledRequestV1 {
    #[serde(deserialize_with = "deserialize_package_id")]
    pub package_id: String,
    #[serde(deserialize_with = "deserialize_skill_id")]
    #[schemars(length(min = 1, max = 64), regex(pattern = r"^[a-z][a-z0-9-]*$"))]
    pub skill_id: String,
    #[schemars(range(min = 1, max = MAX_REVISION))]
    #[serde(deserialize_with = "deserialize_revision")]
    pub expected_revision: u64,
    #[serde(deserialize_with = "deserialize_request_id")]
    pub request_id: Uuid,
    pub enabled: bool,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ListPluginSkillsRequestV1 {
    #[serde(deserialize_with = "deserialize_package_id")]
    pub package_id: String,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ReadPluginSkillRequestV1 {
    #[serde(deserialize_with = "deserialize_package_id")]
    pub package_id: String,
    #[serde(deserialize_with = "deserialize_skill_id")]
    #[schemars(length(min = 1, max = 64), regex(pattern = r"^[a-z][a-z0-9-]*$"))]
    pub skill_id: String,
    #[schemars(range(min = 1, max = MAX_REVISION))]
    #[serde(deserialize_with = "deserialize_revision")]
    pub expected_revision: u64,
}

fn deserialize_skill_id<'de, D: serde::Deserializer<'de>>(
    deserializer: D,
) -> Result<String, D::Error> {
    let value = String::deserialize(deserializer)?;
    if value.len() > 64
        || !value.as_bytes().first().is_some_and(u8::is_ascii_lowercase)
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-')
    {
        return Err(serde::de::Error::custom("invalid skill identity"));
    }
    Ok(value)
}
intent_request!(SetPluginSecretRequestV1, field_id: String, value: String);
intent_request!(DeletePluginSecretRequestV1, field_id: String);
intent_request!(UpdatePluginRequestV1);
intent_request!(UninstallPluginRequestV2);
intent_request!(PurgePluginRequestV1);
intent_request!(RetryPluginRequestV2);
intent_request!(ConnectPluginRequestV1);

use super::{
    host::types::{PluginError, MAX_REVISION},
    manager::PluginManagerState,
};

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

/// Aggregate used only to export the authoritative generic Host contract.
#[derive(JsonSchema)]
pub struct HostContractV3 {
    pub package_skill_reference: super::local_skill_package::PackageSkillReferenceV1,
    pub signed_skill_release: super::host::catalog::SignedSkillReleaseV1,
    pub available_skill_package: super::local_skill_package::AvailableSkillPackageView,
    pub preview_available_skill_request: PreviewAvailableSkillRequestV1,
    pub local_candidate: super::local_skill_package::LocalCandidateView,
    pub local_package: super::local_skill_package::LocalPackageView,
    pub local_commit_result: super::local_skill_package::LocalCommitResult,
    pub local_uninstall_result: super::local_skill_package::LocalUninstallResult,
    pub local_package_revision_request: LocalPackageRevisionRequestV1,
    pub pick_local_package_request: PickLocalPackageRequestV1,
    pub local_candidate_request: LocalCandidateRequestV1,
    pub local_preview_request: LocalPreviewRequestV1,
    pub confirm_local_package_request: ConfirmLocalPackageRequestV1,
    pub reconcile_local_confirmation_request: ReconcileLocalConfirmationRequestV1,
    pub read_plugin_asset_request: ReadPluginAssetRequestV1,
    pub plugin_asset_data: super::presentation::PluginAssetDataV1,
    pub open_plugin_link_request: OpenPluginLinkRequestV1,
    pub standard_manifest: super::host::manifest::StandardPluginManifest,
    pub native_extension: super::host::types::NativeExtensionV1,
    pub plugin_configuration: super::host::types::PluginConfigurationV1,
    pub plugin: super::host::types::PluginViewV3,
    pub connect_plugin_request: ConnectPluginRequestV1,
    pub set_plugin_configuration_request: SetPluginConfigurationRequestV1,
    pub signed_marketplace: super::host::types::SignedMarketplaceV1,
    pub install_request: InstallPluginRequestV3,
    pub enabled_request: SetPluginEnabledRequestV1,
    pub skill_enabled_request: SetPluginSkillEnabledRequestV1,
    pub list_plugin_skills_request: ListPluginSkillsRequestV1,
    pub read_plugin_skill_request: ReadPluginSkillRequestV1,
    pub plugin_skills: super::host::types::PluginSkillsV1,
    pub plugin_skill_preview: super::host::types::PluginSkillPreviewV1,
    pub set_secret_request: SetPluginSecretRequestV1,
    pub delete_secret_request: DeletePluginSecretRequestV1,
    pub update_request: UpdatePluginRequestV1,
    pub uninstall_request: UninstallPluginRequestV2,
    pub purge_request: PurgePluginRequestV1,
    pub retry_request: RetryPluginRequestV2,
    pub operation: super::operation::PluginOperationV3,
    pub lifecycle_hint: super::host::types::PluginLifecycleHintV2,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PickLocalPackageRequestV1 {
    pub target_package_id: Option<String>,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LocalCandidateRequestV1 {
    pub token: Uuid,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LocalPreviewRequestV1 {
    pub token: Uuid,
    #[serde(deserialize_with = "deserialize_skill_id")]
    #[schemars(length(min = 1, max = 64), regex(pattern = r"^[a-z][a-z0-9-]*$"))]
    pub skill_id: String,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConfirmLocalPackageRequestV1 {
    pub token: Uuid,
    pub digest: String,
    pub expected_revision: Option<u64>,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ReconcileLocalConfirmationRequestV1 {
    pub token: Uuid,
    pub digest: String,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LocalPackageRevisionRequestV1 {
    #[serde(deserialize_with = "deserialize_package_id")]
    pub package_id: String,
    #[schemars(range(min = 1, max = MAX_REVISION))]
    #[serde(deserialize_with = "deserialize_revision")]
    pub expected_revision: u64,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PreviewAvailableSkillRequestV1 {
    #[serde(deserialize_with = "deserialize_package_id")]
    pub package_id: String,
    pub digest: String,
    #[serde(deserialize_with = "deserialize_skill_id")]
    #[schemars(length(min = 1, max = 64), regex(pattern = r"^[a-z][a-z0-9-]*$"))]
    pub skill_id: String,
}

#[tauri::command]
pub async fn pick_local_package(
    request: PickLocalPackageRequestV1,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<Option<super::local_skill_package::LocalCandidateView>, PluginError> {
    if request
        .target_package_id
        .as_deref()
        .is_some_and(|id| !super::host::types::valid_domain_id(id))
    {
        return Err(PluginError::InvalidContract);
    }
    let manager = state.manager()?;
    let (sender, receiver) = tokio::sync::oneshot::channel();
    app.dialog().file().pick_folder(move |selected| {
        let _ = sender.send(selected.and_then(|path| path.into_path().ok()));
    });
    let selected = receiver
        .await
        .map_err(|_| PluginError::StorageUnavailable)?;
    let Some(path) = selected else {
        return Ok(None);
    };
    tokio::task::spawn_blocking(move || {
        manager
            .capture_local_package(&path, request.target_package_id.as_deref())
            .map(Some)
    })
    .await
    .map_err(|_| PluginError::StorageUnavailable)?
}

#[tauri::command]
pub async fn list_local_packages(
    state: tauri::State<'_, PluginManagerState>,
) -> Result<Vec<super::local_skill_package::LocalPackageView>, PluginError> {
    let manager = state.manager()?;
    tokio::task::spawn_blocking(move || manager.list_local_packages())
        .await
        .map_err(|_| PluginError::StorageUnavailable)?
}

#[tauri::command]
pub async fn preview_local_candidate(
    request: LocalPreviewRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<String, PluginError> {
    let manager = state.manager()?;
    tokio::task::spawn_blocking(move || {
        manager.preview_local_candidate(&request.token.to_string(), &request.skill_id)
    })
    .await
    .map_err(|_| PluginError::StorageUnavailable)?
}

#[tauri::command]
pub async fn cancel_local_candidate(
    request: LocalCandidateRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<(), PluginError> {
    let manager = state.manager()?;
    tokio::task::spawn_blocking(move || manager.cancel_local_candidate(&request.token.to_string()))
        .await
        .map_err(|_| PluginError::StorageUnavailable)?
}

#[tauri::command]
pub async fn confirm_local_package(
    request: ConfirmLocalPackageRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::local_skill_package::LocalCommitResult, PluginError> {
    state
        .manager()?
        .confirm_local_package(
            &request.token.to_string(),
            &request.digest,
            request.expected_revision,
        )
        .await
}

#[tauri::command]
pub async fn reconcile_local_confirmation(
    request: ReconcileLocalConfirmationRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<Option<super::local_skill_package::LocalCommitResult>, PluginError> {
    if !super::host::types::valid_digest(&request.digest) {
        return Err(PluginError::InvalidContract);
    }
    state
        .manager()?
        .reconcile_local_confirmation(&request.token.to_string(), &request.digest)
        .await
}

#[tauri::command]
pub async fn set_local_package_enabled(
    request: SetPluginEnabledRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::local_skill_package::LocalCommitResult, PluginError> {
    state
        .manager()?
        .set_local_package_enabled(
            &request.package_id,
            request.expected_revision,
            request.enabled,
        )
        .await
}

#[tauri::command]
pub async fn set_local_skill_enabled(
    request: SetPluginSkillEnabledRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::local_skill_package::LocalCommitResult, PluginError> {
    state
        .manager()?
        .set_local_package_skill_enabled(
            &request.package_id,
            request.expected_revision,
            &request.skill_id,
            request.enabled,
        )
        .await
}

#[tauri::command]
pub async fn read_local_skill(
    request: ReadPluginSkillRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<String, PluginError> {
    let manager = state.manager()?;
    tokio::task::spawn_blocking(move || {
        manager.read_local_skill(
            &request.package_id,
            request.expected_revision,
            &request.skill_id,
        )
    })
    .await
    .map_err(|_| PluginError::StorageUnavailable)?
}

#[tauri::command]
pub async fn uninstall_local_package(
    request: LocalPackageRevisionRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::local_skill_package::LocalUninstallResult, PluginError> {
    state
        .manager()?
        .uninstall_local_package(&request.package_id, request.expected_revision)
        .await
}

#[tauri::command]
pub async fn reconcile_local_package(
    request: LocalPackageRevisionRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::local_skill_package::LocalCommitResult, PluginError> {
    state
        .manager()?
        .reconcile_local_package(&request.package_id, request.expected_revision)
        .await
}

#[tauri::command]
pub async fn list_available_skill_packages(
    state: tauri::State<'_, PluginManagerState>,
) -> Result<Vec<super::local_skill_package::AvailableSkillPackageView>, PluginError> {
    let manager = state.manager()?;
    tokio::task::spawn_blocking(move || manager.list_available_skill_packages())
        .await
        .map_err(|_| PluginError::StorageUnavailable)?
}

#[tauri::command]
pub fn list_official_skill_operations(
    state: tauri::State<'_, PluginManagerState>,
) -> Result<Vec<super::operation::PluginOperationV3>, PluginError> {
    state.manager()?.list_official_skill_operations()
}

#[tauri::command]
pub async fn install_official_skill_package(
    request: ListPluginSkillsRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::operation::PluginOperationV3, PluginError> {
    state
        .manager()?
        .install_official_skill_package(&request.package_id)
        .await
}

#[tauri::command]
pub async fn update_official_skill_package(
    request: LocalPackageRevisionRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::operation::PluginOperationV3, PluginError> {
    state
        .manager()?
        .install_official_skill_package_revision(
            &request.package_id,
            Some(request.expected_revision),
        )
        .await
}

#[tauri::command]
pub async fn preview_available_skill(
    request: PreviewAvailableSkillRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<String, PluginError> {
    let manager = state.manager()?;
    tokio::task::spawn_blocking(move || {
        manager.preview_available_skill(&request.package_id, &request.digest, &request.skill_id)
    })
    .await
    .map_err(|_| PluginError::StorageUnavailable)?
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ReadPluginAssetRequestV1 {
    #[serde(deserialize_with = "deserialize_package_id")]
    pub package_id: String,
    pub presentation_digest: String,
    pub asset_id: String,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct OpenPluginLinkRequestV1 {
    #[serde(deserialize_with = "deserialize_package_id")]
    pub package_id: String,
    pub presentation_digest: String,
    pub link_role: String,
}

#[tauri::command]
pub async fn read_plugin_asset(
    request: ReadPluginAssetRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::presentation::PluginAssetDataV1, PluginError> {
    let manager = state.manager()?;
    tokio::task::spawn_blocking(move || manager.read_asset(&request))
        .await
        .map_err(|_| PluginError::StorageUnavailable)?
}

#[tauri::command]
pub async fn open_plugin_link(
    request: OpenPluginLinkRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<(), PluginError> {
    let manager = state.manager()?;
    tokio::task::spawn_blocking(move || {
        let url = manager.presentation_link(&request)?;
        open::that_detached(url).map_err(|_| PluginError::StorageUnavailable)
    })
    .await
    .map_err(|_| PluginError::StorageUnavailable)?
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

#[tauri::command]
pub async fn list_plugins(
    state: tauri::State<'_, PluginManagerState>,
) -> Result<Vec<super::host::types::PluginViewV3>, PluginError> {
    state.manager()?.list_v3().await
}
/// Refresh the protected official source; callers cannot supply a URL or trust root.
#[tauri::command]
pub async fn refresh_plugin_marketplace(
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<Vec<super::host::types::PluginViewV3>, PluginError> {
    let manager = state.manager()?;
    let result = manager.refresh_marketplace().await;
    // A failed tree can still authenticate a revocation. Notify the UI to reread
    // the same owner even when the usable catalog must remain cached.
    if let Ok(plugins) = manager.list() {
        for plugin in plugins {
            emit_generic(&app, &plugin);
        }
    }
    result?;
    manager.list_v3().await
}
#[tauri::command]
pub async fn get_plugin(
    package_id: String,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginViewV3, PluginError> {
    state.manager()?.get_v3(&package_id).await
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
) -> Result<super::host::types::PluginViewV3, PluginError> {
    let package_id = request.package_id.clone();
    let enabled = request.enabled;
    let manager = state.manager()?;
    let plugin = manager.set_enabled(request).await?;
    if enabled {
        let _ = manager.ensure_enabled_connector(&package_id).await;
    }
    emit_generic(&app, &plugin);
    manager.get_v3(&package_id).await
}

#[tauri::command]
pub async fn set_plugin_skill_enabled(
    request: SetPluginSkillEnabledRequestV1,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<super::host::types::PluginViewV3, PluginError> {
    let package_id = request.package_id.clone();
    let manager = state.manager()?;
    let plugin = manager.set_skill_enabled(request).await?;
    emit_generic(&app, &plugin);
    manager.get_v3(&package_id).await
}

#[tauri::command]
pub async fn list_package_skill_references(
    state: tauri::State<'_, PluginManagerState>,
) -> Result<Vec<super::local_skill_package::PackageSkillReferenceV1>, PluginError> {
    let manager = state.manager()?;
    tokio::task::spawn_blocking(move || manager.package_skill_references())
        .await
        .map_err(|_| PluginError::StorageUnavailable)?
}

#[tauri::command]
pub async fn list_plugin_skills(
    request: ListPluginSkillsRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginSkillsV1, PluginError> {
    let manager = state.manager()?;
    tokio::task::spawn_blocking(move || manager.list_package_skills(&request.package_id))
        .await
        .map_err(|_| PluginError::StorageUnavailable)?
}

#[tauri::command]
pub async fn read_plugin_skill(
    request: ReadPluginSkillRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginSkillPreviewV1, PluginError> {
    let manager = state.manager()?;
    tokio::task::spawn_blocking(move || {
        manager.read_package_skill(
            &request.package_id,
            &request.skill_id,
            request.expected_revision,
        )
    })
    .await
    .map_err(|_| PluginError::StorageUnavailable)?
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
pub async fn purge_plugin(
    request: PurgePluginRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::operation::PluginOperationV3, PluginError> {
    state.manager()?.purge_generic(request).await
}

#[tauri::command]
pub async fn retry_plugin(
    request: RetryPluginRequestV2,
    state: tauri::State<'_, PluginManagerState>,
    app: tauri::AppHandle,
) -> Result<super::host::types::PluginViewV3, PluginError> {
    let package_id = request.package_id.clone();
    let manager = state.manager()?;
    let plugin = manager.retry_generic(request).await?;
    emit_generic(&app, &plugin);
    manager.get_v3(&package_id).await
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
) -> Result<super::host::types::PluginViewV3, PluginError> {
    let package_id = request.package_id.clone();
    let manager = state.manager()?;
    manager.set_configuration(request).await?;
    manager.get_v3(&package_id).await
}
#[tauri::command]
pub async fn get_plugin_configuration(
    package_id: String,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginConfigurationV1, PluginError> {
    state.manager()?.get_configuration(&package_id)
}
#[tauri::command]
pub async fn connect_plugin(
    request: ConnectPluginRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginViewV3, PluginError> {
    state.manager()?.connect_plugin(request).await
}
#[tauri::command]
pub async fn set_plugin_secret(
    request: SetPluginSecretRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginViewV3, PluginError> {
    let package_id = request.package_id.clone();
    let manager = state.manager()?;
    manager.set_secret_generic(request).await?;
    manager.get_v3(&package_id).await
}
#[tauri::command]
pub async fn delete_plugin_secret(
    request: DeletePluginSecretRequestV1,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::host::types::PluginViewV3, PluginError> {
    let package_id = request.package_id.clone();
    let manager = state.manager()?;
    manager.delete_secret_generic(request).await?;
    manager.get_v3(&package_id).await
}
#[tauri::command]
pub async fn uninstall_plugin(
    request: UninstallPluginRequestV2,
    state: tauri::State<'_, PluginManagerState>,
) -> Result<super::operation::PluginOperationV3, PluginError> {
    state.manager()?.uninstall_generic(request).await
}
