use std::{fs, path::PathBuf};

use anyhow::Result;

use crate::domain::tool_manifest::ToolCallHistoryRecord;

#[derive(Debug, Clone)]
pub struct ToolHistoryStore {
    path: PathBuf,
}

impl ToolHistoryStore {
    pub fn new(path: PathBuf) -> Self {
        Self { path }
    }

    pub fn read_recent(&self, limit: usize) -> Result<Vec<ToolCallHistoryRecord>> {
        if limit == 0 || !self.path.is_file() {
            return Ok(vec![]);
        }
        let raw = match fs::read_to_string(&self.path) {
            Ok(raw) => raw,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(vec![]),
            Err(error) => return Err(error.into()),
        };
        let mut records: Vec<ToolCallHistoryRecord> =
            serde_json::from_str(&raw).unwrap_or_default();
        records.truncate(limit.min(1000));
        Ok(records)
    }
}
