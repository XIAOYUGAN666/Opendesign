mod client;
mod commands;
mod dialog;
mod types;

#[cfg(test)]
pub(crate) use client::{LocalWorkspaceIntentClient, WorkspaceIntentClient};
pub use commands::{get_workspace_display, pick_workspace_folder};
pub use types::{
    WorkspaceDisplay, WorkspaceErrorCategory, WorkspaceFolderIntentSummary,
    WorkspaceFolderSelectionOutcome, WorkspacePublicError,
};
