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
- assistant-ui 官方 Chain of Thought、Tool Rendering、Data UI、Thread List、Runtime、MCP、User-managed MCP、File Attachments、Custom attachment uploads 文档。
- LangChain 官方 `@langchain/react useStream`、Deep Agents frontend、Deep Agents MCP tools、Deep Agents virtual filesystem、LangChain MCP adapters、LangChain multimodal messages、HITL、message queues、join/rejoin 文档。
- 本地 `src/features/chat` 旧实现、`src/features/connectors`、`package.json`、`langgraph.json`、后端 coordinator/context/middleware/modeling/tools/connectors 代码。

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
10. MCP 线程设置和附件选择的前后端逻辑一并重构，不保留旧 `McpThreadDialog`、前端附件草稿/XHR 上传框架、`additional_kwargs.attachments` 私有消息协议。
11. MCP 前端配置使用 assistant-ui MCP primitives/resource；MCP 后端工具加载使用 LangChain `langchain-mcp-adapters`，工具执行仍发生在 Deep Agents / LangGraph 后端。
12. 附件前端使用 assistant-ui `AttachmentAdapter`；后端只承担上传存储、metadata、Deep Agents 虚拟文件系统注册和 LangChain multimodal content block 适配。
13. 文档和后续计划使用中文。

## 架构边界

新前端分为三层：

1. assistant-ui runtime 层：负责 `AssistantRuntimeProvider`、`useStreamRuntime`、threadId、消息提交、运行中状态和基础 chat runtime。
2. OpenDesign 业务适配层：负责 run context、assistant-ui MCP storage/context bridge、assistant-ui AttachmentAdapter 后端适配、web/knowledge 能力、模型选择、Deep Agents 状态到 assistant-ui message/tool/data parts 的转换。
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
- MCP 配置 UI、MCP storage、MCP 连接状态、附件 add/send/remove 生命周期必须走 assistant-ui 官方扩展点。
- MCP 工具发现和执行必须走 LangChain MCP adapters，不再维护一套自研 MCP tool 调用框架。
- 附件进入后端后必须变成 LangChain 标准 multimodal content blocks，并可注册为 Deep Agents 虚拟文件系统路径。
- 这些能力不能再以独立右侧状态面板承载，而要进入 assistant-ui 的消息、工具调用、数据部件、composer 或 thread 状态模型。
- 旧 DOM 和旧 test id 不是兼容目标；兼容目标是用户行为、后端协议和 assistant-ui 原生扩展方式。

## 后端适配边界

允许修改后端输出形态，用来更好适配 assistant-ui：

- 将 `todos`、`mcp_snapshot`、subagent 进度、工具运行事件转换为 assistant-ui 可渲染的 tool-call part 或 data part。
- 在 LangGraph / Deep Agents 流中补充前端可稳定消费的命名数据事件，例如 `todos`、`mcp_snapshot`、`subagent_event`、`run_event`。
- 调整 message metadata，让工具结果、审批目标能被 assistant-ui renderer 稳定识别。
- 重建 MCP 后端适配层：从 assistant-ui MCP storage/context bridge 读取线程内启用的 MCP server，使用 `langchain_mcp_adapters.client.MultiServerMCPClient` 加载工具，再通过 Deep Agents middleware 注入。
- 重建附件后端适配层：提供 assistant-ui `AttachmentAdapter` 可调用的上传/删除/metadata API，把完成的附件转换为 LangChain multimodal content block，并写入或映射到 Deep Agents 虚拟文件系统路径。
- 修正前端发送 payload，把旧 `config.configurable` 迁移到后端 `context_schema` 能读取的 `context`。

禁止修改的边界：

