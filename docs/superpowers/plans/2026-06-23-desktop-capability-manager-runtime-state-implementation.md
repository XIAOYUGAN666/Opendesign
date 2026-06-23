# Desktop Capability Manager and Tool Runtime State Writer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal（目标）：** 将 Desktop Host 的工具管理从旧 Tool Registry UI 迁移为 Capability Manager UI，并在 Tauri 侧引入独立 Tool Runtime State writer，使前端开关只写运行态快照。

**Architecture（架构）：** Tool Registry 继续作为安装态和 manifest 来源，但不再承载工具启用状态的写入语义。Desktop Host 通过 Tauri commands 读取 `ToolRuntimeStateSnapshot`，写入 provider/tool 运行态；Capability Manager UI 展示 domain、provider status、enabled、risk、approval 和不可用原因。后端 Governance Graph 仍然是最终裁决点，前端状态只是运行态输入。

**Tech Stack（技术栈）：** React、TypeScript、assistant-ui primitives/runtime patterns、Vitest、Tauri v2 commands、Rust、serde、tempfile、Cargo tests。

---

## 范围检查

这个计划只实现第二个可独立交付切片：

- Desktop Host capability manager UI。
- Tauri `ToolRuntimeStateStore` 和 writer commands。
- 前端 command wrappers 和 runtime-state TypeScript contract。
- 将 Composer 工具入口从 MCP ToolMenu 升级为 Capability Manager。
- 让 provider start/stop/health/toggle 写入 Tool Runtime State。
- 为 React、TypeScript contract、Rust store 和 command wiring 增加测试。

这些内容不在本计划中实现：

- 知识库 ingestion、embedding、vector store 管理。
- 完整 HITL approval panel 重构。
- 后端读取 persisted Tool Runtime State 的生产路径。
- assistant-ui Cloud persistence。
- 用户自定义 MCP server OAuth 接入。

## 官方依据

- assistant-ui 文档建议 UI 通过 Runtime/Context hooks 读取状态，并用 primitives 组合业务 UI；本计划在 Desktop Host 内部建立 Capability Manager provider，再将入口挂到 composer toolbar，而不是把运行态藏进 message rendering。
- assistant-ui tool UI 文档将 tool lifecycle 表示为 running、complete、incomplete、requires-action；本计划在 Capability Manager 里展示 approval behavior，但不把前端 approval 当作安全边界。
- Tauri v2 command 文档说明前端通过 `invoke` 调用 Rust command，commands 可返回数据和错误；本计划为 runtime state 增加独立 commands。
- Tauri v2 state/store 文档建议将应用状态通过 Rust 侧可管理的数据层维护；本计划使用项目现有 atomic JSON store 风格，而不直接把 browser localStorage 作为治理输入。

参考链接：

- `https://www.assistant-ui.com/docs/runtimes/pick-a-runtime`
- `https://www.assistant-ui.com/docs/tools`
- `https://www.assistant-ui.com/docs/ui/thread`
- `https://v2.tauri.app/develop/calling-rust/`
- `https://v2.tauri.app/develop/state-management/`
- `https://v2.tauri.app/plugin/store/`

## 文件结构

本计划会创建或修改这些文件：

- `apps/desktop-host/src/lib/toolRuntimeState.ts`
- `apps/desktop-host/src/lib/capabilityManager.ts`
- `apps/desktop-host/src/lib/commands.ts`
- `apps/desktop-host/src/tools/ToolRegistryProvider.tsx`
- `apps/desktop-host/src/tools/ComposerToolBar.tsx`
- `apps/desktop-host/src/capabilities/CapabilityManagerProvider.tsx`
- `apps/desktop-host/src/capabilities/CapabilityManagerButton.tsx`
- `apps/desktop-host/src/capabilities/CapabilityManagerPanel.tsx`
- `apps/desktop-host/src/capabilities/capabilityDisplay.ts`
- `apps/desktop-host/src/test/toolRuntimeState.test.ts`
- `apps/desktop-host/src/test/capabilityManager.test.ts`
- `apps/desktop-host/src/test/CapabilityManagerProvider.test.tsx`
- `apps/desktop-host/src/test/CapabilityManagerPanel.test.tsx`
- `apps/desktop-host/src/test/ComposerToolBar.test.tsx`
- `apps/desktop-host/src-tauri/src/domain/mod.rs`
- `apps/desktop-host/src-tauri/src/domain/tool_runtime_state.rs`
- `apps/desktop-host/src-tauri/src/services/mod.rs`
- `apps/desktop-host/src-tauri/src/services/config_store.rs`
- `apps/desktop-host/src-tauri/src/services/tool_runtime_state_store.rs`
- `apps/desktop-host/src-tauri/src/commands/mod.rs`
- `apps/desktop-host/src-tauri/src/commands/tool_runtime_state.rs`
- `apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`
- `apps/desktop-host/src-tauri/src/lib.rs`
- `apps/desktop-host/src-tauri/tests/tool_runtime_state_store_tests.rs`
- `apps/desktop-host/src-tauri/tests/tool_runtime_state_command_tests.rs`

---

### Task 1: TypeScript Tool Runtime State Contract

**Files:**
- Create: `apps/desktop-host/src/lib/toolRuntimeState.ts`
- Test: `apps/desktop-host/src/test/toolRuntimeState.test.ts`

- [ ] **Step 1: 写失败测试**

创建 `apps/desktop-host/src/test/toolRuntimeState.test.ts`：

```ts
import { describe, expect, it } from "vitest";
import {
  findRuntimeProvider,
  summarizeToolRuntimeState,
  toolsForRuntimeProvider,
  unavailableReason,
  type ToolRuntimeStateSnapshot,
} from "../lib/toolRuntimeState";

const snapshot = {
  version: 1,
  revision: 3,
  providers: [
    { providerId: "opendesign-agent-native", status: "running" },
    {
      providerId: "dlubal-rfem-mcp_server",
      status: "stopped",
      message: "RFEM is not running",
    },
  ],
  tools: [
    {
      toolName: "web_search",
      capabilityId: "web_search",
      providerId: "opendesign-agent-native",
      enabled: true,
      execution: "server",
      ui: { placement: "toolbar" },
    },
    {
      toolName: "dlubal_rfem_get_active_model_info",
      capabilityId: "rfem_software",
      providerId: "dlubal-rfem-mcp_server",
      enabled: true,
      execution: "mcp",
      ui: { placement: "panel" },
    },
  ],
} satisfies ToolRuntimeStateSnapshot;

describe("toolRuntimeState", () => {
  it("summarizes enabled tools and running providers", () => {
    expect(summarizeToolRuntimeState(snapshot)).toEqual({
      revision: 3,
      runningProviders: 1,
      enabledTools: 2,
    });
  });

  it("finds providers and provider tools", () => {
    expect(findRuntimeProvider(snapshot, "opendesign-agent-native")?.status).toBe("running");
    expect(toolsForRuntimeProvider(snapshot, "dlubal-rfem-mcp_server")).toHaveLength(1);
  });

  it("explains unavailable tools from runtime state", () => {
    expect(
      unavailableReason(snapshot, snapshot.tools[1]),
    ).toBe("provider_stopped");
  });
});
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/toolRuntimeState.test.ts
```

