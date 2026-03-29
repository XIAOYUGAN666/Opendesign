# Phase 1 数据模型：assistant-ui 助理运行时

## 1. AssistantSession

- 用途: 会话主实体
- 主键: `session_id`
- 字段:
  - `tenant_id` (string, required)
  - `owner_user_id` (string, required)
  - `status` (enum: active|paused|completed|failed|archived)
  - `created_at` (datetime, required)
  - `updated_at` (datetime, required)
  - `last_event_seq` (int, required, default 0)
  - `retention_tier` (enum: hot|archive)
  - `expires_at` (datetime, required)
- 关系:
  - 1:N -> AssistantMessage
  - 1:N -> ToolExecutionRecord
  - 1:N -> RuntimeEvent
- 约束:
  - 默认仅 `owner_user_id` 可读写，管理员授权可临时扩展访问。

## 2. AssistantMessage

- 用途: 会话消息与流式片段归并
- 主键: `message_id`
- 外键: `session_id`
- 字段:
  - `role` (enum: user|assistant|system|tool)
  - `content` (text, required)
  - `stream_state` (enum: pending|streaming|completed|failed|cancelled)
  - `error_code` (string, nullable)
  - `error_message` (string, nullable)
  - `created_at` (datetime, required)
  - `completed_at` (datetime, nullable)
- 状态迁移:
  - `pending -> streaming -> completed`
  - `pending|streaming -> failed|cancelled`

## 3. ToolExecutionRecord

- 用途: 工具调用生命周期记录
- 主键: `tool_exec_id`
- 外键: `session_id`, `message_id`
- 字段:
  - `tool_name` (string, required)
  - `status` (enum: started|running|succeeded|failed|cancelled)
  - `input_summary` (text, required)
  - `output_summary` (text, nullable)
  - `latency_ms` (int, nullable)
  - `started_at` (datetime, required)
  - `ended_at` (datetime, nullable)
- 约束:
  - `status=succeeded|failed|cancelled` 时 `ended_at` 必填。

## 4. AttachmentRecord

- 用途: 附件接收与动态裁剪结果
- 主键: `attachment_id`
- 外键: `session_id`, `message_id`
- 字段:
  - `original_name` (string, required)
  - `mime_type` (string, required)
  - `size_bytes` (int, required)
  - `process_state` (enum: uploaded|scanning|clipped|accepted|rejected|failed)
  - `clip_policy` (string, required)
  - `clip_summary` (text, nullable)
  - `failure_reason` (string, nullable)
  - `created_at` (datetime, required)
- 约束:
  - 任意输入可上传，但必须经过后端扫描/配额/裁剪流程后才可进入模型上下文。

## 5. RuntimeEvent

- 用途: 前后端统一事件流模型
- 主键: `event_id`
- 外键: `session_id`, `task_id` (nullable)
- 字段:
  - `seq` (int, required)
  - `event_type` (enum: resume_ack|progress|heartbeat|result|error|retry|cancel_ack)
  - `payload` (json, required)
  - `created_at` (datetime, required)
- 约束:
  - 同一 `session_id` 下 `seq` 单调递增且唯一。

## 6. AssistantConfigVersion

- 用途: 助理配置版本与回滚
- 主键: `config_version_id`
- 字段:
  - `version` (string, required)
  - `effective_scope` (enum: immediate|new_session_only)
  - `model_profile` (string, required)
  - `tool_visibility_policy` (json, required)
  - `prompt_template_ref` (string, required)
  - `created_by` (string, required)
  - `created_at` (datetime, required)
  - `rollback_to` (string, nullable)
- 约束:
  - 配置变更必须生成审计事件，回滚必须可追踪。

## 7. 生命周期规则

- 会话数据:
  - `created_at + 180d` 进入归档层。
  - `created_at + 365d` 自动删除。
- 审计与删除:
  - 删除任务必须产出 RuntimeEvent（event_type=`progress`/`result`）并记录删除批次号。

## 8. 一致性校验

- HTTP 状态与 RuntimeEvent 结果必须一致。
- `AssistantMessage.stream_state=completed` 前必须出现至少一条 `progress` 或 `result` 事件。
- `cancelled` 消息必须存在对应 `cancel_ack` 事件。
