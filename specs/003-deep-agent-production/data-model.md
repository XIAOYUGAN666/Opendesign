# Phase 1 数据模型设计

## 1. AgentTask（任务）
- 作用: 表示一次完整的 Deep Agent 执行生命周期。
- 字段:
  - task_id: string, 全局唯一
  - tenant_id: string, 租户标识
  - client_id: string, 调用方标识
  - user_id: string | null
  - input_prompt: string
  - status: enum(pending, running, failed, retrying, completed)
  - current_step_index: int
  - retry_count: int
  - max_retries: int (默认 3)
  - created_at: datetime
  - updated_at: datetime
  - trace_id: string
  - run_id: string
- 校验规则:
  - tenant_id/client_id/task_id 必填
  - retry_count <= max_retries
  - status 仅允许预定义枚举
- 状态转换:
  - pending -> running
  - running -> completed | failed
  - failed -> retrying
  - retrying -> running | failed

## 2. AgentStep（步骤）
- 作用: 任务内单步执行记录，用于进度展示、审计和恢复。
- 字段:
  - step_id: string
  - task_id: string
  - tenant_id: string
  - index: int
  - name: string
  - step_type: enum(plan, model_call, tool_call, post_process)
  - status: enum(pending, running, failed, completed)
  - input_summary: string
  - output_summary: string | null
  - error_code: string | null
  - error_message: string | null
  - started_at: datetime | null
  - finished_at: datetime | null
  - duration_ms: int | null
  - idempotency_key: string
- 校验规则:
  - 同 task_id 内 index 唯一
  - duration_ms >= 0
  - failed 时 error_code/error_message 必填

## 3. ModelProfile（模型配置）
- 作用: 供应商与模型调用策略配置。
- 字段:
  - profile_id: string
  - provider: enum(openai, anthropic, google_gemini)
  - model_name: string
  - timeout_seconds: int
  - max_retries: int
  - temperature: float
  - top_p: float | null
  - enabled: bool
- 校验规则:
  - timeout_seconds > 0
  - temperature in [0,2]
  - profile 启用前必须完成 API key 可用性检查

## 4. ApiClientCredential（调用凭据）
- 作用: API key 的租户隔离与权限控制实体。
- 字段:
  - key_id: string
  - tenant_id: string
  - client_id: string
  - key_hash: string
  - scopes: string[]
  - qps_limit: int
  - daily_quota: int
  - status: enum(active, disabled, revoked)
  - rotated_at: datetime | null
  - created_at: datetime
  - updated_at: datetime
- 校验规则:
  - tenant_id + client_id + key_id 唯一
  - status=revoked 时不可用于鉴权

## 5. ClientSession（实时连接会话）
- 作用: WebSocket 连接管理与断线恢复定位。
- 字段:
  - session_id: string
  - tenant_id: string
  - client_id: string
  - task_id: string | null
  - websocket_id: string
  - status: enum(connected, disconnected)
  - last_event_seq: long
  - last_activity_at: datetime
- 校验规则:
  - last_event_seq 单调递增
  - session 断开后允许基于 task_id 恢复

## 6. AuditLog（审计日志）
- 作用: 生产审计、排障与合规追踪。
- 字段:
  - audit_id: string
  - tenant_id: string
  - client_id: string
  - task_id: string | null
  - action: string
  - result: enum(success, fail)
  - detail: json
  - created_at: datetime

## 关系模型
- AgentTask 1:N AgentStep
- AgentTask 1:N ClientSession（跨重连）
- ApiClientCredential N:1 Tenant
- AgentTask N:1 ModelProfile
- AuditLog 可关联 AgentTask/ApiClientCredential

## 持久化建议
- 任务与步骤: sqlite 起步（本地持久化），后续可平滑迁移 PostgreSQL。
- 会话状态: 内存 + 周期落盘（断线恢复依赖 last_event_seq）。
- 审计日志: 结构化日志文件 + 可选集中式日志平台。
