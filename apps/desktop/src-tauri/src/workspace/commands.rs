use super::{
    client::{LocalWorkspaceIntentClient, WorkspaceIntentClient},
    dialog::{NativeWorkspaceDialog, WorkspaceDialog},
    WorkspaceErrorCategory, WorkspaceFolderSelectionOutcome, WorkspacePublicError,
};
use crate::backend::api::{ApiServerLifecycleSnapshot, ApiServerLifecycleState};
use tauri_plugin_opener::OpenerExt;

#[tauri::command]
pub async fn get_workspace_display(
    workspace_id: String,
    api_server: tauri::State<'_, ApiServerLifecycleState>,
) -> Result<super::WorkspaceDisplay, WorkspacePublicError> {
    resolve_workspace_display(&workspace_id, &api_server).await
}

#[tauri::command]
pub async fn open_workspace_folder(
    app: tauri::AppHandle,
    workspace_id: String,
    workspace_binding_version: u64,
    api_server: tauri::State<'_, ApiServerLifecycleState>,
) -> Result<(), WorkspacePublicError> {
    if workspace_binding_version == 0 {
        return Err(WorkspacePublicError::for_category(
            WorkspaceErrorCategory::ContractViolation,
        ));
    }
    let display = resolve_workspace_display(&workspace_id, &api_server).await?;
    let directory = checked_workspace_directory(display, workspace_binding_version).await?;
    app.opener()
        .open_path(directory, None::<&str>)
        .map_err(|_| WorkspacePublicError::for_category(WorkspaceErrorCategory::FolderUnavailable))
}

async fn checked_workspace_directory(
    display: super::WorkspaceDisplay,
    expected_version: u64,
) -> Result<String, WorkspacePublicError> {
    if display.workspace_binding_version != expected_version {
        return Err(WorkspacePublicError::for_category(
            WorkspaceErrorCategory::BindingChanged,
        ));
    }
    let is_dir = tokio::fs::metadata(&display.display_path)
        .await
        .is_ok_and(|metadata| metadata.is_dir());
    if !is_dir {
        return Err(WorkspacePublicError::for_category(
            WorkspaceErrorCategory::FolderUnavailable,
        ));
    }
    Ok(display.display_path)
}

async fn resolve_workspace_display(
    workspace_id: &str,
    api_server: &ApiServerLifecycleState,
) -> Result<super::WorkspaceDisplay, WorkspacePublicError> {
    let id = uuid::Uuid::parse_str(workspace_id).map_err(|_| {
        WorkspacePublicError::for_category(WorkspaceErrorCategory::ContractViolation)
    })?;
    let connection = match api_server.snapshot().await {
        ApiServerLifecycleSnapshot::Ready { connection } => connection,
        _ => {
            return Err(WorkspacePublicError::for_category(
                WorkspaceErrorCategory::ApiUnavailable,
            ))
        }
    };
    let token = api_server
        .internal_access_token()
        .map_err(|_| WorkspacePublicError::for_category(WorkspaceErrorCategory::ApiUnavailable))?;
    LocalWorkspaceIntentClient::new()?
        .display(connection.endpoint(), token, id)
        .await
}

#[tauri::command]
pub async fn pick_workspace_folder(
    app: tauri::AppHandle,
    api_server: tauri::State<'_, ApiServerLifecycleState>,
) -> Result<WorkspaceFolderSelectionOutcome, WorkspacePublicError> {
    let dialog = NativeWorkspaceDialog::new(app);
    let client = LocalWorkspaceIntentClient::new()?;
    pick_with_ports(&dialog, &client, &api_server).await
}

