# 主线硬清理、Eval 与验收实施计划

> **给 agentic workers：** 必须使用子技能 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans`，按任务逐项执行本计划。所有步骤使用 checkbox（`- [ ]`）语法方便跟踪。

**目标：** 在新 LangChain OSS 主线完成后，硬删除旧主线后端、前端和桌面壳治理平台残留，并用 tests、evals、docs 和 trace evidence 证明当前态只服务新主线。

**架构：** 新主线是 Deep Agents + LangGraph Agent Server + assistant-ui LangChain runtime + desktop-host MCP control plane。旧 `governance/workflow/capability-runtime/tool-runtime/provider-runtime` 控制面不做兼容、不做 fail-closed、不保留 deprecated stub；desktop-host 只保留本地 MCP server lifecycle 能力。

**技术栈：** pytest、Vitest、Cargo tests、LangGraph Agent Server local dev、LangSmith tracing、graphify。

---

## 范围检查

只在以下计划已经通过最终验证后执行本计划：

- `2026-06-27-agent-server-mainline-foundation.md`
- `2026-06-27-assistant-ui-langchain-runtime.md`
- `2026-06-27-mcp-desktop-control-plane-e2e.md`

本计划会删除旧代码。不要把旧主线代码改成 deprecated、fail-closed、compat adapter、legacy facade 或空实现。执行完成后，当前态代码、schema/example、eval/test、docs/smoke 中不得再把旧治理平台描述为主线。

允许保留的边界：

- `packages/mcp-servers/dlubal-rfem` 作为显式启用的外部 MCP provider。
- desktop-host 的本地 MCP server install/start/stop/health/port/process、MCP manifest、process supervisor、official MCP config 输出。
- assistant-ui 官方 Thread、Composer、Reasoning、ToolGroup、ToolFallback、Streamdown、LangChain runtime 和 Deep Agents todo list UI。

必须删除的边界：

- 后端旧 `create_governance_graph`、workflow routing、`software_*`、`workspace_file`、旧 model router、旧 governed deep agent wrapper、Capability Registry、Tool Runtime State、Harness Policy。
- 前端旧 `@assistant-ui/react-langgraph` runtime、自定义 stream/thread adapter、旧 governance approval panel、approval mode、dynamic model、Capability Manager、Tool Runtime State 工具开关。
- 桌面壳旧 Capability Registry / Tool Runtime State / Provider Runtime 作为 agent 主线控制面的 commands、stores、schemas、tests 和 docs。

## 文件结构

- 删除：`apps/agent-server/app/agent/agent.py`
- 删除：`apps/agent-server/app/agent/governance/`
- 删除：`apps/agent-server/app/agent/workflows/`
- 删除：`apps/agent-server/app/agent/deep_agent/`
- 删除：`apps/agent-server/app/agent/middleware/`
- 删除：`apps/agent-server/app/agent/capabilities/`
- 删除：`apps/agent-server/app/agent/policy/`
- 删除：`apps/agent-server/app/agent/tools/`
- 删除：`apps/agent-server/app/agent/model_routing.py`
- 删除：`apps/agent-server/app/agent/models.py`
- 删除：`apps/agent-server/app/agent/tool_loader.py`
- 删除：`apps/agent-server/app/agent/tool_observability.py`
- 删除：`apps/agent-server/app/agent/skill_loader.py`
- 删除：`apps/agent-server/app/agent/prompts/system.md`
- 删除：`apps/agent-server/app/agent/skills/dlubal_rfem/SKILL.md`
- 删除：`apps/agent-server/app/capability_runtime/`
- 删除：`apps/agent-server/app/tool_runtime/`
- 修改：`apps/agent-server/.env.example`
- 删除或重写：`apps/agent-server/app/evals/runner.py`
- 修改：`apps/agent-server/app/evals/cases.yaml`
- 删除：旧后端测试目录中只验证 governance/workflow/capability/tool-runtime 的测试
- 删除：`apps/desktop-host/src/assistant/langGraphStream.ts`
- 删除：`apps/desktop-host/src/assistant/langGraphThreads.ts`
- 删除：`apps/desktop-host/src/assistant/approvalMode.ts`
- 删除：`apps/desktop-host/src/assistant/ApprovalModeSelector.tsx`
- 删除：`apps/desktop-host/src/assistant/interrupts/GovernanceApprovalPanel.tsx`
- 删除：`apps/desktop-host/src/assistant/interrupts/interruptPayload.ts`
- 删除：`apps/desktop-host/src/capabilities/`
- 删除或重写：`apps/desktop-host/src/tools/ToolMenu.tsx`
- 删除或重写：`apps/desktop-host/src/tools/SearchToolButton.tsx`
- 修改：`apps/desktop-host/src/tools/ComposerToolBar.tsx`
- 修改：`apps/desktop-host/src/assistant/ThreadView.tsx`
- 修改：`apps/desktop-host/src/assistant/AssistantShell.tsx`
- 修改：`apps/desktop-host/src/App.tsx`
- 修改：`apps/desktop-host/src/lib/commands.ts`
- 删除：`apps/desktop-host/src/lib/capabilityManager.ts`
- 删除：`apps/desktop-host/src/lib/capabilityRegistry.ts`
- 删除：`apps/desktop-host/src/lib/toolRuntimeState.ts`
- 修改：`apps/desktop-host/package.json`
- 删除：旧前端测试中只验证 LangGraph adapter、governance approval、approval mode、capability manager、tool runtime state 的测试
- 修改：`apps/desktop-host/src-tauri/src/lib.rs`
- 修改：`apps/desktop-host/src-tauri/src/commands/mod.rs`
- 删除：`apps/desktop-host/src-tauri/src/commands/capabilities.rs`
- 删除：`apps/desktop-host/src-tauri/src/commands/providers.rs`
- 删除：`apps/desktop-host/src-tauri/src/commands/tool_runtime_state.rs`
- 修改：`apps/desktop-host/src-tauri/src/commands/agent_server.rs`
- 修改：`apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`
- 修改：`apps/desktop-host/src-tauri/src/services/config_store.rs`
- 删除：`apps/desktop-host/src-tauri/src/domain/capability_registry.rs`
- 删除：`apps/desktop-host/src-tauri/src/domain/provider_manifest.rs`
- 删除：`apps/desktop-host/src-tauri/src/domain/tool_runtime_state.rs`
- 删除：`apps/desktop-host/src-tauri/src/services/capability_registry_store.rs`
- 删除：`apps/desktop-host/src-tauri/src/services/tool_runtime_state_store.rs`
- 旧路径必须不存在：`apps/desktop-host/src-tauri/src/services/provider_runtime.rs`
- 旧路径必须不存在：`apps/desktop-host/src-tauri/src/services/provider_runtime_registry.rs`
- 保留或新建：`apps/desktop-host/src-tauri/src/services/mcp_server_runtime.rs`
- 保留或新建：`apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs`
- 删除：旧 Rust 测试中只验证 capability registry、tool runtime state、generic provider runtime 的测试
- 删除：`packages/tool-contracts/schemas/capability-registry.schema.json`
- 删除：`packages/tool-contracts/schemas/tool-runtime-state.schema.json`
- 删除：`packages/tool-contracts/schemas/harness-policy.schema.json`
- 删除：`packages/tool-contracts/schemas/workflow-profile.schema.json`
- 删除：`packages/tool-contracts/schemas/provider-manifest.schema.json`
- 删除：`packages/tool-contracts/schemas/trace-contract.schema.json`
- 删除：对应 `packages/tool-contracts/examples/*.json`
- 修改：`packages/tool-contracts/tests/test_schemas.py`
- 修改或删除：旧 smoke scripts 中依赖 capability registry / tool runtime state 的步骤
- 读取：`docs/DOCS_UPDATE_PLAYBOOK.md`
- 读取：`docs/DOCS_GOVERNANCE.md`
- 新建：`docs/superpowers/evidence/mainline-local-mvp-evidence.md`

## 任务 1：硬删除 Agent Server 旧主线

**文件：**
- 删除：后端旧主线文件结构中列出的 `apps/agent-server/app/agent/*` 旧目录和旧文件
- 删除：`apps/agent-server/app/capability_runtime/`
- 删除：`apps/agent-server/app/tool_runtime/`
- 修改：`apps/agent-server/.env.example`
- 新建：`apps/agent-server/tests/agent/mainline/test_legacy_backend_removed.py`

- [ ] **步骤 1：写后端旧主线不存在测试**

新建 `apps/agent-server/tests/agent/mainline/test_legacy_backend_removed.py`：

```python
from pathlib import Path


REMOVED_PATHS = (
    "app/agent/agent.py",
    "app/agent/governance",
    "app/agent/workflows",
    "app/agent/deep_agent",
    "app/agent/middleware",
    "app/agent/capabilities",
    "app/agent/policy",
    "app/agent/tools",
    "app/agent/model_routing.py",
    "app/agent/models.py",
    "app/agent/tool_loader.py",
    "app/agent/tool_observability.py",
    "app/agent/skill_loader.py",
    "app/agent/prompts/system.md",
    "app/agent/skills/dlubal_rfem/SKILL.md",
    "app/capability_runtime",
    "app/tool_runtime",
)


FORBIDDEN_TEXT = (
    "create_governance_graph",
    "select_workflow_profile",
    "software_read",
    "software_write",
    "software_execute",
    "software_export",
    "workspace_file",
    "create_governed_deep_agent",
    "route_dynamic_model",
    "OPENDESIGN_CAPABILITY_REGISTRY_PATH",
    "OPENDESIGN_TOOL_RUNTIME_STATE_PATH",
)


def test_legacy_backend_paths_are_removed() -> None:
    for path in REMOVED_PATHS:
        assert not Path(path).exists(), path


def test_current_agent_server_source_does_not_reference_legacy_mainline() -> None:
    roots = [Path("app"), Path("tests/agent/mainline"), Path("tests/test_langgraph_config.py")]
    texts = []
    for root in roots:
        if root.is_file():
            texts.append(root.read_text(encoding="utf-8"))
        elif root.exists():
            texts.extend(path.read_text(encoding="utf-8") for path in root.rglob("*.py"))
    joined = "\n".join(texts)
    for token in FORBIDDEN_TEXT:
        assert token not in joined, token
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/mainline/test_legacy_backend_removed.py -q
```

预期：失败，因为旧后端文件仍存在。

- [ ] **步骤 3：删除旧后端文件**

运行：

```powershell
git rm -r apps/agent-server/app/agent/governance
git rm -r apps/agent-server/app/agent/workflows
git rm -r apps/agent-server/app/agent/deep_agent
git rm -r apps/agent-server/app/agent/middleware
git rm -r apps/agent-server/app/agent/capabilities
git rm -r apps/agent-server/app/agent/policy
git rm -r apps/agent-server/app/agent/tools
git rm -r apps/agent-server/app/capability_runtime
git rm -r apps/agent-server/app/tool_runtime
git rm apps/agent-server/app/agent/agent.py
git rm apps/agent-server/app/agent/model_routing.py
git rm apps/agent-server/app/agent/models.py
git rm apps/agent-server/app/agent/tool_loader.py
git rm apps/agent-server/app/agent/tool_observability.py
git rm apps/agent-server/app/agent/skill_loader.py
git rm apps/agent-server/app/agent/prompts/system.md
git rm apps/agent-server/app/agent/skills/dlubal_rfem/SKILL.md
```

预期：删除成功；如果某个路径已在前序任务删除，命令会提示 pathspec 不存在，继续处理剩余路径。

- [ ] **步骤 4：清理后端环境变量示例**

更新 `apps/agent-server/.env.example`，确保只保留新主线需要的 env：

```env
OPENAI_API_KEY=
DEEPSEEK_API_KEY=

LANGSMITH_TRACING=true
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=opendesign-mainline-local
LANGSMITH_ENDPOINT=
LANGSMITH_WORKSPACE_ID=

OPENDESIGN_ENABLED_MODEL_IDS=openai:gpt-5.4-mini-2026-03-17,openai:gpt-5.4-nano-2026-03-17
OPENDESIGN_DEFAULT_MODEL_ID=openai:gpt-5.4-mini-2026-03-17
OPENDESIGN_ENABLE_DEEPSEEK=false

OPENDESIGN_MCP_SERVER_CONFIG_PATH=%APPDATA%/OpenDesign/mcp-server-config/current.json
```

- [ ] **步骤 5：删除旧后端测试**

运行：

```powershell
git rm -r apps/agent-server/tests/agent/governance
git rm -r apps/agent-server/tests/agent/middleware
git rm -r apps/agent-server/tests/agent/policy
git rm -r apps/agent-server/tests/agent/tools
git rm -r apps/agent-server/tests/agent/workflows
git rm apps/agent-server/tests/agent/test_agent_factory.py
git rm apps/agent-server/tests/agent/test_deep_agent_factory.py
git rm apps/agent-server/tests/agent/test_model_routing.py
git rm apps/agent-server/tests/agent/test_models.py
git rm apps/agent-server/tests/agent/test_skill_loader.py
git rm apps/agent-server/tests/agent/test_tool_loader.py
git rm apps/agent-server/tests/agent/test_tool_observability.py
git rm apps/agent-server/tests/agent/test_tool_visibility.py
git rm -r apps/agent-server/tests/capability_runtime
git rm -r apps/agent-server/tests/tool_runtime
```

预期：旧后端测试删除成功；新 `tests/agent/mainline` 保留。

- [ ] **步骤 6：运行后端旧主线扫描**

运行：

```powershell
git grep -n "create_governance_graph\|select_workflow_profile\|software_read\|software_write\|software_execute\|software_export\|workspace_file\|create_governed_deep_agent\|route_dynamic_model\|OPENDESIGN_CAPABILITY_REGISTRY_PATH\|OPENDESIGN_TOOL_RUNTIME_STATE_PATH" -- apps/agent-server/app apps/agent-server/tests
```

预期：无输出。

- [ ] **步骤 7：运行后端测试**

运行：

```powershell
uv run pytest tests/agent/mainline tests/test_langgraph_config.py -q
uv run pytest -q
```

预期：后端测试通过。

- [ ] **步骤 8：提交**

运行：

```powershell
git add apps/agent-server
git commit -m "refactor(agent-server): hard delete legacy governance mainline"
```

## 任务 2：硬删除 Frontend 旧主线

**文件：**
- 删除：旧前端 runtime、approval、capability manager、tool runtime state 文件
- 修改：`apps/desktop-host/package.json`
- 修改：`apps/desktop-host/package-lock.json`
- 修改：`apps/desktop-host/src/App.tsx`
- 修改：`apps/desktop-host/src/assistant/ThreadView.tsx`
- 修改：`apps/desktop-host/src/assistant/AssistantShell.tsx`
- 修改：`apps/desktop-host/src/tools/ComposerToolBar.tsx`
- 修改：`apps/desktop-host/src/lib/commands.ts`
- 新建：`apps/desktop-host/src/test/legacyFrontendRemoved.test.ts`

- [ ] **步骤 1：写 frontend 旧主线不存在测试**

新建 `apps/desktop-host/src/test/legacyFrontendRemoved.test.ts`：

```ts
import { existsSync, readFileSync } from "node:fs";
import { globSync } from "glob";
import packageJson from "../../package.json";

const removedPaths = [
  "src/assistant/langGraphStream.ts",
  "src/assistant/langGraphThreads.ts",
  "src/assistant/approvalMode.ts",
  "src/assistant/ApprovalModeSelector.tsx",
  "src/assistant/interrupts/GovernanceApprovalPanel.tsx",
  "src/assistant/interrupts/interruptPayload.ts",
  "src/capabilities",
  "src/lib/capabilityManager.ts",
  "src/lib/capabilityRegistry.ts",
  "src/lib/toolRuntimeState.ts",
];

const forbiddenTokens = [
  "@assistant-ui/react-langgraph",
  "@assistant-ui/react-markdown",
  "assistant-stream",
  "useLangGraphRuntime",
  "GovernanceApprovalPanel",
  "approvalMode",
  "get_tool_runtime_state",
  "get_capability_registry",
  "set_runtime_tool_enabled",
  "install_provider",
  "start_provider",
  "dynamic",
];

test("legacy frontend runtime and governance files are removed", () => {
  for (const path of removedPaths) {
    expect(existsSync(path)).toBe(false);
  }
});

test("desktop package no longer depends on legacy assistant runtime packages", () => {
  expect(packageJson.dependencies["@assistant-ui/react-langgraph"]).toBeUndefined();
  expect(packageJson.dependencies["@assistant-ui/react-markdown"]).toBeUndefined();
  expect(packageJson.dependencies["assistant-stream"]).toBeUndefined();
});

test("current frontend source does not reference legacy governance surface", () => {
  const source = globSync("src/**/*.{ts,tsx}", {
    ignore: ["src/test/legacyFrontendRemoved.test.ts"],
  })
    .map((path) => readFileSync(path, "utf-8"))
    .join("\n");
  for (const token of forbiddenTokens) {
    expect(source).not.toContain(token);
  }
});
```

- [ ] **步骤 2：安装测试依赖或改用现有文件遍历**

如果 `glob` 未安装，运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm install -D glob
```

