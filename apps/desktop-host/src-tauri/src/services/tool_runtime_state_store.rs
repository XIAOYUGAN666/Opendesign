use std::{collections::HashMap, fs, io::Write, path::PathBuf};

use anyhow::{anyhow, Context, Result};

use crate::domain::{
    tool_manifest::ToolRegistrySnapshot,
    tool_runtime_state::{
        ProviderRuntimeSnapshot, ToolRuntimeSnapshot, ToolRuntimeStateSnapshot, ToolRuntimeUi,
    },
};

#[derive(Debug, Clone)]
pub struct ToolRuntimeStateStore {
    path: PathBuf,
}

impl ToolRuntimeStateStore {
    pub fn new(path: PathBuf) -> Self {
        Self { path }
    }

    pub fn read_or_project_from_registry(
        &self,
        registry: &ToolRegistrySnapshot,
    ) -> Result<ToolRuntimeStateSnapshot> {
        let previous = if self.path.exists() {
            Some(self.read_existing()?)
        } else {
            None
        };
        let mut snapshot = project_runtime_state(registry, previous.as_ref());

        if previous.as_ref() != Some(&snapshot) {
            if let Some(previous) = previous.as_ref() {
                snapshot.revision = previous.revision + 1;
            }
            self.write(&snapshot)
                .context("Failed to persist projected tool runtime state")?;
        }

        Ok(snapshot)
    }

    pub fn write(&self, snapshot: &ToolRuntimeStateSnapshot) -> Result<()> {
        let parent = self
            .path
            .parent()
            .ok_or_else(|| anyhow!("Tool runtime state path has no parent"))?;
        fs::create_dir_all(parent)?;

        let mut temp = tempfile::NamedTempFile::new_in(parent)?;
        temp.write_all(serde_json::to_string_pretty(snapshot)?.as_bytes())?;
        temp.write_all(b"\n")?;
        temp.flush()?;
        temp.as_file().sync_all()?;
        temp.persist(&self.path).map_err(|error| error.error)?;
        Ok(())
    }

    pub fn set_tool_enabled(
        &self,
        provider_id: &str,
        tool_name: &str,
        enabled: bool,
    ) -> Result<ToolRuntimeStateSnapshot> {
        let mut snapshot = self.read_existing()?;
        let tool = snapshot
            .tools
            .iter_mut()
            .find(|tool| tool.provider_id == provider_id && tool.tool_name == tool_name)
            .ok_or_else(|| anyhow!("Unknown runtime tool: {tool_name}"))?;
        tool.enabled = enabled;
        snapshot.revision += 1;
        self.write(&snapshot)
            .context("Failed to persist tool runtime state")?;
        Ok(snapshot)
    }

    pub fn read_existing(&self) -> Result<ToolRuntimeStateSnapshot> {
        let raw = fs::read_to_string(&self.path)?;
        Ok(serde_json::from_str(&raw)?)
    }
}

fn project_runtime_state(
    registry: &ToolRegistrySnapshot,
    previous: Option<&ToolRuntimeStateSnapshot>,
) -> ToolRuntimeStateSnapshot {
    let previous_enabled: HashMap<(String, String), bool> = previous
        .map(|state| {
            state
                .tools
                .iter()
                .map(|tool| {
                    (
                        (tool.provider_id.clone(), tool.tool_name.clone()),
                        tool.enabled,
                    )
                })
                .collect()
        })
        .unwrap_or_default();

    ToolRuntimeStateSnapshot {
        version: 1,
        revision: previous.map(|state| state.revision).unwrap_or(1),
        providers: registry
            .providers
            .iter()
            .map(|provider| ProviderRuntimeSnapshot {
                provider_id: provider.id.clone(),
                status: normalize_provider_status(&provider.status),
                message: provider.error.clone(),
            })
            .collect(),
        tools: registry
            .tools
            .iter()
            .map(|tool| {
                let enabled = previous_enabled
                    .get(&(tool.provider.clone(), tool.name.clone()))
                    .copied()
                    .unwrap_or(tool.enabled);
                ToolRuntimeSnapshot {
                    tool_name: tool.name.clone(),
                    capability_id: capability_id_for_tool(tool),
                    provider_id: tool.provider.clone(),
                    enabled,
                    execution: tool
                        .execution
                        .clone()
                        .unwrap_or_else(|| match tool.kind.as_str() {
                            "mcp" => "mcp".to_string(),
                            "frontend" => "client".to_string(),
                            _ => "server".to_string(),
                        }),
                    ui: ToolRuntimeUi {
                        placement: normalize_runtime_placement(tool.ui.placement.as_deref()),
                    },
                }
            })
            .collect(),
    }
}

fn capability_id_for_tool(tool: &crate::domain::tool_manifest::ToolSnapshot) -> String {
    match tool.domain.as_deref() {
        Some("web") => "web_search".to_string(),
        Some(domain) => format!("{domain}_software"),
        None => tool.name.clone(),
    }
}

fn normalize_provider_status(status: &str) -> String {
    match status {
        "running" => "running",
        "stopped" | "installed" => "stopped",
        "error" => "error",
        _ => "unknown",
    }
    .to_string()
}

fn normalize_runtime_placement(placement: Option<&str>) -> Option<String> {
    match placement {
        Some("hidden") => Some("hidden".to_string()),
        Some("composer") | Some("toolbar") => Some("toolbar".to_string()),
        Some("tool_menu") | Some("mcp_menu") | Some("panel") => Some("panel".to_string()),
        _ => None,
    }
}
