mod client;
mod commands;
mod dialog;
mod types;

pub(crate) use client::LocalWorkspaceIntentClient;
#[cfg(test)]
pub(crate) use client::WorkspaceIntentClient;
pub use commands::{get_workspace_display, open_workspace_folder, pick_workspace_folder};
pub use types::{
    WorkspaceDisplay, WorkspaceErrorCategory, WorkspaceFolderIntentSummary,
    WorkspaceFolderSelectionOutcome, WorkspacePublicError,
};
