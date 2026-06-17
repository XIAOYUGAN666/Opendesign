# Web 前端架构

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-07-01
Scope: frontend

当前 Web 前端是 React + Vite 应用。聊天主链路已经切换为 assistant-ui runtime/primitives：`@assistant-ui/react-langchain` 的 `useStreamRuntime` 包装 `@langchain/react` `useStream`，继续连接本地 LangGraph Agent Server，不维护自研 streaming 协议。

## 入口

- React entry：[src/main.tsx](../../src/main.tsx)
- Chat feature：[src/features/chat/README.md](../../src/features/chat/README.md)
- Chat shell：[src/features/chat/ChatLayout.tsx](../../src/features/chat/ChatLayout.tsx)
- Admin feature：[src/features/admin](../../src/features/admin)
- Connectors feature：[src/features/connectors](../../src/features/connectors)

## Chat 数据流

```mermaid
sequenceDiagram
    participant User
    participant Composer as assistant-ui ComposerPrimitive
    participant Runtime as useStreamRuntime
    participant Stream as @langchain/react useStream
    participant AS as LangGraph Agent Server
    participant AUX as Auxiliary API

    User->>Composer: send message / add attachment / configure MCP
    Composer->>AUX: upload attachments via AttachmentAdapter
    Composer->>AUX: load/save MCP storage
    Composer->>Runtime: assistant-ui runtime action
    Runtime->>Stream: LangChain useStream options
    Stream->>AS: official LangGraph run stream
    AS-->>Stream: messages / values / subagents / tool calls / interrupts
    Stream-->>Runtime: runtime state
    Runtime-->>Composer: render Thread, Message, Composer and data/tool parts
```

## Runtime 层

`src/features/chat/ChatLayout.tsx` 只负责：

- 读取和保存当前 `threadId` 到 `localStorage`；
- 挂载 `OpenDesignRuntimeProvider`；
- 渲染 `OpenDesignChat`。

`src/features/chat/runtime/OpenDesignRuntimeProvider.tsx` 负责创建 assistant-ui runtime：

- `useStreamRuntime({ apiUrl: "http://127.0.0.1:2024", assistantId: "agent" })`
- `threadId` / `onThreadId`
- `messagesKey: "messages"`
- `adapters.attachments`
- `AssistantRuntimeProvider`

`src/features/chat/runtime/run-context.ts` 保留默认 run context / submit options helper；新增 per-run context 时应在 runtime 层扩展，不要把 submit orchestration 重新塞回 `ChatLayout.tsx`。

## UI 结构

当前聊天 UI 由 assistant-ui primitives 组合：

- `ui/OpenDesignChat.tsx`：组合 `ThreadSidebar`、主线程区域和 composer。
- `ui/Thread.tsx`：使用 `ThreadPrimitive.Root`、`Viewport`、`Messages`、`Empty`、`ScrollToBottom`。
- `ui/Message.tsx`：使用 `MessagePrimitive.Parts` 映射 markdown、tool calls 和 data parts。
- `ui/Composer.tsx`：使用 `ComposerPrimitive.Root`、`Input`、`AddAttachment`、`Attachments`、`Cancel`、`Send`。
- `assistant-ui/MarkdownText.tsx`：接入 `@assistant-ui/react-markdown`。
- `assistant-ui/ToolFallback.tsx`：渲染未注册的后端 tool call。
- `assistant-ui/DataParts.tsx`：把 Deep Agents / LangGraph state 渲染为 message-local data parts。

## Agent State

不再保留右侧 Agent State 面板。当前 Agent State 跟随 assistant-ui message parts 渲染：

- `todos` -> `features/data-parts/todos.tsx`
- `subagents` -> `features/data-parts/subagents.tsx`
- `mcp_snapshot` -> `features/data-parts/mcp-snapshot.tsx`

这保持了 assistant-ui 的 message-local 扩展方式，也避免前端维护第二套与 stream state 并行的自研 panel 状态。

## Attachments

附件由 assistant-ui `AttachmentAdapter` 接管：

- `features/attachments/OpenDesignAttachmentAdapter.ts`
- `features/attachments/api.ts`
- 后端 API：`POST /api/attachments`、`GET /api/attachments/{attachment_id}`、`DELETE /api/attachments/{attachment_id}`

发送流程：

1. `ComposerPrimitive.AddAttachment` 触发 adapter `add()`。
2. `add()` 将 `thread_id` 和文件上传到 `/api/attachments`。
3. 后端返回 `url` 与 `/attachments/{attachment_id}/{filename}` 虚拟路径。
4. adapter `send()` 生成 assistant-ui 官方 `image` / `file` message parts。
5. Agent 后端仍只能通过 `/attachments/...` 虚拟路径读取附件内容。

不要恢复旧 `useAttachmentDrafts`、`AttachmentStrip`、`pending_attachments` 作为前端主链路，或 `additional_kwargs.attachments`。

## MCP

MCP 配置入口位于 composer 内的 `assistant-ui/McpConfig.tsx`。

前端结构：

- `features/mcp/mcp-connectors.ts`：声明浏览器可见的 connector preset。
- `features/mcp/mcp-storage.ts`：把 assistant-ui MCP storage 持久化到 `/api/threads/{thread_id}/mcp/storage`。

后端结构：

- `/api/threads/{thread_id}/mcp/storage` 保存 assistant-ui storage 文档。
- `McpRuntimeService.langchain_mcp_client_config(thread_id)` 只读取 `connected: true` 的 server。
- `RunScopedMcpToolsMiddleware` 仍要求 run context 中的 `enabled_mcp_servers` 非空，并优先按 `thread_id` 通过 `load_tools_for_thread(...)` 加载 MCP tools。
- LangChain `MultiServerMCPClient` 负责实际工具发现与调用适配。

旧 `/api/threads/{thread_id}/mcp` settings API 仍可用于兼容和管理面，但聊天 UI 主入口不再是 `McpThreadDialog`，也不通过聊天内 `mcp_connect` 连接 server。

## Models 与 capabilities

当前 composer 内没有旧模型选择器。后端模型仍由 `DEFAULT_MODEL` 和可选 run context `model` 控制；前端不通过 `/api/models` 拉取模型 catalog。

线程 capabilities API 仍存在：

```text
GET /api/threads/{thread_id}/capabilities
PUT /api/threads/{thread_id}/capabilities
```

新增 capability UI 时应作为 assistant-ui runtime 上下文扩展实现，不恢复旧自研 chat submit flow。

## 已移除的旧前端概念

- 自研 SSE event parser。
- `src/features/chat/lib/deepAgentStream.ts` normalization 层。
- 右侧 `TaskBoard` / `RunEventsPanel` / `ToolTimeline` 作为当前主线。
- `McpThreadDialog`。
- `useAttachmentDrafts` / `AttachmentStrip`。
- 旧 `agent_tasks` / team activity / custom todo protocol 作为当前主线。
- 通过 `mcp_connect` 在对话内连接 MCP server 的主流程。
- 旧 StateGraph 特定节点事件 UI。

## 验证

```powershell
npm test
npm run build
```

涉及真实 Agent Server 流式协议时再运行：

```powershell
$env:OPENDESIGN_AGENT_E2E="1"
npx playwright test e2e/chat-runtime-e2e.spec.ts
```