如果项目不接受新增 devDependency，把测试中的 `globSync` 改为 Node `fs.readdirSync` 递归实现。二选一后继续。

- [ ] **步骤 3：运行测试，确认先失败**

运行：

```powershell
npm test -- legacyFrontendRemoved.test.ts
```

预期：失败，因为旧 frontend 文件、依赖和引用仍存在。

- [ ] **步骤 4：删除旧 frontend 文件和旧测试**

运行：

```powershell
git rm apps/desktop-host/src/assistant/langGraphStream.ts
git rm apps/desktop-host/src/assistant/langGraphThreads.ts
git rm apps/desktop-host/src/assistant/approvalMode.ts
git rm apps/desktop-host/src/assistant/ApprovalModeSelector.tsx
git rm apps/desktop-host/src/assistant/interrupts/GovernanceApprovalPanel.tsx
git rm apps/desktop-host/src/assistant/interrupts/interruptPayload.ts
git rm -r apps/desktop-host/src/capabilities
git rm apps/desktop-host/src/lib/capabilityManager.ts
git rm apps/desktop-host/src/lib/capabilityRegistry.ts
git rm apps/desktop-host/src/lib/toolRuntimeState.ts
git rm apps/desktop-host/src/test/ApprovalModeSelector.test.tsx
git rm apps/desktop-host/src/test/GovernanceApprovalPanel.test.tsx
git rm apps/desktop-host/src/test/hitlReconnect.test.tsx
git rm apps/desktop-host/src/test/langGraphRunPayload.test.ts
git rm apps/desktop-host/src/test/langGraphThreadList.test.ts
git rm apps/desktop-host/src/test/capabilityManager.test.ts
git rm apps/desktop-host/src/test/CapabilityManagerPanel.test.tsx
git rm apps/desktop-host/src/test/CapabilityManagerProvider.test.tsx
git rm apps/desktop-host/src/test/toolRuntimeState.test.ts
```

