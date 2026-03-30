# Runtime Contract（HTTP + WebSocket + 工具事件）

## v1 Baseline Freeze（T003）

基线版本：`v1`

以下字段在 v1 期间视为不可破坏字段，仅允许追加，不允许删除或改语义：

- HTTP 关键字段
  - 会话创建：`thread_id`、`status`、`created_at`
  - 运行创建：`run_id`、`status`、`trace_id`
  - 运行状态：`run_id`、`status`、`current_step_seq`、`retry_count`
- WebSocket 事件包络关键字段
  - `event_seq`、`event_type`、`thread_id`、`run_id`、`trace_id`、`timestamp`、`payload`
- 工具事件关键字段
  - `tool_call.started`: `tool_call_id`、`step_id`、`tool_name`、`tool_source`
  - `tool_call.completed`: `tool_call_id`、`status`、`duration_ms`
  - `tool_call.failed`: `tool_call_id`、`status`、`error_code`

若发生字段删除、重命名或语义变化，必须升级到 `v2` 并保留 `v1` 兼容窗口。

## 1. 目标
定义用户端与管理端在 MVP 阶段必须遵循的统一契约，确保后续 tasks 可直接拆解为合同测试与实现任务。

## 2. 鉴权与头信息
- `Authorization: Bearer <token>`
- `X-Role: user | admin`
- `X-Request-Id: <uuid>`（可选，缺省由服务端生成）

## 3. HTTP Contract

### 3.1 创建会话
- Method: POST
- Path: /api/v1/chat/sessions
- Role: user
- Request:
```json
{
  "title": "可选标题"
}
```
- Response 201:
```json
{
  "thread_id": "th_123",
  "status": "active",
  "created_at": "2026-03-30T10:00:00Z"
}
```

### 3.2 发起运行
- Method: POST
- Path: /api/v1/chat/sessions/{thread_id}/runs
- Role: user
- Request:
```json
{
  "message": "请调研并总结方案",
  "idempotency_key": "idem_001"
}
```
- Response 202:
```json
{
  "run_id": "run_123",
  "status": "queued",
  "trace_id": "trace_123"
}
```

### 3.3 查询运行状态
- Method: GET
- Path: /api/v1/chat/sessions/{thread_id}/runs/{run_id}
- Role: user
- Response 200:
```json
{
  "run_id": "run_123",
  "status": "running",
  "current_step_seq": 2,
  "retry_count": 0
}
```

### 3.4 重试运行
- Method: POST
- Path: /api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry
- Role: user
- Request:
```json
{
  "mode": "same_input",
  "idempotency_key": "idem_retry_001"
}
```
- Response 202:
```json
{
  "run_id": "run_123",
  "status": "running",
  "retry_count": 1
}
```
- Error 409: 当前已有重试进行中

### 3.5 管理端模型配置列表
- Method: GET
- Path: /api/v1/admin/model-configs
- Role: admin
- Response 200:
```json
{
  "items": [
    {
      "model_config_id": "mc_001",
      "name": "default-openai",
      "status": "enabled"
    }
  ]
}
```

### 3.6 管理端提示词回滚
- Method: POST
- Path: /api/v1/admin/prompt-versions/{prompt_id}/rollback
- Role: admin
- Request:
```json
{
  "target_version": 12,
  "reason": "线上效果回退"
}
```
- Response 200:
```json
{
  "prompt_id": "agent_main",
  "active_version": 12,
  "rolled_back": true
}
```

## 4. WebSocket Contract
- Path: /ws/v1/chat/threads/{thread_id}
- Query:
  - `run_id` 可选
  - `last_event_seq` 可选，用于断线恢复

### 4.1 通用事件包络
```json
{
  "event_seq": 10,
  "event_type": "step.progress",
  "thread_id": "th_123",
  "run_id": "run_123",
  "trace_id": "trace_123",
  "timestamp": "2026-03-30T10:00:05Z",
  "payload": {}
}
```

### 4.2 事件类型
- `task.started`
- `step.progress`
- `tool_call.started`
- `tool_call.completed`
- `tool_call.failed`
- `final.answer`
- `error`

## 5. 工具事件 Contract

### 5.1 tool_call.started
```json
{
  "tool_call_id": "tc_001",
  "step_id": "step_2",
  "tool_name": "web_research",
  "tool_source": "mcp_remote",
  "input_digest": "query=..."
}
```

### 5.2 tool_call.completed
```json
{
  "tool_call_id": "tc_001",
  "status": "success",
  "duration_ms": 1250,
  "output_digest": "found 3 references"
}
```

### 5.3 tool_call.failed
```json
{
  "tool_call_id": "tc_001",
  "status": "timeout",
  "error_code": "RETRYABLE_TIMEOUT",
  "message": "tool execution timed out"
}
```

## 6. 错误码约定
- `RETRYABLE_TIMEOUT`
- `RETRYABLE_DEPENDENCY`
- `NON_RETRYABLE_VALIDATION`
- `NON_RETRYABLE_PERMISSION`
- `NON_RETRYABLE_INTERNAL`

## 7. 兼容性与版本策略
- URI 前缀固定为 `/api/v1` 与 `/ws/v1`。
- 新增字段仅可追加，不得破坏既有字段语义。
- 若发生破坏性变更，必须升级到 v2 并保留 v1 至少一个发布周期。
