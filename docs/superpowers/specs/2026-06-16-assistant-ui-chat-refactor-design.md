# assistant-ui 聊天前端完全重构设计

日期：2026-06-16

## 背景

本设计用于指导 `src/features/chat` 的完全重构。目标是删除旧的自研聊天 UI 实现，全面接入 assistant-ui，同时继续使用本地 LangGraph / Deep Agents 后端。后端入口仍是 `langgraph.json` 中的 `agent -> backend/app/agent/graph.py:make_graph`，前端仍通过 LangChain React `useStream` 协议与本地 Agent Server 通信。

本设计综合参考了：

- assistant-ui 官方 `llms.txt`、LangChain React Runtime、Primitives、Thread、Message、Composer、Base Demo。
- LangChain 官方 `@langchain/react useStream`、Deep Agents frontend、HITL、message queues、join/rejoin 文档。
- 本地 `src/features/chat` 旧实现、`package.json`、`langgraph.json`、后端 coordinator/context/middleware/modeling/tools 代码。

## 已确认决策

1. `src/features/chat` 进行完全重构，旧自研 UI 代码删除重建。
2. 第一版做功能等价迁移，不采用分阶段保留旧 UI 的方式。
3. 主 runtime 优先使用 `@assistant-ui/react-langchain` 的 `useStreamRuntime`。
4. 如果 `useStreamRuntime` 无法满足关键 Deep Agents 协议，再切换到官方 `@assistant-ui/react-langgraph`。
5. 不优先手写 `useStream + useExternalStoreRuntime`，除非后续明确需要。
6. 后端保持本地 LangGraph / Deep Agents，不迁移为 AI SDK 或 OpenAI 直连。
7. 页面视觉参考 assistant-ui Base Demo：左侧轻量会话栏，中间大留白聊天画布和底部居中 composer，右侧保留本项目的 Agent State。
8. 文档和后续计划使用中文。

## 架构边界

新前端分为三层：

1. assistant-ui runtime 层：负责 `AssistantRuntimeProvider`、`useStreamRuntime`、threadId、消息提交、运行中状态和基础 chat runtime。
2. OpenDesign 业务桥接层：负责 run context、附件预上传、MCP 设置、web/knowledge 能力、模型选择、Deep Agents 状态读取。
3. UI primitives 层：使用 assistant-ui `ThreadPrimitive`、`MessagePrimitive`、`ComposerPrimitive`、`ActionBarPrimitive` 和相关 hooks 构建界面。

数据流如下：

```mermaid
flowchart LR
  UI["assistant-ui primitives"]
  Runtime["OpenDesignRuntimeProvider / useStreamRuntime"]
  LangChain["LangChain useStream"]
  Backend["Local LangGraph Server / assistantId: agent"]
  Agent["Deep Agents coordinator"]
  State["Agent State panels"]
  APIs["Existing FastAPI routes"]

  UI --> Runtime
  Runtime --> LangChain
  LangChain --> Backend
  Backend --> Agent
  Runtime --> State
  State --> APIs
  UI --> APIs
```

关键要求：

- `messages` 仍为 graph state 的消息 key。
- 必须保留 `values.todos`、`values.mcp_snapshot`、`subagents`、`toolCalls`、`interrupt/respond`、`stop/cancel` 的可视化和操作能力。
- 旧 DOM 和旧 test id 不是兼容目标；兼容目标是用户行为和后端协议。

## 目录结构

重构后的 `src/features/chat` 建议结构：

```txt
src/features/chat/
  ChatLayout.tsx
  index.ts
  chat.css
  types.ts

  runtime/
    OpenDesignRuntimeProvider.tsx
    run-context.ts
    thread-state.ts
    langchain-state.ts

  ui/
    OpenDesignChat.tsx
    Thread.tsx
    Message.tsx
    Composer.tsx
    ThreadSidebar.tsx
    AgentStatePanel.tsx
    StatusBar.tsx

  panels/
    TaskBoard.tsx
    SubagentPanel.tsx
    ToolTimeline.tsx
    RunEventsPanel.tsx
    McpSnapshotPanel.tsx

  features/
    approvals/
    attachments/
    capabilities/
    mcp/
    model-selector/
    export/
    tools/

  lib/
    messages.ts
    attachments.ts
    thread-api.ts
    stream-guards.ts
```

映射关系：