- 不替换 Deep Agents 顶层 harness。
- 不绕开 LangGraph 线程、运行、stream 协议层。
- 不把 LangChain 模型、工具、middleware 基础层改成另一套框架。
- 不为了 UI 方便新建一套并行聊天后端协议。
- 不让浏览器直接执行需要后端权限、密钥或本地进程访问的 MCP 工具。
- 不把上传文件暴露成任意宿主文件路径；Deep Agents 只能通过受控虚拟路径读取。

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
    McpConfig.tsx
    MessageActions.tsx

  features/
    approvals/
    attachments/
      OpenDesignAttachmentAdapter.ts
    capabilities/
    mcp/
      mcp-storage.ts
      mcp-connectors.ts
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
- `features/mcp/` 只放 assistant-ui MCP resource/storage 的适配代码，不放自研 MCP 弹窗或工具勾选 UI。
- `features/attachments/` 只放 assistant-ui `AttachmentAdapter` 和必要的上传 API client，不放自研附件草稿状态机。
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
| 附件上传 | `features/attachments/OpenDesignAttachmentAdapter.ts` | assistant-ui `AttachmentAdapter` + `ComposerPrimitive.Attachments` |
| MCP 线程配置 | `features/mcp/` + `assistant-ui/McpConfig.tsx` | `@assistant-ui/react-mcp` 的 `McpManagerResource`、`McpConfigDialog` 或 primitives |
| 模型选择 | `features/model-selector/` | Composer/header 内的 assistant-ui 控件，输出到 `OpenDesignRunContext.model` |
| web/knowledge 开关 | `features/capabilities/` | Composer/header 内的 assistant-ui 控件，发送时写入 run context |

## 运行时协议

`OpenDesignRuntimeProvider` 负责创建 assistant-ui runtime，并保存 thread 相关状态：

- `apiUrl` 指向本地 LangGraph Agent Server。
- `assistantId` 对应 `langgraph.json` 中的 `agent`。
- `threadId` 继续持久化到 localStorage，用于 join/rejoin。
- `messagesKey` 使用默认 `"messages"`。

发送消息流程：

1. Composer 收到 assistant-ui 用户消息。
2. assistant-ui runtime 在发送前调用 `AttachmentAdapter.send()`，把 composer 中的附件变为完成态 content parts。
3. 前端构造后端能读取的 LangChain 标准 human message：
   - 无附件时：`{ type: "human", content }`。
   - 有附件时：`content` 使用标准 multimodal blocks，例如 `{ type: "image", url/base64 }` 或 `{ type: "file", url/base64, mime_type, filename }`，同时用 `extras` 标记受控的 Deep Agents 虚拟文件路径。
