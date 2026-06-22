# Desktop Host 前端架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-22
Scope: `apps/desktop-host/src`

本文档描述 `apps/desktop-host` 的 React 前端架构。前端负责界面、assistant-ui runtime、用户输入和 Tauri command 调用，不直接管理本地进程，也不直接读写 Tool Registry 文件。

> 2026-06-22 更新：桌面端已采用 Claude 风格 App Shell：自定义窗口顶栏、可折叠主侧栏、插件目录侧栏和内容区。RFEM MCP 主入口迁移到插件工作区，Composer 下方工具栏保留为快捷状态入口并可跳转详情。Deep Agents 审批通过 `useLangGraphInterruptState` 和 `useLangGraphSendCommand` 直接 resume，不再使用 Tauri `resume_interrupt`。RFEM MCP 当前实现细节以 `../current-architecture.md` 为准。

相关文档：

- `windows-desktop-agent-core-loop.md`：主线闭环和跨层边界。
- `desktop-host-tauri-architecture.md`：Tauri / Rust 本地宿主边界。
- `agent-server-architecture.md`：LangGraph Agent Server 边界。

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
- 通过 Tauri command 启动 MCP provider 并刷新 Tool Registry snapshot。
- 用 assistant-ui 渲染线程、消息列表和 composer。
- 用 LangGraph runtime 连接本地 Agent Server。
- 生成 human-in-the-loop 审批 payload。

它不负责：

- 直接调用 `langgraph dev`、`python server.py` 或系统进程 API。
- 直接读写 `%APPDATA%/OpenDesign/tool-registry/current.json`。
- 直接调用模型 provider。
- 绕过 LangGraph runtime 调用 MCP tools。

## 目录结构

```txt
apps/desktop-host/src/
  App.tsx
  main.tsx
  assistant/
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
  mcp/
    ToolRegistryProvider.tsx
    ComposerMcpToolbar.tsx
    McpProviderSheet.tsx
    McpToolList.tsx
    McpStatusBadge.tsx
  settings/
    SettingsView.tsx
  test/
    DeepAgentApproval.test.tsx
    ComposerMcpToolbar.test.tsx
    McpProviderSheet.test.tsx
    ToolRegistryProvider.test.tsx
    toolRegistry.test.ts
```

## 应用入口

`main.tsx` 只负责把 `App` 挂载到 `#root`：

```txt
ReactDOM.createRoot(...).render(<App />)
```

`App.tsx` 是当前前端编排层：

1. 创建 assistant-ui LangGraph runtime。
2. 挂载 `ToolRegistryProvider`，由它启动 Agent Server、读取 Tool Registry、插件目录和最近调用历史。
3. 挂载 `AppNavigationProvider`，管理聊天页、插件页、主侧栏折叠和前进/后退。
4. 将 `ComposerMcpToolbar` 注入 assistant-ui `Thread` 的 Composer 下方，并把“进入详情”连接到插件工作区。
5. 通过 `AssistantShell` 渲染窗口顶栏、主侧栏、插件目录侧栏和聊天/插件内容区。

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
- LangGraph stream 负责消息流、运行状态和后续 interrupt 恢复语义。

后续如果 Agent Server 端口、assistant id 或连接策略变为可配置，应先从 Tauri settings 或 config command 读取，再传给 `RuntimeProvider`，不要在业务组件中散落硬编码 URL。

## Chat Thread

`assistant/ThreadView.tsx` 当前使用 assistant-ui primitives：

- `ThreadPrimitive.Root`
- `ThreadPrimitive.Viewport`
- `ThreadPrimitive.Messages`
- `ComposerPrimitive.Root`
- `ComposerPrimitive.Input`
- `ComposerPrimitive.Send`

当前实现复用项目本地 assistant-ui registry 组件，支持 Markdown、reasoning、tool group、tool fallback、Composer 附件区和 RFEM MCP 工具栏。

后续完善消息渲染时建议保持这些边界：

- 普通文本、reasoning、tool call、错误消息等分支在 `ThreadView` 内组织。
- 工具审批卡片作为消息 part 或 interrupt UI 插入，不放进 `App.tsx`。
- 样式和布局可以独立拆分，但不要让 UI 组件绕过 runtime 直接调用 Agent Server。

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
setMcpToolEnabled(providerId, toolName, enabled) -> set_mcp_tool_enabled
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

这些类型应与以下文件保持同构：

- `packages/tool-contracts/schemas/tool-registry.schema.json`
- `apps/agent-server/app/tool_registry/schema.py`
- `apps/desktop-host/src-tauri/src/domain/tool_manifest.rs`