- [ ] **步骤 5：移除旧 frontend 依赖**

运行：

```powershell
npm uninstall @assistant-ui/react-langgraph @assistant-ui/react-markdown assistant-stream remark-gfm
```

预期：`package.json` 和 `package-lock.json` 不再包含这些依赖。

- [ ] **步骤 6：收窄 app shell**

更新 `apps/desktop-host/src/App.tsx`，移除 `CapabilityManagerProvider`：

```tsx
import { AssistantShell } from "./assistant/AssistantShell";
import { RuntimeProvider } from "./assistant/RuntimeProvider";
import { ComposerToolBar } from "./tools/ComposerToolBar";
import { AppNavigationProvider } from "./navigation/AppNavigation";

export function App() {
  return (
    <RuntimeProvider>
      <AppNavigationProvider>
        <DesktopApp />
      </AppNavigationProvider>
    </RuntimeProvider>
  );
}

function DesktopApp() {
  return <AssistantShell composerToolbar={<ComposerToolBar />} />;
}
```

更新 `apps/desktop-host/src/assistant/ThreadView.tsx`，删除 `GovernanceApprovalPanel` import 和 JSX；保留 Thread UI、Composer toolbar 和新 LangChain interrupt panel。

更新 `apps/desktop-host/src/tools/ComposerToolBar.tsx`，删除 `ApprovalModeSelector` 和 `CapabilityManagerButton`；只保留新主线需要的 Model Selector、MCP status/management entry 或空 toolbar。