| 旧功能 | 新位置 | assistant-ui 接入方式 |
| --- | --- | --- |
| `ChatLayout.tsx` 大状态容器 | `runtime/OpenDesignRuntimeProvider.tsx` + `ui/OpenDesignChat.tsx` | `AssistantRuntimeProvider` + `useStreamRuntime` |
| `ConversationPane` | `ui/Thread.tsx` | `ThreadPrimitive.Root/Viewport/Messages/Empty/ScrollToBottom` |
| `MarkdownMessage` | `ui/Message.tsx` | `MessagePrimitive.Parts` + `@assistant-ui/react-markdown` |
| `Composer` | `ui/Composer.tsx` | `ComposerPrimitive.Root/Input/Send/Cancel/AddAttachment/Attachments` |
| `ThreadSidebar` | `ui/ThreadSidebar.tsx` | assistant-ui thread primitives 优先，必要时用本地 thread adapter |
| `TaskBoard` | `panels/TaskBoard.tsx` | `useLangChainState("todos")` |
| `SubagentActivityPanel` | `panels/SubagentPanel.tsx` | Deep Agents `stream.subagents` 只读桥 |
| `ToolTimeline` / tool renderers | `features/tools/` + `panels/ToolTimeline.tsx` | `MessagePrimitive.Parts` tool-call 分支和 tool UI registry |
| HITL 审批 | `features/approvals/` | `useLangChainInterruptState` / `useLangChainSubmit`，必要时桥接 `stream.respond` |
| 附件上传 | `features/attachments/` | Composer 附件 UI + 现有附件 API |
| MCP 线程配置 | `features/mcp/` | 保留现有 FastAPI，发送时写入 run context |
| 模型选择 | `features/model-selector/` | 输出到 `OpenDesignRunContext.model` |
| web/knowledge 开关 | `features/capabilities/` | 保留线程能力 API，发送时写入 run context |

## 运行时协议

`OpenDesignRuntimeProvider` 负责创建 assistant-ui runtime，并保存 thread 相关状态：

- `apiUrl` 指向本地 LangGraph Agent Server。
- `assistantId` 对应 `langgraph.json` 中的 `agent`。
- `threadId` 继续持久化到 localStorage，用于 join/rejoin。
- `messagesKey` 使用默认 `"messages"`。

发送消息时保留旧业务流程：

1. Composer 收到 assistant-ui 用户消息。
2. 如果有附件，先创建或确认 thread，再上传到 `/api/threads/{thread_id}/attachments`。
3. 构造后端能读取的 human message：
   - 无附件时：`{ type: "human", content }`。
   - 有附件时：`content` 包含 Deep Agents 虚拟文件系统路径提示，`additional_kwargs.attachments` 保存附件元数据。
4. 调用 LangGraph run submit，并保留 `multitaskStrategy: "enqueue"`。

run context 需要从旧的 `config.configurable` 校正为优先使用 LangGraph run payload 的 `context` 字段：

```ts
{
  context: {
    user_id,
    organization_id,
    workspace_id,
    project_id,
    model,
    web_search_enabled,
    knowledge_enabled,
    enabled_mcp_servers,
    enabled_tool_groups
  }
}
```

原因是本地后端 `create_deep_agent(... context_schema=OpenDesignRunContext)`，且中间件读取的是 `request.runtime.context`。

中断和审批：

- 优先使用 `useLangChainInterruptState` 和 `useLangChainSubmit`。
- 审批响应保持 `approve`、`edit`、`reject` 三类。
- 如果官方 hook 无法覆盖本地 `interruptId` / `namespace` 目标语义，保留一个 `ApprovalBridge` 直接调用底层 `stream.respond(response, target)`。

取消：

- UI 使用 `ComposerPrimitive.Cancel`。
- 技术上先尝试 `runs.cancel(threadId, runId, false, "interrupt")`，再调用 `stream.stop()`。
- 如果 `useStreamRuntime` 无法支持或桥接这一点，这是切换到 `@assistant-ui/react-langgraph` 的硬门槛。

Deep Agents 状态读取：

- `todos`、`mcp_snapshot` 使用 `useLangChainState`。
- `subagents`、`toolCalls` 如果 `react-langchain` 未直接暴露，则通过 Provider 内只读 `OpenDesignStreamContext` 暴露给 Agent State 和工具面板。

## UI 设计

视觉基准为 assistant-ui Base Demo：

- 左侧轻量会话栏。
- 中间大留白聊天画布。
- 空线程时标题居中。
- Composer 固定在视觉下方居中，最大宽度约 `720px` 到 `760px`。
- 右侧保留 OpenDesign 的 Agent State 面板。

桌面布局：

```txt
┌───────────────┬──────────────────────────────────────┬──────────────────┐
│ Thread list   │ Header: toggle + 新聊天              │ Agent State      │
│ 新讨论串      │                                      │                  │
│ 现在/早些时候 │        今天我能帮你什么？             │ todos            │
│ history       │                                      │ subagents        │
│               │        rounded composer              │ tools/events     │
│               │        + model / tools / send         │ approvals        │
└───────────────┴──────────────────────────────────────┴──────────────────┘
```

组件使用：

