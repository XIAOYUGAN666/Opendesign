# assistant-ui 聊天前端完全重构设计

日期：2026-06-16
更新：2026-06-17

## 背景

本设计用于指导 `src/features/chat` 的完全重构。目标是删除旧的自研聊天 UI 实现，全面接入 assistant-ui，同时继续使用本地 Deep Agents / LangGraph / LangChain 后端。

后端边界保持不变：

- Deep Agents 是顶层 agent harness。
- LangGraph 是运行、线程、流式协议层。
- LangChain 是模型、工具和 middleware 基础层。

后端入口仍是 `langgraph.json` 中的 `agent -> backend/app/agent/graph.py:make_graph`，前端优先通过 LangChain React `useStream` 协议与本地 Agent Server 通信。

本设计综合参考了：

- assistant-ui 官方 `llms.txt`、LangChain React Runtime、Primitives、Thread、Message、Composer、Base Demo。
- assistant-ui 官方 Chain of Thought、Tool Rendering、Data UI、Thread List、Runtime 文档。
- LangChain 官方 `@langchain/react useStream`、Deep Agents frontend、HITL、message queues、join/rejoin 文档。
- 本地 `src/features/chat` 旧实现、`package.json`、`langgraph.json`、后端 coordinator/context/middleware/modeling/tools 代码。

## 已确认决策

1. `src/features/chat` 进行完全重构，旧自研 UI 代码删除重建。
2. 第一版做功能等价迁移，不采用分阶段保留旧 UI 的方式。
3. 主 runtime 优先使用 `@assistant-ui/react-langchain` 的 `useStreamRuntime`。
4. 如果 `useStreamRuntime` 无法满足关键 Deep Agents 协议，再切换到官方 `@assistant-ui/react-langgraph`。
5. 不优先手写 `useStream + useExternalStoreRuntime`，除非官方 runtime 验证失败且 `react-langgraph` 也无法覆盖。
6. 后端保持本地 Deep Agents / LangGraph / LangChain 分层，不迁移为 AI SDK 或 OpenAI 直连。
7. 页面视觉参考 assistant-ui Base Demo：左侧轻量会话栏，中间大留白聊天画布和底部居中 composer。
8. 不保留固定右侧 Agent State 面板。Agent State 必须按 assistant-ui 原生模式呈现为 message parts、tool-call UI、data UI、thread/composer 状态或运行状态控件。
9. 旧功能全部迁移到 assistant-ui runtime、primitives、tool rendering、data rendering、thread list、composer attachments、action bar 等扩展点内，不保留平行的自研聊天框架。
10. 文档和后续计划使用中文。

## 架构边界

新前端分为三层：

1. assistant-ui runtime 层：负责 `AssistantRuntimeProvider`、`useStreamRuntime`、threadId、消息提交、运行中状态和基础 chat runtime。
2. OpenDesign 业务适配层：负责 run context、附件预上传、MCP 设置、web/knowledge 能力、模型选择、Deep Agents 状态到 assistant-ui message/tool/data parts 的转换。
3. UI primitives 层：使用 assistant-ui `ThreadPrimitive`、`MessagePrimitive`、`ComposerPrimitive`、`ActionBarPrimitive`、thread list primitives 和相关 hooks 构建界面。

数据流如下：

```mermaid
flowchart LR
  UI["assistant-ui primitives"]
  Runtime["OpenDesignRuntimeProvider / useStreamRuntime"]
  LangChain["LangChain useStream protocol"]
  Backend["Local LangGraph Server / assistantId: agent"]
  Agent["Deep Agents coordinator"]
  Parts["assistant-ui message parts / tool UI / data UI"]
  APIs["Existing FastAPI routes"]

  UI --> Runtime
  Runtime --> LangChain
  LangChain --> Backend
  Backend --> Agent
  Agent --> Parts
  Parts --> UI
  UI --> APIs
  Runtime --> APIs
```

关键要求：

- `messages` 仍为 graph state 的消息 key。
- 必须保留 `values.todos`、`values.mcp_snapshot`、`subagents`、`toolCalls`、`interrupt/respond`、`stop/cancel` 的可视化和操作能力。
- 这些能力不能再以独立右侧状态面板承载，而要进入 assistant-ui 的消息、工具调用、数据部件、composer 或 thread 状态模型。
- 旧 DOM 和旧 test id 不是兼容目标；兼容目标是用户行为、后端协议和 assistant-ui 原生扩展方式。