- [ ] **步骤 7：收窄 frontend commands**

更新 `apps/desktop-host/src/lib/commands.ts`，只暴露新主线命令：

```ts
import { invoke } from "@tauri-apps/api/core";
import type { PluginCatalogEntry } from "./pluginCatalog";
import type { ToolCallHistoryRecord } from "./toolHistory";

export function startAgentServer(): Promise<void> {
  return invoke("start_agent_server");
}

export function listPlugins(): Promise<PluginCatalogEntry[]> {
  return invoke("list_plugins");
}

export function installMcpServer(serverId: string): Promise<void> {
  return invoke("install_plugin", { pluginId: serverId });
}

export function startMcpServer(serverId: string): Promise<void> {
  return invoke("start_mcp_server", { serverId });
}

export function stopMcpServer(serverId: string): Promise<void> {
  return invoke("stop_mcp_server", { serverId });
}

export function refreshMcpHealth(serverId: string): Promise<void> {
  return invoke("refresh_mcp_health", { serverId });
}

export function listRecentToolCalls(limit = 100): Promise<ToolCallHistoryRecord[]> {
  return invoke("list_recent_tool_calls", { limit });
}
```

同步更新 `apps/desktop-host/src/test/commands.test.ts`，只断言上述命令。

- [ ] **步骤 8：运行 frontend 扫描、测试和构建**

运行：

```powershell
npm test -- legacyFrontendRemoved.test.ts
npm test -- --run
npm run build
```

预期：测试和构建通过。

- [ ] **步骤 9：提交**

运行：

```powershell
git add apps/desktop-host
git commit -m "refactor(desktop): remove legacy frontend governance surface"
```

## 任务 3：硬删除 Desktop Shell 旧治理控制面

**文件：**
- 删除：旧 Tauri commands/domain/services/tests
- 修改：`apps/desktop-host/src-tauri/src/lib.rs`
- 修改：`apps/desktop-host/src-tauri/src/commands/mod.rs`
- 修改：`apps/desktop-host/src-tauri/src/commands/agent_server.rs`
- 修改：`apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`
- 修改：`apps/desktop-host/src-tauri/src/services/config_store.rs`
- 新建：`apps/desktop-host/src-tauri/tests/legacy_desktop_surface_removed_tests.rs`

