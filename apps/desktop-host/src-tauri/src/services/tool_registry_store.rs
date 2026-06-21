use std::{collections::HashMap, fs, io::Write, path::PathBuf};

use anyhow::{anyhow, Context, Result};
use chrono::Utc;

use crate::domain::{
    mcp_manifest::McpManifest,
    tool_manifest::{ToolProviderSnapshot, ToolRegistrySnapshot, ToolSnapshot},
};

const LEGACY_RFEM_PROVIDER_ID: &str = "dlubal-rfem";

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
        let parent = self
            .path
            .parent()
            .ok_or_else(|| anyhow!("Tool registry path has no parent"))?;
        fs::create_dir_all(parent)?;

        let mut temp = tempfile::NamedTempFile::new_in(parent)?;
        temp.write_all(serde_json::to_string_pretty(snapshot)?.as_bytes())?;
        temp.write_all(b"\n")?;
        temp.flush()?;
        temp.as_file().sync_all()?;
        temp.persist(&self.path).map_err(|error| error.error)?;
        Ok(())
    }

    pub fn register_manifest(
        &self,
        manifest: &McpManifest,
        endpoint: Option<String>,
        status: &str,
    ) -> Result<ToolRegistrySnapshot> {
        let mut snapshot = self.read_or_default()?;
        let enabled_by_name: HashMap<String, bool> = snapshot
            .tools
            .iter()
            .filter(|tool| tool.provider == manifest.id || tool.provider == LEGACY_RFEM_PROVIDER_ID)
            .map(|tool| (tool.name.clone(), tool.enabled))
            .collect();

        snapshot.providers.retain(|provider| {
            provider.id != manifest.id && provider.id != LEGACY_RFEM_PROVIDER_ID
        });
        snapshot.tools.retain(|tool| {
            tool.provider != manifest.id && tool.provider != LEGACY_RFEM_PROVIDER_ID
        });

        snapshot.providers.push(ToolProviderSnapshot {
            id: manifest.id.clone(),
            name: manifest.name.clone(),
            kind: "mcp".to_string(),
            status: status.to_string(),
            endpoint,
            version: Some(manifest.version.clone()),
            description: Some(manifest.description.clone()),
            error: None,
        });
        snapshot.tools.extend(manifest.tools.iter().map(|tool| {
            ToolSnapshot {
                name: tool.name.clone(),
                display_name: tool.display_name.clone(),
                provider: manifest.id.clone(),
                kind: "mcp".to_string(),
                category: tool.category.clone(),
                risk: tool.risk.clone(),
                enabled: enabled_by_name
                    .get(&tool.name)
                    .copied()
                    .unwrap_or(tool.enabled_by_default),
                description: Some(tool.description.clone()),
                source: "manifest".to_string(),
                interrupt: tool.interrupt.clone(),
            }
        }));
        self.bump_and_write(snapshot)
    }

    pub fn set_tool_enabled(
        &self,
        provider_id: &str,
        tool_name: &str,
        enabled: bool,
    ) -> Result<ToolRegistrySnapshot> {
        let mut snapshot = self.read_or_default()?;
        if !snapshot
            .providers
            .iter()
            .any(|provider| provider.id == provider_id)
        {
            return Err(anyhow!("Unknown MCP provider: {provider_id}"));
        }
        let tool = snapshot
            .tools
            .iter_mut()
            .find(|tool| tool.provider == provider_id && tool.name == tool_name)
            .ok_or_else(|| anyhow!("Unknown MCP tool: {tool_name}"))?;
        tool.enabled = enabled;
        self.bump_and_write(snapshot)
    }

    pub fn set_provider_status(
        &self,
        provider_id: &str,
        status: &str,
        endpoint: Option<String>,
        error: Option<String>,
    ) -> Result<ToolRegistrySnapshot> {
        let mut snapshot = self.read_or_default()?;
        let provider = snapshot
            .providers
            .iter_mut()
            .find(|provider| provider.id == provider_id)
            .ok_or_else(|| anyhow!("Unknown MCP provider: {provider_id}"))?;
        provider.status = status.to_string();
        provider.endpoint = endpoint;
        provider.error = error;
        self.bump_and_write(snapshot)
    }

    fn bump_and_write(&self, mut snapshot: ToolRegistrySnapshot) -> Result<ToolRegistrySnapshot> {
        snapshot.revision += 1;
        snapshot.updated_at = Utc::now().to_rfc3339();
        self.write(&snapshot)
            .context("Failed to persist tool registry")?;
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
