# Web 前端架构（Agent-only）

## 1. 设计目标

Web 前端专注 Agent Runtime 的生产调试与验收：

- 提交任务与选择模型
- 订阅执行事件流
- 查询状态与执行重试
- 断线恢复订阅

## 2. 页面结构

当前页面为单页控制台：

1. 顶部标题区

- OpenDesign Agent Runtime

2. 运行状态区

- 后端健康状态条

3. 执行区

- AgentRuntimePanel（提示词、模型、执行/刷新/重试/恢复/断开）
- 事件流列表（progress/result/error/heartbeat）

4. 生产能力增强区

- AssistantRuntimeSurface（assistant-ui 风格消息流与队列位次）
- AssistantConfigPanel（配置发布、当前生效版本、审计轨迹）
- 稳定性控制（取消当前任务、断线恢复、手动重试）

## 3. 代码映射

- [src/components/ChatLayout.tsx](../../src/components/ChatLayout.tsx)
- [src/features/agent/AgentRuntimePanel.tsx](../../src/features/agent/AgentRuntimePanel.tsx)
- [src/features/agent/AssistantRuntimeSurface.tsx](../../src/features/agent/AssistantRuntimeSurface.tsx)
- [src/features/agent/AssistantConfigPanel.tsx](../../src/features/agent/AssistantConfigPanel.tsx)
- [src/hooks/useAgentRuntime.ts](../../src/hooks/useAgentRuntime.ts)
- [src/features/agent/useAssistantRuntime.ts](../../src/features/agent/useAssistantRuntime.ts)
- [src/features/agent/api.ts](../../src/features/agent/api.ts)
- [src/features/agent/ws.ts](../../src/features/agent/ws.ts)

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

2. WebSocket

- 前端连接：`/ws/agent/{task_id}`
- Vite 代理后端：`/api/agent/ws/agent/{task_id}`
- 支持参数：`last_event_seq`
- 支持恢复确认事件：`resume_ack`

## 5. 运行配置

1. API 相关

- `VITE_AGENT_API_KEY`
- `VITE_AGENT_TENANT_ID`
- `VITE_AGENT_CLIENT_ID`

2. Vite

- 固定端口：1420
- 代理 `/api` 与 `/ws/agent`