预期：失败，因为 `src/lib/toolRuntimeState.ts` 尚不存在。

- [ ] **Step 3: 实现 TypeScript contract**

创建 `apps/desktop-host/src/lib/toolRuntimeState.ts`：

```ts
export type RuntimeProviderStatus = "running" | "stopped" | "error" | "unknown";
export type RuntimeExecution = "server" | "mcp" | "client";
export type RuntimeToolUiPlacement = "hidden" | "toolbar" | "panel";
export type RuntimeUnavailableReason =
  | "disabled"
  | "provider_stopped"
  | "provider_error"
  | "provider_unknown"
  | "available";

export type ProviderRuntimeSnapshot = {
  providerId: string;
  status: RuntimeProviderStatus;
  message?: string;
};

export type ToolRuntimeUi = {
  placement?: RuntimeToolUiPlacement;
};

export type ToolRuntimeSnapshot = {
  toolName: string;
  capabilityId: string;
  providerId: string;
  enabled: boolean;
  execution: RuntimeExecution;
  ui?: ToolRuntimeUi;
};

export type ToolRuntimeStateSnapshot = {
  version: number;
  revision: number;
  providers: ProviderRuntimeSnapshot[];
  tools: ToolRuntimeSnapshot[];
};

export function summarizeToolRuntimeState(snapshot: ToolRuntimeStateSnapshot) {
  return {
    revision: snapshot.revision,
    runningProviders: snapshot.providers.filter(
      (provider) => provider.status === "running",
    ).length,
    enabledTools: snapshot.tools.filter((tool) => tool.enabled).length,
  };
}

export function findRuntimeProvider(
  snapshot: ToolRuntimeStateSnapshot | null,
  providerId: string,
) {
  return snapshot?.providers.find((provider) => provider.providerId === providerId) ?? null;
}

export function toolsForRuntimeProvider(
  snapshot: ToolRuntimeStateSnapshot | null,
  providerId: string,
) {
  return snapshot?.tools.filter((tool) => tool.providerId === providerId) ?? [];
}

export function unavailableReason(
  snapshot: ToolRuntimeStateSnapshot,
  tool: ToolRuntimeSnapshot,
): RuntimeUnavailableReason {
  if (!tool.enabled) return "disabled";
  const provider = findRuntimeProvider(snapshot, tool.providerId);
  if (!provider) return "provider_unknown";
  if (provider.status === "running") return "available";
  if (provider.status === "error") return "provider_error";
  return "provider_stopped";
}
```

- [ ] **Step 4: 运行测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/toolRuntimeState.test.ts
```

预期：通过。

- [ ] **Step 5: 提交**

```powershell
git add apps/desktop-host/src/lib/toolRuntimeState.ts apps/desktop-host/src/test/toolRuntimeState.test.ts
git commit -m "feat: add desktop tool runtime state contract"
```

---

### Task 2: Rust Tool Runtime State Domain and Store

**Files:**
- Create: `apps/desktop-host/src-tauri/src/domain/tool_runtime_state.rs`
- Modify: `apps/desktop-host/src-tauri/src/domain/mod.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/config_store.rs`
- Create: `apps/desktop-host/src-tauri/src/services/tool_runtime_state_store.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/mod.rs`
- Test: `apps/desktop-host/src-tauri/tests/tool_runtime_state_store_tests.rs`

- [ ] **Step 1: 写失败测试**

创建 `apps/desktop-host/src-tauri/tests/tool_runtime_state_store_tests.rs`：

```rust
use opendesign_desktop_host::services::{
    tool_registry_store::ToolRegistryStore,
    tool_runtime_state_store::ToolRuntimeStateStore,
};

#[test]
fn runtime_state_projects_builtin_tools_from_registry() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let registry_store = ToolRegistryStore::new(temp_dir.path().join("registry.json"));
    let runtime_store = ToolRuntimeStateStore::new(temp_dir.path().join("runtime.json"));

    let registry = registry_store.read_or_default().expect("registry");
    let runtime = runtime_store
        .read_or_project_from_registry(&registry)
        .expect("runtime state");

    assert_eq!(runtime.version, 1);
    assert_eq!(runtime.providers.len(), registry.providers.len());
    assert!(runtime
        .tools
        .iter()
        .any(|tool| tool.tool_name == "web_search"
            && tool.capability_id == "web_search"
            && tool.provider_id == "opendesign-agent-native"));
}

