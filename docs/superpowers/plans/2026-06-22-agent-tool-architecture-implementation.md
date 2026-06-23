# OpenDesign Agent 工具架构重构实施计划

> **给执行智能体的要求：** REQUIRED SUB-SKILL：执行本计划时使用 `superpowers:executing-plans`；涉及源码变更时先使用 `superpowers:test-driven-development`。本计划必须在用户审查确认后执行。步骤使用 checkbox 跟踪。

**目标：** 一次性重构 OpenDesign 工具架构，删除旧 MCP/RFEM 专用兼容接口，建立 Registry 驱动的 native/MCP/frontend 工具体系、动态工具过滤、MCP stateful session、内置 Deep Agents skills。

**架构：** Tool Registry 保持薄产品策略快照；Agent Server 将 Registry 转换为 LangChain / Deep Agents 官方 tools、interrupt_on、middleware 和 skills；Desktop Host 只负责 provider 生命周期和 Registry 写入；前端提供搜索开关、MCP 工具菜单和 headless tool runner。

**技术栈：** Python 3.11+、Deep Agents、LangChain 1.x、langchain-mcp-adapters、Tavily、Rust/Tauri、React、TypeScript、Vitest、pytest。

---

## 文件结构总览

### Agent Server

- 修改：`apps/agent-server/app/tool_registry/schema.py`  
  扩展 Provider / Tool schema 与查询方法。
- 修改：`apps/agent-server/app/tool_registry/reader.py`  
  读取新字段，保留 failure 写回。
- 新建：`apps/agent-server/app/tools/__init__.py`  
  OpenDesign 工具包入口。
- 新建：`apps/agent-server/app/tools/catalog.py`  
  汇总 native tools 与 frontend headless tool schema。
- 新建：`apps/agent-server/app/tools/native/web_search.py`  
  Tavily web_search 懒构造。
- 新建：`apps/agent-server/app/tools/frontend/registry.py`  
  frontend headless tool 定义。
- 修改：`apps/agent-server/app/agent/tool_loader.py`  
  装配 native + MCP + frontend tools。
- 新建：`apps/agent-server/app/agent/tool_filtering.py`  
  `wrap_model_call` / `wrap_tool_call` 动态过滤和执行前 guard。
- 新建：`apps/agent-server/app/mcp/session_manager.py`  
  MCP stateless/stateful session 管理。
- 修改：`apps/agent-server/app/mcp/client.py`  
  接入 session manager。
- 新建：`apps/agent-server/app/agent/skill_loader.py`  
  读取包内 `app/agent/skills` 并映射到 Deep Agents `/skills/`。
- 新建：`apps/agent-server/app/agent/skills/rfem_modeling/SKILL.md`  
  第一阶段内置 skill 模板。
- 修改：`apps/agent-server/app/agent/agent.py`  
  接入 tools、filtering middleware、skills、backend/checkpointer。
- 修改：`apps/agent-server/app/settings.py`  
  `TAVILY_API_KEY` 改为工具调用时懒校验。

### Desktop Host / Frontend

- 修改：`apps/desktop-host/src-tauri/src/domain/tool_manifest.rs`  
  Rust schema 扩展。
- 修改：`apps/desktop-host/src-tauri/src/services/tool_registry_store.rs`  
  通用 writer、内置工具写入、删除 legacy RFEM 兼容。
- 修改：`apps/desktop-host/src-tauri/src/commands/tool_registry.rs`  
  `set_mcp_tool_enabled` 改为 `set_tool_enabled`。
- 修改：`apps/desktop-host/src-tauri/src/lib.rs`  
  注册新 Tauri command，移除旧 command。
- 修改：`apps/desktop-host/src/lib/toolRegistry.ts`  
  TypeScript schema 扩展。
- 修改：`apps/desktop-host/src/lib/commands.ts`  
  `setMcpToolEnabled` 改为 `setToolEnabled`。
