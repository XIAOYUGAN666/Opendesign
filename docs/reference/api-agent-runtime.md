# Agent Runtime API 参考

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-03-30
Review Due: 2026-04-15
Scope: backend

## 1. 鉴权头

运行时接口统一要求以下头信息（不同路由会附加角色或 scope 约束）：

- `Authorization: Bearer <AGENT_API_KEY>`
- `X-Tenant-Id: <tenant>`
- `X-Client-Id: <client>`
- `X-User-Id: <user>`
- `X-Role: user | admin`（chat v1 接口要求 `user`）

## 2. Agent Runtime（现有生产链路）

### 2.1 执行任务

- 方法：POST
- 路径：`/api/agent/execute`
- 请求关键字段：`input_prompt`、`model_profile`

### 2.2 查询状态

- 方法：GET
- 路径：`/api/agent/{task_id}/status`

### 2.3 失败重试

- 方法：POST
- 路径：`/api/agent/{task_id}/retry`

### 2.4 显式取消

- 方法：POST
- 路径：`/api/agent/{task_id}/cancel`

### 2.5 WebSocket 事件流

- 前端连接路径：`/ws/agent/{task_id}`
- 后端实际路径：`/api/agent/ws/agent/{task_id}`
- 常见事件：`resume_ack`、`progress`、`heartbeat`、`result`、`error`

## 3. Chat Runtime v1（Spec 005 US1/US2）

### 3.1 创建会话

- 方法：POST
- 路径：`/api/v1/chat/sessions`
- 请求：`{ "title": "可选标题" }`
- 响应：`thread_id`、`status`、`created_at`

### 3.2 创建运行

- 方法：POST
- 路径：`/api/v1/chat/sessions/{thread_id}/runs`
- 请求：`{ "message": "...", "idempotency_key": "..." }`
- 响应：`run_id`、`status`、`trace_id`

### 3.3 查询运行状态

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

说明：当前 chat v1 使用“创建运行 + 状态轮询”闭环，chat 专用 WS 订阅入口将在后续故事实现。

## 4. 管理员配置 API

- `POST /api/agent/config/versions`：发布新配置版本
- `GET /api/agent/config/active`：查询当前生效版本
- `POST /api/agent/config/{version_id}/rollback`：回滚到指定版本
- `GET /api/agent/config/audit`：查询配置审计轨迹

说明：以上接口需 `agent:admin` 作用域。

## 5. 常见错误

- 401/403：检查鉴权头、角色、scope 与租户信息。
- 404：检查 `thread_id`/`run_id`/`task_id` 是否存在。
- 409：并发重试冲突（Agent retry 场景）。
- 429：`X-Client-Id` 维度限流冲突。
- provider unavailable/timeout：按 runbook 执行降级或重试策略。