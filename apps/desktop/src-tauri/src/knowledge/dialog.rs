use std::{future::Future, path::PathBuf, pin::Pin};

use tauri_plugin_dialog::DialogExt;
use tokio::sync::oneshot;

use super::{KnowledgeCommandError, KnowledgeErrorCategory};

pub(crate) type KnowledgeDialogFuture<'a> =
    Pin<Box<dyn Future<Output = Result<Option<Vec<PathBuf>>, KnowledgeCommandError>> + Send + 'a>>;

pub(crate) trait KnowledgeFileDialog: Send + Sync + 'static {
    fn pick_files(&self, extensions: Vec<String>) -> KnowledgeDialogFuture<'_>;
    fn save_file(&self, _filename: String) -> KnowledgeDialogFuture<'_> {
        Box::pin(async {
            Err(KnowledgeCommandError::for_category(
                KnowledgeErrorCategory::DialogFailure,
            ))
        })
    }
}

pub(crate) struct NativeKnowledgeFileDialog {
    app: tauri::AppHandle,
}

impl NativeKnowledgeFileDialog {
    pub(crate) fn new(app: tauri::AppHandle) -> Self {
        Self { app }
    }
}

impl KnowledgeFileDialog for NativeKnowledgeFileDialog {
    fn save_file(&self, filename: String) -> KnowledgeDialogFuture<'_> {
        let app = self.app.clone();
        Box::pin(async move {
            let (sender, receiver) = oneshot::channel();
            app.dialog()
                .file()
                .set_file_name(filename)
                .save_file(move |selected| {
                    let result = selected
                        .map(|item| {
                            item.into_path().map(|path| vec![path]).map_err(|_| {
                                KnowledgeCommandError::for_category(
                                    KnowledgeErrorCategory::DialogFailure,
                                )
                            })
                        })
                        .transpose();
                    let _ = sender.send(result);
                });
            receiver.await.map_err(|_| {
                KnowledgeCommandError::for_category(KnowledgeErrorCategory::DialogFailure)
            })?
        })
    }
    fn pick_files(&self, extensions: Vec<String>) -> KnowledgeDialogFuture<'_> {
        let app = self.app.clone();
        Box::pin(async move {
            let (sender, receiver) = oneshot::channel();
            let extension_refs = extensions.iter().map(String::as_str).collect::<Vec<_>>();
            app.dialog()
                .file()
                .add_filter("Supported knowledge files", &extension_refs)
                .pick_files(move |selected| {
                    let result = selected
                        .map(|items| {
                            items
                                .into_iter()
                                .map(|item| {
                                    item.into_path().map_err(|_| {
                                        KnowledgeCommandError::for_category(
                                            KnowledgeErrorCategory::DialogFailure,
                                        )
                                    })
                                })
                                .collect()
                        })
                        .transpose();
                    let _ = sender.send(result);
                });
            receiver.await.map_err(|_| {
                KnowledgeCommandError::for_category(KnowledgeErrorCategory::DialogFailure)
            })?
        })
    }
}
