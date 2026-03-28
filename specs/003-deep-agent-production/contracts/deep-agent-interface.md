# Contracts: Deep Agent 后端接口契约

## 1. HTTP API

### 1.1 POST /api/agent/execute
- 说明: 创建并启动任务。
- 鉴权: `Authorization: Bearer <api_key>`
- Headers:
  - X-Tenant-Id: string (required)
  - X-Client-Id: string (required)
  - Idempotency-Key: string (optional)
- Request:
```json
{
  "input_prompt": "请生成钢梁验算步骤",
  "model_profile": "openai-gpt-4.1",
  "context": {
    "session_id": "sess_123"
  }
}
```
- Response 202:
```json
{
  "task_id": "task_001",
  "status": "pending",
  "trace_id": "tr_xxx",
  "run_id": "run_xxx"
}
```
- Error:
  - 400 INVALID_REQUEST
  - 401 UNAUTHORIZED
  - 403 FORBIDDEN_SCOPE
  - 429 RATE_LIMITED
  - 503 PROVIDER_UNAVAILABLE

### 1.2 GET /api/agent/{task_id}/status
- 说明: 查询任务最新状态。
- Response 200:
```json
{
  "task_id": "task_001",
  "status": "running",
  "current_step_index": 2,
  "retry_count": 0,
  "last_updated": "2026-03-28T12:00:00Z",
  "error": null
}
```
- Error:
  - 404 TASK_NOT_FOUND
  - 409 TENANT_SCOPE_CONFLICT

### 1.3 POST /api/agent/{task_id}/retry
- 说明: 从失败步骤恢复重试。
- Response 202:
```json
{
  "task_id": "task_001",
  "status": "retrying",
  "retry_count": 1
}
```
- Error:
  - 400 TASK_NOT_RETRYABLE
  - 409 RETRY_IN_PROGRESS
  - 429 RATE_LIMITED

## 2. WebSocket 协议

### 2.1 Endpoint
- `ws://<host>/ws/agent/{task_id}`
- 鉴权: query token 或 header token（二选一，生产推荐 header）

### 2.2 事件类型

#### progress
```json
{
  "type": "progress",
  "task_id": "task_001",
  "seq": 12,
  "step_id": "step_03",
  "step_index": 3,
  "status": "running",
  "message": "正在调用模型"
}
```

#### result
```json
{
  "type": "result",
  "task_id": "task_001",
  "seq": 31,
  "status": "completed",
  "output": "最终回答文本"
}
```

#### error
```json
{
  "type": "error",
  "task_id": "task_001",
  "seq": 22,
  "code": "PROVIDER_TIMEOUT",
  "message": "模型调用超时"
}
```

#### heartbeat
```json
{
  "type": "heartbeat",
  "task_id": "task_001",
  "seq": 25,
  "ts": "2026-03-28T12:00:00Z"
}
```

#### resume_ack
```json
{
  "type": "resume_ack",
  "task_id": "task_001",
  "from_seq": 20,
  "to_seq": 25
}
```

### 2.3 Resume 机制
- 客户端断线重连时携带 `last_event_seq`。
- 服务端补发 `(last_event_seq, latest_seq]` 区间事件。
- 若窗口外不可补发，返回 `RESUME_OUT_OF_WINDOW`，客户端转 HTTP 拉取 status。

## 3. 错误码规范
- INVALID_REQUEST
- UNAUTHORIZED
- FORBIDDEN_SCOPE
- TASK_NOT_FOUND
- TASK_NOT_RETRYABLE
- RETRY_IN_PROGRESS
- TENANT_SCOPE_CONFLICT
- RATE_LIMITED
- PROVIDER_TIMEOUT
- PROVIDER_UNAVAILABLE
- INTERNAL_ERROR

## 4. 幂等与并发约束
- execute 支持 Idempotency-Key，重复请求返回同一 task_id。
- retry 在同 task_id 上仅允许单飞执行，冲突返回 409 RETRY_IN_PROGRESS。

## 5. 审计字段要求
- 所有请求/事件必须包含: tenant_id, client_id, trace_id, run_id, task_id。
