# LangGraph Agent Server 与辅助 API 参考

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-01
Review Due: 2026-06-15
Scope: backend

当前聊天运行时 API 是 LangGraph Agent Server v2 event streaming；本项目还通过 `langgraph.json` `http.app` 挂载 [backend/main.py](../../backend/main.py) 作为稳定入口，并由 [backend/app/api/app.py](../../backend/app/api/app.py) 注册本机辅助管理 API routers。本文保留原入口文件名以维持链接稳定。

## 1. 本地入口

- Agent Server：`http://127.0.0.1:2024`
- API 文档：`http://127.0.0.1:2024/docs`
- OpenAPI：`http://127.0.0.1:2024/openapi.json`
- Graph ID / Assistant ID：`agent`
- 聊天前端：`http://127.0.0.1:1420/`
- 管理入口：`http://127.0.0.1:1420/admin`

`/docs` 是 Agent Server + auxiliary API 自动生成的文档页，不是聊天前端。

## 2. Chat v2 Event Streaming

前端通过 `@langchain/react` v1 `useStream` 使用以下接口。

### 2.1 命令接口

- 方法：POST
- 路径：`/threads/{thread_id}/commands`
- 用途：启动 run、响应 interrupt 等。
- 前端来源：`stream.submit(...)`、`stream.respond(...)`

### 2.2 事件流接口

- 方法：POST
- 路径：`/threads/{thread_id}/stream/events`
- 响应类型：`text/event-stream`
- 当前 transport：SSE

常见 SDK 投影：

- `stream.messages`
- `stream.toolCalls`
- `stream.interrupt` / `stream.interrupts`
- `stream.isLoading`
- `stream.error`

### 2.3 Thread 与 State

常用调试接口：

- `POST /threads`
- `GET /threads/{thread_id}/state`
- `GET /threads/{thread_id}/history`

本地图状态使用 SQLite checkpoint，默认文件为 `.langgraph_api/opendesign-checkpoints.sqlite`。长期记忆使用 SQLite Store，默认文件为 `.langgraph_api/opendesign-memory.sqlite`。Persistent Task System 使用独立 SQLite 文件，默认 `.langgraph_api/opendesign-tasks.sqlite`。如果 Agent Server thread 元数据被清理，浏览器 localStorage 中的旧 `thread_id` 可能失效，前端会在 404/not found 后清理本地 thread id。

## 3. Chat 输入 State

`ChatLayout` 提交给 graph 的主要字段：

```json
{
  "messages": [{ "type": "human", "content": "..." }],
  "web_search_enabled": false,
  "dlubal_knowledge_enabled": false,
  "rfem_mcp_enabled": false,
  "agent_todos": [],
  "background_tasks": [],
  "team_members": [],
  "team_messages": [],
  "team_protocols": []
}
```

提交 options：

```json
{
  "multitaskStrategy": "enqueue",
  "context": { "user_id": "local-user" }
}
```

`context.user_id` 用于后端长期记忆命名空间。

`agent_todos` 通常由后端 `todo_write` 工具通过 graph state 更新产生，前端提交新消息时不需要手动构造。它的元素形态为：

```json
{
  "content": "Implement planning tool",
  "status": "in_progress"
}
```

`agent_tasks` 通常由后端 `task_create`、`task_claim`、`task_complete` 等 Persistent Task System 工具通过 graph state 更新产生，前端提交新消息时不需要手动构造。任务的持久事实来源是 SQLite `agent_tasks` 表，graph state 只保存最新快照。

`background_tasks` 通常由后端后台任务 runtime 更新，前端提交新消息时不需要手动构造。当前只有 `task` 工具支持 `run_in_background=true`，后台任务状态包括 `running`、`completed`、`failed`。完成通知会进入模型系统提示词中的 `background_notifications` section，不会作为用户消息显示。

`team_members`、`team_messages` 和 `team_protocols` 通常由后端 Agent Teams runtime 更新，前端提交新消息时不需要手动构造。`team_spawn_teammate` 注册队友并启动协议 idle mailbox loop，`team_send_message` 写入队友 inbox，`team_check_inbox` 或 graph 入口节点消费 Lead inbox。队友消息会进入模型系统提示词中的 `team_notifications` section，不会作为用户消息显示。`team_request_shutdown`、`team_request_plan`、`team_review_plan` 和 `team_review_permission` 维护 request-response 协议状态，协议快照进入 `team_protocols`，并作为独立系统提示词 section 注入。

## 4. RFEM HITL Interrupt

