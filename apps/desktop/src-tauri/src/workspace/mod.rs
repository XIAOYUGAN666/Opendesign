mod client;
mod commands;
mod dialog;
mod types;

#[cfg(test)]
pub(crate) use client::{LocalWorkspaceIntentClient, WorkspaceIntentClient};
pub use commands::pick_workspace_folder;
pub use types::{
    WorkspaceErrorCategory, WorkspaceFolderIntentSummary, WorkspaceFolderSelectionOutcome,
    WorkspacePublicError,
};