4. MCP 启用状态不再从旧弹窗读取。发送前从 assistant-ui MCP storage/context bridge 或后端线程 storage 解析当前 thread 的 connected server ids，写入 run `context` 或由后端根据 thread id 解析。
5. 调用 LangGraph run submit，并保留 `multitaskStrategy: "enqueue"`。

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
    enabled_mcp_servers
  }
}
```

原因是本地后端 `create_deep_agent(... context_schema=OpenDesignRunContext)`，且中间件读取的是 `request.runtime.context`。

`enabled_tool_groups` 保留为短期后端兼容字段，但不再由前端 MCP UI 直接编辑。第一版如果仍需要 RFEM read/write profile，必须由后端 connector manifest 映射为 MCP server config 的 `allowedTools` / `disabledTools` 或等价的后端过滤策略；前端只表达 server 连接、认证和 profile 选择，不表达任意 tool group 勾选框。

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

## MCP 官方化方案

前端 MCP：

- 删除 `src/features/chat/components/McpThreadDialog.tsx` 和 chat 内所有自研 MCP 线程设置 UI。
- 安装并使用 `@assistant-ui/react-mcp`。
- 在 assistant-ui provider 内通过 `useAui({ mcp: McpManagerResource({ connectors, storage }) })` 挂载 MCP scope。
- UI 优先使用 assistant-ui registry 的 `McpConfigDialog`；如需匹配本项目视觉，只组合 `McpManagerPrimitive`、`McpServerPrimitive`、`McpAddFormPrimitive`，不重建一套业务状态机。
- `storage` 使用 `McpCustomStorage`，由后端保存 thread-scoped custom servers、auth state 和连接所需记录；连接生命周期交给 `McpManagerResource`。默认 `McpLocalStorage()` 只能作为本地原型，不作为正式实现。
- MCP 连接状态在 header/composer 以 assistant-ui 控件呈现，不再作为右侧面板或独立全局状态 UI。

后端 MCP：

- 保留 `langchain-mcp-adapters`，并以 `MultiServerMCPClient` 作为唯一 MCP tool discovery / invocation 入口。
- 删除或停用 agent 可调用的 `mcp_connect` / `mcp_list_servers` 控制工具。MCP server 是否连接由用户通过 assistant-ui MCP UI 决定，不让模型自己改变连接状态。
- 将现有 `backend/app/modules/connectors` 从“自研 MCP runtime UI 后端”收敛为三类职责：
  1. connector preset 声明：内置 RFEM、remote HTTP 等 server 的名称、URL、transport、auth 方式。
  2. MCP storage backend：实现 assistant-ui `McpCustomStorage` 所需的 custom server 和 auth state load/save。
  3. LangChain adapter config builder：把 connected server records 转换为 `MultiServerMCPClient` 支持的 server config。
- `RunScopedMcpToolsMiddleware` 继续是 Deep Agents / LangChain middleware，但职责变窄：按当前 thread 的 MCP storage 读取已连接 server，加载 tools，并注入到 model request。它不再消费前端 tool group 勾选状态。
- 工具命名优先使用官方 server-name prefix 约定。若为避免冲突仍需 `mcp__server__tool` 兼容旧测试和旧消息，必须集中在一个名称转换 adapter 中，不能散落到 UI 和工具 renderer。
- 高风险工具控制放在 LangChain / Deep Agents HITL：通过 MCP tool metadata、manifest 风险声明或 `allowedTools` / `disabledTools` 生成中断策略，而不是让前端自研 per-tool 审批或 per-tool 开关。

RFEM 和本地进程：

- RFEM MCP server 本身可以继续留在 `backend/app/integrations/dlubal/rfem_mcp_server`，它是 MCP server 实现，不属于 chat UI 自研框架。
- 启停 RFEM 本地 MCP server、密钥写入、日志查看仍是后端业务能力，但 chat 内不再使用旧 connector 页面式交互。chat 只通过 assistant-ui MCP 配置入口连接它。
- 如果 RFEM profile 仍是产品必需能力，第一版只支持粗粒度 profile，例如 `read_only` / `advanced`。后端把 profile 转换为官方 MCP tool filtering 配置或集中后端过滤；前端不展示任意工具列表勾选。

## 附件官方化方案

前端附件：

- 删除 `src/features/chat/extensions/attachments/useAttachmentDrafts.ts`、自研 `AttachmentStrip`、自研 XHR 上传和旧 `AttachmentRecord` UI 状态。
- 使用 assistant-ui `ComposerPrimitive.AddAttachment`、`ComposerPrimitive.Attachments`、`MessagePrimitive.Attachments`。
- 在 runtime adapters 中注册 `OpenDesignAttachmentAdapter`：
  - `accept` 定义支持的 MIME / 扩展名。
  - `add()` 做前端轻量校验并调用后端上传 API；返回 `running` / `requires-action` / `incomplete` 状态。
  - `send()` 把上传结果转换成 assistant-ui `CompleteAttachment` content parts。
  - `remove()` 调用后端删除未发送附件；已发送消息不可变，只允许隐藏或引用失效。
- 附件错误通过 assistant-ui `composer.attachmentAddError` 事件展示，不保留自研 validation error 状态机。

后端附件：

- 新建或重建 `backend/app/modules/attachments`，只承担上传存储和 metadata，不承担 chat composer 状态。
- API 形态服务于 `AttachmentAdapter`：
  - `POST /api/attachments` 或 `POST /api/threads/{thread_id}/attachments`：接收 multipart 文件，校验大小和类型，返回稳定 `attachment_id`、`url` 或可读取引用、`mime_type`、`filename`、`size_bytes`。
  - `DELETE /api/attachments/{attachment_id}`：删除未发送附件或标记失效。
  - `GET /api/attachments/{attachment_id}`：仅在需要预览或模型读取 URL 时提供受控访问。
- 对大文件或生产部署，后端可以切换到预签名 URL 模式；前端 `AttachmentAdapter` 的接口不变。
- 上传完成后，后端必须能把附件映射成两种消费形态：
  1. LangChain multimodal message content block：`image`、`file` 等标准块，供支持多模态的模型直接消费。
  2. Deep Agents 虚拟文件系统路径：例如 `/attachments/{attachment_id}/{filename}`，供 `read_file` 在 agent 运行中读取。
- Deep Agents backend 不能直接暴露宿主磁盘真实路径。附件路径必须通过 `StateBackend` / `StoreBackend` / 自定义受控 backend 映射，遵守当前 `CompositeBackend` 的隔离思路。
- 旧 `additional_kwargs.attachments` 只作为读取历史消息的兼容解析，不再用于新消息发送。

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
npm install @assistant-ui/react @assistant-ui/react-langchain @assistant-ui/react-markdown @assistant-ui/react-mcp @assistant-ui/store @langchain/langgraph-sdk
```