- 新建：`apps/desktop-host/src/tools/ToolRegistryProvider.tsx`  
  通用工具 Registry React context。
- 新建：`apps/desktop-host/src/tools/ComposerToolBar.tsx`  
  输入框工具条 `[+] [搜索] [MCP 工具]`。
- 新建：`apps/desktop-host/src/tools/SearchToolButton.tsx`  
  搜索工具开关。
- 新建：`apps/desktop-host/src/tools/ToolMenu.tsx`  
  MCP 工具 provider 分组菜单。
- 新建：`apps/desktop-host/src/tools/HeadlessToolRunner.tsx`  
  frontend headless tool 执行器模板。
- 修改：`apps/desktop-host/src/App.tsx`  
  替换旧 `ComposerMcpToolbar` 和 Provider。
- 修改：相关测试文件：`apps/desktop-host/src/test/*.test.tsx`。

### 文档

- 修改：`docs/architecture/agent-server-architecture.md`
- 修改：`docs/superpowers/specs/2026-06-22-agent-tool-architecture-design.md`
- 修改：`docs/superpowers/plans/2026-06-22-agent-tool-architecture-implementation.md`

---

## Task 1：扩展 Tool Registry schema

**Files:**

- Modify: `apps/agent-server/app/tool_registry/schema.py`
- Modify: `apps/agent-server/tests/tool_registry/test_reader.py`
- Modify: `apps/desktop-host/src/lib/toolRegistry.ts`
- Modify: `apps/desktop-host/src-tauri/src/domain/tool_manifest.rs`
- Modify: `apps/desktop-host/src/test/toolRegistry.test.ts`

- [ ] **Step 1：写 Python schema 失败测试**

在 `apps/agent-server/tests/tool_registry/test_reader.py` 增加 registry JSON，覆盖：

```python
"sessionMode": "stateful",
"reloadPolicy": "dynamic_filter",
"ui": {"icon": "search", "order": 20, "group": "builtin"},
"domain": "web",
"capability": "search",
"origin": "builtin",
"execution": "server",
"requirements": {"env": ["TAVILY_API_KEY"]}
```

断言：

```python
assert registry.providers[0].session_mode == "stateful"
assert registry.providers[0].reload_policy == "dynamic_filter"
assert registry.tools[0].domain == "web"
assert registry.tools[0].capability == "search"
assert registry.tools[0].origin == "builtin"
assert registry.tools[0].execution == "server"
assert registry.tools[0].requirements.env == ("TAVILY_API_KEY",)
assert registry.tools[0].ui.placement == "composer"
```

- [ ] **Step 2：运行失败测试**

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest tests/tool_registry/test_reader.py -q
```

Expected：失败，字段不存在。

- [ ] **Step 3：实现 Python schema**

在 `schema.py` 增加 Literal 类型、dataclass 字段和默认值：

```python
ProviderSessionMode = Literal["stateless", "stateful"]
ProviderReloadPolicy = Literal["graph_rebuild", "dynamic_filter"]
ToolDomain = Literal["web", "rfem", "knowledge", "workspace", "frontend", "system"]
ToolCapability = Literal["search", "read", "create", "update", "delete", "execute", "export"]
ToolOrigin = Literal["framework", "builtin", "plugin", "manifest"]
ToolExecution = Literal["server", "mcp", "client"]
```

Provider 默认：

```python
session_mode: ProviderSessionMode = "stateless"
reload_policy: ProviderReloadPolicy = "graph_rebuild"
```

Tool 默认：

```python
origin: ToolOrigin | None = None
execution: ToolExecution | None = None
```

- [ ] **Step 4：实现 TS/Rust schema**

在 `toolRegistry.ts` 与 `tool_manifest.rs` 增加同名字段，serde 使用 camelCase：

```rust
#[serde(rename = "sessionMode", default = "default_session_mode")]
pub session_mode: String,
```

- [ ] **Step 5：运行测试**

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest tests/tool_registry/test_reader.py -q

cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/toolRegistry.test.ts
```

