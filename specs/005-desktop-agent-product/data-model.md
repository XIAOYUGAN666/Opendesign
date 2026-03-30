# Phase 1 数据模型设计（线程-任务-步骤-工具调用）

## 1. Thread（会话线程）
- 作用: 承载多轮消息与运行上下文。
- 字段:
  - thread_id: string, 全局唯一
  - owner_user_id: string
  - title: string
  - status: enum(active, paused, archived)
  - last_run_id: string | null
  - last_checkpoint_id: string | null
  - created_at: datetime
  - updated_at: datetime
- 校验:
  - owner_user_id 必填
  - status 必须在枚举范围

## 2. Message（消息）
- 作用: 保存用户输入、系统输出与编辑版本。
- 字段:
  - message_id: string
  - thread_id: string
  - role: enum(user, assistant, system)
  - content: text
  - version: int
  - edited_from_message_id: string | null
  - created_at: datetime
- 校验:
  - 同一 message 版本号递增
  - edited_from_message_id 若存在必须属于同一 thread

## 3. Run（任务运行）
- 作用: 一次从输入到结果的执行实例。
- 字段:
  - run_id: string
  - thread_id: string
  - trigger_message_id: string
  - status: enum(queued, running, waiting_tool, composing, completed, failed_retryable, failed_terminal)
  - retry_count: int
  - max_retry: int
  - trace_id: string
  - started_at: datetime | null
  - finished_at: datetime | null
- 校验:
  - retry_count <= max_retry
  - completed/failed_terminal 必须有 finished_at

## 4. Step（执行步骤）
- 作用: 记录运行中的离散步骤状态。
- 字段:
  - step_id: string
  - run_id: string
  - seq: int
  - step_type: enum(planning, reasoning, tool_call, synthesis)
  - status: enum(pending, running, succeeded, failed)
  - summary: string
  - error_code: string | null
  - started_at: datetime | null
  - finished_at: datetime | null
- 校验:
  - run_id + seq 唯一
  - status=failed 时 error_code 必填

## 5. ToolCall（工具调用）
- 作用: 保存一次工具调用的完整可追踪记录。
- 字段:
  - tool_call_id: string
  - run_id: string
  - step_id: string
  - tool_name: string
  - tool_source: enum(mcp_local, mcp_remote)
  - input_digest: string
  - output_digest: string | null
  - status: enum(initiated, in_progress, success, timeout, error)
  - started_at: datetime
  - finished_at: datetime | null
  - retry_index: int
- 校验:
  - status=success/error/timeout 时 finished_at 必填

## 6. Citation（来源引用）
- 作用: 记录最终答案中的可追溯来源。
- 字段:
  - citation_id: string
  - run_id: string
  - source_type: enum(web_research, business_tool)
  - source_ref: string
  - snippet: text
  - confidence: float
- 校验:
  - confidence 范围 [0,1]

## 7. PromptVersion（提示词版本）
- 作用: 管理端治理对象。
- 字段:
  - prompt_version_id: string
  - prompt_key: string
  - version: int
  - content_hash: string
  - status: enum(draft, active, rolled_back)
  - created_by: string
  - created_at: datetime
  - activated_at: datetime | null
- 校验:
  - 同一 prompt_key 下 version 唯一

## 8. ModelConfig（模型配置）
- 作用: 定义模型路由策略与参数集。
- 字段:
  - model_config_id: string
  - name: string
  - provider: string
  - model_name: string
  - timeout_seconds: int
  - status: enum(enabled, disabled)
  - created_by: string
  - updated_at: datetime
- 校验:
  - timeout_seconds > 0

## 9. AuditLog（审计日志）
- 作用: 管理端操作与关键运行行为追踪。
- 字段:
  - audit_id: string
  - actor_id: string
  - actor_role: enum(user, admin, system)
  - action: string
  - target_type: string
  - target_id: string
  - result: enum(success, fail)
  - trace_id: string | null
  - created_at: datetime
- 校验:
  - 管理操作必须写入审计

## 关系模型
- Thread 1:N Message
- Thread 1:N Run
- Run 1:N Step
- Step 1:N ToolCall
- Run 1:N Citation
- PromptVersion 与 ModelConfig 由管理员维护并影响后续 Run
- AuditLog 可关联 PromptVersion/ModelConfig/Run

## 状态流转
- Thread: active -> paused -> archived
- Run: queued -> running -> waiting_tool -> composing -> completed
- Run 异常: running/waiting_tool/composing -> failed_retryable -> running | failed_terminal
- Step: pending -> running -> succeeded | failed
- ToolCall: initiated -> in_progress -> success | timeout | error
