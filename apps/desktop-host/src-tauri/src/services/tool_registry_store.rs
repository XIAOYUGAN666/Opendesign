use std::{collections::HashMap, fs, io::Write, path::PathBuf};

use anyhow::{anyhow, Context, Result};
use chrono::Utc;

use crate::domain::{
    mcp_manifest::McpManifest,
    tool_manifest::{
        ProviderUi, ToolProviderSnapshot, ToolRegistrySnapshot, ToolRequirements, ToolSnapshot,
        ToolUi,
    },
};

const OPENDESIGN_NATIVE_PROVIDER_ID: &str = "opendesign-agent-native";
const WEB_SEARCH_TOOL_NAME: &str = "web_search";
const RFEM_MCP_PROVIDER_ID: &str = "dlubal-rfem-mcp_server";

#[derive(Debug, Clone)]
pub struct ToolRegistryStore {
    path: PathBuf,
}

impl ToolRegistryStore {
    pub fn new(path: PathBuf) -> Self {
        Self { path }
    }

    pub fn read_or_default(&self) -> Result<ToolRegistrySnapshot> {
        let mut snapshot = if !self.path.exists() {
            self.empty_snapshot()
        } else {
            let raw = fs::read_to_string(&self.path)?;
            serde_json::from_str(&raw)?
        };
        ensure_builtin_tools(&mut snapshot);
        Ok(snapshot)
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
            .filter(|tool| tool.provider == manifest.id)
            .map(|tool| (tool.name.clone(), tool.enabled))
            .collect();

        snapshot
            .providers
            .retain(|provider| provider.id != manifest.id && provider.id != "dlubal-rfem");
        snapshot
            .tools
            .retain(|tool| tool.provider != manifest.id && tool.provider != "dlubal-rfem");

        snapshot.providers.push(ToolProviderSnapshot {
            id: manifest.id.clone(),
            name: manifest.name.clone(),
            kind: "mcp".to_string(),
            status: status.to_string(),
            endpoint,
            version: Some(manifest.version.clone()),
            description: Some(manifest.description.clone()),
            error: None,
            session_mode: if manifest.id == RFEM_MCP_PROVIDER_ID {
                "stateful".to_string()
            } else {
                "stateless".to_string()
            },
            reload_policy: "graph_rebuild".to_string(),
            ui: ProviderUi {
                icon: Some("plug".to_string()),
                order: Some(100),
                group: Some("mcp".to_string()),
            },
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
                domain: if manifest.id == RFEM_MCP_PROVIDER_ID {
                    Some("rfem".to_string())
                } else {
                    None
                },
                capability: Some(tool.category.clone()),
                origin: Some("manifest".to_string()),
                execution: Some("mcp".to_string()),
                requirements: ToolRequirements::default(),
                ui: ToolUi {
                    icon: None,
                    order: None,
                    placement: Some("mcp_menu".to_string()),
                    group: Some(manifest.id.clone()),
                },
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
            return Err(anyhow!("Unknown tool provider: {provider_id}"));
        }
        let tool = snapshot
            .tools
            .iter_mut()
            .find(|tool| tool.provider == provider_id && tool.name == tool_name)
            .ok_or_else(|| anyhow!("Unknown tool: {tool_name}"))?;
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
            .ok_or_else(|| anyhow!("Unknown tool provider: {provider_id}"))?;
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

fn ensure_builtin_tools(snapshot: &mut ToolRegistrySnapshot) {
    if let Some(provider) = snapshot
        .providers
        .iter_mut()
        .find(|provider| provider.id == OPENDESIGN_NATIVE_PROVIDER_ID)
    {
        provider.name = "OpenDesign 内置工具".to_string();
        provider.kind = "native".to_string();
        provider.status = "running".to_string();
        provider.description = Some("OpenDesign Agent Server 内置服务端工具".to_string());
        provider.session_mode = "stateless".to_string();
        provider.reload_policy = "dynamic_filter".to_string();
        provider.ui = ProviderUi {
            icon: Some("sparkles".to_string()),
            order: Some(10),
            group: Some("builtin".to_string()),
        };
    } else {
        snapshot.providers.push(ToolProviderSnapshot {
            id: OPENDESIGN_NATIVE_PROVIDER_ID.to_string(),
            name: "OpenDesign 内置工具".to_string(),
            kind: "native".to_string(),
            status: "running".to_string(),
            endpoint: None,
            version: None,
            description: Some("OpenDesign Agent Server 内置服务端工具".to_string()),
            error: None,
            session_mode: "stateless".to_string(),
            reload_policy: "dynamic_filter".to_string(),
            ui: ProviderUi {
                icon: Some("sparkles".to_string()),
                order: Some(10),
                group: Some("builtin".to_string()),
            },
        });
    }

    if let Some(tool) = snapshot.tools.iter_mut().find(|tool| {
        tool.provider == OPENDESIGN_NATIVE_PROVIDER_ID && tool.name == WEB_SEARCH_TOOL_NAME
    }) {
        tool.display_name = "网页搜索".to_string();
        tool.kind = "native".to_string();
        tool.category = "search".to_string();
        tool.risk = "external_effect".to_string();
        tool.description = Some("使用 Tavily 进行外部网页搜索".to_string());
        tool.source = "builtin".to_string();
        tool.domain = Some("web".to_string());
        tool.capability = Some("search".to_string());
        tool.origin = Some("builtin".to_string());
        tool.execution = Some("server".to_string());
        tool.requirements = ToolRequirements {
            env: vec!["TAVILY_API_KEY".to_string()],
        };
        tool.ui = ToolUi {
            icon: Some("search".to_string()),
            order: Some(20),
            placement: Some("composer".to_string()),
            group: Some("builtin".to_string()),
        };
    } else {
        snapshot.tools.push(ToolSnapshot {
            name: WEB_SEARCH_TOOL_NAME.to_string(),
            display_name: "网页搜索".to_string(),
            provider: OPENDESIGN_NATIVE_PROVIDER_ID.to_string(),
            kind: "native".to_string(),
            category: "search".to_string(),
            risk: "external_effect".to_string(),
            enabled: false,
            description: Some("使用 Tavily 进行外部网页搜索".to_string()),
            source: "builtin".to_string(),
            interrupt: crate::domain::tool_manifest::InterruptPolicy {
                required: false,
                allowed_decisions: vec![],
                description: "外部网页搜索".to_string(),
            },
            domain: Some("web".to_string()),
            capability: Some("search".to_string()),
            origin: Some("builtin".to_string()),
            execution: Some("server".to_string()),
            requirements: ToolRequirements {
                env: vec!["TAVILY_API_KEY".to_string()],
            },
            ui: ToolUi {
                icon: Some("search".to_string()),
                order: Some(20),
                placement: Some("composer".to_string()),
                group: Some("builtin".to_string()),
            },
        });
    }
}

#[cfg(test)]
mod tests {
    use super::ToolRegistryStore;

    #[test]
    fn read_or_default_includes_builtin_web_search() {
        let temp_dir = tempfile::tempdir().expect("temp dir");
        let store = ToolRegistryStore::new(temp_dir.path().join("current.json"));

        let snapshot = store.read_or_default().expect("registry snapshot");

        let provider = snapshot
            .providers
            .iter()
            .find(|provider| provider.id == "opendesign-agent-native")
            .expect("native provider");
        assert_eq!(provider.kind, "native");
        assert_eq!(provider.status, "running");
        assert_eq!(provider.reload_policy, "dynamic_filter");

        let tool = snapshot
            .tools
            .iter()
            .find(|tool| {
                tool.provider == "opendesign-agent-native" && tool.name == "web_search"
            })
            .expect("web_search tool");
        assert!(!tool.enabled);
        assert_eq!(tool.kind, "native");
        assert_eq!(tool.risk, "external_effect");
        assert_eq!(tool.domain.as_deref(), Some("web"));
        assert_eq!(tool.capability.as_deref(), Some("search"));
        assert_eq!(tool.origin.as_deref(), Some("builtin"));
        assert_eq!(tool.execution.as_deref(), Some("server"));
        assert_eq!(tool.ui.placement.as_deref(), Some("composer"));
    }

    #[test]
    fn set_tool_enabled_supports_native_tools() {
        let temp_dir = tempfile::tempdir().expect("temp dir");
        let store = ToolRegistryStore::new(temp_dir.path().join("current.json"));
        store.read_or_default().expect("initial snapshot");

        let snapshot = store
            .set_tool_enabled("opendesign-agent-native", "web_search", true)
            .expect("toggle web search");

        let tool = snapshot
            .tools
            .iter()
            .find(|tool| {
                tool.provider == "opendesign-agent-native" && tool.name == "web_search"
            })
            .expect("web_search tool");
        assert!(tool.enabled);
    }
}
