# Agent Runtime API 参考

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-03-29
Review Due: 2026-04-15
Scope: backend

## 1. 鉴权头

所有 Agent 接口请求需包含：

- `Authorization: Bearer <AGENT_API_KEY>`
- `X-Tenant-Id: <tenant>`
- `X-Client-Id: <client>`
- `X-User-Id: <user>`

## 2. 执行任务

- 方法：POST
- 路径：`/api/agent/execute`
- 说明：创建并启动任务执行流程

常见请求字段（示例语义）：

- `input_prompt`
- `model_profile`

## 3. 查询状态

- 方法：GET
- 路径：`/api/agent/{task_id}/status`
- 说明：获取任务最新状态与快照

## 4. 失败重试

- 方法：POST
- 路径：`/api/agent/{task_id}/retry`
- 说明：对可重试任务发起重试

## 5. WebSocket 事件流

- 前端连接路径：`/ws/agent/{task_id}`
- 后端实际路径：`/api/agent/ws/agent/{task_id}`
- 说明：订阅任务执行事件

常见事件类型：

- `resume_ack`
- `progress`
- `heartbeat`
- `result`
- `error`

## 6. 显式取消

- 方法：POST
- 路径：`/api/agent/{task_id}/cancel`
- 说明：取消当前任务并回传 `cancel_ack` 或终态事件

## 7. 会话历史恢复

- 方法：GET
- 路径：`/api/agent/sessions/{session_id}/history`
- 说明：按会话所有权返回消息历史

## 8. 管理员配置 API

- `POST /api/agent/config/versions`：发布新配置版本
- `GET /api/agent/config/active`：查询当前生效版本
- `POST /api/agent/config/{version_id}/rollback`：回滚到指定版本
- `GET /api/agent/config/audit`：查询配置审计轨迹

说明：以上接口需 `agent:admin` 作用域。

## 9. 错误处理建议

- 401/403：检查鉴权头与租户信息。
- 404：检查 task_id 是否存在。
- 429：检查 `X-Client-Id` 维度下的限流冲突。
- provider unavailable/timeout：按 runbook 执行降级或重试策略。