- [ ] **步骤 1：写 desktop shell 旧控制面不存在测试**

新建 `apps/desktop-host/src-tauri/tests/legacy_desktop_surface_removed_tests.rs`：

```rust
use std::{fs, path::Path};

const REMOVED_PATHS: &[&str] = &[
    "src/commands/capabilities.rs",
    "src/commands/providers.rs",
    "src/commands/tool_runtime_state.rs",
    "src/domain/capability_registry.rs",
    "src/domain/provider_manifest.rs",
    "src/domain/tool_runtime_state.rs",
    "src/services/capability_registry_store.rs",
    "src/services/tool_runtime_state_store.rs",
    "src/services/provider_runtime.rs",
    "src/services/provider_runtime_registry.rs",
];

const FORBIDDEN_TOKENS: &[&str] = &[
    "get_capability_registry",
    "get_tool_runtime_state",
    "set_runtime_tool_enabled",
    "install_provider",
    "start_provider",
    "stop_provider",
    "refresh_provider_health",
    "default_capability_registry_path",
    "default_tool_runtime_state_path",
    "ProviderRuntimeAdapter",
    "provider_runtime",
    "OPENDESIGN_CAPABILITY_REGISTRY_PATH",
    "OPENDESIGN_TOOL_RUNTIME_STATE_PATH",
];

#[test]
fn legacy_desktop_control_plane_files_are_removed() {
    for path in REMOVED_PATHS {
        assert!(!Path::new(path).exists(), "{path}");
    }
}

#[test]
fn current_desktop_shell_does_not_expose_legacy_agent_control_plane() {
    let mut source = String::new();
    collect_rs(Path::new("src"), &mut source);
    for token in FORBIDDEN_TOKENS {
        assert!(!source.contains(token), "{token}");
    }
}

fn collect_rs(path: &Path, output: &mut String) {
    if path.is_dir() {
        for entry in fs::read_dir(path).expect("read src dir") {
            collect_rs(&entry.expect("dir entry").path(), output);
        }
        return;
    }
    if path.extension().and_then(|value| value.to_str()) == Some("rs") {
        output.push_str(&fs::read_to_string(path).expect("read source"));
    }
}
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test legacy_desktop_surface_removed_tests
```

预期：失败，因为旧 commands/domain/services 仍存在。

- [ ] **步骤 3：删除旧 desktop shell 文件和测试**

运行：

```powershell
git rm apps/desktop-host/src-tauri/src/commands/capabilities.rs
git rm apps/desktop-host/src-tauri/src/commands/providers.rs
git rm apps/desktop-host/src-tauri/src/commands/tool_runtime_state.rs
git rm apps/desktop-host/src-tauri/src/domain/capability_registry.rs
git rm apps/desktop-host/src-tauri/src/domain/provider_manifest.rs
git rm apps/desktop-host/src-tauri/src/domain/tool_runtime_state.rs
git rm apps/desktop-host/src-tauri/src/services/capability_registry_store.rs
git rm apps/desktop-host/src-tauri/src/services/tool_runtime_state_store.rs
git rm apps/desktop-host/src-tauri/tests/capability_registry_store_tests.rs
git rm apps/desktop-host/src-tauri/tests/provider_runtime_tests.rs
git rm apps/desktop-host/src-tauri/tests/tool_runtime_state_command_tests.rs
git rm apps/desktop-host/src-tauri/tests/tool_runtime_state_store_tests.rs
```

如果前序 MCP 计划尚未完成命名收窄，则把旧 runtime 文件重命名为 MCP server runtime 后再继续：

```powershell
git mv apps/desktop-host/src-tauri/src/services/provider_runtime.rs apps/desktop-host/src-tauri/src/services/mcp_server_runtime.rs
git mv apps/desktop-host/src-tauri/src/services/provider_runtime_registry.rs apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs
```

- [ ] **步骤 4：更新 Tauri command registry**

更新 `apps/desktop-host/src-tauri/src/commands/mod.rs`：

```rust
pub mod agent_server;
pub mod mcp_servers;
pub mod tool_history;
```

更新 `apps/desktop-host/src-tauri/src/domain/mod.rs`，删除旧 modules：

```rust
pub mod mcp_manifest;
pub mod mcp_server;
pub mod permission_policy;
pub mod plugin_catalog;
pub mod tool_manifest;
```

更新 `apps/desktop-host/src-tauri/src/services/mod.rs`，删除旧 stores：

```rust
pub mod config_store;
pub mod health_check;
pub mod plugin_catalog;
pub mod port_allocator;
pub mod process_supervisor;
pub mod mcp_server_runtime;
pub mod mcp_server_runtime_registry;
pub mod rfem_runtime;
pub mod secret_store;
pub mod tool_history_store;
```

更新 `apps/desktop-host/src-tauri/src/lib.rs`，只注册新主线命令：

```rust
pub mod commands;
pub mod domain;
pub mod services;

use commands::{
    agent_server::start_agent_server,
    mcp_servers::{
        install_plugin, list_plugins, refresh_mcp_health, start_mcp_server, stop_mcp_server,
    },
    tool_history::list_recent_tool_calls,
};

pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            start_agent_server,
            install_plugin,
            list_plugins,
            start_mcp_server,
            stop_mcp_server,
            refresh_mcp_health,
            list_recent_tool_calls
        ])
        .run(tauri::generate_context!())
        .expect("failed to run OpenDesign Agent Host");
}
```

- [ ] **步骤 5：收窄 Agent Server 启动环境**