- `Thread` 使用 `ThreadPrimitive.Root`、`ThreadPrimitive.Viewport`、`ThreadPrimitive.Messages`、`ThreadPrimitive.Empty`、`ThreadPrimitive.ScrollToBottom`。
- `Message` 使用 `MessagePrimitive.Root`、`MessagePrimitive.Parts`、`MessagePrimitive.Attachments`、`MessagePrimitive.Error`。
- `Composer` 使用 `ComposerPrimitive.Root`、`ComposerPrimitive.Input`、`ComposerPrimitive.Send`、`ComposerPrimitive.Cancel`、`ComposerPrimitive.AddAttachment`、`ComposerPrimitive.Attachments`。
- `MessageActionBar` 使用 `ActionBarPrimitive.Copy`、`ActionBarPrimitive.Edit`、`ActionBarPrimitive.Reload`、`ActionBarPrimitive.ExportMarkdown`。
- 新代码使用 `AuiIf` 和 children render function，不使用 deprecated `components` prop。
- 按钮优先使用 `lucide-react` 图标。

右侧 Agent State：

- 只有存在运行状态或状态数据时显示实质内容。
- `todos.length > 0` 或 run active 时显示 TaskBoard。
- `subagents` 显示当前子代理活动。
- `mcp_snapshot` 显示本次 run 启用的 MCP server 和 tool group。
- tool timeline 展示未归属到消息下方的工具事件。
- 审批优先贴近触发 tool card；无法归属时显示在 Agent State 顶部。

移动端：

- 左侧 thread list 变抽屉。
- 右侧 Agent State 变底部 tabs 或侧滑面板。
- 中间 Thread + Composer 始终是主界面。

## 依赖

需要安装：

```bash
npm install @assistant-ui/react @assistant-ui/react-langchain @assistant-ui/react-markdown @langchain/langgraph-sdk
```

已有依赖：

- `@langchain/react`
- `@langchain/core`
- `lucide-react`
- React 18

禁止安装：

- `@assistant-ui/styles`
- `@assistant-ui/react-ui`

这两个包在 assistant-ui setup 文档中已标记为废弃。

`@assistant-ui/react-langgraph` 暂不安装；只有 runtime 验证失败时再作为官方回退方案加入。

## 删除和保留范围

删除：

- `src/features/chat` 内旧自研聊天 UI 结构。
- 旧的 `ChatShell`、`ConversationPane`、`Composer`、`ThreadSidebar` 大状态组件形态。
- 与旧 DOM/test id 强绑定的测试断言。

保留并迁移：

- 线程历史、新建、切换、删除、刷新。
- 模型选择。
- web/knowledge 能力开关。
- MCP 线程设置。
- 附件选择、校验、上传和消息 shape。
- markdown 渲染。
- tool card 和 tool timeline。
- HITL 审批。
- task board / todos。
- subagent 活动视图。
- run cancel/stop。
- 导出 Markdown。

不改：

- 本地 LangGraph / Deep Agents 后端架构。
- `langgraph.json` 的 graph id。
- connectors、capabilities、conversation 等后端 API 的业务含义。
- 工作区中已有的未归属后端改动。

## 验证门槛

实现前 runtime 验证：

1. `useStreamRuntime` 能指定 `apiUrl`、`assistantId`、`threadId`、`onThreadId`。
2. 发送时能携带 `context` 和 `multitaskStrategy`。
3. 能读取 `messagesKey = "messages"`。
4. 能读取 `todos` 和 `mcp_snapshot`。
5. 能处理中断恢复。
6. 能支持或桥接 cancel/stop。

如果第 2、5、6 点无法满足，切换到 `@assistant-ui/react-langgraph`。

实现后验收：

1. `npm run build` 通过。
2. `npm test` 通过。
3. 更新 chat 相关测试，验证行为而不是旧 DOM。
4. 覆盖空状态 Base Demo 布局、发送消息、附件上传 shape、threadId 持久化、web/knowledge/MCP context、todos Agent State、approval resume、cancel/stop。
5. 通过浏览器或 Playwright 检查桌面和移动布局，确保左侧线程栏、中间聊天区、右侧 Agent State 不重叠。
6. 本地 LangGraph server 可连接，`assistantId: agent` 能发起一次 run。

## 风险和回退

风险：

- `@assistant-ui/react-langchain` 是较新的轻量 wrapper，官方说明它没有暴露所有 `react-langgraph` 能力。
- `subagents`、`toolCalls`、end-to-end cancellation 可能需要桥接或回退。
- 当前旧测试大量绑定旧 DOM，测试迁移成本较高。
- 当前工作区已有大量后端脏改动，前端重构必须避免混入。

回退：

- 如果只是 `subagents` 或 `toolCalls` 暴露不足，使用只读 `OpenDesignStreamContext` 补 Agent State，不切 runtime。
- 如果 `context`、interrupt resume、cancel/stop 任一关键协议无法实现，安装并切换到官方 `@assistant-ui/react-langgraph`。
- 不回退到旧自研 UI，除非用户明确要求停止 assistant-ui 重构。

## 非目标

- 不重构后端 agent 架构。
- 不引入 assistant-ui Cloud。
- 不迁移为 AI SDK runtime。
- 不实现新的产品功能，只迁移并重构现有聊天功能。
- 不保留旧视觉风格；视觉以 assistant-ui Base Demo 为基准，并加上右侧 Agent State。