Expected：通过。

## Task 2：改造 Desktop Host registry writer，删除旧 MCP/RFEM 工具启用接口

**Files:**

- Modify: `apps/desktop-host/src-tauri/src/services/tool_registry_store.rs`
- Modify: `apps/desktop-host/src-tauri/src/commands/tool_registry.rs`
- Modify: `apps/desktop-host/src-tauri/src/lib.rs`
- Modify: `apps/desktop-host/src/lib/commands.ts`
- Modify: `apps/desktop-host/src/test/ToolRegistryProvider.test.tsx`

- [ ] **Step 1：写 writer 测试**

覆盖：

- `read_or_default()` 会写入 `opendesign-agent-native / web_search`；
- `web_search.enabled` 默认 `false`；
- `set_tool_enabled("opendesign-agent-native", "web_search", true)` 可用；
- 旧 `set_mcp_tool_enabled` 不再存在。

- [ ] **Step 2：实现 `ensure_builtin_tools()`**

在 `ToolRegistryStore::read_or_default()` 之后调用：

```rust
snapshot.ensure_builtin_tools();
```

内置 provider：

```rust
id: "opendesign-agent-native"
kind: "native"
status: "running"
reload_policy: "dynamic_filter"
```

内置 tool：

```rust
provider: "opendesign-agent-native"
name: "web_search"
kind: "native"
enabled: false
risk: "external_effect"
domain: Some("web")
capability: Some("search")
origin: Some("builtin")
execution: Some("server")
```

- [ ] **Step 3：替换 command**

Rust：

```rust
#[tauri::command]
pub async fn set_tool_enabled(
    provider_id: String,
    tool_name: String,
    enabled: bool,
) -> Result<ToolRegistrySnapshot, String>
```

TypeScript：

```ts
export function setToolEnabled(
  providerId: string,
  toolName: string,
  enabled: boolean,
): Promise<ToolRegistrySnapshot> {
  return invoke("set_tool_enabled", { providerId, toolName, enabled });
}
```

- [ ] **Step 4：删除旧接口**

删除：

- `set_mcp_tool_enabled`
- `setMcpToolEnabled`
- `LEGACY_RFEM_PROVIDER_ID`
- registry writer 中的旧 RFEM provider 迁移逻辑

- [ ] **Step 5：运行测试**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/ToolRegistryProvider.test.tsx
```

Expected：通过。

## Task 3：实现 native `web_search` inventory tool

**Files:**

- Create: `apps/agent-server/app/tools/__init__.py`
- Create: `apps/agent-server/app/tools/native/__init__.py`
- Create: `apps/agent-server/app/tools/native/web_search.py`
- Create: `apps/agent-server/app/tools/catalog.py`
- Modify: `apps/agent-server/app/agent/tool_loader.py`
- Modify: `apps/agent-server/app/settings.py`
- Modify: `apps/agent-server/tests/agent/test_tool_loader.py`
- Modify: `apps/agent-server/tests/settings/test_settings.py`

- [ ] **Step 1：写失败测试**

新增断言：

- Registry 未启用 `web_search` 时仍注册轻量 tool schema，且装配阶段不会初始化 Tavily client；
- `web_search` tool name 固定为 `web_search`，不暴露 Tavily 默认的 `tavily_search`；
- 调用 `web_search` 且存在 `TAVILY_API_KEY` 时构造 Tavily；
- 调用 `web_search` 但缺少 `TAVILY_API_KEY` 时抛出 `MissingSettingsError(("TAVILY_API_KEY",))`；
- `load_settings()` 不要求 `TAVILY_API_KEY`。

- [ ] **Step 2：实现 web_search 工厂**

```python
from __future__ import annotations

import os
from typing import Any

from langchain_core.tools import tool
from langchain_tavily import TavilySearch
from langchain_tavily.tavily_search import TavilySearchInput

