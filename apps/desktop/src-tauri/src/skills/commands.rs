use std::{
    path::PathBuf,
    sync::{Arc, Mutex},
};

use crate::agent_server::AgentServerLifecycleState;
use schemars::JsonSchema;
use serde::Deserialize;
use tauri::State;
use tauri_plugin_dialog::DialogExt;
use tokio::sync::oneshot;

use super::{
    manager::SkillManager,
    types::{PendingSkillImportV1, SkillCatalogEntryV1, SkillFilePreviewV1, SkillPublicError},
};

#[derive(Default)]
pub struct SkillManagerState(Mutex<Option<Arc<SkillManager>>>);

impl SkillManagerState {
    pub fn initialize(
        &self,
        bundle_root: PathBuf,
        data_root: PathBuf,
    ) -> Result<(), SkillPublicError> {
        let manager = Arc::new(SkillManager::new(bundle_root, data_root)?);
        *self
            .0
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))? = Some(manager);
        Ok(())
    }

    pub fn manager(&self) -> Result<Arc<SkillManager>, SkillPublicError> {
        self.0
            .lock()
            .map_err(|_| SkillPublicError::new("unavailable"))?
            .clone()
            .ok_or_else(|| SkillPublicError::new("unavailable"))
    }
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillIdRequestV1 {
    pub id: String,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillReadRequestV1 {
    pub id: String,
    pub file_id: String,
    pub pending_token: Option<String>,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillInstallRequestV1 {
    pub id: String,
    pub expected_digest: String,
    pub pending_token: Option<String>,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillRevisionRequestV1 {
    pub id: String,
    pub expected_revision: u64,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillTrustRequestV1 {
    pub id: String,
    pub digest: String,
    pub expected_revision: u64,
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillHostContractV1 {
    pub entries: Vec<SkillCatalogEntryV1>,
    pub pending_import: PendingSkillImportV1,
    pub preview: SkillFilePreviewV1,
    pub error: SkillPublicError,
    pub get_request: SkillIdRequestV1,
    pub read_request: SkillReadRequestV1,
    pub install_request: SkillInstallRequestV1,
    pub revision_request: SkillRevisionRequestV1,
    pub trust_request: SkillTrustRequestV1,
}

#[tauri::command]
pub fn list_skills(
    state: State<'_, SkillManagerState>,
) -> Result<Vec<SkillCatalogEntryV1>, SkillPublicError> {
    state.manager()?.list()
}

#[tauri::command]
pub fn get_skill(
    state: State<'_, SkillManagerState>,
    request: SkillIdRequestV1,
) -> Result<SkillCatalogEntryV1, SkillPublicError> {
    state
        .manager()?
        .list()?
        .into_iter()
        .find(|entry| entry.id == request.id)
        .ok_or_else(|| SkillPublicError::new("unknownSkill"))
}

#[tauri::command]
pub fn read_skill_file(
    state: State<'_, SkillManagerState>,
    request: SkillReadRequestV1,
) -> Result<SkillFilePreviewV1, SkillPublicError> {
    state.manager()?.read_file(
        &request.id,
        &request.file_id,
        request.pending_token.as_deref(),
    )
}

#[tauri::command]
pub async fn pick_skill_folder(
    app: tauri::AppHandle,
    state: State<'_, SkillManagerState>,
) -> Result<Option<PendingSkillImportV1>, SkillPublicError> {
    let manager = state.manager()?;
    let (sender, receiver) = oneshot::channel();
    app.dialog().file().pick_folder(move |selected| {
        let _ = sender.send(selected.and_then(|file_path| file_path.into_path().ok()));
    });
    let selected = receiver
        .await
        .map_err(|_| SkillPublicError::new("dialogFailure"))?;
    selected
        .map(|folder| manager.import_local(&folder))
        .transpose()
}

#[tauri::command]
pub async fn install_skill(
    state: State<'_, SkillManagerState>,
    agent: State<'_, AgentServerLifecycleState>,
    request: SkillInstallRequestV1,
) -> Result<SkillCatalogEntryV1, SkillPublicError> {
    let manager = state.manager()?;
    let result = manager.install(
        &request.id,
        &request.expected_digest,
        request.pending_token.as_deref(),
    )?;
    if let Err(error) = sync_skills(&manager, &agent).await {
        eprintln!("[skills][install] Agent sync: {}", error.category);
    }
    Ok(result)
}

#[tauri::command]
pub async fn confirm_local_skill_trust(
    state: State<'_, SkillManagerState>,
    agent: State<'_, AgentServerLifecycleState>,
    request: SkillTrustRequestV1,
) -> Result<SkillCatalogEntryV1, SkillPublicError> {
    let manager = state.manager()?;
    let result =
        manager.confirm_local_trust(&request.id, &request.digest, request.expected_revision)?;
    if let Err(error) = sync_skills(&manager, &agent).await {
        eprintln!("[skills][trust] Agent sync: {}", error.category);
    }
    Ok(result)
}

#[tauri::command]
pub async fn uninstall_skill(
    state: State<'_, SkillManagerState>,
    agent: State<'_, AgentServerLifecycleState>,
    request: SkillRevisionRequestV1,
) -> Result<SkillCatalogEntryV1, SkillPublicError> {
    let manager = state.manager()?;
    let result = manager.uninstall(&request.id, request.expected_revision)?;
    if sync_skills(&manager, &agent).await.is_ok() {
        return manager.ack_uninstall(&request.id, result.revision);
    }
    Ok(result)
}

pub(crate) async fn sync_skills(
    manager: &SkillManager,
    agent: &AgentServerLifecycleState,
) -> Result<(), SkillPublicError> {
    let snapshot = manager.host_snapshot()?;
    let client = agent
        .skill_runtime_client()
        .await
        .map_err(|_| SkillPublicError::new("agentUnavailable"))?;
    client.publish(&snapshot).await?;
    Ok(())
}

#[tauri::command]
pub async fn reconcile_skills(
    state: State<'_, SkillManagerState>,
    agent: State<'_, AgentServerLifecycleState>,
) -> Result<(), SkillPublicError> {
    let manager = state.manager()?;
    sync_skills(&manager, &agent).await?;
    for (id, revision) in manager.pending_uninstalls()? {
        manager.ack_uninstall(&id, revision)?;
    }
    Ok(())
}
