# Chat Runtime API 参考

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-19
Review Due: 2026-06-15
Scope: backend

`/api/v1/chat/*` 是当前唯一运行时主线。旧 `/api/agent/*` 与 `/ws/agent/*` 已删除。

## 1. 鉴权头

运行时接口统一要求以下头信息：

- `Authorization: Bearer <CHAT_API_KEY>`
- `X-Tenant-Id: <tenant>`
- `X-Client-Id: <client>`
- `X-User-Id: <user>`
- `X-Role: user`

Chat 接口要求 `X-Role: user`。管理端 API 已下线，仅保留前端管理员页面空壳。

## 2. Chat Runtime v1

### 2.1 创建会话

- 方法：POST
- 路径：`/api/v1/chat/sessions`
- 请求：`{ "title": "可选标题" }`
- 响应：`thread_id`、`status`、`created_at`

### 2.2 查询会话列表

- 方法：GET
- 路径：`/api/v1/chat/sessions?limit=50`
- 响应：`sessions[]`

### 2.3 删除会话

- 方法：DELETE
- 路径：`/api/v1/chat/sessions/{thread_id}`
- 响应：204

删除后该 `thread_id` 对外表现为不存在。

### 2.4 创建运行

- 方法：POST
- 路径：`/api/v1/chat/sessions/{thread_id}/runs`
- 请求：`{ "message": "...", "idempotency_key": "..." }`
- 响应：`run_id`、`status`、`trace_id`

### 2.5 查询运行状态

- 方法：GET
- 路径：`/api/v1/chat/sessions/{thread_id}/runs/{run_id}`
- 响应关键字段：
  - `run_id`
  - `status`
  - `current_step_seq`
  - `retry_count`
  - `trace_id`
  - `final_answer`
  - `citations`

### 2.6 查询消息

- 方法：GET
- 路径：`/api/v1/chat/sessions/{thread_id}/messages`

### 2.7 编辑消息并重算

- 方法：PUT
- 路径：`/api/v1/chat/sessions/{thread_id}/messages/{message_id}`

### 2.8 失败重试

- 方法：POST
- 路径：`/api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry`

### 2.9 显式取消

- 方法：POST
- 路径：`/api/v1/chat/sessions/{thread_id}/runs/{run_id}/cancel`
- 行为：将 `queued`/`running` run 转为 `cancelled`，发布 `cancel_ack`，并写入审计。

### 2.10 WebSocket 事件流

- 路径：`/ws/v1/chat/threads/{thread_id}`
- 常用参数：`run_id`、`last_event_seq`、`token`、`tenant_id`、`client_id`、`user_id`
- 恢复确认事件：`resume_ack`

## 3. 管理端

管理端功能已下线，后端不再暴露 `/api/v1/admin/*`。

前端仅保留 `/admin` 页面空壳，暂不提供模型配置、提示词版本或审计检索能力。

## 4. 常见错误

- 401/403：检查鉴权头、角色与租户信息。
- 404：检查 `thread_id`/`run_id` 是否存在，或会话是否已删除。
- 409：并发重试冲突。
- 429：`X-Client-Id` 维度限流冲突。
- provider unavailable/timeout：按 runbook 执行重试或排障。