from app.settings import MissingSettingsError


def create_web_search_tool() -> Any:
    @tool("web_search", args_schema=TavilySearchInput)
    def web_search(**kwargs: Any) -> Any:
        """Search the web for current, external information."""
        if not os.getenv("TAVILY_API_KEY", "").strip():
            raise MissingSettingsError(("TAVILY_API_KEY",))
        return TavilySearch().invoke(kwargs)

    return web_search
```

- [ ] **Step 3：实现 native catalog**

```python
NATIVE_TOOL_FACTORIES = {
    "web_search": create_web_search_tool,
}
```

- [ ] **Step 4：修改 settings**

`REQUIRED_API_KEYS` 删除 `TAVILY_API_KEY`，`Settings.tavily_api_key` 改为可选。`tool_loader.py` 中使用 `load_tool_inventory()` 装配所有已注册工具；`enabled` 可见性只由 `tool_filtering.py` 的 `wrap_model_call` 控制。

- [ ] **Step 5：运行测试**

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest tests/agent/test_tool_loader.py tests/settings/test_settings.py -q
```

Expected：通过。

## Task 4：实现动态工具过滤和执行前 guard

**Files:**

- Create: `apps/agent-server/app/agent/tool_filtering.py`
- Modify: `apps/agent-server/app/agent/agent.py`
- Modify: `apps/agent-server/tests/agent/test_agent_factory.py`
- Create: `apps/agent-server/tests/agent/test_tool_filtering.py`

- [ ] **Step 1：写过滤测试**

构造 fake request：

```python
request.tools = [web_search_tool, rfem_tool]
```

Registry 中关闭 `web_search` 后，断言 `wrap_model_call` 输出只包含 RFEM 工具。

- [ ] **Step 2：写 guard 测试**

工具调用开始前 Registry 中关闭该 tool，断言返回：

```txt
Tool web_search is disabled by OpenDesign Tool Registry.
```

- [ ] **Step 3：实现 middleware**

使用 LangChain middleware 模式：

- model call 前读取 Registry，过滤 `request.tools`；
- tool call 前读取 Registry，校验 provider/tool 是否仍可执行。

- [ ] **Step 4：接入 `create_deep_agent`**

在 `agent.py` 的 `middleware` 列表中加入：

```python
tool_filtering = create_tool_filtering(...)
middleware=[router, tool_filtering, tool_observability]
```

- [ ] **Step 5：运行测试**

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest tests/agent/test_tool_filtering.py tests/agent/test_agent_factory.py -q
```

Expected：通过。

## Task 5：实现 MCP stateful session manager

**Files:**

- Create: `apps/agent-server/app/mcp/session_manager.py`
- Modify: `apps/agent-server/app/mcp/client.py`
- Modify: `apps/agent-server/app/agent/tool_loader.py`
- Modify: `apps/agent-server/tests/mcp/test_client.py`
- Create: `apps/agent-server/tests/mcp/test_session_manager.py`

- [ ] **Step 1：写测试**

覆盖：

- stateless provider 调用 `client.get_tools()`；
- stateful provider 调用 `client.session(provider_id)` 和 `load_mcp_tools(session)`；
- RFEM provider schema 中 `sessionMode == "stateful"`；
- endpoint 改变时关闭旧 session。

- [ ] **Step 2：实现 `McpSessionManager`**

核心职责：

```python
class McpSessionManager:
    async def load_tools(self, providers: Sequence[ToolProviderSnapshot]) -> tuple[list[Any], list[McpProviderFailure]]:
        ...

    async def aclose(self) -> None:
        ...
```

stateful session 使用 `AsyncExitStack` 保持上下文。

- [ ] **Step 3：接入 loader**

`tool_loader.py` 不直接调用旧 `load_mcp_tools(mcp_config)`，而是传 provider snapshot 给 session manager。

- [ ] **Step 4：运行测试**

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest tests/mcp/test_client.py tests/mcp/test_session_manager.py tests/agent/test_tool_loader.py -q
```

