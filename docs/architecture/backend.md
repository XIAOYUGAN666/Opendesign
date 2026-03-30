# 后端架构（Agent + Chat Runtime v1）

## 1. 目标与范围

当前后端包含两条运行时路径：

1. Agent Runtime（既有生产链路）

- 任务执行：`POST /api/agent/execute`
- 状态查询：`GET /api/agent/{task_id}/status`
- 失败重试：`POST /api/agent/{task_id}/retry`
- 显式取消：`POST /api/agent/{task_id}/cancel`
- 会话历史恢复：`GET /api/agent/sessions/{session_id}/history`
- 配置版本化与回滚审计：`/api/agent/config/*`
- 事件流订阅：`WS /api/agent/ws/agent/{task_id}`

2. Chat Runtime v1（Spec 005 US1-US10）

- 创建会话：`POST /api/v1/chat/sessions`
- 发起运行：`POST /api/v1/chat/sessions/{thread_id}/runs`
- 失败重试：`POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry`
- 查询运行：`GET /api/v1/chat/sessions/{thread_id}/runs/{run_id}`
- 线程事件流：`WS /ws/v1/chat/threads/{thread_id}`
- 管理审计检索：`GET /api/v1/admin/audits`

说明：legacy chat 会话能力（`/api/sessions`、`/ws/chat/*`）仍保持下线。

## 2. Agent 主链路时序

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant API as FastAPI Agent API
    participant ORCH as AgentOrchestrator
    participant EXEC as Executor/ModelRouter
    participant TASKDB as TaskRepository
    participant STATE as RunStateStore

    FE->>API: POST /api/agent/execute
    API->>TASKDB: create_task(pending)
    API->>ORCH: stream(AgentExecutionRequest)

    loop each step
        ORCH->>TASKDB: upsert_step(running/completed)
        ORCH->>TASKDB: update_task_status(running)
        ORCH->>EXEC: execute_step(...)
        ORCH-->>API: progress/error/result
        API->>STATE: save_event(seq,event)
        API-->>FE: WS event broadcast
    end

    FE->>API: GET /api/agent/{task_id}/status
    API-->>FE: task status snapshot
```

## 3. 关键模块

1. API 层

- [backend/app/api/agent.py](../../backend/app/api/agent.py)
- [backend/app/api/chat.py](../../backend/app/api/chat.py)
- [backend/app/api/session.py](../../backend/app/api/session.py)
- [backend/app/api/websocket.py](../../backend/app/api/websocket.py)
- [backend/app/api/admin.py](../../backend/app/api/admin.py)

2. 编排层

- [backend/app/runtime/orchestrator.py](../../backend/app/runtime/orchestrator.py)
- [backend/app/runtime/graph_runtime.py](../../backend/app/runtime/graph_runtime.py)
- [backend/app/runtime/planner.py](../../backend/app/runtime/planner.py)
- [backend/app/runtime/executor.py](../../backend/app/runtime/executor.py)
- [backend/app/runtime/error_policy.py](../../backend/app/runtime/error_policy.py)
- [backend/app/runtime/config_service.py](../../backend/app/runtime/config_service.py)
- [backend/app/runtime/event_stream.py](../../backend/app/runtime/event_stream.py)
- [backend/app/runtime/retry_policy.py](../../backend/app/runtime/retry_policy.py)

3. 模型路由与 Provider

- [backend/app/runtime/model_router.py](../../backend/app/runtime/model_router.py)
- [backend/app/runtime/model_adapters/openai_adapter.py](../../backend/app/runtime/model_adapters/openai_adapter.py)
- [backend/app/runtime/model_adapters/anthropic_adapter.py](../../backend/app/runtime/model_adapters/anthropic_adapter.py)
- [backend/app/runtime/model_adapters/gemini_adapter.py](../../backend/app/runtime/model_adapters/gemini_adapter.py)

4. 状态与持久化

- [backend/app/state/task_repository.py](../../backend/app/state/task_repository.py)
- [backend/app/state/store.py](../../backend/app/state/store.py)
- [backend/app/state/run_state_store.py](../../backend/app/state/run_state_store.py)
- [backend/app/state/checkpointer.py](../../backend/app/state/checkpointer.py)
- [backend/app/models/assistant_runtime.py](../../backend/app/models/assistant_runtime.py)
- [backend/app/models/assistant_config.py](../../backend/app/models/assistant_config.py)

5. 鉴权与租户隔离

- [backend/app/security/api_key_auth.py](../../backend/app/security/api_key_auth.py)
- [backend/app/security/scope_guard.py](../../backend/app/security/scope_guard.py)
- [backend/app/security/role_guard.py](../../backend/app/security/role_guard.py)

6. 工具网关与适配

- [backend/app/tools/gateway.py](../../backend/app/tools/gateway.py)
- [backend/app/tools/mcp_remote_adapter.py](../../backend/app/tools/mcp_remote_adapter.py)

## 4. 运行约束

1. API 调用必须带三项头信息

- `Authorization: Bearer <agent_api_key>`
- `X-Tenant-Id`
- `X-Client-Id`
- `X-User-Id`
- `X-Role`（chat v1 需 `user`）

2. 策略约束

- 禁止自动模型回退，失败后仅允许手动重试
- 同会话任务串行执行，并支持取消当前任务
- WS 断线恢复通过 `last_event_seq` + `resume_ack` 续传确认
- chat v1 已支持线程级 WS 事件回放、终态去重与重连恢复
- 管理接口强制角色校验并在越权时写入审计（`admin.access.denied`）

## 6. 2026-03-30 增量更新（US5-US10 + Phase13）

1. 重试闭环

- chat run 在工具异常下区分 `failed_retryable` 与 `failed_terminal`。
- 新增单 run 并发重试锁，冲突返回 `RETRY_IN_PROGRESS`。

2. 断线恢复

- chat WS 在连接后先返回 `resume_ack`，再补发缺失事件。
- 事件流回放对终态事件去重，避免重复终态渲染。

3. 审计检索

- `/api/v1/admin/audits` 支持 actor/target/action/result/thread/run/trace/tool/time 过滤。
- SQLite 审计表新增 trace_id/run_id/thread_id/created_at 索引。

4. 权限隔离

- 管理接口越权统一返回 `NON_RETRYABLE_PERMISSION`。
- role_guard 在越权时写审计，保留 actor 与目标接口信息。

3. 默认模型由环境变量驱动

- `MODEL_PROVIDER_DEFAULT`
- `DEFAULT_MODEL`

4. gpt-5 系列建议超时配置

- `OPENAI_TIMEOUT_SECONDS=60`
- `OPENAI_COMPLEX_TIMEOUT_SECONDS=90`
- `OPENAI_GPT5_MIN_TIMEOUT_SECONDS=60`

## 5. 启动与验证

实际启动与验收流程请参考：

- [docs/tutorials/local-web-agent-quickstart.md](../tutorials/local-web-agent-quickstart.md)