已有依赖：

- `@langchain/react`
- `@langchain/core`
- `lucide-react`
- React 18

后端已有依赖应继续使用：

- `deepagents`
- `langgraph`
- `langchain`
- `langchain-mcp-adapters`
- `mcp`

禁止安装：

- `@assistant-ui/styles`
- `@assistant-ui/react-ui`

这两个包在 assistant-ui setup 文档中已标记为废弃。

`@assistant-ui/react-langgraph` 暂不安装；只有 runtime 验证失败时再作为官方回退方案加入。

不安装 `@ai-sdk/mcp` 或 AI SDK runtime；本项目 MCP tool discovery / invocation 的正式路径是 LangChain MCP adapters + Deep Agents middleware。

## 删除和保留范围

删除：

- `src/features/chat` 内旧自研聊天 UI 结构。
- 旧的 `ChatShell`、`ConversationPane`、`Composer`、`ThreadSidebar` 大状态组件形态。
- 独立 `TaskBoard`、`SubagentPanel`、`ToolTimeline`、`RunEventsPanel`、`McpSnapshotPanel` 面板形态。
- `McpThreadDialog` 和 chat 内自研 MCP 线程设置状态机。
- `extensions/attachments` 中的自研附件草稿、XHR 上传、`AttachmentStrip` 和新消息发送时的 `additional_kwargs.attachments` 协议。
- 前端任意 tool group 勾选 UI；RFEM profile 只能通过后端 manifest 映射为官方 MCP filtering 或后端集中过滤。
- agent 可调用的 `mcp_connect` / `mcp_list_servers` 控制工具，除非后续发现有 chat 之外的明确业务入口需要保留。
- 与旧 DOM/test id 强绑定的测试断言。

保留并迁移到 assistant-ui：

- 线程历史、新建、切换、删除、刷新。
- 模型选择。
- web/knowledge 能力开关。
- MCP 线程设置：迁移为 `@assistant-ui/react-mcp` resource、primitives 和 `McpCustomStorage`。
- 附件选择、校验、上传和消息 shape：迁移为 assistant-ui `AttachmentAdapter`、composer attachments、LangChain multimodal blocks 和 Deep Agents 虚拟文件路径。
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
- connectors、capabilities、conversation 等后端 API 的业务含义；但 chat-facing MCP 和附件 API 形态可以重建为 assistant-ui storage/adapter 友好的接口。
- 工作区中已有的未归属后端改动。

## 验证门槛

实现前 runtime 验证：

1. `useStreamRuntime` 能指定 `apiUrl`、`assistantId`、`threadId`、`onThreadId`。
2. 发送时能携带 `context` 和 `multitaskStrategy`。
3. 能读取 `messagesKey = "messages"`。
4. 能读取或接收 `todos`、`mcp_snapshot`、subagent/tool 事件，并以 assistant-ui part 形式渲染。
5. 能处理中断恢复。
6. 能支持或桥接 cancel/stop。
7. 能注册 assistant-ui `AttachmentAdapter`，并在发送前拿到完成态 attachments。
8. 能在 provider 层挂载 `@assistant-ui/react-mcp` resource，并通过 `McpCustomStorage` 和后端线程设置同步。

如果第 2、5、6 点无法满足，切换到 `@assistant-ui/react-langgraph`。

