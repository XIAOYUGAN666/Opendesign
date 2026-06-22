# Desktop Host 前端架构说明

Owner: OpenDesign Team  
Status: Active  
Last Updated: 2026-06-22  
Scope: `apps/desktop-host/src`

本文档描述 `apps/desktop-host` 的 React 前端架构。前端负责界面、assistant-ui runtime、用户输入和 Tauri command 调用，不直接管理本地进程，也不直接读写 Tool Registry 文件。

相关文档：

- `windows-desktop-agent-core-loop.md`：主线闭环和跨层边界。
- `desktop-host-tauri-architecture.md`：Tauri / Rust 本地宿主边界。
- `agent-server-architecture.md`：LangGraph Agent Server 边界。
- `../current-architecture.md`：当前落地事实。

## 架构定位

前端是用户操作层，运行在 Tauri WebView 中，由 Vite 构建。当前技术栈：

- React
- TypeScript
- Vite
- assistant-ui
- `@assistant-ui/react-langgraph`
- `@langchain/langgraph-sdk`
- `@tauri-apps/api`

它负责：

- 启动时请求 Tauri 后端启动本地 Agent Server。
- 通过 Tauri command 安装、启动、停止和检查 OpenDesign 管理的 MCP provider。
- 读取 Tool Registry snapshot 并渲染工具状态。
- 用 assistant-ui 渲染线程、消息列表和 composer。
- 用 LangGraph runtime 连接本地 Agent Server。
- 生成 human-in-the-loop 审批 payload。
- 执行受控的 frontend headless tools。

它不负责：

- 直接调用 `langgraph dev`、`python server.py` 或系统进程 API。
- 直接读写 `%APPDATA%/OpenDesign/tool-registry/current.json`。
- 直接调用模型 provider。
- 绕过 LangGraph runtime 调用 MCP tools。
- 允许 Agent 任意执行浏览器 API。

## 目录结构

```txt
apps/desktop-host/src/
  App.tsx
  main.tsx
  assistant/
    AssistantShell.tsx
    RuntimeProvider.tsx
    ThreadView.tsx
    interrupts/
      DeepAgentApprovalPanel.tsx
  navigation/
    AppNavigation.tsx
  plugins/
    PluginCatalogSidebar.tsx
    PluginDetailsView.tsx
  shell/
    PrimarySidebar.tsx
    WindowTitleBar.tsx
  lib/
    commands.ts
    pluginCatalog.ts
    toolRegistry.ts
  tools/
    ToolRegistryProvider.tsx
    ComposerToolBar.tsx
    SearchToolButton.tsx
    ToolMenu.tsx
    HeadlessToolRunner.tsx
    headlessTools.ts
  mcp/
    McpToolList.tsx
    McpStatusBadge.tsx
  settings/
    SettingsView.tsx
  test/
```

`src/mcp` 只保留 MCP 展示相关的通用小组件。工具控制面已迁移到 `src/tools`，不再保留 RFEM 专用 Provider/Toolbar/Sheet。

## 应用入口

`main.tsx` 只负责把 `App` 挂载到 `#root`。

`App.tsx` 是当前前端编排层：

1. 创建 assistant-ui LangGraph runtime。
2. 启动 Agent Server。
3. 挂载 `ToolRegistryProvider`，读取 Tool Registry、插件目录和最近调用历史。
4. 挂载 `AppNavigationProvider`，管理聊天页、插件页、主侧栏折叠和前进/后退。
5. 将 `ComposerToolBar` 注入 assistant-ui Composer 输入框右侧区域。
6. 通过 `AssistantShell` 渲染窗口顶栏、主侧栏、插件目录侧栏和聊天/插件内容区。

当前插件目录只包含第一方 Dlubal RFEM MCP，不提供远程 marketplace、任意 URL、OAuth 或删除固定 provider 的入口。

## Runtime Provider

`assistant/RuntimeProvider.tsx` 是 assistant-ui 与 LangGraph 的连接点。

当前固定配置：

```txt
apiUrl: http://127.0.0.1:2024
assistantId: agent
```

数据路径：

```mermaid
flowchart LR
    UI["React / assistant-ui"] --> Runtime["useLangGraphRuntime"]
    Runtime --> Stream["unstable_createLangGraphStream"]
    Stream --> SDK["@langchain/langgraph-sdk Client"]
    SDK --> Server["LangGraph Agent Server :2024"]
```

这意味着：

- 前端不直接创建 Agent。
- 前端不直接加载工具。
- 前端只把用户消息交给 LangGraph runtime。
- LangGraph stream 负责消息流、运行状态和 interrupt/resume 语义。

## Tauri Command Client

`lib/commands.ts` 是前端访问本地能力的唯一薄封装。

当前命令：

```txt
startAgentServer() -> start_agent_server
listPlugins() -> list_plugins
installPlugin(pluginId) -> install_plugin
startMcpServer(serverId) -> start_mcp_server
stopMcpServer(serverId) -> stop_mcp_server
refreshMcpHealth(serverId) -> refresh_mcp_health
getToolRegistry() -> get_tool_registry
setToolEnabled(providerId, toolName, enabled) -> set_tool_enabled
listRecentToolCalls(limit) -> list_recent_tool_calls
```

约束：

- React 组件调用 `commands.ts`，不要直接散落 `invoke("...")`。
- command 的参数和返回值类型在 `commands.ts` 附近维护。
- 需要新增本地能力时，先设计 Rust command，再在这里补一个类型化函数。

## Tool Registry 前端模型

`lib/toolRegistry.ts` 定义前端读取 snapshot 所需的 TypeScript 类型：