RFEM 高风险工具会触发 LangGraph `interrupt()`，前端通过 `stream.respond(...)` 恢复：

interrupt value 形态：

```json
{
  "kind": "rfem_tool_approval",
  "tool_name": "rfem_create_member_load",
  "risk_level": "high",
  "args": {},
  "message": "RFEM 高风险工具调用需要用户确认。",
  "allowed_decisions": ["approve", "edit", "reject"]
}
```

当前前端支持：

```json
{ "type": "approve" }
```

或：

```json
{ "type": "reject" }
```

或：

```json
{
  "type": "edit",
  "args": { "member_id": 8, "force": 12.5 }
}
```

后端通过 `ToolNode.awrap_tool_call` 上的 pre-tool hook 处理 RFEM 审批；`edit` 会更新本次 tool call args 后再执行原始工具，并把最终参数写入 `tool_audit_logs`。

## 5. Auxiliary API

这些接口由 [backend/app/api/routers](../../backend/app/api/routers) 提供，经 [backend/main.py](../../backend/main.py) 挂载在同一个 Agent Server 上。

### 5.1 Health

- `GET /health`
- 返回：`{"status": "ok"}`

### 5.2 Knowledge Admin

- `POST /api/admin/knowledge/sources/scan`
  - 扫描 `DLUBAL_KNOWLEDGE_ROOT` 下的 PDF 和 `.txt` URL 清单。
- `POST /api/admin/knowledge/sources/import`
  - body：`{"sources": ["..."], "category": "用户提供"}`
  - 支持 PDF 路径、目录、URL、`.txt` 链接清单。
- `GET /api/admin/knowledge/sources`
  - 返回已登记知识来源。
- `GET /api/admin/knowledge/status`
  - 返回 `ready`、`no_sources`、`no_index`、`indexing`、`stale`、`failed` 等状态。
- `POST /api/admin/knowledge/index/rebuild`
  - 创建后台索引任务。
- `GET /api/admin/knowledge/index-jobs`
  - 返回最近 50 个索引任务。

### 5.3 MCP Admin

- `GET /api/admin/mcp/rfem`
  - 返回 RFEM MCP 默认诊断配置。
- `POST /api/admin/mcp/rfem/test`
  - 对 `RFEM_MCP_URL` 做轻量 HTTP 探测。
- `GET /api/admin/mcp/tools`
  - 返回当前默认工具策略示例。
- `GET /api/admin/mcp/audit`
  - 返回 `tool_audit_logs` 最近 100 条，包含 `thread_id`、`run_id`、server、tool、decision 与最终参数 JSON。

### 5.4 Thread Capabilities

- `GET /api/threads/{thread_id}/capabilities`
- `PUT /api/threads/{thread_id}/capabilities`

body：

```json
{
  "web_search_enabled": true,
  "dlubal_knowledge_enabled": false,
  "rfem_mcp_enabled": false
}
```

这些 flags 会影响后端 Tool Registry selector：

- `web_search_enabled`：允许 web search 工具，但仍需本轮消息有 web/search/latest/source intent。
- `dlubal_knowledge_enabled`：允许 Dlubal RAG 分支，但仍需 Dlubal/RFEM/RSTAB intent。
- `rfem_mcp_enabled`：允许 RFEM MCP 工具，并对高风险工具触发审批。

## 6. 已废弃接口

以下接口不再作为当前主链路：

- `POST /api/v1/chat/sessions`
- `POST /api/v1/chat/sessions/{thread_id}/runs`
- `GET /api/v1/chat/sessions/{thread_id}/runs/{run_id}`
- `POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry`
- `POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/cancel`
- `WS /ws/v1/chat/threads/{thread_id}`
- `POST /api/agent/*`
- `WS /ws/agent/*`
- `/threads/{thread_id}/runs/stream`

## 7. 常见错误

- 404 `/stream/events` 或 `/commands`：后端不是当前 v2 stack，或未设置 `FF_V2_EVENT_STREAMING=true`。
- 404 `/threads/{thread_id}/state`：旧 thread 已失效，清理 localStorage 后新建会话。
- `UnicodeDecodeError: 'gbk' codec can't decode ...`：Windows 启动 Agent Server 时缺少 `PYTHONUTF8=1`。
- pip 依赖冲突：不要安装 `langgraph-cli[inmem]`。
- Dlubal 开关显示“索引不可用”：`/api/admin/knowledge/status` 不是 `ready`，需要先添加来源并重建索引。
- RFEM 工具不可用：检查 `backend/mcp.json`、`RFEM_MCP_URL` 和外部 RFEM MCP 服务。