## 后端适配边界

允许修改后端输出形态，用来更好适配 assistant-ui：

- 将 `todos`、`mcp_snapshot`、subagent 进度、工具运行事件转换为 assistant-ui 可渲染的 tool-call part 或 data part。
- 在 LangGraph / Deep Agents 流中补充前端可稳定消费的命名数据事件，例如 `todos`、`mcp_snapshot`、`subagent_event`、`run_event`。
- 调整 message metadata 或 `additional_kwargs`，让附件、工具结果、审批目标能被 assistant-ui renderer 稳定识别。
- 修正前端发送 payload，把旧 `config.configurable` 迁移到后端 `context_schema` 能读取的 `context`。

禁止修改的边界：

- 不替换 Deep Agents 顶层 harness。
- 不绕开 LangGraph 线程、运行、stream 协议层。
- 不把 LangChain 模型、工具、middleware 基础层改成另一套框架。
- 不为了 UI 方便新建一套并行聊天后端协议。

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
    StatusBar.tsx

  assistant-ui/
    MarkdownText.tsx
    ReasoningGroup.tsx
    ToolFallback.tsx
    ToolGroup.tsx
    DataParts.tsx
    Attachments.tsx
    MessageActions.tsx

  features/
    approvals/
    attachments/
    capabilities/
    mcp/
    model-selector/
    export/
    tools/
    data-parts/

  lib/
    messages.ts
    attachments.ts
    thread-api.ts
    stream-guards.ts