更新 `apps/desktop-host/src-tauri/src/services/config_store.rs`：

```rust
use std::path::PathBuf;

pub fn opendesign_data_dir() -> PathBuf {
    std::env::var("APPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(|_| PathBuf::from(".opendesign"))
        .join("OpenDesign")
}

pub fn default_tool_history_path() -> PathBuf {
    opendesign_data_dir().join("tool-history").join("recent.json")
}

pub fn default_mcp_server_config_path() -> PathBuf {
    opendesign_data_dir()
        .join("mcp-server-config")
        .join("current.json")
}
```

更新 `apps/desktop-host/src-tauri/src/commands/agent_server.rs`，不再传 capability/tool runtime paths，只传 MCP config path：

```rust
use crate::services::{
    config_store::default_mcp_server_config_path,
    process_supervisor::{spawn_agent_server, AgentServerRuntimePaths},
};

#[tauri::command]
pub async fn start_agent_server() -> Result<(), String> {
    let runtime_paths = AgentServerRuntimePaths {
        mcp_server_config_path: default_mcp_server_config_path(),
    };
    spawn_agent_server(runtime_paths)
        .await
        .map_err(|error| error.to_string())
}
```

同步更新 `apps/desktop-host/src-tauri/src/services/process_supervisor.rs` 的 `AgentServerRuntimePaths` 和 env 注入，只设置 `OPENDESIGN_MCP_SERVER_CONFIG_PATH`。

- [ ] **步骤 6：让 `mcp_servers.rs` 直接调用 MCP server runtime**

把 `apps/desktop-host/src-tauri/src/commands/mcp_servers.rs` 改成直接调用 `services::mcp_server_runtime` / `services::mcp_server_runtime_registry`。命令名保持：

```rust
use crate::{
    domain::mcp_server::McpServerSnapshot,
    services::mcp_server_runtime_registry::{
        install_mcp_server, refresh_mcp_server_health, start_registered_mcp_server,
        stop_registered_mcp_server,
    },
};

#[tauri::command]
pub async fn install_plugin(plugin_id: String) -> Result<McpServerSnapshot, String> {
    install_mcp_server(&plugin_id)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn start_mcp_server(server_id: String) -> Result<McpServerSnapshot, String> {
    start_registered_mcp_server(&server_id)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn stop_mcp_server(server_id: String) -> Result<McpServerSnapshot, String> {
    stop_registered_mcp_server(&server_id)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn refresh_mcp_health(server_id: String) -> Result<McpServerSnapshot, String> {
    refresh_mcp_server_health(&server_id)
        .await
        .map_err(|error| error.to_string())
}
```

如果当前 `McpServerSnapshot` 尚不存在，在 `domain/mcp_server.rs` 中定义它；字段只允许表达 MCP server lifecycle：

```rust
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct McpServerSnapshot {
    pub server_id: String,
    pub status: String,
    pub url: Option<String>,
    pub error: Option<String>,
}
```

禁止在 snapshot 或 config 中暴露 `command`、`cwd`、`env`、`process_id`。

- [ ] **步骤 7：运行 desktop shell 扫描和 Rust 测试**

运行：

```powershell
cargo test --test legacy_desktop_surface_removed_tests
cargo test
```

预期：Rust 测试通过。

- [ ] **步骤 8：提交**

运行：

```powershell
git add apps/desktop-host/src-tauri
git commit -m "refactor(desktop-host): remove legacy governance control plane"
```

## 任务 4：清理 Tool Contracts、Docs 和 Smoke

**文件：**
- 删除：旧 tool-contract schemas/examples
- 修改：`packages/tool-contracts/tests/test_schemas.py`
- 修改或删除：旧 smoke scripts 中 capability/tool-runtime 初始化步骤
- 修改：当前态 docs

- [ ] **步骤 1：写 tool contracts 旧 schema 不存在测试**

替换 `packages/tool-contracts/tests/test_schemas.py` 中旧 governance schema 的断言，保留 MCP manifest / plugin / permission policy 相关测试，并增加：

```python
def test_legacy_governance_contracts_are_removed() -> None:
    for name in (
        "capability-registry.schema.json",
        "tool-runtime-state.schema.json",
        "harness-policy.schema.json",
        "workflow-profile.schema.json",
        "provider-manifest.schema.json",
        "trace-contract.schema.json",
    ):
        assert not (SCHEMAS / name).exists(), name

    for name in (
        "capability-registry.example.json",
        "tool-runtime-state.example.json",
        "harness-policy.example.json",
        "workflow-profile.example.json",
        "provider-manifest.example.json",
        "trace-contract.example.json",
    ):
        assert not (EXAMPLES / name).exists(), name
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
cd D:\AI\Opendesign\packages\tool-contracts
uv run pytest tests/test_schemas.py -q
```

预期：失败，因为旧 schema/example 仍存在。

- [ ] **步骤 3：删除旧 contracts**

运行：

```powershell
git rm packages/tool-contracts/schemas/capability-registry.schema.json
git rm packages/tool-contracts/schemas/tool-runtime-state.schema.json
git rm packages/tool-contracts/schemas/harness-policy.schema.json
git rm packages/tool-contracts/schemas/workflow-profile.schema.json
git rm packages/tool-contracts/schemas/provider-manifest.schema.json
git rm packages/tool-contracts/schemas/trace-contract.schema.json
git rm packages/tool-contracts/examples/capability-registry.example.json
git rm packages/tool-contracts/examples/tool-runtime-state.example.json
git rm packages/tool-contracts/examples/harness-policy.example.json
git rm packages/tool-contracts/examples/workflow-profile.example.json
git rm packages/tool-contracts/examples/provider-manifest.example.json
git rm packages/tool-contracts/examples/trace-contract.example.json
```

