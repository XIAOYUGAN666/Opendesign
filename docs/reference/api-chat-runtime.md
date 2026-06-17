# API Reference: Chat Runtime

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-07-01
Scope: backend/frontend

当前 chat runtime 使用 LangGraph Agent Server 官方 API。前端通过 `@assistant-ui/react-langchain` 的 `useStreamRuntime` 接入，底层由该 adapter 包装 `@langchain/react` `useStream`；项目不维护自研 HTTP stream client。

## Agent Server

默认开发地址：

```text
http://127.0.0.1:2024
```

Graph id：

```text
agent
```

启动：

```powershell
npm run agent:dev
```

健康检查：

```powershell
npm run agent:check
```

## Frontend runtime

当前前端 runtime 入口：

```ts
const runtime = useStreamRuntime({
  apiUrl: "http://127.0.0.1:2024",
  assistantId: "agent",
  threadId,
  onThreadId,
  messagesKey: "messages",
  adapters: {
    attachments,
  },
});
```

assistant-ui 负责 Thread、Message、Composer、Attachments、tool fallback 和 data parts 渲染。LangGraph stream 仍是官方 messages / values / tool calls / interrupts 投影。

## Runtime context

后端 `OpenDesignRunContext` 支持以下字段。不是每个字段都由当前默认 UI 显式提交；新增 UI 控件时应通过 assistant-ui runtime 层扩展，不要恢复旧 `ChatLayout.submitMessage()` 编排。

| Field | Type | Meaning |
| --- | --- | --- |
| `user_id` | string | 用户 id；后端 Store namespace 优先使用 Agent Server trusted identity |
| `organization_id` | string | 组织 id |
| `workspace_id` | string | 工作区 id |
| `project_id` | string | 项目 id；用于 `/project/` namespace |
| `thread_id` | string | 当前 LangGraph thread；用于 thread-scoped MCP storage |
| `permissions` | string[] | 当前用户权限 |
| `model` | string | 可选模型 id |
| `web_search_enabled` | boolean | 是否暴露 web search |
| `knowledge_enabled` | boolean | 是否暴露知识库检索 |
| `enabled_mcp_servers` | string[] | 本次 run 启用的 MCP connector ids |
| `enabled_tool_groups` | string[] | 可选 canonical tool names 或 groups allowlist |

## Stream state

后端自定义 values schema 是 `OpenDesignCoordinatorState`，它扩展官方 Deep Agents state，但不重新定义 `todos`。

| Stream projection | Source | Frontend rendering |
| --- | --- | --- |
| `messages` | LangGraph / LangChain messages | assistant-ui `ThreadPrimitive` / `MessagePrimitive` |
| `values.todos` | Deep Agents built-in todo middleware | assistant-ui data part `todos` |
| `values.mcp_snapshot` | `RunScopedMcpToolsMiddleware` | assistant-ui data part `mcp_snapshot` |
| `subagents` | Deep Agents subagent activity | assistant-ui data part `subagents` |
| tool calls | LangChain tool call lifecycle | assistant-ui tool fallback |
| interrupts | LangGraph / LangChain HITL | assistant-ui LangChain runtime interrupt handling |

No custom OpenDesign subagent event protocol is used.

## Auxiliary API

Auxiliary routes are mounted through `langgraph.json` `http.app`.

### Health

```text
GET /health
```

### Thread capabilities

```text
GET /api/threads/{thread_id}/capabilities
PUT /api/threads/{thread_id}/capabilities
```

Capability flags can be submitted into run context by future assistant-ui runtime extensions.

### assistant-ui MCP storage

```text
GET /api/threads/{thread_id}/mcp/storage
PUT /api/threads/{thread_id}/mcp/storage
```

Storage document shape:

```json
{
  "servers": [
    {
      "id": "rfem",
      "name": "RFEM",
      "transport": "http",
      "url": "http://127.0.0.1:8100/mcp",
      "auth": { "type": "none" },
      "profile": "read_only",
      "connected": true
    }
  ]
}
```

Only `connected: true` servers are converted into LangChain `MultiServerMCPClient` config for the current thread. Dynamic tool exposure still requires the run context to include the matching server id in `enabled_mcp_servers`; `enabled_tool_groups` is an optional narrower allowlist.

### Compatibility MCP settings

```text
GET /api/threads/{thread_id}/mcp
PUT /api/threads/{thread_id}/mcp
```

These endpoints are retained for compatibility and management surfaces. The current chat composer uses assistant-ui MCP storage instead of the old `McpThreadDialog`.

### MCP connectors

```text
GET  /api/mcp/connectors
GET  /api/mcp/connectors/{connector_id}
POST /api/mcp/connectors/{connector_id}/secrets
POST /api/mcp/connectors/{connector_id}/start
POST /api/mcp/connectors/{connector_id}/stop
POST /api/mcp/connectors/{connector_id}/restart
POST /api/mcp/connectors/{connector_id}/discover
GET  /api/mcp/connectors/{connector_id}/capabilities
GET  /api/mcp/connectors/{connector_id}/logs
```

### Attachments

assistant-ui `AttachmentAdapter` uses these routes:

```text
POST   /api/attachments
GET    /api/attachments/{attachment_id}
DELETE /api/attachments/{attachment_id}
```

Upload request is `multipart/form-data` with:

| Field | Meaning |
| --- | --- |
| `thread_id` | Current thread id |
| `file` | Uploaded file |

Upload response includes `attachment_id`, browser-readable `url`, and agent-only `virtual_path`. The adapter converts uploaded files into assistant-ui `image` / `file` message parts; do not send `additional_kwargs.attachments`.

### Knowledge admin

```text
GET  /api/admin/knowledge/sources
GET  /api/admin/knowledge/status
GET  /api/admin/knowledge/jobs
GET  /api/admin/knowledge/logs
GET  /api/admin/knowledge/config
PUT  /api/admin/knowledge/config
POST /api/admin/knowledge/files/upload
POST /api/admin/knowledge/files/import-paths
POST /api/admin/knowledge/directories
POST /api/admin/knowledge/urls
POST /api/admin/knowledge/sources/{source_id}/parse
POST /api/admin/knowledge/retrieval-test
GET  /api/admin/knowledge/sources/{source_id}/chunks
POST /api/admin/knowledge/sources/{source_id}/toggle
DELETE /api/admin/knowledge/sources/{source_id}
```

## HITL

High-risk tools use official LangGraph / LangChain interrupts configured through Deep Agents `interrupt_on`.

Frontend approval/resume must use assistant-ui LangChain runtime interrupt support, which delegates to official `@langchain/react` behavior. Do not add custom approval events or custom stream channels.

## Smoke test

```powershell
npm run agent:dev
$env:OPENDESIGN_AGENT_E2E="1"
npx playwright test e2e/chat-runtime-e2e.spec.ts
```