Expected：通过。

## Task 6：前端通用工具 Registry Provider 和工具条

**Files:**

- Create: `apps/desktop-host/src/tools/ToolRegistryProvider.tsx`
- Create: `apps/desktop-host/src/tools/ComposerToolBar.tsx`
- Create: `apps/desktop-host/src/tools/SearchToolButton.tsx`
- Create: `apps/desktop-host/src/tools/ToolMenu.tsx`
- Modify: `apps/desktop-host/src/App.tsx`
- Modify: `apps/desktop-host/src/assistant/AssistantShell.tsx`
- Modify: `apps/desktop-host/src/test/ComposerMcpToolbar.test.tsx`
- Modify: `apps/desktop-host/src/test/ToolRegistryProvider.test.tsx`

- [ ] **Step 1：迁移 Provider**

从 `src/mcp/ToolRegistryProvider.tsx` 迁移到 `src/tools/ToolRegistryProvider.tsx`，删除 `RFEM_PROVIDER_ID`。

- [ ] **Step 2：实现通用 context**

暴露：

```ts
{
  registry,
  providers,
  tools,
  toolsByProvider,
  setToolEnabled,
  refreshRegistry,
  startProvider,
  stopProvider,
  refreshProviderHealth
}
```

- [ ] **Step 3：实现搜索按钮**

`SearchToolButton` 查找：

```ts
providerId = "opendesign-agent-native"
toolName = "web_search"
```

点击只切换 Registry，不执行搜索。

- [ ] **Step 4：实现 MCP 工具菜单**

`ToolMenu` 只展示 `kind === "mcp"` 或 `execution === "mcp"` 的工具，按 provider 分组。

- [ ] **Step 5：替换 App**

`App.tsx` 使用：

```tsx
<ToolRegistryProvider>
  <AssistantShell composerToolbar={<ComposerToolBar />} />
</ToolRegistryProvider>
```

- [ ] **Step 6：运行测试**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/ToolRegistryProvider.test.tsx src/test/ComposerMcpToolbar.test.tsx
```

Expected：通过。测试名称后续可改为 `ComposerToolBar.test.tsx`。

## Task 7：frontend headless tools 模板

**Files:**

- Create: `apps/agent-server/app/tools/frontend/__init__.py`
- Create: `apps/agent-server/app/tools/frontend/registry.py`
- Create: `apps/desktop-host/src/tools/HeadlessToolRunner.tsx`
- Create: `apps/desktop-host/src/tools/headlessTools.ts`
- Create: `apps/desktop-host/src/test/HeadlessToolRunner.test.tsx`

- [ ] **Step 1：后端定义 schema-only tool**

第一阶段工具：

```txt
frontend_get_selection
```

执行时 interrupt payload：

```json
{
  "type": "tool",
  "tool_call": {
    "id": "call_xxx",
    "name": "frontend_get_selection",
    "args": {}
  }
}
```

- [ ] **Step 2：前端实现白名单**

```ts
export const headlessTools = {
  frontend_get_selection: async () => {
    return window.getSelection()?.toString() ?? "";
  },
};
```

- [ ] **Step 3：实现 runner**

`HeadlessToolRunner` 检测 interrupt payload，执行白名单工具，然后 resume。

- [ ] **Step 4：测试**

模拟 interrupt payload，断言：

- 正确工具被调用；
- 未知工具返回结构化错误；
- 不执行任意函数名。

## Task 8：接入封闭内置 Deep Agents skills

**Files:**

- Create: `apps/agent-server/app/agent/skills/rfem_modeling/SKILL.md`
- Create: `apps/agent-server/app/agent/skill_loader.py`
- Modify: `apps/agent-server/app/agent/agent.py`
- Create: `apps/agent-server/tests/agent/test_skill_loader.py`

- [ ] **Step 1：创建内置 skill**

路径必须是：

```txt
apps/agent-server/app/agent/skills/rfem_modeling/SKILL.md
```

内容：

```md
---
name: rfem-modeling
description: 当用户需要进行 RFEM 建模、结构构件创建、荷载定义、结果检查或模型修正时使用。
---