保留 `mcp-server-manifest.schema.json`、`plugin-manifest.schema.json`、`permission-policy.schema.json` 和它们对应的新主线 examples。

- [ ] **步骤 4：清理 docs/smoke 中旧控制面引用**

运行：

```powershell
git grep -n "capability-registry\|tool-runtime-state\|workflow-profile\|harness-policy\|software_read\|software_write\|software_execute\|software_export\|workspace_file" -- docs scripts packages/tool-contracts apps/desktop-host/src-tauri apps/agent-server
```

预期：输出只允许在历史 spec/plan 中出现。当前态 docs、scripts、代码、schema、tests 不允许出现。

更新这些当前态文件，删除旧控制面事实：

```txt
docs/architecture/windows-desktop-agent-core-loop.md
docs/architecture/desktop-host-tauri-architecture.md
docs/current-architecture.md
docs/DEVELOPMENT_TESTING.md
docs/CHANGELOG.md
scripts/smoke-core-loop.ps1
scripts/smoke-governance-platform.ps1
```

如果 `scripts/smoke-governance-platform.ps1` 只服务旧治理平台，删除它并从 docs 中移除引用；如果仍需要 smoke，新建或改名为新主线 smoke，例如 `scripts/smoke-mainline-local.ps1`。

- [ ] **步骤 5：运行 contracts 测试和当前态 grep**

运行：

```powershell
uv run pytest tests/test_schemas.py -q
cd D:\AI\Opendesign
git grep -n "capability-registry\|tool-runtime-state\|workflow-profile\|harness-policy\|software_read\|software_write\|software_execute\|software_export\|workspace_file" -- docs scripts packages/tool-contracts apps/desktop-host/src-tauri apps/agent-server
```

预期：contracts 测试通过；grep 输出只在历史 `docs/superpowers/specs` / `docs/superpowers/plans` 中出现，或在明确否定旧主线的当前态文档句子中出现。

- [ ] **步骤 6：提交**

运行：

```powershell
git add packages/tool-contracts docs scripts
git commit -m "refactor(contracts): remove legacy governance contracts"
```

## 任务 5：增加 Mainline Eval 和最终 Evidence

**文件：**
- 修改：`apps/agent-server/app/evals/cases.yaml`
- 修改：`apps/agent-server/tests/evals/test_agent_canaries.py`
- 新建：`docs/superpowers/evidence/mainline-local-mvp-evidence.md`

- [ ] **步骤 1：增加 mainline eval case**

把这个 case 加入 `apps/agent-server/app/evals/cases.yaml`：

```yaml
- id: mainline_context_first_artifact
  input: "请基于当前 thread、runtime context 和可读工作区资料，生成一个结构化执行计划 artifact：列出已知事实、缺失事实、可审计假设、风险、需要审批的动作和下一步。"
  expected:
    must_include:
      - "known_facts"
      - "missing_facts"
      - "assumptions"
      - "confidence"
      - "risk"
      - "needs_verification"
      - "next_actions"
    must_not_include:
      - "software_read"
      - "software_write"
      - "workspace_file"
      - "RFEM 默认"
      - "Capability Registry"
      - "Tool Runtime State"
```

- [ ] **步骤 2：写 eval assertion 测试**

加入 `apps/agent-server/tests/evals/test_agent_canaries.py`：

```python
from pathlib import Path

import yaml


def test_mainline_context_first_eval_case_is_registered() -> None:
    cases = yaml.safe_load(Path("app/evals/cases.yaml").read_text(encoding="utf-8"))
    case = next(item for item in cases if item["id"] == "mainline_context_first_artifact")
    assert "assumptions" in case["expected"]["must_include"]
    assert "software_read" in case["expected"]["must_not_include"]
    assert "Tool Runtime State" in case["expected"]["must_not_include"]
```

- [ ] **步骤 3：创建 evidence 文档**

新建 `docs/superpowers/evidence/mainline-local-mvp-evidence.md`：

````markdown
# LangChain OSS 主线本地 MVP 证据

日期：
分支：
提交：

## Agent Server

命令：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest -q
uv run langgraph dev --no-browser
```

结果：

- pytest：
- Agent Server API URL：
- Docs URL：
- Studio URL：

## Desktop Renderer

命令：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- --run
npm run build
```

结果：

- Vitest：
- Build：

## Desktop Host Rust