- `ToolRegistrySnapshot`
- `ToolProviderSnapshot`
- `ToolSnapshot`
- `InterruptPolicy`
- `ProviderUi`
- `ToolRequirements`
- `ToolUi`

这些类型应与以下文件保持同构：

- `packages/tool-contracts/schemas/tool-registry.schema.json`
- `apps/agent-server/app/tool_registry/schema.py`
- `apps/desktop-host/src-tauri/src/domain/tool_manifest.rs`

新增 registry 字段时必须同步 Python / Rust / TypeScript，不允许只改前端类型。

## ToolRegistryProvider

`tools/ToolRegistryProvider.tsx` 是前端工具状态入口。它维护：

- registry snapshot
- plugin catalog
- provider 列表
- tool 列表
- recent tool history
- loading / mutating / installing 状态
- provider/tool 查询 helper

它暴露的动作是通用的：

```txt
installProvider(providerId)
startProvider(providerId)
stopProvider(providerId)
refreshHealth(providerId)
setToolEnabled(providerId, toolName, enabled)
reload()
refreshHistory()
```

该 Provider 不包含 RFEM 常量，也不假设只有一个 MCP provider。

## Composer 工具栏

Composer 输入框右侧工具栏由 `tools/ComposerToolBar.tsx` 负责：

```txt
+  搜索  MCP 工具
```

- `SearchToolButton.tsx` 控制 `opendesign-agent-native/web_search`。
- `ToolMenu.tsx` 展示 MCP provider 分组和单工具开关。
- `+` 保留给后续附件、上下文或快捷动作扩展。

搜索工具属于 native tool，不属于 MCP。MCP 工具菜单只展示 `execution === "mcp"` 或 provider kind 为 MCP 的工具。

## Frontend headless tools

`tools/headlessTools.ts` 定义浏览器端可执行工具白名单。当前模板：

```txt
frontend_get_selection
```

`tools/HeadlessToolRunner.tsx` 负责识别 Agent interrupt payload、执行白名单工具，并通过调用方传入的 `resume` 回传结果。

约束：

- 只执行白名单工具。
- 不从 Agent payload 动态解析任意 JS/API。
- 浏览器态能力必须显式建模为工具名、参数和返回值。
- 涉及危险浏览器动作时，应先引入用户确认。

## Plugin Workspace

`plugins/PluginCatalogSidebar.tsx` 渲染可安装插件目录。首版目录只有 Dlubal RFEM MCP，但条目来自 Tauri `list_plugins` command 返回的 catalog，而不是硬编码工具清单。

`plugins/PluginDetailsView.tsx` 展示：

- 插件名称、版本、Provider ID 和运行状态。
- 安装、启动、停止和重新检查动作。
- Endpoint、工具数量和运行错误。
- 完整工具列表和最近调用记录。

安装动作调用 Tauri `install_plugin`。启动、停止、健康检查和工具开关复用通用 Tool Registry command。

## Human-in-the-loop UI

`assistant/interrupts/DeepAgentApprovalPanel.tsx` 负责读取 Deep Agents HITL interrupt，并构造恢复 payload：

```json
{
  "decisions": [
    { "type": "approve" },
    { "type": "reject", "message": "用户拒绝执行 dlubal_rfem_run_rfem_script" }
  ]
}
```

审批面板使用 `useLangGraphInterruptState` 读取 `action_requests`，用 `useLangGraphSendCommand` 发送 `{ "resume": { "decisions": [...] } }`。

## 状态管理

当前前端状态来源：

- `AppNavigationProvider`：当前表面、选中插件、前进/后退和主侧栏折叠状态。
- `ToolRegistryProvider`：registry、provider、tools、history 和本地 mutation 状态。
- assistant-ui runtime：线程和消息状态。

短期不需要引入额外全局 store。后续出现多页面共享 registry/settings/provider catalog 或需要订阅 provider health 时，再抽象状态层。

## 开发与测试

常用命令：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run dev
npm run build
npm test
```

当前重点测试：

- `src/test/toolRegistry.test.ts`
- `src/test/ToolRegistryProvider.test.tsx`
- `src/test/HeadlessToolRunner.test.tsx`
- `src/test/AppNavigation.test.tsx`
- `src/test/AssistantShell.test.tsx`
- `src/test/PluginWorkspace.test.tsx`
- `src/test/DeepAgentApproval.test.tsx`

## 扩展规则

### 新增工具 UI

1. 如果是 native tool，在 registry 中标记 `kind: "native"`、`execution: "server"`，前端按 `ui.placement` 决定按钮位置。
2. 如果是 MCP tool，优先放入 `ToolMenu` provider 分组。
3. 如果是 frontend headless tool，先在 `headlessTools.ts` 加白名单和测试，再接 runtime resume。

### 新增 provider 管理

从 Tauri 获取 provider catalog / registry snapshot 后渲染列表。前端只表达用户意图，例如 start、stop、configure；实际进程、端口、路径和 snapshot 写入由 Tauri 负责。

### 新增 Tauri command

1. 先在 Rust command 层实现。
2. 在 `src/lib/commands.ts` 增加类型化封装。
3. React 组件只调用封装函数。
4. 为纯数据转换补 Vitest。

## 当前已知缺口

- Agent Server URL 和 assistant id 仍硬编码。
- 插件目录只有 RFEM 固定 provider，没有远程 provider marketplace。
- Headless tool runner 已有协议模板，但还未深度接入具体画布/选择业务。
- UI 错误模型仍是字符串摘要，尚未引入结构化错误码。
