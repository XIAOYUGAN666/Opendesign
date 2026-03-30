# Web 前端架构（Agent + Chat 模块）

## 1. 设计目标

Web 前端当前分为两类能力：

1. Agent Runtime 控制台
- 提交任务与选择模型
- 订阅执行事件流
- 查询状态与执行重试
- 断线恢复订阅

2. Chat 模块（Spec 005 US1/US2 已交付模块）
- 多轮消息状态管理
- 追问输入与结果渲染
- 基于 thread 的提交与状态刷新

## 2. 页面结构

当前主页面仍为 Agent 控制台，chat 模块以功能子模块形式交付：

1. 顶部标题区

- OpenDesign Agent Runtime

2. 运行状态区

- 后端健康状态条

3. 执行区（Agent）

- AgentRuntimePanel（提示词、模型、执行/刷新/重试/恢复/断开）
- 事件流列表（progress/result/error/heartbeat）

4. 生产能力增强区（Agent）

- AssistantRuntimeSurface（assistant-ui 风格消息流与队列位次）
- AssistantConfigPanel（配置发布、当前生效版本、审计轨迹）
- 稳定性控制（取消当前任务、断线恢复、手动重试）

5. Chat 模块（US2）

- ConversationView：多轮消息展示与追问交互
- conversationStore：线程内消息/运行状态管理
- runtimeClient：`/api/v1/chat/*` 调用与状态轮询

## 3. 代码映射

- [src/components/ChatLayout.tsx](../../src/components/ChatLayout.tsx)
- [src/features/agent/AgentRuntimePanel.tsx](../../src/features/agent/AgentRuntimePanel.tsx)
- [src/features/agent/AssistantRuntimeSurface.tsx](../../src/features/agent/AssistantRuntimeSurface.tsx)
- [src/features/agent/AssistantConfigPanel.tsx](../../src/features/agent/AssistantConfigPanel.tsx)
- [src/hooks/useAgentRuntime.ts](../../src/hooks/useAgentRuntime.ts)
- [src/features/agent/useAssistantRuntime.ts](../../src/features/agent/useAssistantRuntime.ts)
- [src/features/agent/api.ts](../../src/features/agent/api.ts)
- [src/features/agent/ws.ts](../../src/features/agent/ws.ts)
- [src/features/chat/components/ConversationView.tsx](../../src/features/chat/components/ConversationView.tsx)
- [src/features/chat/store/conversationStore.ts](../../src/features/chat/store/conversationStore.ts)
- [src/features/chat/services/runtimeClient.ts](../../src/features/chat/services/runtimeClient.ts)

## 4. Web 协议

1. HTTP

- `POST /api/agent/execute`
- `GET /api/agent/{task_id}/status`
- `POST /api/agent/{task_id}/retry`
- `POST /api/agent/{task_id}/cancel`
- `GET /api/agent/sessions/{session_id}/history`
- `POST /api/agent/config/versions`
- `GET /api/agent/config/active`
- `POST /api/agent/config/{version_id}/rollback`
- `GET /api/agent/config/audit`
- `POST /api/v1/chat/sessions`
- `POST /api/v1/chat/sessions/{thread_id}/runs`
- `GET /api/v1/chat/sessions/{thread_id}/runs/{run_id}`

2. WebSocket

- 前端连接：`/ws/agent/{task_id}`
- Vite 代理后端：`/api/agent/ws/agent/{task_id}`
- 支持参数：`last_event_seq`
- 支持恢复确认事件：`resume_ack`

说明：chat v1 的专用 WS 通道不在当前阶段范围内。

## 5. 运行配置

1. API 相关

- `VITE_AGENT_API_KEY`
- `VITE_AGENT_TENANT_ID`
- `VITE_AGENT_CLIENT_ID`

2. Vite

- 固定端口：1420
- 代理 `/api` 与 `/ws/agent`