#[test]
fn runtime_tool_toggle_persists_without_rewriting_registry() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let registry_store = ToolRegistryStore::new(temp_dir.path().join("registry.json"));
    let runtime_store = ToolRuntimeStateStore::new(temp_dir.path().join("runtime.json"));
    let registry = registry_store.read_or_default().expect("registry");
    runtime_store
        .read_or_project_from_registry(&registry)
        .expect("initial runtime");

    let runtime = runtime_store
        .set_tool_enabled("opendesign-agent-native", "web_search", true)
        .expect("enable runtime tool");

    assert_eq!(runtime.revision, 2);
    assert!(runtime
        .tools
        .iter()
        .find(|tool| tool.tool_name == "web_search")
        .expect("web search runtime")
        .enabled);
    assert!(!registry_store
        .read_or_default()
        .expect("registry after runtime toggle")
        .tools
        .iter()
        .find(|tool| tool.name == "web_search")
        .expect("registry web search")
        .enabled);
}
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test tool_runtime_state_store_tests
```

预期：失败，因为 `tool_runtime_state_store` 和 `tool_runtime_state` 尚不存在。

- [ ] **Step 3: 实现 Rust domain**

创建 `apps/desktop-host/src-tauri/src/domain/tool_runtime_state.rs`：

```rust
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ProviderRuntimeSnapshot {
    pub provider_id: String,
    pub status: String,
    #[serde(default)]
    pub message: Option<String>,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ToolRuntimeUi {
    #[serde(default)]
    pub placement: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ToolRuntimeSnapshot {
    pub tool_name: String,
    pub capability_id: String,
    pub provider_id: String,
    pub enabled: bool,
    pub execution: String,
    #[serde(default)]
    pub ui: ToolRuntimeUi,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ToolRuntimeStateSnapshot {
    pub version: u64,
    pub revision: u64,
    pub providers: Vec<ProviderRuntimeSnapshot>,
    pub tools: Vec<ToolRuntimeSnapshot>,
}
```

修改 `apps/desktop-host/src-tauri/src/domain/mod.rs`：

```rust
pub mod mcp_manifest;
pub mod mcp_server;
pub mod permission_policy;
pub mod plugin_catalog;
pub mod tool_manifest;
pub mod tool_runtime_state;
```

- [ ] **Step 4: 增加 runtime state path**

修改 `apps/desktop-host/src-tauri/src/services/config_store.rs`：

```rust
use std::path::PathBuf;

pub fn opendesign_data_dir() -> PathBuf {
    std::env::var("APPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(|_| PathBuf::from(".opendesign"))
        .join("OpenDesign")
}

pub fn default_tool_registry_path() -> PathBuf {
    opendesign_data_dir()
        .join("tool-registry")
        .join("current.json")
}

pub fn default_tool_runtime_state_path() -> PathBuf {
    opendesign_data_dir()
        .join("tool-runtime-state")
        .join("current.json")
}

pub fn default_tool_history_path() -> PathBuf {
    opendesign_data_dir()
        .join("tool-history")
        .join("recent.json")
}
```

- [ ] **Step 5: 实现 store**

创建 `apps/desktop-host/src-tauri/src/services/tool_runtime_state_store.rs`：

```rust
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
            let raw = fs::read_to_string(&self.path)?;
            Some(serde_json::from_str::<ToolRuntimeStateSnapshot>(&raw)?)
        } else {
            None
        };
        let snapshot = project_runtime_state(registry, previous.as_ref());
        if previous.is_none() {
            self.write(&snapshot)?;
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
                    capability_id: tool
                        .domain
                        .as_ref()
                        .map(|domain| {
                            if domain == "web" {
                                "web_search".to_string()
                            } else {
                                format!("{domain}_software")
                            }
                        })
                        .unwrap_or_else(|| tool.name.clone()),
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
        Some("composer") => Some("toolbar".to_string()),
        Some("tool_menu") | Some("mcp_menu") => Some("panel".to_string()),
        Some("toolbar") => Some("toolbar".to_string()),
        Some("panel") => Some("panel".to_string()),
        _ => None,
    }
}
```

修改 `apps/desktop-host/src-tauri/src/services/mod.rs`：

```rust
pub mod config_store;
pub mod health_check;
pub mod plugin_catalog;
pub mod port_allocator;
pub mod process_supervisor;
pub mod rfem_runtime;
pub mod secret_store;
pub mod tool_history_store;
pub mod tool_registry_store;
pub mod tool_runtime_state_store;
```

- [ ] **Step 6: 运行测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test tool_runtime_state_store_tests
```

预期：通过。

- [ ] **Step 7: 提交**

```powershell
git add apps/desktop-host/src-tauri/src/domain/mod.rs apps/desktop-host/src-tauri/src/domain/tool_runtime_state.rs apps/desktop-host/src-tauri/src/services/config_store.rs apps/desktop-host/src-tauri/src/services/mod.rs apps/desktop-host/src-tauri/src/services/tool_runtime_state_store.rs apps/desktop-host/src-tauri/tests/tool_runtime_state_store_tests.rs
git commit -m "feat: add tauri tool runtime state store"
```

---

### Task 3: Tauri Runtime State Commands and TypeScript Invoke Wrappers

**Files:**
- Create: `apps/desktop-host/src-tauri/src/commands/tool_runtime_state.rs`
- Modify: `apps/desktop-host/src-tauri/src/commands/mod.rs`
- Modify: `apps/desktop-host/src-tauri/src/lib.rs`
- Modify: `apps/desktop-host/src/lib/commands.ts`
- Test: `apps/desktop-host/src-tauri/tests/tool_runtime_state_command_tests.rs`

- [ ] **Step 1: 写失败测试**

创建 `apps/desktop-host/src-tauri/tests/tool_runtime_state_command_tests.rs`：

```rust
use opendesign_desktop_host::{
    commands::tool_runtime_state::runtime_state_from_stores,
    services::{
        tool_registry_store::ToolRegistryStore,
        tool_runtime_state_store::ToolRuntimeStateStore,
    },
};

#[test]
fn runtime_state_command_projects_registry_into_runtime_state() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let registry_store = ToolRegistryStore::new(temp_dir.path().join("registry.json"));
    let runtime_store = ToolRuntimeStateStore::new(temp_dir.path().join("runtime.json"));

    let runtime = runtime_state_from_stores(&registry_store, &runtime_store)
        .expect("runtime state");

    assert!(runtime
        .tools
        .iter()
        .any(|tool| tool.tool_name == "web_search"));
}
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test tool_runtime_state_command_tests
```

预期：失败，因为 command 模块还不存在。

- [ ] **Step 3: 实现 Tauri commands**

创建 `apps/desktop-host/src-tauri/src/commands/tool_runtime_state.rs`：

```rust
use crate::{
    domain::tool_runtime_state::ToolRuntimeStateSnapshot,
    services::{
        config_store::{default_tool_registry_path, default_tool_runtime_state_path},
        tool_registry_store::ToolRegistryStore,
        tool_runtime_state_store::ToolRuntimeStateStore,
    },
};

#[tauri::command]
pub async fn get_tool_runtime_state() -> Result<ToolRuntimeStateSnapshot, String> {
    runtime_state_from_stores(
        &ToolRegistryStore::new(default_tool_registry_path()),
        &ToolRuntimeStateStore::new(default_tool_runtime_state_path()),
    )
    .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn set_runtime_tool_enabled(
    provider_id: String,
    tool_name: String,
    enabled: bool,
) -> Result<ToolRuntimeStateSnapshot, String> {
    let registry_store = ToolRegistryStore::new(default_tool_registry_path());
    let runtime_store = ToolRuntimeStateStore::new(default_tool_runtime_state_path());
    let registry = registry_store
        .read_or_default()
        .map_err(|error| error.to_string())?;
    runtime_store
        .read_or_project_from_registry(&registry)
        .map_err(|error| error.to_string())?;
    runtime_store
        .set_tool_enabled(&provider_id, &tool_name, enabled)
        .map_err(|error| error.to_string())
}

pub fn runtime_state_from_stores(
    registry_store: &ToolRegistryStore,
    runtime_store: &ToolRuntimeStateStore,
) -> anyhow::Result<ToolRuntimeStateSnapshot> {
    let registry = registry_store.read_or_default()?;
    runtime_store.read_or_project_from_registry(&registry)
}
```

修改 `apps/desktop-host/src-tauri/src/commands/mod.rs`：

```rust
pub mod agent_server;
pub mod mcp_servers;
pub mod tool_registry;
pub mod tool_runtime_state;
```

修改 `apps/desktop-host/src-tauri/src/lib.rs`，新增 imports 和 handler：

```rust
use commands::{
    agent_server::start_agent_server,
    mcp_servers::{
        install_plugin, list_mcp_servers, list_plugins, refresh_mcp_health, start_mcp_server,
        stop_mcp_server,
    },
    tool_registry::{get_tool_registry, list_recent_tool_calls, set_tool_enabled},
    tool_runtime_state::{get_tool_runtime_state, set_runtime_tool_enabled},
};
```

并在 `tauri::generate_handler![...]` 中加入：

```rust
get_tool_runtime_state,
set_runtime_tool_enabled,
```

- [ ] **Step 4: 增加 TypeScript command wrappers**

修改 `apps/desktop-host/src/lib/commands.ts`：

```ts
import { invoke } from "@tauri-apps/api/core";
import type { PluginCatalogEntry } from "./pluginCatalog";
import type { ToolCallHistoryRecord, ToolRegistrySnapshot } from "./toolRegistry";
import type { ToolRuntimeStateSnapshot } from "./toolRuntimeState";

export function startAgentServer(): Promise<void> {
  return invoke("start_agent_server");
}

export function startMcpServer(serverId: string): Promise<ToolRegistrySnapshot> {
  return invoke("start_mcp_server", { serverId });
}

export function listPlugins(): Promise<PluginCatalogEntry[]> {
  return invoke("list_plugins");
}

export function installPlugin(pluginId: string): Promise<ToolRegistrySnapshot> {
  return invoke("install_plugin", { pluginId });
}

export function listMcpServers(): Promise<ToolRegistrySnapshot> {
  return invoke("list_mcp_servers");
}

export function stopMcpServer(serverId: string): Promise<ToolRegistrySnapshot> {
  return invoke("stop_mcp_server", { serverId });
}

export function refreshMcpHealth(serverId: string): Promise<ToolRegistrySnapshot> {
  return invoke("refresh_mcp_health", { serverId });
}

export function setToolEnabled(
  providerId: string,
  toolName: string,
  enabled: boolean,
): Promise<ToolRegistrySnapshot> {
  return invoke("set_tool_enabled", { providerId, toolName, enabled });
}

export function getToolRuntimeState(): Promise<ToolRuntimeStateSnapshot> {
  return invoke("get_tool_runtime_state");
}

export function setRuntimeToolEnabled(
  providerId: string,
  toolName: string,
  enabled: boolean,
): Promise<ToolRuntimeStateSnapshot> {
  return invoke("set_runtime_tool_enabled", { providerId, toolName, enabled });
}

export function listRecentToolCalls(
  limit = 100,
): Promise<ToolCallHistoryRecord[]> {
  return invoke("list_recent_tool_calls", { limit });
}

export function getToolRegistry(): Promise<ToolRegistrySnapshot> {
  return invoke("get_tool_registry");
}
```

- [ ] **Step 5: 运行测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test tool_runtime_state_command_tests
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/toolRuntimeState.test.ts
```

预期：两条命令都通过。

- [ ] **Step 6: 提交**

```powershell
git add apps/desktop-host/src-tauri/src/commands/tool_runtime_state.rs apps/desktop-host/src-tauri/src/commands/mod.rs apps/desktop-host/src-tauri/src/lib.rs apps/desktop-host/src/lib/commands.ts apps/desktop-host/src-tauri/tests/tool_runtime_state_command_tests.rs
git commit -m "feat: expose tool runtime state commands"
```

---

### Task 4: Capability Manager Data Projection

**Files:**
- Create: `apps/desktop-host/src/lib/capabilityManager.ts`
- Test: `apps/desktop-host/src/test/capabilityManager.test.ts`

- [ ] **Step 1: 写失败测试**

创建 `apps/desktop-host/src/test/capabilityManager.test.ts`：

```ts
import { describe, expect, it } from "vitest";
import { buildCapabilityItems } from "../lib/capabilityManager";
import type { ToolRegistrySnapshot } from "../lib/toolRegistry";
import type { ToolRuntimeStateSnapshot } from "../lib/toolRuntimeState";

const registry = {
  revision: 1,
  updatedAt: "2026-06-23T00:00:00Z",
  providers: [
    {
      id: "opendesign-agent-native",
      name: "OpenDesign 内置工具",
      kind: "native",
      status: "running",
    },
  ],
  tools: [
    {
      name: "web_search",
      displayName: "网页搜索",
      provider: "opendesign-agent-native",
      kind: "native",
      risk: "external_effect",
      enabled: false,
      interrupt: { required: false, allowedDecisions: [], description: "" },
      domain: "web",
      capability: "search",
      execution: "server",
    },
  ],
} satisfies ToolRegistrySnapshot;

const runtime = {
  version: 1,
  revision: 4,
  providers: [{ providerId: "opendesign-agent-native", status: "running" }],
  tools: [
    {
      toolName: "web_search",
      capabilityId: "web_search",
      providerId: "opendesign-agent-native",
      enabled: true,
      execution: "server",
    },
  ],
} satisfies ToolRuntimeStateSnapshot;

describe("buildCapabilityItems", () => {
  it("merges registry metadata with runtime enabled state", () => {
    expect(buildCapabilityItems(registry, runtime)).toEqual([
      expect.objectContaining({
        toolName: "web_search",
        displayName: "网页搜索",
        domain: "web",
        providerId: "opendesign-agent-native",
        providerStatus: "running",
        enabled: true,
        unavailableReason: "available",
      }),
    ]);
  });
});
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/capabilityManager.test.ts
```

预期：失败，因为 `capabilityManager.ts` 尚不存在。

- [ ] **Step 3: 实现 projection**

创建 `apps/desktop-host/src/lib/capabilityManager.ts`：

```ts
import type { ToolRegistrySnapshot, ToolSnapshot } from "./toolRegistry";
import {
  findRuntimeProvider,
  unavailableReason,
  type RuntimeUnavailableReason,
  type ToolRuntimeStateSnapshot,
  type ToolRuntimeSnapshot,
} from "./toolRuntimeState";

export type CapabilityItem = {
  toolName: string;
  displayName: string;
  providerId: string;
  providerName: string;
  providerStatus: string;
  domain: string;
  action: string;
  risk: string;
  enabled: boolean;
  execution: string;
  approvalRequired: boolean;
  unavailableReason: RuntimeUnavailableReason;
};

export function buildCapabilityItems(
  registry: ToolRegistrySnapshot | null,
  runtime: ToolRuntimeStateSnapshot | null,
): CapabilityItem[] {
  if (!registry || !runtime) return [];
  return runtime.tools.map((runtimeTool) => {
    const registryTool = findRegistryTool(registry, runtimeTool);
    const provider = registry.providers.find(
      (item) => item.id === runtimeTool.providerId,
    );
    const runtimeProvider = findRuntimeProvider(runtime, runtimeTool.providerId);
    return {
      toolName: runtimeTool.toolName,
      displayName:
        registryTool?.displayName ||
        registryTool?.name ||
        runtimeTool.toolName,
      providerId: runtimeTool.providerId,
      providerName: provider?.name || runtimeTool.providerId,
      providerStatus: runtimeProvider?.status ?? "unknown",
      domain: registryTool?.domain ?? "system",
      action: registryTool?.capability ?? "read",
      risk: registryTool?.risk ?? "read",
      enabled: runtimeTool.enabled,
      execution: runtimeTool.execution,
      approvalRequired: registryTool?.interrupt.required ?? false,
      unavailableReason: unavailableReason(runtime, runtimeTool),
    };
  });
}

function findRegistryTool(
  registry: ToolRegistrySnapshot,
  runtimeTool: ToolRuntimeSnapshot,
): ToolSnapshot | undefined {
  return registry.tools.find(
    (tool) =>
      tool.provider === runtimeTool.providerId &&
      tool.name === runtimeTool.toolName,
  );
}
```

- [ ] **Step 4: 运行测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/capabilityManager.test.ts
```

预期：通过。

- [ ] **Step 5: 提交**

```powershell
git add apps/desktop-host/src/lib/capabilityManager.ts apps/desktop-host/src/test/capabilityManager.test.ts
git commit -m "feat: project capability manager state"
```

---

### Task 5: Capability Manager Provider

**Files:**
- Create: `apps/desktop-host/src/capabilities/CapabilityManagerProvider.tsx`
- Modify: `apps/desktop-host/src/tools/ToolRegistryProvider.tsx`
- Test: `apps/desktop-host/src/test/CapabilityManagerProvider.test.tsx`

- [ ] **Step 1: 写失败测试**

创建 `apps/desktop-host/src/test/CapabilityManagerProvider.test.tsx`：

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  CapabilityManagerProvider,
  useCapabilityManager,
} from "../capabilities/CapabilityManagerProvider";
import type { ToolRegistrySnapshot } from "../lib/toolRegistry";
import type { ToolRuntimeStateSnapshot } from "../lib/toolRuntimeState";
import * as commands from "../lib/commands";

vi.mock("../lib/commands", () => ({
  startAgentServer: vi.fn(),
  getToolRegistry: vi.fn(),
  getToolRuntimeState: vi.fn(),
  setRuntimeToolEnabled: vi.fn(),
  listRecentToolCalls: vi.fn(),
  listPlugins: vi.fn(),
  installPlugin: vi.fn(),
  startMcpServer: vi.fn(),
  stopMcpServer: vi.fn(),
  refreshMcpHealth: vi.fn(),
}));

const registry = {
  revision: 1,
  updatedAt: "2026-06-23T00:00:00Z",
  providers: [
    { id: "opendesign-agent-native", name: "OpenDesign 内置工具", kind: "native", status: "running" },
  ],
  tools: [
    {
      name: "web_search",
      displayName: "网页搜索",
      provider: "opendesign-agent-native",
      kind: "native",
      risk: "external_effect",
      enabled: false,
      interrupt: { required: false, allowedDecisions: [], description: "" },
      domain: "web",
      capability: "search",
      execution: "server",
    },
  ],
} satisfies ToolRegistrySnapshot;

const runtime = {
  version: 1,
  revision: 1,
  providers: [{ providerId: "opendesign-agent-native", status: "running" }],
  tools: [
    {
      toolName: "web_search",
      capabilityId: "web_search",
      providerId: "opendesign-agent-native",
      enabled: false,
      execution: "server",
    },
  ],
} satisfies ToolRuntimeStateSnapshot;

function Harness() {
  const manager = useCapabilityManager();
  return (
    <div>
      <div>capabilities:{manager.capabilities.length}</div>
      <div>enabled:{manager.enabledCount}</div>
      <button
        type="button"
        onClick={() =>
          manager.setCapabilityEnabled(
            "opendesign-agent-native",
            "web_search",
            true,
          )
        }
      >
        enable search
      </button>
    </div>
  );
}

describe("CapabilityManagerProvider", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(commands.startAgentServer).mockResolvedValue(undefined);
    vi.mocked(commands.getToolRegistry).mockResolvedValue(registry);
    vi.mocked(commands.getToolRuntimeState).mockResolvedValue(runtime);
    vi.mocked(commands.listRecentToolCalls).mockResolvedValue([]);
    vi.mocked(commands.listPlugins).mockResolvedValue([]);
    vi.mocked(commands.setRuntimeToolEnabled).mockResolvedValue({
      ...runtime,
      revision: 2,
      tools: runtime.tools.map((tool) => ({ ...tool, enabled: true })),
    });
  });

  it("loads registry metadata and runtime state", async () => {
    render(
      <CapabilityManagerProvider>
        <Harness />
      </CapabilityManagerProvider>,
    );

    expect(await screen.findByText("capabilities:1")).toBeInTheDocument();
    expect(screen.getByText("enabled:0")).toBeInTheDocument();
  });

  it("writes capability enablement through runtime state command", async () => {
    const user = userEvent.setup();
    render(
      <CapabilityManagerProvider>
        <Harness />
      </CapabilityManagerProvider>,
    );
    await screen.findByText("enabled:0");

    await user.click(screen.getByRole("button", { name: "enable search" }));

    expect(commands.setRuntimeToolEnabled).toHaveBeenCalledWith(
      "opendesign-agent-native",
      "web_search",
      true,
    );
    expect(await screen.findByText("enabled:1")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/CapabilityManagerProvider.test.tsx
```

预期：失败，因为 `CapabilityManagerProvider` 尚不存在。

- [ ] **Step 3: 实现 provider**

创建 `apps/desktop-host/src/capabilities/CapabilityManagerProvider.tsx`：

```tsx
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";
import {
  getToolRegistry,
  getToolRuntimeState,
  listPlugins,
  listRecentToolCalls,
  setRuntimeToolEnabled,
  startAgentServer,
} from "@/lib/commands";
import {
  buildCapabilityItems,
  type CapabilityItem,
} from "@/lib/capabilityManager";
import type { PluginCatalogEntry } from "@/lib/pluginCatalog";
import type {
  ToolCallHistoryRecord,
  ToolRegistrySnapshot,
} from "@/lib/toolRegistry";
import type { ToolRuntimeStateSnapshot } from "@/lib/toolRuntimeState";

const DEFAULT_HISTORY_LIMIT = 100;

type CapabilityManagerContextValue = {
  registry: ToolRegistrySnapshot | null;
  runtimeState: ToolRuntimeStateSnapshot | null;
  catalog: PluginCatalogEntry[];
  history: ToolCallHistoryRecord[];
  capabilities: CapabilityItem[];
  enabledCount: number;
  isLoading: boolean;
  isMutating: boolean;
  error: string | null;
  reload: () => Promise<void>;
  setCapabilityEnabled: (
    providerId: string,
    toolName: string,
    enabled: boolean,
  ) => Promise<void>;
};

const CapabilityManagerContext =
  createContext<CapabilityManagerContextValue | null>(null);

export function CapabilityManagerProvider({ children }: PropsWithChildren) {
  const [registry, setRegistry] = useState<ToolRegistrySnapshot | null>(null);
  const [runtimeState, setRuntimeState] =
    useState<ToolRuntimeStateSnapshot | null>(null);
  const [catalog, setCatalog] = useState<PluginCatalogEntry[]>([]);
  const [history, setHistory] = useState<ToolCallHistoryRecord[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isMutating, setIsMutating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [nextRegistry, nextRuntime, nextCatalog, nextHistory] =
        await Promise.all([
          getToolRegistry(),
          getToolRuntimeState(),
          listPlugins(),
          listRecentToolCalls(DEFAULT_HISTORY_LIMIT),
        ]);
      setRegistry(nextRegistry);
      setRuntimeState(nextRuntime);
      setCatalog(nextCatalog);
      setHistory(nextHistory);
    } catch (reloadError) {
      setError(errorMessage(reloadError));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    async function initialize() {
      try {
        await startAgentServer();
      } catch (startupError) {
        if (active) setError(errorMessage(startupError));
      }
      if (active) await reload();
    }

    void initialize();
    return () => {
      active = false;
    };
  }, [reload]);

  const setCapabilityEnabled = useCallback(
    async (providerId: string, toolName: string, enabled: boolean) => {
      if (!runtimeState) return;
      const previous = runtimeState;
      setIsMutating(true);
      setError(null);
      setRuntimeState(toggleRuntimeTool(previous, providerId, toolName, enabled));
      try {
        const next = await setRuntimeToolEnabled(providerId, toolName, enabled);
        setRuntimeState(next);
      } catch (toggleError) {
        setRuntimeState(previous);
        setError(errorMessage(toggleError));
      } finally {
        setIsMutating(false);
      }
    },
    [runtimeState],
  );

  const capabilities = useMemo(
    () => buildCapabilityItems(registry, runtimeState),
    [registry, runtimeState],
  );
  const enabledCount = capabilities.filter((item) => item.enabled).length;

  const value = useMemo<CapabilityManagerContextValue>(
    () => ({
      registry,
      runtimeState,
      catalog,
      history,
      capabilities,
      enabledCount,
      isLoading,
      isMutating,
      error,
      reload,
      setCapabilityEnabled,
    }),
    [
      registry,
      runtimeState,
      catalog,
      history,
      capabilities,
      enabledCount,
      isLoading,
      isMutating,
      error,
      reload,
      setCapabilityEnabled,
    ],
  );

  return (
    <CapabilityManagerContext.Provider value={value}>
      {children}
    </CapabilityManagerContext.Provider>
  );
}

export function useCapabilityManager() {
  const context = useContext(CapabilityManagerContext);
  if (!context) {
    throw new Error("useCapabilityManager must be used inside CapabilityManagerProvider");
  }
  return context;
}

function toggleRuntimeTool(
  snapshot: ToolRuntimeStateSnapshot,
  providerId: string,
  toolName: string,
  enabled: boolean,
): ToolRuntimeStateSnapshot {
  return {
    ...snapshot,
    tools: snapshot.tools.map((tool) =>
      tool.providerId === providerId && tool.toolName === toolName
        ? { ...tool, enabled }
        : tool,
    ),
  };
}

function errorMessage(error: unknown) {
  if (error instanceof Error) return error.message;
  return String(error);
}
```

- [ ] **Step 4: 将旧 ToolRegistry hook 改成 CapabilityManager facade**

先回到 `apps/desktop-host/src/capabilities/CapabilityManagerProvider.tsx`，把旧 `ToolRegistryProvider` 负责的 provider 生命周期动作移入 `CapabilityManagerContextValue`：

```ts
installingProviderId: string | null;
installProvider: (pluginId: string) => Promise<void>;
startProvider: (providerId: string) => Promise<void>;
stopProvider: (providerId: string) => Promise<void>;
refreshHealth: (providerId: string) => Promise<void>;
refreshHistory: () => Promise<void>;
providerById: (providerId: string) => ToolProviderSnapshot | null;
toolsByProvider: (providerId: string) => ToolSnapshot[];
```

实现规则：

- `installProvider` 调用 `installPlugin` 后同时刷新 registry、catalog、runtime state。
- `startProvider` 调用 `startMcpServer` 后刷新 runtime state。
- `stopProvider` 调用 `stopMcpServer` 后刷新 runtime state。
- `refreshHealth` 调用 `refreshMcpHealth` 后刷新 runtime state。
- `refreshHistory` 只刷新 recent tool calls。
- `setCapabilityEnabled` 只调用 `setRuntimeToolEnabled`，不能调用 `setToolEnabled`。
- `providerById` 从 `registry.providers` 读取 provider metadata。
- `toolsByProvider` 返回 registry metadata 与 runtime `enabled` 合并后的工具数组。

然后修改 `apps/desktop-host/src/tools/ToolRegistryProvider.tsx`，让它不再拥有自己的 state。它只负责提供旧 `useToolRegistry` API：

```tsx
export function ToolRegistryProvider({ children }: PropsWithChildren) {
  return (
    <CapabilityManagerProvider>
      <ToolRegistryFacadeProvider>{children}</ToolRegistryFacadeProvider>
    </CapabilityManagerProvider>
  );
}
```

在同一个文件中新增 `ToolRegistryFacadeProvider`，从 `useCapabilityManager()` 映射旧字段：

```tsx
function ToolRegistryFacadeProvider({ children }: PropsWithChildren) {
  const manager = useCapabilityManager();
  const tools = manager.tools;
  const value = useMemo<ToolRegistryContextValue>(
    () => ({
      registry: manager.registry,
      catalog: manager.catalog,
      providers: manager.registry?.providers ?? [],
      tools,
      history: manager.history,
      isLoading: manager.isLoading,
      isMutating: manager.isMutating,
      installingProviderId: manager.installingProviderId,
      error: manager.error,
      enabledToolsCount: tools.filter((tool) => tool.enabled).length,
      approvalToolsCount: tools.filter(
        (tool) => tool.enabled && tool.interrupt.required,
      ).length,
      reload: manager.reload,
      installProvider: manager.installProvider,
      startProvider: manager.startProvider,
      stopProvider: manager.stopProvider,
      refreshHealth: manager.refreshHealth,
      refreshHistory: manager.refreshHistory,
      setToolEnabled: manager.setCapabilityEnabled,
      providerById: manager.providerById,
      toolsByProvider: manager.toolsByProvider,
    }),
    [manager, tools],
  );

  return (
    <ToolRegistryContext.Provider value={value}>
      {children}
    </ToolRegistryContext.Provider>
  );
}
```

修改 `apps/desktop-host/src/test/ToolRegistryProvider.test.tsx`：

- mock `getToolRuntimeState` 和 `setRuntimeToolEnabled`。
- 移除 `setToolEnabled` mock。
- 点击 `enable search` 后断言 `setRuntimeToolEnabled("opendesign-agent-native", "web_search", true)` 被调用。
- 断言 `tools:2/2` 来证明旧 `useToolRegistry().tools` 已经使用 runtime enabled 状态，而不是 registry enabled 字段。

- [ ] **Step 5: 运行 provider 测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/CapabilityManagerProvider.test.tsx src/test/ToolRegistryProvider.test.tsx
```

预期：通过。

- [ ] **Step 6: 提交**

```powershell
git add apps/desktop-host/src/capabilities/CapabilityManagerProvider.tsx apps/desktop-host/src/tools/ToolRegistryProvider.tsx apps/desktop-host/src/test/CapabilityManagerProvider.test.tsx
git commit -m "feat: add desktop capability manager provider"
```

---

### Task 6: Capability Manager UI

**Files:**
- Create: `apps/desktop-host/src/capabilities/capabilityDisplay.ts`
- Create: `apps/desktop-host/src/capabilities/CapabilityManagerPanel.tsx`
- Create: `apps/desktop-host/src/capabilities/CapabilityManagerButton.tsx`
- Modify: `apps/desktop-host/src/tools/ComposerToolBar.tsx`
- Test: `apps/desktop-host/src/test/CapabilityManagerPanel.test.tsx`
- Test: `apps/desktop-host/src/test/ComposerToolBar.test.tsx`

- [ ] **Step 1: 写 UI 失败测试**

创建 `apps/desktop-host/src/test/CapabilityManagerPanel.test.tsx`：

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { CapabilityManagerPanel } from "../capabilities/CapabilityManagerPanel";
import type { CapabilityItem } from "../lib/capabilityManager";

const capabilities = [
  {
    toolName: "web_search",
    displayName: "网页搜索",
    providerId: "opendesign-agent-native",
    providerName: "OpenDesign 内置工具",
    providerStatus: "running",
    domain: "web",
    action: "search",
    risk: "external_effect",
    enabled: true,
    execution: "server",
    approvalRequired: false,
    unavailableReason: "available",
  },
  {
    toolName: "dlubal_rfem_get_active_model_info",
    displayName: "读取当前模型",
    providerId: "dlubal-rfem-mcp_server",
    providerName: "Dlubal RFEM",
    providerStatus: "stopped",
    domain: "engineering_software",
    action: "read",
    risk: "read",
    enabled: true,
    execution: "mcp",
    approvalRequired: false,
    unavailableReason: "provider_stopped",
  },
] satisfies CapabilityItem[];

describe("CapabilityManagerPanel", () => {
  it("renders domain, provider status, risk, and unavailable reason", () => {
    render(
      <CapabilityManagerPanel
        capabilities={capabilities}
        isMutating={false}
        onToggle={vi.fn()}
      />,
    );

    expect(screen.getByText("web")).toBeInTheDocument();
    expect(screen.getByText("engineering_software")).toBeInTheDocument();
    expect(screen.getByText("provider_stopped")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "禁用 网页搜索" })).toBeInTheDocument();
  });

  it("toggles a capability through the provided callback", async () => {
    const user = userEvent.setup();
    const onToggle = vi.fn();
    render(
      <CapabilityManagerPanel
        capabilities={capabilities}
        isMutating={false}
        onToggle={onToggle}
      />,
    );

    await user.click(screen.getByRole("button", { name: "禁用 网页搜索" }));

    expect(onToggle).toHaveBeenCalledWith(
      "opendesign-agent-native",
      "web_search",
      false,
    );
  });
});
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/CapabilityManagerPanel.test.tsx
```

预期：失败，因为 UI 文件尚不存在。

- [ ] **Step 3: 实现 display helpers**

创建 `apps/desktop-host/src/capabilities/capabilityDisplay.ts`：

```ts
import type { CapabilityItem } from "@/lib/capabilityManager";