async fn pick_with_ports(
    dialog: &dyn WorkspaceDialog,
    client: &dyn WorkspaceIntentClient,
    api_server: &ApiServerLifecycleState,
) -> Result<WorkspaceFolderSelectionOutcome, WorkspacePublicError> {
    let selected_path = match dialog.pick_folder().await? {
        Some(selected_path) => selected_path,
        None => return Ok(WorkspaceFolderSelectionOutcome::Cancelled),
    };
    let connection = match api_server.snapshot().await {
        ApiServerLifecycleSnapshot::Ready { connection } => connection,
        _ => {
            return Err(WorkspacePublicError::for_category(
                WorkspaceErrorCategory::ApiUnavailable,
            ));
        }
    };
    let internal_token = api_server
        .internal_access_token()
        .map_err(|_| WorkspacePublicError::for_category(WorkspaceErrorCategory::ApiUnavailable))?;
    let intent = client
        .create_intent(connection.endpoint(), internal_token, selected_path)
        .await?;
    Ok(WorkspaceFolderSelectionOutcome::Selected { intent })
}

#[cfg(test)]
mod tests {
    use std::{
        future::Future,
        path::PathBuf,
        pin::Pin,
        sync::{
            atomic::{AtomicUsize, Ordering},
            Arc,
        },
    };

    use super::{pick_with_ports, WorkspaceDialog, WorkspaceIntentClient};
    use crate::{
        backend::api::{ApiServerLifecycleState, TauriInternalApiToken},
        workspace::{
            WorkspaceErrorCategory, WorkspaceFolderIntentSummary, WorkspaceFolderSelectionOutcome,
            WorkspacePublicError,
        },
    };

    struct CancelledDialog;

    impl WorkspaceDialog for CancelledDialog {
        fn pick_folder(
            &self,
        ) -> Pin<Box<dyn Future<Output = Result<Option<PathBuf>, WorkspacePublicError>> + Send + '_>>
        {
            Box::pin(async { Ok(None) })
        }
    }

    struct RecordingClient {
        calls: Arc<AtomicUsize>,
    }

    impl WorkspaceIntentClient for RecordingClient {
        fn create_intent(
            &self,
            _endpoint: &str,
            _internal_token: TauriInternalApiToken,
            _selected_path: PathBuf,
        ) -> Pin<
            Box<
                dyn Future<Output = Result<WorkspaceFolderIntentSummary, WorkspacePublicError>>
                    + Send
                    + '_,
            >,
        > {
            let calls = self.calls.clone();
            Box::pin(async move {
                calls.fetch_add(1, Ordering::SeqCst);
                Err(WorkspacePublicError::for_category(
                    WorkspaceErrorCategory::ApiUnavailable,
                ))
            })
        }
    }

    #[tokio::test]
    async fn a_cancelled_picker_creates_no_workspace_intent() {
        let calls = Arc::new(AtomicUsize::new(0));
        let client = RecordingClient {
            calls: calls.clone(),
        };
        let api_server = ApiServerLifecycleState::new();

        let outcome = pick_with_ports(&CancelledDialog, &client, &api_server)
            .await
            .expect("cancelled picker outcome");

        assert!(matches!(
            outcome,
            WorkspaceFolderSelectionOutcome::Cancelled
        ));
        assert_eq!(calls.load(Ordering::SeqCst), 0);
    }

    #[tokio::test]
    async fn folder_open_requires_the_expected_binding_and_an_existing_directory() {
        let directory = tempfile::tempdir().expect("test directory");
        let file = tempfile::NamedTempFile::new_in(directory.path()).expect("test file");
        let display = |path: &std::path::Path| super::super::WorkspaceDisplay {
            workspace_id: uuid::Uuid::new_v4(),
            workspace_binding_version: 2,
            display_path: path.to_string_lossy().into_owned(),
        };

        assert!(
            super::checked_workspace_directory(display(directory.path()), 2)
                .await
                .is_ok()
        );
        assert!(matches!(
            super::checked_workspace_directory(display(directory.path()), 1).await,
            Err(error) if error.category == WorkspaceErrorCategory::BindingChanged
        ));
        assert!(matches!(
            super::checked_workspace_directory(display(file.path()), 2).await,
            Err(error) if error.category == WorkspaceErrorCategory::FolderUnavailable
        ));
    }
}
