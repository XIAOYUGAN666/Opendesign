use std::{fs, path::PathBuf};

use anyhow::Result;
use chrono::Utc;

use crate::domain::tool_manifest::{
    InterruptPolicy, ToolProviderSnapshot, ToolRegistrySnapshot, ToolSnapshot,
};

#[derive(Debug, Clone)]
pub struct ToolRegistryStore {
    path: PathBuf,
}

impl ToolRegistryStore {
    pub fn new(path: PathBuf) -> Self {
        Self { path }
    }

    pub fn read_or_default(&self) -> Result<ToolRegistrySnapshot> {
        if !self.path.exists() {
            return Ok(self.empty_snapshot());
        }
        let raw = fs::read_to_string(&self.path)?;
        Ok(serde_json::from_str(&raw)?)
    }

    pub fn write(&self, snapshot: &ToolRegistrySnapshot) -> Result<()> {
        if let Some(parent) = self.path.parent() {
            fs::create_dir_all(parent)?;
        }
        fs::write(&self.path, serde_json::to_string_pretty(snapshot)?)?;
        Ok(())
    }

    pub fn register_rfem_running(&self, endpoint: String) -> Result<ToolRegistrySnapshot> {
        let mut snapshot = self.read_or_default()?;
        snapshot.revision += 1;
        snapshot.updated_at = Utc::now().to_rfc3339();
        snapshot.providers = vec![ToolProviderSnapshot {
            id: "dlubal-rfem".to_string(),
            kind: "mcp".to_string(),
            status: "running".to_string(),
            endpoint: Some(endpoint),
            error: None,
        }];
        snapshot.tools = vec![
            ToolSnapshot {
                name: "dlubal_rfem.get_active_model_info".to_string(),
                provider: "dlubal-rfem".to_string(),
                kind: "mcp".to_string(),
                risk: "read".to_string(),
                enabled: true,
                description: Some("Read active RFEM model metadata.".to_string()),
                interrupt: InterruptPolicy {
                    required: false,
                    allowed_decisions: vec![],
                    description: "Read-only RFEM model inspection.".to_string(),
                },
            },
            ToolSnapshot {
                name: "dlubal_rfem.run_calculation".to_string(),
                provider: "dlubal-rfem".to_string(),
                kind: "mcp".to_string(),
                risk: "execute".to_string(),
                enabled: true,
                description: Some("Run calculation on the active RFEM model.".to_string()),
                interrupt: InterruptPolicy {
                    required: true,
                    allowed_decisions: vec!["approve".to_string(), "reject".to_string()],
                    description: "Run RFEM calculation on the active RFEM model.".to_string(),
                },
            },
        ];
        self.write(&snapshot)?;
        Ok(snapshot)
    }

    fn empty_snapshot(&self) -> ToolRegistrySnapshot {
        ToolRegistrySnapshot {
            revision: 0,
            updated_at: Utc::now().to_rfc3339(),
            providers: vec![],
            tools: vec![],
        }
    }
}