实现后验收：

1. `npm run build` 通过。
2. `npm test` 通过。
3. 更新 chat 相关测试，验证行为而不是旧 DOM。
4. 覆盖空状态 Base Demo 布局、发送消息、AttachmentAdapter add/send/remove、threadId 持久化、web/knowledge/MCP context、todos data part、tool-call UI、approval resume、cancel/stop。
5. 通过浏览器或 Playwright 检查桌面和移动布局，确保左侧线程栏、中间聊天区、composer 和消息内 tool/data UI 不重叠。
6. 确认没有独立右侧 Agent State 面板，也没有平行的自研聊天状态 UI。
7. 本地 LangGraph server 可连接，`assistantId: agent` 能发起一次 run。
8. MCP storage 测试覆盖 connector preset、custom server、auth state、thread-scoped connected server 读取。
9. 后端 MCP 测试覆盖 connected servers -> `MultiServerMCPClient` config -> Deep Agents tools injection。
10. 附件后端测试覆盖上传校验、删除、metadata、LangChain multimodal block 转换和 Deep Agents 虚拟路径映射。
11. 搜索确认新代码不再依赖 `McpThreadDialog`、`useAttachmentDrafts`、`additional_kwargs.attachments` 新发送路径或旧右侧 Agent State panel。

## 风险和回退

风险：

- `@assistant-ui/react-langchain` 是较新的轻量 wrapper，官方说明它没有暴露所有 `react-langgraph` 能力。
- `subagents`、`toolCalls`、end-to-end cancellation 可能需要后端输出适配或 runtime 回退。
- `@assistant-ui/react-mcp` 会把已连接 MCP 工具注册成 frontend tools；本项目不能把需要后端权限、密钥或本地进程的工具交给浏览器执行，必须把它作为配置和 storage UI 入口，并由后端 LangChain MCP adapters 执行。
- `@assistant-ui/react-mcp` 当前官方范围不覆盖 MCP resources/prompts/sampling、持久化的 per-tool enable/disable 和 per-tool consent prompts；RFEM 细粒度权限必须先落到后端 profile / filtering / HITL。
- 附件同时要满足模型多模态读取和 Deep Agents 文件系统读取，URL、base64、虚拟路径、权限和生命周期需要统一，否则容易产生不可读或越权文件引用。
- RFEM 本地进程和 stdio MCP server 不能当作浏览器直连能力；生产路径必须由后端控制进程、密钥和日志。
- 当前旧测试大量绑定旧 DOM，测试迁移成本较高。
- 当前工作区已有大量后端脏改动，前端重构必须避免混入。

回退：

- 如果只是 state 显示形态不足，优先修改后端输出 assistant-ui-compatible tool/data/message parts。
- 如果 `react-langchain` 无法表达 subgraph/namespaced events、tool metadata 或 cancellation，则安装并切换到官方 `@assistant-ui/react-langgraph`。
- 如果 `react-mcp` 的自动 frontend tool 注册与本项目 backend-authoritative 执行冲突，仍保留 `McpManagerResource` / primitives / `McpCustomStorage` 作为配置 UI，禁止浏览器执行后端权限工具，并由发送上下文或 thread storage 驱动后端 tool injection。
- 如果 attachment metadata 无法经 `useStreamRuntime` 直接进入后端，优先通过上传后端记录 + run context attachment ids 解析；仍失败时再把 runtime 回退到官方 `react-langgraph`。
- 不回退到旧自研 UI，除非用户明确要求停止 assistant-ui 重构。

## 非目标

- 不重构后端 agent 架构。
- 不引入 assistant-ui Cloud。
- 不迁移为 AI SDK runtime。
- 不实现浏览器侧的后端权限 MCP tool 执行。
- 不实现 MCP resources、prompts、sampling 或逐工具同意弹窗；第一版只做 server 连接、认证、后端工具注入和 HITL 风险控制。
- 不实现新的产品功能，只迁移并重构现有聊天功能。
- 不保留旧视觉风格；视觉以 assistant-ui Base Demo 为基准，并把 Agent State 收敛到 assistant-ui 的消息、工具、数据和运行状态模型中。
