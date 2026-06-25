use anyhow::Result;

use crate::{
    domain::tool_manifest::ToolCallHistoryRecord,
    services::{
        config_store::default_tool_history_path,
        tool_history_store::ToolHistoryStore,
    },
};

#[tauri::command]
pub async fn list_recent_tool_calls(limit: usize) -> Result<Vec<ToolCallHistoryRecord>, String> {
    ToolHistoryStore::new(default_tool_history_path())
        .read_recent(limit)
        .map_err(|error| error.to_string())
}
