# Desktop Host 前端架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-30
Scope: `apps/desktop-host/src`

Desktop Host 前端是用户意图和运行态展示层。它使用 React、assistant-ui LangChain runtime 和 Tauri command，但不直接执行 agent 工具。

## 职责

前端负责：

- 渲染 assistant-ui Thread、Composer、消息、reasoning、tool-call 和 run 状态。
- 使用 `@assistant-ui/react-langchain` 连接本地 LangGraph Agent Server。
- 展示 Model Selector，并把选择写入 LangGraph runtime context。
- 展示 Deep Agents `todos`。
- 展示 MCP server catalog、安装状态、启动状态、健康状态和只读运行日志。
- 通过 Tauri command 表达 install/start/stop/health 意图。
- 使用 LangGraph SDK `Command` payload 提交 HITL resume。

前端不负责：

- 直接读写 `%APPDATA%/OpenDesign/.../*.json`。
- 直接把 MCP 或 browser tool 注册进模型上下文。
- 绕过后端 HITL 执行工具。
- 维护自研 LangGraph stream/thread adapter。

## 目录结构

```txt
apps/desktop-host/src/
  App.tsx
  assistant/
    AssistantShell.tsx
    RuntimeProvider.tsx
    ThreadView.tsx
    ThreadModelSelector.tsx
    modelCatalog.ts
    interrupts/
      LangChainInterruptPanel.tsx
    runStatus/
      RunStatusPanel.tsx
      RunStatusSection.tsx
      DeepAgentProgressSection.tsx
  components/assistant-ui/
    streamdown-text.tsx
    reasoning.tsx
    tool-group.tsx
    tool-fallback.tsx
    thread.tsx
  mcp/
    McpServerManagerProvider.tsx
  lib/
    commands.ts
    toolHistory.ts
  plugins/
  tools/
    ComposerToolBar.tsx
```

## Runtime

`assistant/RuntimeProvider.tsx` 使用 `useStreamRuntime`：

```txt
apiUrl: http://127.0.0.1:2024
assistantId: agent
```

前端只发送用户消息、runtime context 和 resume payload。工具选择、MCP tool loading、HITL policy 和执行都由 Agent Server 主线决定。

新会话由 `ThreadListPrimitive.New` 切换，历史项由 `ThreadListItemPrimitive.Trigger` 切换。`@langchain/react` 的 stream 在第一次 submit 时创建并持有 Agent Server `threadId`；审批等 thread-scoped 请求只读取 `useLangChainStream().threadId`。`AppNavigation` 只在 `chat` 与 `plugins` 产品 surface 之间导航，不拥有任何 thread ID。不得传入自定义 `unstable_threadListAdapter`、嵌套第二个 `useRemoteThreadListRuntime` 或预生成 LangGraph UUID。

官方默认模式下，assistant-ui ThreadList 只保证 renderer session 内的任务列表。Agent Server 仍持久化已运行 thread 的 checkpoint，但跨应用重启枚举和恢复历史任务、远端 rename/archive/delete 目前未完成，不能描述为已有能力。该边界见 [ADR 0001](../adr/0001-official-assistant-ui-langchain-agent-server-stack.md)。

## MCP Server Actions

前端 MCP 操作统一走命令：

```txt
installPlugin(pluginId)
startMcpServer(serverId)
stopMcpServer(serverId)
refreshMcpHealth(serverId)
getMcpServerLogs(serverId)
clearMcpServerLogs(serverId)
```

UI 不依赖 RFEM 专用分支判断 server 生命周期。

插件详情页的 MCP 运行日志只展示 Tauri 捕获的 stdout/stderr/lifecycle 文本，并允许刷新、暂停自动滚动和清空本地缓冲。日志视图不提供交互式 shell，不把日志写入模型上下文，也不替代 Agent Server 的工具执行链路。

## HITL UI

中断恢复使用 `@assistant-ui/react-langchain` interrupt hooks 与 LangGraph SDK：

```ts
submit(null, { command: { resume } })
```

前端不得在本地认为 approve 后直接执行工具。

## 当前实现状态

- `RuntimeProvider.tsx` 直接使用 `useStreamRuntime({ apiUrl: "http://127.0.0.1:2024", assistantId: "agent" })`；这是唯一 runtime。新任务和历史项只使用官方 Thread/ThreadList primitives，导航不参与 thread 生命周期。
- `ThreadModelSelector.tsx` 把模型和 reasoning effort 写入 composer `runConfig.custom`。
- `runStatus/DeepAgentProgressSection.tsx` 通过 `useLangChainState("todos", [])` 直接投影 Deep Agents todo state；`RunStatusPanel.tsx` 和 `RunStatusSection.tsx` 只保存 renderer UI 折叠状态、布局动画与可访问性语义。Todo 内容、状态与顺序仍以 LangGraph state 为唯一事实源。
- 右侧任务状态栏属于 chat surface 的 Run State Display。`AssistantShell` 将开关渲染在 chat 主页面 Thread 区域右上角（不属于 `WindowTitleBar`）；右栏以 `320px` 推动式布局展开时，该开关随 Thread 右边缘移动。在 chat workspace 进入 `<920px` 时右栏按边沿自动收起；不使用 overlay，也不把开关或模块折叠状态写入 thread metadata、runtime context、Tauri 或 Agent Server。
- `LangChainInterruptPanel.tsx` 目前支持 approve/reject 两类 resume；side-effect tool 的 edit/respond 交互仍需后续 UI 扩展。
- `thread.tsx` 已使用 `MessagePrimitive.GroupedParts`、`groupPartByType`、Streamdown、Reasoning、ToolGroup 和 ToolFallback。前端不维护自研 tool runtime state。
- `ThreadRuntimeStatus.tsx` 只读取 assistant-ui / LangChain 官方 loading、error projection，在 hydrated thread 仍未返回消息时显示加载状态，并将 stream 的 hydrate/run error 放在 Thread 主区；它不管理 Agent 状态或工具执行。
- `PluginDetailsView.tsx` 已展示 MCP server 运行日志；`McpServerManagerProvider.tsx` 通过 Tauri command 拉取历史日志，并监听 `mcp-server-log` 事件追加新日志。

## 验证

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- AppNavigation RuntimeProvider PrimarySidebar ApprovalRuntimeProvider useThreadActions AssistantShell useStreamRuntimeBranches
npm test
npm run build
```
