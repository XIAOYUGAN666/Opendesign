# 后端架构（Agent-only）

## 1. 目标与范围

当前后端仅保留 Agent Runtime 生产主链路，聚焦以下能力：

- 任务执行：`POST /api/agent/execute`
- 状态查询：`GET /api/agent/{task_id}/status`
- 失败重试：`POST /api/agent/{task_id}/retry`
- 显式取消：`POST /api/agent/{task_id}/cancel`
- 会话历史恢复：`GET /api/agent/sessions/{session_id}/history`
- 配置版本化与回滚审计：`/api/agent/config/*`
- 事件流订阅：`WS /api/agent/ws/agent/{task_id}`

legacy chat 会话能力（`/api/sessions`、`/ws/chat/*`）已下线，不再属于运行时路径。

## 2. 主链路时序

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

2. 编排层

- [backend/app/runtime/orchestrator.py](../../backend/app/runtime/orchestrator.py)
- [backend/app/runtime/planner.py](../../backend/app/runtime/planner.py)
- [backend/app/runtime/executor.py](../../backend/app/runtime/executor.py)
- [backend/app/runtime/error_policy.py](../../backend/app/runtime/error_policy.py)
- [backend/app/runtime/config_service.py](../../backend/app/runtime/config_service.py)

3. 模型路由与 Provider

- [backend/app/runtime/model_router.py](../../backend/app/runtime/model_router.py)
- [backend/app/runtime/model_adapters/openai_adapter.py](../../backend/app/runtime/model_adapters/openai_adapter.py)
- [backend/app/runtime/model_adapters/anthropic_adapter.py](../../backend/app/runtime/model_adapters/anthropic_adapter.py)
- [backend/app/runtime/model_adapters/gemini_adapter.py](../../backend/app/runtime/model_adapters/gemini_adapter.py)

4. 状态与持久化

- [backend/app/state/task_repository.py](../../backend/app/state/task_repository.py)
- [backend/app/state/store.py](../../backend/app/state/store.py)
- [backend/app/models/assistant_runtime.py](../../backend/app/models/assistant_runtime.py)
- [backend/app/models/assistant_config.py](../../backend/app/models/assistant_config.py)

5. 鉴权与租户隔离

- [backend/app/security/api_key_auth.py](../../backend/app/security/api_key_auth.py)
- [backend/app/security/scope_guard.py](../../backend/app/security/scope_guard.py)

## 4. 运行约束

1. API 调用必须带三项头信息

- `Authorization: Bearer <agent_api_key>`
- `X-Tenant-Id`
- `X-Client-Id`
- `X-User-Id`

2. 策略约束

- 禁止自动模型回退，失败后仅允许手动重试
- 同会话任务串行执行，并支持取消当前任务
- WS 断线恢复通过 `last_event_seq` + `resume_ack` 续传确认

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