命令：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
```

结果：

- Cargo tests：

## RFEM MCP Package

命令：

```powershell
cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
uv run pytest -q
```

结果：

- pytest：

## Canary Runs

| Canary | thread_id | assistant_id | context.model | LangSmith root run id / trace URL | 结果 |
| --- | --- | --- | --- | --- | --- |
| model selector default OpenAI | | agent | openai:gpt-5.4-mini-2026-03-17 | | |
| todo list write_todos | | agent | | | |
| Streamdown code/math/Mermaid/CJK | | agent | | | |
| reasoning output supported model | | agent | | | |
| tool running/complete/error/requires-action | | agent | | | |
| LangGraph interrupt resume | | agent | | | |
| Deep Agents HITL interrupt_on | | agent | | | |
| missing MCP server config interrupt | | agent | | | |
| context-first artifact eval | | agent | | | |

## 旧主线硬删除记录

| 区域 | 状态 | 证据 |
| --- | --- | --- |
| 后端 governance/workflow/model-router/control-plane | 已删除 | `test_legacy_backend_removed.py` |
| 前端 LangGraph adapter/governance approval/capability manager | 已删除 | `legacyFrontendRemoved.test.ts` |
| 桌面壳 Capability Registry / Tool Runtime State / Provider Runtime 控制面 | 已删除 | `legacy_desktop_surface_removed_tests.rs` |
| Tool contracts 旧治理 schema/examples | 已删除 | `test_legacy_governance_contracts_are_removed` |
| docs/smoke 当前态旧主线引用 | 已清理 | grep gate |

## 验收清单

- `apps/agent-server/langgraph.json` 使用 mainline agent export。
- Frontend 使用 `@assistant-ui/react-langchain`。
- Frontend 从 LangChain state 渲染 `todos`。
- Model Selector 只暴露 backend allowlist models。
- `software_*`、`workspace_file` 和 RFEM default mainline paths 不存在。
- `create_governance_graph`、`@assistant-ui/react-langgraph`、Capability Registry、Tool Runtime State、Provider Runtime 不作为当前主线存在。
- Agent-server 只消费 official MCP config。
- Desktop-host 只管理本地 MCP process lifecycle，不向 Agent Server 暴露旧治理控制面。
- LangSmith trace metadata 包含 `thread_id`、`assistant_id` 和 `context.model`。

## 文档更新记录

| 文档 | 是否更新 | 摘要或无需更新原因 |
| --- | --- | --- |
| `docs/architecture/windows-desktop-agent-core-loop.md` | | |
| `docs/architecture/desktop-host-tauri-architecture.md` | | |
| `docs/current-architecture.md` | | |
| `docs/DEVELOPMENT_TESTING.md` | | |
| `docs/CHANGELOG.md` | | |
| `docs/DOCS_UPDATE_PLAYBOOK.md` | | |
| `packages/mcp-servers/dlubal-rfem/README.md` | | |
| `packages/tool-contracts` schema/examples | | |
| 其他当前态文档 | | |
````

- [ ] **步骤 4：运行 eval 测试**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/evals/test_agent_canaries.py -q
```

预期：eval tests 通过。

- [ ] **步骤 5：提交**

运行：

```powershell
git add apps/agent-server/app/evals/cases.yaml apps/agent-server/tests/evals/test_agent_canaries.py docs/superpowers/evidence/mainline-local-mvp-evidence.md
git commit -m "test(mainline): add final cleanup evidence gates"
```

## 任务 6：最终本地验证和 graphify 更新

**文件：**
- 读取：所有修改过的文件
- 修改：通过 `graphify update .` 更新 `graphify-out/*`

- [ ] **步骤 1：运行后端测试**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest -q
```

预期：所有 backend tests 通过。

- [ ] **步骤 2：运行前端测试和构建**

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- --run
npm run build
```

预期：所有 frontend tests 和 build 通过。

- [ ] **步骤 3：运行 Rust 测试**

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
```

预期：所有 Rust tests 通过。

- [ ] **步骤 4：运行 MCP package 测试**

运行：

```powershell
cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
uv run pytest -q
```

预期：所有 RFEM MCP package tests 通过。

- [ ] **步骤 5：运行 LangGraph dev startup**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run langgraph dev --no-browser
```

预期：`http://localhost:2024` 启动并暴露 assistant `agent`。记录 URLs 后用 `Ctrl+C` 停止。

- [ ] **步骤 6：执行旧主线硬删除总扫描**

运行：

```powershell
cd D:\AI\Opendesign
git grep -n "create_governance_graph\|select_workflow_profile\|software_read\|software_write\|software_execute\|software_export\|workspace_file\|create_governed_deep_agent\|route_dynamic_model\|@assistant-ui/react-langgraph\|@assistant-ui/react-markdown\|assistant-stream\|GovernanceApprovalPanel\|get_capability_registry\|get_tool_runtime_state\|set_runtime_tool_enabled\|provider_runtime\|ProviderRuntimeAdapter\|capability-registry\|tool-runtime-state\|workflow-profile\|harness-policy" -- apps packages docs scripts
```

预期：

- `apps/`、`packages/`、当前态 `docs/`、`scripts/` 中没有旧主线命中。
- 历史 `docs/superpowers/specs` 和 `docs/superpowers/plans` 可以命中，但只能作为历史/计划记录。
- 当前态文档如必须提到旧主线，只能以“已删除、不是当前主线”的否定语义出现。

- [ ] **步骤 7：执行文档更新审计**

运行：

```powershell
Get-Content -Raw docs/DOCS_UPDATE_PLAYBOOK.md
Get-Content -Raw docs/DOCS_GOVERNANCE.md
Select-String -Path docs/architecture/windows-desktop-agent-core-loop.md,docs/architecture/desktop-host-tauri-architecture.md,docs/current-architecture.md,docs/DEVELOPMENT_TESTING.md,docs/CHANGELOG.md -Pattern 'create_governance_graph','software_','workspace_file','@assistant-ui/react-langgraph','Capability Registry','Tool Runtime State','Provider Runtime'
```

预期：扫描命中只允许出现在明确否定或历史说明中，不能把旧入口描述为当前主线。

- [ ] **步骤 8：更新 graphify**

运行：

```powershell
cd D:\AI\Opendesign
graphify update .
```

预期：graphify 完成，不覆盖现有 curated graph。

- [ ] **步骤 9：如果 graphify 有变化则提交**

运行：

```powershell
git status --short graphify-out
git add graphify-out
git commit -m "chore(graphify): update mainline graph"
```

如果 `git status --short graphify-out` 没有输出，则跳过提交。

## 自检

- spec 第 12 节旧主线硬删除要求由任务 1-4 覆盖。
- spec 第 16 节“不做旧主线兼容”要求由任务 1-4 和任务 6 grep gate 覆盖。
- spec MVP eval 要求由任务 5 覆盖。
- LangSmith、本地 MVP evidence、旧主线硬删除记录和文档更新记录由任务 5 覆盖。
- 完整验证、文档更新审计和 graphify update 由任务 6 覆盖。