# RFEM Modeling

## 目标

指导 OpenDesign Agent 使用 RFEM MCP 工具完成结构建模任务。

## 工作流程

1. 先读取当前模型状态。
2. 判断用户意图属于查询、创建、修改还是删除。
3. 对写入类操作，先形成计划。
4. 如果工具风险等级要求审批，等待审批。
5. 执行 MCP 工具并汇总结果。
```

- [ ] **Step 2：实现 loader**

`skill_loader.py` 必须只读取 `app.agent.skills` package resources，不读取：

```txt
.agents/skills
%USERPROFILE%\.codex\skills
%USERPROFILE%\.agents\skills
```

- [ ] **Step 3：接入 Deep Agents**

`create_deep_agent` 增加：

```python
skills=["/skills/"]
```

backend 由 loader 准备，只读映射 `/skills/`。

- [ ] **Step 4：测试**

断言 loader 输出包含 `/skills/rfem_modeling/SKILL.md`，且不会扫描工作区 `.agents/skills`。

## Task 9：删除旧 RFEM/MCP UI 绑定和更新插件视图

**Files:**

- Modify/Delete: `apps/desktop-host/src/mcp/ComposerMcpToolbar.tsx`
- Modify/Delete: `apps/desktop-host/src/mcp/McpProviderSheet.tsx`
- Modify: `apps/desktop-host/src/plugins/PluginCatalogSidebar.tsx`
- Modify: `apps/desktop-host/src/plugins/PluginDetailsView.tsx`
- Modify: `apps/desktop-host/src/test/PluginWorkspace.test.tsx`
- Modify: `apps/desktop-host/src/test/McpProviderSheet.test.tsx`

- [ ] 删除 RFEM 固定 provider 文案。
- [ ] 插件详情页从通用 ToolRegistryProvider 读取 provider/tool。
- [ ] 所有 tool enabled 操作改用 `setToolEnabled(providerId, toolName, enabled)`。
- [ ] 测试中不再 mock `RFEM_PROVIDER_ID`。

## Task 10：更新架构文档并全量验证

**Files:**

- Modify: `docs/architecture/agent-server-architecture.md`
- Modify: `docs/superpowers/specs/2026-06-22-agent-tool-architecture-design.md`
- Modify: `docs/superpowers/plans/2026-06-22-agent-tool-architecture-implementation.md`

- [ ] 更新 `agent-server-architecture.md`：
  - Registry 薄策略快照；
  - native/MCP/frontend/tools 分类；
  - MCP stateful session；
  - dynamic filtering；
  - frontend headless tools；
  - 内置 skills 路径 `app/agent/skills`。

- [ ] 运行 Agent Server 测试：

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest -q
```

- [ ] 运行 Desktop Host 测试：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
```

- [ ] 如果测试通过，检查 diff：

```powershell
cd D:\AI\Opendesign
git diff -- apps/agent-server apps/desktop-host docs
```

Expected：diff 只包含本计划范围内的 schema、tool loader、session manager、frontend tool UI、skills、文档和测试变更。

## 执行前审查门

用户确认本计划后才执行代码。执行前需要再次确认：

1. `apps/agent-server/app/agent/skills/` 是 OpenDesign 内置 Deep Agents skills 唯一路径；
2. 不读取 `.agents/skills`；
3. 不保留旧 `set_mcp_tool_enabled` / `setMcpToolEnabled`；
4. `web_search` 默认 disabled；
5. RFEM MCP 默认 stateful；
6. 前端搜索按钮只控制 Registry，不直接搜索。
