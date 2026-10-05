use std::{future::Future, path::PathBuf, pin::Pin};

use tauri_plugin_dialog::DialogExt;
use tokio::sync::oneshot;

use super::{WorkspaceErrorCategory, WorkspacePublicError};

pub(crate) trait WorkspaceDialog: Send + Sync + 'static {
    fn pick_folder(
        &self,
    ) -> Pin<Box<dyn Future<Output = Result<Option<PathBuf>, WorkspacePublicError>> + Send + '_>>;
}

pub(crate) struct NativeWorkspaceDialog {
    app: tauri::AppHandle,
}

impl NativeWorkspaceDialog {
    pub(crate) fn new(app: tauri::AppHandle) -> Self {
        Self { app }
    }
}

impl WorkspaceDialog for NativeWorkspaceDialog {
    fn pick_folder(
        &self,
    ) -> Pin<Box<dyn Future<Output = Result<Option<PathBuf>, WorkspacePublicError>> + Send + '_>>
    {
        let app = self.app.clone();
        Box::pin(async move {
            let (sender, receiver) = oneshot::channel();
            app.dialog().file().pick_folder(move |selected| {
                let result = selected
                    .map(|file_path| {
                        file_path.into_path().map_err(|_| {
                            WorkspacePublicError::for_category(
                                WorkspaceErrorCategory::DialogFailure,
                            )
                        })
                    })
                    .transpose();
                let _ = sender.send(result);
            });
            receiver.await.map_err(|_| {
                WorkspacePublicError::for_category(WorkspaceErrorCategory::DialogFailure)
            })?
        })
    }
}
