# 后端架构（Chat Runtime v1）

## 1. 目标与范围

当前后端以 Chat Runtime v1 作为唯一产品主线。旧 `/api/agent/*` 入口、管理端 API、task repository、assistant runtime/config 兼容层已删除，后续运行、重试、取消、事件与审计都围绕 `thread_id/run_id` 模型演进。

1. Chat Runtime v1（产品主线，Spec 005 US1-US10）

- 创建会话：`POST /api/v1/chat/sessions`
- 发起运行：`POST /api/v1/chat/sessions/{thread_id}/runs`
- 失败重试：`POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry`
- 显式取消：`POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/cancel`
- 查询运行：`GET /api/v1/chat/sessions/{thread_id}/runs/{run_id}`
- 线程事件流：`WS /ws/v1/chat/threads/{thread_id}`
- 管理端 API：已下线

说明：legacy chat 会话能力（`/api/sessions`、`/ws/chat/*`）和旧 Agent Runtime（`/api/agent/*`、`/ws/agent/*`）均已下线。

## 2. Chat 主链路时序

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant API as FastAPI Chat API
    participant ORCH as ChatOrchestrator
    participant GRAPH as LangGraph StateGraph
    participant AGENT as LangChain Agent
    participant MCP as MultiServerMCPClient
    participant STATE as RunStateStore

    FE->>API: POST /api/v1/chat/sessions
    API->>STATE: create thread
    FE->>API: POST /api/v1/chat/sessions/{thread_id}/runs
    API->>STATE: create run(queued)
    API->>ORCH: run(ChatRunRequest)
    ORCH->>STATE: append user message + run running
    ORCH->>GRAPH: ainvoke(state, thread_id)
    GRAPH->>AGENT: agent_turn node
    AGENT->>MCP: load all enabled mcp.json tools
    MCP-->>AGENT: LangChain tools
    AGENT-->>GRAPH: final_answer + tool calls + citations
    GRAPH-->>ORCH: final_answer + citations + tool_calls
    ORCH->>STATE: persist steps, citations, assistant message
    FE->>API: GET /api/v1/chat/sessions/{thread_id}/runs/{run_id}
    API-->>FE: run status + answer + citations
```

## 3. 关键模块

1. API 层

- [backend/app/api/chat.py](../../backend/app/api/chat.py)
- [backend/app/api/session.py](../../backend/app/api/session.py)
- [backend/app/api/websocket.py](../../backend/app/api/websocket.py)

2. 编排层

- [backend/app/runtime/agent_runtime.py](../../backend/app/runtime/agent_runtime.py)
- [backend/app/runtime/graph_runtime.py](../../backend/app/runtime/graph_runtime.py)
- [backend/app/runtime/orchestrator.py](../../backend/app/runtime/orchestrator.py)
- [backend/app/runtime/event_stream.py](../../backend/app/runtime/event_stream.py)
- [backend/app/runtime/retry_policy.py](../../backend/app/runtime/retry_policy.py)

3. 模型路由与 Provider

- [backend/app/runtime/model_factory.py](../../backend/app/runtime/model_factory.py)
- 主链路使用 LangChain `provider:model` 字符串与 `init_chat_model()` 构建模型，不再维护自定义 provider adapter。

4. 状态与持久化

- [backend/app/state/run_state_store.py](../../backend/app/state/run_state_store.py)
- [backend/app/state/checkpointer.py](../../backend/app/state/checkpointer.py)

5. 鉴权与租户隔离

- [backend/app/security/api_key_auth.py](../../backend/app/security/api_key_auth.py)
- [backend/app/security/role_guard.py](../../backend/app/security/role_guard.py)

6. 工具网关与本地工具

- [backend/app/tools/gateway.py](../../backend/app/tools/gateway.py)

## 4. 运行约束

1. API 调用必须带三项头信息

- `Authorization: Bearer <agent_api_key>`
- `X-Tenant-Id`
- `X-Client-Id`
- `X-User-Id`
- `X-Role`（chat v1 需 `user`）

2. 策略约束

- 禁止自动模型回退，失败后仅允许手动重试
- 同 thread/run 模型支持取消、重试与断线恢复
- WS 断线恢复通过 `last_event_seq` + `resume_ack` 续传确认
- chat v1 已支持线程级 WS 事件回放、终态去重与重连恢复
- 管理端 API 已下线，聊天主链路仅接受 user 角色。

3. LangChain/LangGraph 官方方法约束

- 产品主线执行层必须基于 LangGraph `StateGraph`、显式 state schema、nodes、edges 和 `compile()`。
- 需要会话状态或恢复能力时，必须通过 LangGraph checkpointer 和 `thread_id` 执行，不再新增自定义并行运行时。
- LangChain `create_agent()` 用作 agent loop；MCP 工具通过 `mcp.json` 交给 `MultiServerMCPClient.get_tools()` 后由 agent 自主选择。
- LangGraph 保留为产品外壳，负责线程状态、运行边界、持久化与事件审计。
- Deep Agents 能力作为上层参考或后续 harness 选型，不与 `/api/v1/chat/*` 主入口并行扩展。

## 5. 2026-03-30 增量更新（US5-US10 + Phase13）

1. 重试闭环

- chat run 在工具异常下区分 `failed_retryable` 与 `failed_terminal`。
- 新增单 run 并发重试锁，冲突返回 `RETRY_IN_PROGRESS`。

2. 断线恢复

- chat WS 在连接后先返回 `resume_ack`，再补发缺失事件。
- 事件流回放对终态事件去重，避免重复终态渲染。

3. 管理端下线

- `/api/v1/admin/*` 不再注册。
- ChatOrchestrator 不再读取 active prompt version，运行时提示词版本依赖已移除。

3. 默认模型与模型策略由环境变量驱动

- `DEFAULT_MODEL`
- `MODEL_POLICY_JSON`
- `MODEL_AUTO_FALLBACK`
- `MODEL_RETRY_*`

4. gpt-5 系列建议超时配置

- `OPENAI_TIMEOUT_SECONDS=60`
- `OPENAI_COMPLEX_TIMEOUT_SECONDS=90`
- `OPENAI_GPT5_MIN_TIMEOUT_SECONDS=60`

## 6. 启动与验证

实际启动与验收流程请参考：

- [docs/tutorials/local-web-agent-quickstart.md](../tutorials/local-web-agent-quickstart.md)