export function groupCapabilitiesByDomain(items: CapabilityItem[]) {
  return items.reduce<Record<string, CapabilityItem[]>>((groups, item) => {
    const domain = item.domain || "system";
    groups[domain] = [...(groups[domain] ?? []), item];
    return groups;
  }, {});
}

export function statusLabel(status: string) {
  if (status === "running") return "运行中";
  if (status === "stopped") return "已停止";
  if (status === "error") return "错误";
  return "未知";
}
```

- [ ] **Step 4: 实现 panel**

创建 `apps/desktop-host/src/capabilities/CapabilityManagerPanel.tsx`：

```tsx
import { ShieldCheckIcon, ToggleLeftIcon, ToggleRightIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { CapabilityItem } from "@/lib/capabilityManager";
import { groupCapabilitiesByDomain, statusLabel } from "./capabilityDisplay";

type CapabilityManagerPanelProps = {
  capabilities: CapabilityItem[];
  isMutating: boolean;
  onToggle: (providerId: string, toolName: string, enabled: boolean) => void;
};

export function CapabilityManagerPanel({
  capabilities,
  isMutating,
  onToggle,
}: CapabilityManagerPanelProps) {
  const groups = groupCapabilitiesByDomain(capabilities);
  const domains = Object.keys(groups).sort();
  return (
    <div className="max-h-[min(70vh,36rem)] overflow-y-auto">
      <div className="grid gap-3">
        {domains.map((domain) => (
          <section key={domain} className="space-y-2">
            <div className="flex items-center justify-between gap-3">
              <h3 className="text-xs font-medium uppercase tracking-normal text-muted-foreground">
                {domain}
              </h3>
              <span className="text-xs text-muted-foreground">
                {groups[domain].filter((item) => item.enabled).length}/{groups[domain].length}
              </span>
            </div>
            <ul className="space-y-1.5">
              {groups[domain].map((item) => (
                <li
                  key={`${item.providerId}:${item.toolName}`}
                  className="grid grid-cols-[minmax(0,1fr)_auto] gap-3 rounded-md border border-border/60 px-2.5 py-2"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="truncate text-sm font-medium">{item.displayName}</span>
                      {item.approvalRequired ? (
                        <ShieldCheckIcon aria-label="需要审批" className="size-3.5 text-amber-600" />
                      ) : null}
                    </div>
                    <div className="flex flex-wrap gap-1.5 text-xs text-muted-foreground">
                      <span>{item.providerName}</span>
                      <span>{statusLabel(item.providerStatus)}</span>
                      <span>{item.action}</span>
                      <span>{item.risk}</span>
                      {item.unavailableReason !== "available" ? (
                        <span>{item.unavailableReason}</span>
                      ) : null}
                    </div>
                  </div>
                  <Button
                    type="button"
                    size="icon"
                    variant={item.enabled ? "outline" : "secondary"}
                    disabled={isMutating}
                    aria-label={`${item.enabled ? "禁用" : "启用"} ${item.displayName}`}
                    onClick={() =>
                      onToggle(item.providerId, item.toolName, !item.enabled)
                    }
                  >
                    {item.enabled ? (
                      <ToggleRightIcon className="size-4" />
                    ) : (
                      <ToggleLeftIcon className="size-4" />
                    )}
                  </Button>
                </li>
              ))}
            </ul>
          </section>
        ))}
        {capabilities.length === 0 ? (
          <p className="rounded-md border border-dashed px-3 py-6 text-center text-sm text-muted-foreground">
            暂无能力
          </p>
        ) : null}
      </div>
    </div>
  );
}
```

- [ ] **Step 5: 实现 composer entry**

创建 `apps/desktop-host/src/capabilities/CapabilityManagerButton.tsx`：

```tsx
import { SlidersHorizontalIcon } from "lucide-react";
import {
  Popover,
  PopoverContent,
  PopoverDescription,
  PopoverHeader,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover";
import { useCapabilityManager } from "./CapabilityManagerProvider";
import { CapabilityManagerPanel } from "./CapabilityManagerPanel";

export function CapabilityManagerButton() {
  const manager = useCapabilityManager();
  return (
    <Popover>
      <PopoverTrigger
        aria-label="打开能力管理"
        className="hover:bg-muted focus-visible:ring-ring/50 inline-flex h-7 items-center gap-1.5 rounded-md px-2 text-xs text-muted-foreground outline-none focus-visible:ring-2"
      >
        <SlidersHorizontalIcon className="size-3.5" />
        能力
        <span className="rounded-full bg-muted px-1.5 py-0.5">
          {manager.enabledCount}/{manager.capabilities.length}
        </span>
      </PopoverTrigger>
      <PopoverContent side="top" align="start" sideOffset={10} className="w-[min(92vw,38rem)] p-3">
        <PopoverHeader>
          <PopoverTitle render={<h2 />} className="text-sm">
            能力管理
          </PopoverTitle>
          <PopoverDescription>
            控制运行态启用状态；最终执行仍由后端策略裁决。
          </PopoverDescription>
        </PopoverHeader>
        <div className="mt-3">
          <CapabilityManagerPanel
            capabilities={manager.capabilities}
            isMutating={manager.isMutating}
            onToggle={(providerId, toolName, enabled) =>
              void manager.setCapabilityEnabled(providerId, toolName, enabled)
            }
          />
        </div>
      </PopoverContent>
    </Popover>
  );
}
```

修改 `apps/desktop-host/src/tools/ComposerToolBar.tsx`：

```tsx
import { CapabilityManagerButton } from "@/capabilities/CapabilityManagerButton";
import { cn } from "@/lib/utils";
import { SearchToolButton } from "./SearchToolButton";

type ComposerToolBarProps = {
  className?: string;
};

export function ComposerToolBar({ className }: ComposerToolBarProps) {
  return (
    <div
      data-slot="composer-tool-bar"
      className={cn("flex min-h-7 min-w-0 items-center gap-1.5", className)}
    >
      <SearchToolButton />
      <CapabilityManagerButton />
    </div>
  );
}
```

- [ ] **Step 6: 更新 toolbar 测试**

修改 `apps/desktop-host/src/test/ComposerToolBar.test.tsx`，mock `useCapabilityManager` 并断言能力入口：

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ComposerToolBar } from "@/tools/ComposerToolBar";

vi.mock("@/tools/ToolRegistryProvider", () => ({
  useToolRegistry: () => ({
    tools: [
      {
        provider: "opendesign-agent-native",
        name: "web_search",
        enabled: false,
      },
    ],
    providers: [],
    isMutating: false,
    setToolEnabled: vi.fn(),
  }),
}));

vi.mock("@/capabilities/CapabilityManagerProvider", () => ({
  useCapabilityManager: () => ({
    capabilities: [],
    enabledCount: 0,
    isMutating: false,
    setCapabilityEnabled: vi.fn(),
  }),
}));

describe("ComposerToolBar", () => {
  it("renders search and capability manager entries", () => {
    render(<ComposerToolBar />);

    expect(screen.queryByRole("button", { name: "添加" })).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "开启网页搜索工具" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "打开能力管理" })).toBeInTheDocument();
  });
});
```

- [ ] **Step 7: 运行 UI 测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/CapabilityManagerPanel.test.tsx src/test/ComposerToolBar.test.tsx
```

预期：通过。

- [ ] **Step 8: 提交**

```powershell
git add apps/desktop-host/src/capabilities/capabilityDisplay.ts apps/desktop-host/src/capabilities/CapabilityManagerPanel.tsx apps/desktop-host/src/capabilities/CapabilityManagerButton.tsx apps/desktop-host/src/tools/ComposerToolBar.tsx apps/desktop-host/src/test/CapabilityManagerPanel.test.tsx apps/desktop-host/src/test/ComposerToolBar.test.tsx
git commit -m "feat: add desktop capability manager UI"
```

---

### Task 7: Migrate Provider Runtime Writes From Registry Store

**Files:**
- Modify: `apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`
- Modify: `apps/desktop-host/src-tauri/tests/mcp_command_tests.rs`

- [ ] **Step 1: 写失败测试**

在 `apps/desktop-host/src-tauri/tests/mcp_command_tests.rs` 增加：

```rust
use opendesign_desktop_host::services::{
    tool_registry_store::ToolRegistryStore,
    tool_runtime_state_store::ToolRuntimeStateStore,
};

#[test]
fn mcp_status_projection_can_update_runtime_state_after_registry_change() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let registry_store = ToolRegistryStore::new(temp_dir.path().join("registry.json"));
    let runtime_store = ToolRuntimeStateStore::new(temp_dir.path().join("runtime.json"));
    let registry = registry_store.read_or_default().expect("registry");
    runtime_store
        .read_or_project_from_registry(&registry)
        .expect("runtime");
    let updated_registry = registry_store
        .set_provider_status("opendesign-agent-native", "error", None, Some("boom".to_string()))
        .expect("provider status");

    let runtime = runtime_store
        .read_or_project_from_registry(&updated_registry)
        .expect("updated runtime");

    let provider = runtime
        .providers
        .iter()
        .find(|provider| provider.provider_id == "opendesign-agent-native")
        .expect("native provider");
    assert_eq!(provider.status, "error");
    assert_eq!(provider.message.as_deref(), Some("boom"));
}
```

- [ ] **Step 2: 运行测试并确认当前行为**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test mcp_command_tests mcp_status_projection_can_update_runtime_state_after_registry_change
```

预期：通过。如果失败，修正 `ToolRuntimeStateStore::read_or_project_from_registry` 让 provider status/message 从 registry 投影。

- [ ] **Step 3: 在 MCP commands 中同步 runtime state**

修改 `apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`：

```rust
use crate::services::{
    config_store::{default_tool_registry_path, default_tool_runtime_state_path},
    tool_runtime_state_store::ToolRuntimeStateStore,
};
```

在 `start_mcp_server`、`stop_mcp_server`、`refresh_mcp_health` 的返回路径中统一包装 `ToolRegistrySnapshot`：

```rust
fn sync_runtime_state(snapshot: ToolRegistrySnapshot) -> Result<ToolRegistrySnapshot> {
    ToolRuntimeStateStore::new(default_tool_runtime_state_path())
        .read_or_project_from_registry(&snapshot)?;
    Ok(snapshot)
}
```

并将返回 registry snapshot 的表达式改成：

```rust
store
    .set_provider_status(&server_id, "stopped", None, None)
    .and_then(sync_runtime_state)
    .map_err(|error| error.to_string())
```

`start_mcp_server_with_runtime` 中的 `store.register_manifest(...)` 和 `store.set_provider_status(...)` 也要使用 `sync_runtime_state` 包装最终返回值。

- [ ] **Step 4: 运行 Rust 测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test mcp_command_tests
cargo test --test tool_runtime_state_store_tests
cargo test --test tool_runtime_state_command_tests
```

预期：全部通过。

- [ ] **Step 5: 提交**

```powershell
git add apps/desktop-host/src-tauri/src/commands/mcp_servers.rs apps/desktop-host/src-tauri/tests/mcp_command_tests.rs
git commit -m "feat: sync mcp provider changes to runtime state"
```

---

### Task 8: Full Verification

**Files:**
- 只验证已有变更。

- [ ] **Step 1: 运行 Desktop Host TypeScript 测试**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
```

预期：通过。

- [ ] **Step 2: 运行 Desktop Host build**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run build
```

预期：通过。

- [ ] **Step 3: 运行 Tauri Rust 测试**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
```

预期：通过。

- [ ] **Step 4: 验证工作区只包含计划内变更**

```powershell
cd D:\AI\Opendesign
git status --short
```

预期：只显示本计划文件和本计划列出的 Desktop Host / Tauri 文件，或者没有未提交变更。

---

## 自审

Spec 覆盖：

- Desktop Host capability manager UI：Task 4、Task 5、Task 6。
- Tauri Tool Runtime State writer：Task 2、Task 3、Task 7。
- 前端 UI 只能控制 Tool Runtime State：Task 3、Task 5、Task 6。
- 后端仍是最终执行裁决点：计划只写 runtime state，不修改 Governance Graph policy enforcement。
- provider status、enabled、reason 展示：Task 1、Task 4、Task 6。

官方建议对齐：

- assistant-ui 侧使用 React provider + primitives 组合 UI，不把 capability state 塞进消息渲染内部。
- Tauri 侧使用独立 commands 暴露 Rust 数据层，并保持 command 名称唯一。
- 状态持久化沿用项目现有 Rust atomic JSON store，不把浏览器 localStorage 当成治理输入。

类型一致性：

- Rust `provider_id/tool_name/capability_id` 序列化为 TypeScript `providerId/toolName/capabilityId`。
- TypeScript `ToolRuntimeStateSnapshot` 与第一阶段 `packages/tool-contracts/schemas/tool-runtime-state.schema.json` 字段一致。
- 前端 `setRuntimeToolEnabled(providerId, toolName, enabled)` 与 Tauri `set_runtime_tool_enabled(provider_id, tool_name, enabled)` 参数一致。
