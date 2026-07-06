use std::{
    collections::{HashMap, VecDeque},
    sync::{Mutex, OnceLock},
};

use chrono::Utc;
use tauri::Emitter;

use crate::domain::mcp_server::McpServerLogEntry;

pub const MCP_SERVER_LOG_EVENT: &str = "mcp-server-log";
const MAX_LOG_LINES_PER_SERVER: usize = 1_000;

#[derive(Default)]
struct ServerLogState {
    next_sequence: u64,
    entries: VecDeque<McpServerLogEntry>,
}

static MCP_SERVER_LOGS: OnceLock<Mutex<HashMap<String, ServerLogState>>> = OnceLock::new();

pub fn append_mcp_server_log(
    server_id: &str,
    stream: impl Into<String>,
    message: impl Into<String>,
) -> McpServerLogEntry {
    let mut logs = log_store().lock().expect("mcp server log mutex poisoned");
    let state = logs.entry(server_id.to_string()).or_default();
    state.next_sequence += 1;
    let entry = McpServerLogEntry {
        server_id: server_id.to_string(),
        timestamp: Utc::now().to_rfc3339(),
        sequence: state.next_sequence,
        stream: stream.into(),
        message: message.into(),
    };
    state.entries.push_back(entry.clone());
    while state.entries.len() > MAX_LOG_LINES_PER_SERVER {
        state.entries.pop_front();
    }
    entry
}

pub fn append_and_emit_mcp_server_log(
    app_handle: Option<&tauri::AppHandle>,
    server_id: &str,
    stream: impl Into<String>,
    message: impl Into<String>,
) -> McpServerLogEntry {
    let entry = append_mcp_server_log(server_id, stream, message);
    if let Some(app_handle) = app_handle {
        let _ = app_handle.emit(MCP_SERVER_LOG_EVENT, &entry);
    }
    entry
}

pub fn list_mcp_server_logs(server_id: &str) -> Vec<McpServerLogEntry> {
    let logs = log_store().lock().expect("mcp server log mutex poisoned");
    logs.get(server_id)
        .map(|state| state.entries.iter().cloned().collect())
        .unwrap_or_default()
}

pub fn clear_mcp_server_logs(server_id: &str) {
    let mut logs = log_store().lock().expect("mcp server log mutex poisoned");
    logs.remove(server_id);
}

fn log_store() -> &'static Mutex<HashMap<String, ServerLogState>> {
    MCP_SERVER_LOGS.get_or_init(|| Mutex::new(HashMap::new()))
}