当前还提供 `summarizeToolRegistry(snapshot)`，用于统计：

- revision
- running providers 数量
- enabled tools 数量

后续如果新增 registry 字段，不要只改前端类型。必须先改契约，再同步 Python / Rust / TypeScript。

## Plugin Workspace 与 Composer MCP Toolbar

`plugins/PluginCatalogSidebar.tsx` 渲染可安装插件目录。首版目录只有 Dlubal RFEM MCP，但条目来自 Tauri `list_plugins` command 返回的 catalog，而不是硬编码工具清单。

`plugins/PluginDetailsView.tsx` 是 RFEM MCP 的主详情页面，显示：

- 插件名称、版本、Provider ID 和运行状态。
- 安装、启动、停止和重新检查动作。
- Endpoint、工具数量和运行错误。
- 完整工具列表和最近调用记录。

安装动作调用 Tauri `install_plugin`。启动、停止、健康检查和工具开关继续复用现有 Tool Registry command。

`mcp/ComposerMcpToolbar.tsx` 是固定 RFEM MCP provider 的主入口，位置在 assistant-ui Composer 输入区域下方。

它显示：

- RFEM 状态：未运行、启动中、运行中、连接错误。
- 已启用工具数和需确认工具数。
- 启动、停止、重新检查和进入详情动作。
- 搜索工具和单工具开关。

`McpProviderSheet.tsx` 是详情视图，显示 provider endpoint、version、安全错误摘要、完整工具列表和最近调用记录。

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

审批面板使用 `useLangGraphInterruptState` 读取 `action_requests`，用 `useLangGraphSendCommand` 发送 `{ resume: { decisions } }`。`start_rfem` 不进入审批面板。

## 状态管理

当前前端状态很少：

- `AppNavigationProvider` 维护当前表面、选中插件、前进/后退和主侧栏折叠状态。
- `ToolRegistryProvider` 维护 registry、plugin catalog、provider、tools、history、loading、mutation、installingProviderId 和 error 状态。
- assistant-ui runtime 维护线程和消息状态。

短期不需要引入额外全局 store。后续出现以下情况时再考虑抽象状态层：

- 多页面共享 registry、settings、provider catalog。
- 需要轮询或订阅 provider health。
- 需要跨组件展示 Agent Server / MCP server 运行状态。
- 需要持久化 UI 设置。

## 错误处理

当前 `App.tsx` 对 `startAgentServer().then(...).catch(console.error)` 只打印错误，尚未显示用户可见错误。

建议后续增加统一错误模型：

- Agent Server 启动失败：显示端口、命令和日志位置。
- MCP server 启动失败：显示 provider id、命令和错误。
- Tool Registry 读取失败：提示 registry 路径和修复动作。
- LangGraph 连接失败：提示 `127.0.0.1:2024` 状态。

错误文案属于前端；错误原因和本地诊断事实应由 Tauri command 返回。

## 开发与测试

常用命令：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run dev
npm run build
npm test
```

当前相关测试：

- `src/test/toolRegistry.test.ts`
- `src/test/ToolRegistryProvider.test.tsx`
- `src/test/ComposerMcpToolbar.test.tsx`
- `src/test/McpProviderSheet.test.tsx`
- `src/test/AppNavigation.test.tsx`
- `src/test/AssistantShell.test.tsx`
- `src/test/PluginWorkspace.test.tsx`
- `src/test/DeepAgentApproval.test.tsx`

涉及完整桌面闭环时，使用仓库根目录的 smoke 脚本：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-core-loop.ps1
```

## 扩展规则

### 新增页面

短期可以在 `src/settings`、`src/mcp`、`src/assistant` 按领域拆分。只有当页面数量和导航复杂度上升时再引入 router。

### 新增 Tauri command

1. 先在 Rust command 层实现。
2. 在 `src/lib/commands.ts` 增加类型化封装。
3. React 组件只调用封装函数。
4. 为纯数据转换补 Vitest。

### 新增工具 UI

工具调用状态、审批、结果卡片应优先挂到 assistant-ui message rendering 或 tool-call UI 体系里，不要做成独立于线程之外的临时面板，除非它确实是全局状态。

### 新增 provider 管理

从 Tauri 获取 provider catalog / registry snapshot 后渲染列表。前端只表达用户意图，例如 start、stop、configure；实际进程、端口、路径和 snapshot 写入由 Tauri 负责。

## 当前已知缺口

- Agent Server URL 和 assistant id 仍硬编码。
- 目前插件目录只有 RFEM 固定 provider，没有远程 provider marketplace。
- UI 错误模型仍是字符串摘要，尚未引入结构化错误码。
