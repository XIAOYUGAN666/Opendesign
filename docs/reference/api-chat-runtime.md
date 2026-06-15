# API Reference: Chat Runtime

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-15
Review Due: 2026-06-28
Scope: backend/frontend

当前 chat runtime 使用 LangGraph Agent Server 官方 API。前端通过 `@langchain/react useStream` 调用，不直接维护自研 HTTP stream client。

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

## Official stream

前端调用：

```ts
await stream.submit(
  {
    messages: [{ type: "human", content }],
    pending_attachments: pendingAttachments,
  },
  {
    multitaskStrategy: "enqueue",
    context: runtimeContext,
  },
);
```

Runtime context fields：

| Field | Type | Meaning |
| --- | --- | --- |
| `user_id` | string | 用户 id；后端 Store namespace 优先使用 Agent Server trusted identity |
| `project_id` | string | 项目 id；用于 `/project/` namespace |
| `model` | string | 可选模型 id |
| `web_search_enabled` | boolean | 是否暴露 web search |
| `dlubal_knowledge_enabled` | boolean | 是否暴露 Dlubal knowledge search |
| `enabled_mcp_servers` | string[] | 本次 run 启用的 MCP connector ids |
| `enabled_tool_groups` | string[] | 本次 run 启用的 canonical tool names 或 groups |
| `attachment_refs` | string[] | 本次 run 可见的 attachment ids |

Deep Agents values state：

后端自定义 values schema 是 `OpenDesignCoordinatorState`，它扩展官方 Deep Agents state，
但不重新定义 `todos`。

| Field | Source | Frontend use |
| --- | --- | --- |
| `todos` | Deep Agents built-in todo middleware | `TaskBoard` |
| `mcp_snapshot` | `RunScopedMcpToolsMiddleware` | `RunEventsPanel` |
| `pending_attachments` | submit input | attachment UI |
| `attachment_refs` | backend state | attachment rendering |

Subagents：

- `stream.subagents` is read directly by `subagentListFromStream(...)`.
- No custom OpenDesign subagent event protocol is used.

## Auxiliary API

Auxiliary routes are mounted through `langgraph.json` `http.app`.

### Health

```text
GET /health
```

### Attachment model capabilities

```text
GET /api/models/attachment-capabilities
```

This endpoint only tells the attachment UI which configured model ids can accept image/PDF/text
attachments. It is not a LangChain model catalog or model-selection API.

### Thread capabilities

```text
GET /api/threads/{thread_id}/capabilities
PUT /api/threads/{thread_id}/capabilities
```

Capability flags are submitted into run context on the next chat run.

### Thread MCP settings

```text
GET /api/threads/{thread_id}/mcp
PUT /api/threads/{thread_id}/mcp
```

Settings include connector enabled state and enabled tool names. The next run converts them into:

- `enabled_mcp_servers`
- `enabled_tool_groups`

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

```text
POST   /api/threads/{thread_id}/attachments
GET    /api/threads/{thread_id}/attachments
GET    /api/threads/{thread_id}/attachments/{attachment_id}
GET    /api/threads/{thread_id}/attachments/{attachment_id}/content
GET    /api/threads/{thread_id}/attachments/{attachment_id}/download
GET    /api/threads/{thread_id}/attachments/{attachment_id}/thumbnail
PATCH  /api/threads/{thread_id}/attachments/{attachment_id}
DELETE /api/threads/{thread_id}/attachments/{attachment_id}
DELETE /api/threads/{thread_id}/attachments
```

### Knowledge admin

```text
POST /api/admin/knowledge/sources/scan
POST /api/admin/knowledge/sources/import
GET  /api/admin/knowledge/sources
GET  /api/admin/knowledge/status
POST /api/admin/knowledge/index/rebuild
GET  /api/admin/knowledge/index-jobs
```

## HITL

High-risk tools use official LangGraph / LangChain interrupts configured through Deep Agents `interrupt_on`.

Frontend approval/resume must use official `@langchain/react` interrupt handling. Do not add custom approval events or custom stream channels.

## Smoke test

```powershell
npm run agent:dev
$env:OPENDESIGN_AGENT_E2E="1"
npx playwright test e2e/chat-runtime-e2e.spec.ts
```