```

目录约束：

- 不再创建 `panels/`，不再创建独立 `AgentStatePanel.tsx`。
- `features/tools/` 只放 assistant-ui tool-call renderer、tool 状态映射和工具结果组件。
- `features/data-parts/` 只放 assistant-ui data UI renderer，用来渲染 agent state 派生出的命名 data part。
- 自定义 React 组件必须挂在 assistant-ui primitives、tool renderer、data renderer、composer、thread list 或 action bar 内，不能成为第二套聊天 UI。

映射关系：

| 旧功能 | 新位置 | assistant-ui 接入方式 |
| --- | --- | --- |
| `ChatLayout.tsx` 大状态容器 | `runtime/OpenDesignRuntimeProvider.tsx` + `ui/OpenDesignChat.tsx` | `AssistantRuntimeProvider` + `useStreamRuntime` |
| `ConversationPane` | `ui/Thread.tsx` | `ThreadPrimitive.Root/Viewport/Messages/Empty/ScrollToBottom` |
| `MarkdownMessage` | `assistant-ui/MarkdownText.tsx` + `ui/Message.tsx` | `MessagePrimitive.Parts` + `@assistant-ui/react-markdown` |
| `Composer` | `ui/Composer.tsx` | `ComposerPrimitive.Root/Input/Send/Cancel/AddAttachment/Attachments` |
| `ThreadSidebar` | `ui/ThreadSidebar.tsx` | assistant-ui thread list primitives 优先，必要时接本地 thread adapter |
| `TaskBoard` / todos | `features/data-parts/todos.tsx` 或 `features/tools/todos.tsx` | assistant-ui data part 或 tool-call UI，显示在对应 agent turn 内 |
| `SubagentActivityPanel` | `features/data-parts/subagents.tsx` 或 `features/tools/subagents.tsx` | 子代理启动/进度/结果作为 tool-call UI 或 data part，归属到触发消息 |
| `ToolTimeline` / tool renderers | `assistant-ui/ToolGroup.tsx` + `features/tools/` | `MessagePrimitive.GroupedParts` 的 `tool-call` 分组和 tool renderer |
| `RunEventsPanel` | `assistant-ui/ReasoningGroup.tsx` + `assistant-ui/DataParts.tsx` | reasoning/tool/data 分组渲染，必要时用 thread/composer 状态条 |
| `McpSnapshotPanel` | `features/data-parts/mcp-snapshot.tsx` | `mcp_snapshot` data UI，显示在消息流或本轮运行摘要内 |
| HITL 审批 | `features/approvals/` | tool-call UI 的 `requires-action` 状态 + `useLangChainSubmit` 或官方 resume API |
| 附件上传 | `features/attachments/` | Composer 附件 UI + 现有附件 API |
| MCP 线程配置 | `features/mcp/` | Composer/header 内的 assistant-ui 控件，发送时写入 run context |
| 模型选择 | `features/model-selector/` | Composer/header 内的 assistant-ui 控件，输出到 `OpenDesignRunContext.model` |
| web/knowledge 开关 | `features/capabilities/` | Composer/header 内的 assistant-ui 控件，发送时写入 run context |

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
- 审批 UI 放在触发中断的 tool-call message part 内，或者作为同一 agent turn 的 standalone tool UI。
- 如果官方 hook 无法覆盖本地 `interruptId` / `namespace` 目标语义，增加一个很薄的 assistant-ui tool renderer bridge 调用底层 resume/respond 能力；不恢复旧审批面板。

取消：

- UI 使用 `ComposerPrimitive.Cancel`。
- 技术上先尝试 `runs.cancel(threadId, runId, false, "interrupt")`，再调用 `stream.stop()`。
- 如果 `useStreamRuntime` 无法支持或桥接这一点，这是切换到 `@assistant-ui/react-langgraph` 的硬门槛。

Deep Agents 状态读取：

- `todos`、`mcp_snapshot` 可以先通过 `useLangChainState` 验证读取。
- 读取到的自定义 state 只能用于生成或渲染 assistant-ui data part/tool-call UI，不能用于外部独立状态面板。
- `subagents`、`toolCalls` 如果 `react-langchain` 未直接暴露，应优先通过后端补充 assistant-ui-compatible message/data/tool parts。
- 如果后端补充后仍无法表达 subgraph/namespaced events、tool metadata 或 cancellation，再切换到 `@assistant-ui/react-langgraph`。

## UI 设计

视觉基准为 assistant-ui Base Demo：

- 左侧轻量会话栏。
- 中间大留白聊天画布。
- 空线程时标题居中。
- Composer 固定在视觉下方居中，最大宽度约 `720px` 到 `760px`。
- 不设置固定右侧栏。

桌面布局：

```txt
┌───────────────┬──────────────────────────────────────────────────────┐
│ Thread list   │ Header: sidebar toggle + 新聊天 + model/tools status │
│ 新讨论串      │                                                      │
│ 现在/早些时候 │              今天我能帮你什么？                       │
│ history       │                                                      │
│               │              rounded composer                        │
│               │              + attachments / model / tools / send     │
└───────────────┴──────────────────────────────────────────────────────┘
```

组件使用：

- `Thread` 使用 `ThreadPrimitive.Root`、`ThreadPrimitive.Viewport`、`ThreadPrimitive.Messages`、`ThreadPrimitive.Empty`、`ThreadPrimitive.ScrollToBottom`。
- `Message` 使用 `MessagePrimitive.Root`、`MessagePrimitive.Parts`、`MessagePrimitive.GroupedParts`、`MessagePrimitive.Attachments`、`MessagePrimitive.Error`。
- `Composer` 使用 `ComposerPrimitive.Root`、`ComposerPrimitive.Input`、`ComposerPrimitive.Send`、`ComposerPrimitive.Cancel`、`ComposerPrimitive.AddAttachment`、`ComposerPrimitive.Attachments`。
- `MessageActionBar` 使用 `ActionBarPrimitive.Copy`、`ActionBarPrimitive.Edit`、`ActionBarPrimitive.Reload`、`ActionBarPrimitive.ExportMarkdown`。
- 新代码使用 `AuiIf` 和 children render function，不使用 deprecated `components` prop。
- 按钮优先使用 `lucide-react` 图标。

Agent State 的 assistant-ui 原生呈现规则：

- tool calls 和 tool results：显示在 assistant message 内，使用 `MessagePrimitive.GroupedParts` 将 `tool-call` 与必要的 reasoning/data part 分组。
- HITL 审批：显示为对应 tool-call 的 `requires-action` 状态，用户直接在消息中的 tool card 上 approve/edit/reject。
- todos/计划：优先由后端发出 `todos` data part；前端用 data UI 在对应 agent turn 内展示。如果短期只能读取 `values.todos`，也必须渲染到 thread 内的 assistant-ui data part 区域。
- subagents：子代理启动、执行、完成事件作为 standalone tool UI 或 data part，放在触发它的消息下方。
- MCP snapshot：作为 `mcp_snapshot` data part 或 composer/header 状态指示呈现，不做独立面板。
- run events：归入 reasoning/tool/data 分组，或使用 assistant-ui thread/composer 运行状态控件。
- running/queue/cancel：使用 assistant-ui composer、thread、queue 相关 primitives，不做额外状态栏体系。

移动端：

- 左侧 thread list 变抽屉或覆盖层。
- 主界面仍然只有 Thread + Composer。
- Agent State 仍在消息流、tool UI、data UI 内呈现，不增加底部状态面板或侧滑面板。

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
- 独立 `TaskBoard`、`SubagentPanel`、`ToolTimeline`、`RunEventsPanel`、`McpSnapshotPanel` 面板形态。
- 与旧 DOM/test id 强绑定的测试断言。

保留并迁移到 assistant-ui：

- 线程历史、新建、切换、删除、刷新。
- 模型选择。
- web/knowledge 能力开关。
- MCP 线程设置。
- 附件选择、校验、上传和消息 shape。
- markdown 渲染。
- tool card 和 tool-call 分组。
- HITL 审批。
- task board / todos。
- subagent 活动视图。
- run cancel/stop。
- 导出 Markdown。

不改：

- 本地 Deep Agents / LangGraph / LangChain 后端架构。
- `langgraph.json` 的 graph id。
- connectors、capabilities、conversation 等后端 API 的业务含义。
- 工作区中已有的未归属后端改动。

## 验证门槛

实现前 runtime 验证：

1. `useStreamRuntime` 能指定 `apiUrl`、`assistantId`、`threadId`、`onThreadId`。
2. 发送时能携带 `context` 和 `multitaskStrategy`。
3. 能读取 `messagesKey = "messages"`。
4. 能读取或接收 `todos`、`mcp_snapshot`、subagent/tool 事件，并以 assistant-ui part 形式渲染。
5. 能处理中断恢复。
6. 能支持或桥接 cancel/stop。

如果第 2、5、6 点无法满足，切换到 `@assistant-ui/react-langgraph`。

实现后验收：

1. `npm run build` 通过。
2. `npm test` 通过。
3. 更新 chat 相关测试，验证行为而不是旧 DOM。
4. 覆盖空状态 Base Demo 布局、发送消息、附件上传 shape、threadId 持久化、web/knowledge/MCP context、todos data part、tool-call UI、approval resume、cancel/stop。
5. 通过浏览器或 Playwright 检查桌面和移动布局，确保左侧线程栏、中间聊天区、composer 和消息内 tool/data UI 不重叠。
6. 确认没有独立右侧 Agent State 面板，也没有平行的自研聊天状态 UI。
7. 本地 LangGraph server 可连接，`assistantId: agent` 能发起一次 run。

## 风险和回退

风险：

- `@assistant-ui/react-langchain` 是较新的轻量 wrapper，官方说明它没有暴露所有 `react-langgraph` 能力。
- `subagents`、`toolCalls`、end-to-end cancellation 可能需要后端输出适配或 runtime 回退。
- 当前旧测试大量绑定旧 DOM，测试迁移成本较高。
- 当前工作区已有大量后端脏改动，前端重构必须避免混入。

回退：

- 如果只是 state 显示形态不足，优先修改后端输出 assistant-ui-compatible tool/data/message parts。
- 如果 `react-langchain` 无法表达 subgraph/namespaced events、tool metadata 或 cancellation，则安装并切换到官方 `@assistant-ui/react-langgraph`。
- 不回退到旧自研 UI，除非用户明确要求停止 assistant-ui 重构。

## 非目标

- 不重构后端 agent 架构。
- 不引入 assistant-ui Cloud。
- 不迁移为 AI SDK runtime。
- 不实现新的产品功能，只迁移并重构现有聊天功能。
- 不保留旧视觉风格；视觉以 assistant-ui Base Demo 为基准，并把 Agent State 收敛到 assistant-ui 的消息、工具、数据和运行状态模型中。
