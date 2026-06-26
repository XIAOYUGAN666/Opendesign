use std::{collections::HashMap, fs, io::Write, path::PathBuf};

use anyhow::{anyhow, Context, Result};

use crate::domain::{
    provider_manifest::ProviderManifest,
    tool_runtime_state::{
        ProviderRuntimeSnapshot, ToolRuntimeSnapshot, ToolRuntimeStateSnapshot, ToolRuntimeUi,
    },
};

const OPENDESIGN_SYSTEM_PROVIDER_ID: &str = "opendesign-system";

#[derive(Debug, Clone)]
pub struct ToolRuntimeStateStore {
    path: PathBuf,
}

impl ToolRuntimeStateStore {
    pub fn new(path: PathBuf) -> Self {
        Self { path }
    }

    pub fn read_or_default(&self) -> Result<ToolRuntimeStateSnapshot> {
        if self.path.exists() {
            self.read_existing()
        } else {
            Ok(default_runtime_state())
        }
    }

    pub fn read_existing(&self) -> Result<ToolRuntimeStateSnapshot> {
        let raw = fs::read_to_string(&self.path)?;
        Ok(serde_json::from_str(&raw)?)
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

    pub fn register_manifest(
        &self,
        manifest: &ProviderManifest,
        status: &str,
        endpoint: Option<String>,
    ) -> Result<ToolRuntimeStateSnapshot> {
        let previous = self.read_or_default()?;
        let previous_enabled: HashMap<(String, String), bool> = previous
            .tools
            .iter()
            .map(|tool| {
                (
                    (tool.provider_id.clone(), tool.tool_name.clone()),
                    tool.enabled,
                )
            })
            .collect();
        let mut snapshot = previous;

        snapshot
            .providers
            .retain(|provider| provider.provider_id != manifest.id);
        snapshot
            .tools
            .retain(|tool| tool.provider_id != manifest.id);

        snapshot.providers.push(ProviderRuntimeSnapshot {
            provider_id: manifest.id.clone(),
            status: normalize_provider_status(status),
            endpoint,
            session_mode: Some(manifest.session_mode.clone()),
            message: None,
        });
        snapshot.tools.extend(manifest.tools.iter().map(|tool| {
            let enabled = previous_enabled
                .get(&(manifest.id.clone(), tool.name.clone()))
                .copied()
                .unwrap_or(tool.enabled_by_default.unwrap_or(true));
            ToolRuntimeSnapshot {
                tool_name: tool.name.clone(),
                capability_id: tool.capability_id.clone(),
                provider_id: manifest.id.clone(),
                action: tool.action.clone(),
                risks: vec![tool.risk.clone()],
                enabled,
                execution: manifest.execution.clone(),
                ui: ToolRuntimeUi {
                    placement: normalize_runtime_placement(tool.category.as_deref()),
                },
            }
        }));
        snapshot.revision += 1;
        self.write(&snapshot)
            .context("Failed to persist tool runtime state")?;
        Ok(snapshot)
    }

    pub fn set_provider_status(
        &self,
        provider_id: &str,
        status: &str,
        endpoint: Option<String>,
        message: Option<String>,
    ) -> Result<ToolRuntimeStateSnapshot> {
        let mut snapshot = self.read_or_default()?;
        let provider = snapshot
            .providers
            .iter_mut()
            .find(|provider| provider.provider_id == provider_id)
            .ok_or_else(|| anyhow!("Unknown runtime provider: {provider_id}"))?;
        provider.status = normalize_provider_status(status);
        provider.endpoint = endpoint;
        provider.message = message;
        snapshot.revision += 1;
        self.write(&snapshot)
            .context("Failed to persist tool runtime state")?;
        Ok(snapshot)
    }

    pub fn set_runtime_tool_enabled(
        &self,
        provider_id: &str,
        tool_name: &str,
        enabled: bool,
    ) -> Result<ToolRuntimeStateSnapshot> {
        let mut snapshot = self.read_or_default()?;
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
}

fn default_runtime_state() -> ToolRuntimeStateSnapshot {
    ToolRuntimeStateSnapshot {
        version: 1,
        revision: 1,
        providers: vec![ProviderRuntimeSnapshot {
            provider_id: OPENDESIGN_SYSTEM_PROVIDER_ID.to_string(),
            status: "running".to_string(),
            endpoint: None,
            session_mode: Some("stateless".to_string()),
            message: None,
        }],
        tools: vec![
            ToolRuntimeSnapshot {
                tool_name: "read_system_status".to_string(),
                capability_id: "system_status".to_string(),
                provider_id: OPENDESIGN_SYSTEM_PROVIDER_ID.to_string(),
                action: "read".to_string(),
                risks: vec!["read".to_string()],
                enabled: true,
                execution: "server".to_string(),
                ui: ToolRuntimeUi {
                    placement: Some("hidden".to_string()),
                },
            },
            ToolRuntimeSnapshot {
                tool_name: "web_search".to_string(),
                capability_id: "web_search".to_string(),
                provider_id: OPENDESIGN_SYSTEM_PROVIDER_ID.to_string(),
                action: "search".to_string(),
                risks: vec!["external_effect".to_string()],
                enabled: false,
                execution: "server".to_string(),
                ui: ToolRuntimeUi {
                    placement: Some("toolbar".to_string()),
                },
            },
        ],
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

fn normalize_runtime_placement(category: Option<&str>) -> Option<String> {
    match category {
        Some("lifecycle") | Some("read") | Some("write") | Some("execute") => {
            Some("panel".to_string())
        }
        Some("hidden") => Some("hidden".to_string()),
        Some("toolbar") | Some("search") => Some("toolbar".to_string()),
        _ => Some("panel".to_string()),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn default_runtime_state_disables_web_search() {
        let snapshot = default_runtime_state();
        let web_search = snapshot
            .tools
            .iter()
            .find(|tool| tool.tool_name == "web_search")
            .expect("default web_search tool");

        assert!(!web_search.enabled);
    }

    #[test]
    fn set_runtime_tool_enabled_can_update_default_state_before_file_exists() {
        let temp_dir = tempfile::tempdir().expect("tempdir");
        let path = temp_dir.path().join("tool-runtime-state").join("current.json");
        let store = ToolRuntimeStateStore::new(path.clone());

        let snapshot = store
            .set_runtime_tool_enabled(OPENDESIGN_SYSTEM_PROVIDER_ID, "web_search", true)
            .expect("toggle default tool");

        assert!(path.exists());
        assert_eq!(snapshot.revision, 2);
        assert!(snapshot
            .tools
            .iter()
            .any(|tool| tool.tool_name == "web_search" && tool.enabled));
    }
}
