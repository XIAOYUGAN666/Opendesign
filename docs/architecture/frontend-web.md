# Web 前端架构（用户端 + 管理端）

## 1. 设计目标

Web 前端当前分为两类能力：

1. 用户端（默认入口）
- 提交任务与选择模型
- 订阅执行事件流
- 查询状态与执行重试
- 断线恢复订阅

2. 管理端（admin 角色）
- 模型配置管理
- 提示词版本发布与回滚
- 审计日志检索与链路定位

3. Chat 模块（Spec 005 US1-US10 已交付模块）
- 多轮消息状态管理
- 追问输入与结果渲染
- 基于 thread 的提交与状态刷新
- 失败后重试（原输入/改写输入）
- 断线重连恢复与连接状态提示

## 2. 页面结构

当前页面按角色与路径隔离：

1. 全局导航（AppNav）

- user 仅显示“助手会话”
- admin 显示“模型配置/提示词版本/审计日志/实验配置”

2. 用户端页面（`/`）

- ChatLayout（运行态面板 + assistant-ui surface）

3. 管理端页面（`/admin/*`）

- `/admin/model-config`
- `/admin/prompt-version`
- `/admin/audit`
- `/admin/experiments`

4. 角色路由守卫

- 在 `src/main.tsx` 按 `app_role` 与路径做前端守卫
- user 访问 `/admin/*` 统一显示拒绝页面

5. Chat 模块关键能力

- ConversationView：多轮消息展示与追问交互
- RetryPanel：失败重试入口
- ConnectionBanner：断线恢复反馈
- conversationStore：线程内消息/运行状态管理
- runtimeClient：`/api/v1/chat/*` 调用与状态轮询
- wsClient：`/ws/v1/chat/*` 订阅与 resume_ack 恢复

## 3. 代码映射

- [src/components/ChatLayout.tsx](../../src/components/ChatLayout.tsx)
- [src/main.tsx](../../src/main.tsx)
- [src/features/chat/components/AppNav.tsx](../../src/features/chat/components/AppNav.tsx)
- [src/features/agent/AgentRuntimePanel.tsx](../../src/features/agent/AgentRuntimePanel.tsx)
- [src/features/agent/AssistantRuntimeSurface.tsx](../../src/features/agent/AssistantRuntimeSurface.tsx)
- [src/features/agent/AssistantConfigPanel.tsx](../../src/features/agent/AssistantConfigPanel.tsx)
- [src/hooks/useAgentRuntime.ts](../../src/hooks/useAgentRuntime.ts)
- [src/features/agent/useAssistantRuntime.ts](../../src/features/agent/useAssistantRuntime.ts)
- [src/features/agent/api.ts](../../src/features/agent/api.ts)
- [src/features/agent/ws.ts](../../src/features/agent/ws.ts)
- [src/features/chat/components/ConversationView.tsx](../../src/features/chat/components/ConversationView.tsx)
- [src/features/chat/components/RetryPanel.tsx](../../src/features/chat/components/RetryPanel.tsx)
- [src/features/chat/components/ConnectionBanner.tsx](../../src/features/chat/components/ConnectionBanner.tsx)
- [src/features/chat/store/conversationStore.ts](../../src/features/chat/store/conversationStore.ts)
- [src/features/chat/services/runtimeClient.ts](../../src/features/chat/services/runtimeClient.ts)
- [src/features/chat/services/wsClient.ts](../../src/features/chat/services/wsClient.ts)
- [src/features/admin/pages/ModelConfigPage.tsx](../../src/features/admin/pages/ModelConfigPage.tsx)
- [src/features/admin/pages/PromptVersionPage.tsx](../../src/features/admin/pages/PromptVersionPage.tsx)
- [src/features/admin/pages/AuditPage.tsx](../../src/features/admin/pages/AuditPage.tsx)
- [src/features/admin/services/auditClient.ts](../../src/features/admin/services/auditClient.ts)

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
- `POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry`
- `GET /api/v1/admin/audits`

2. WebSocket

- 前端连接：`/ws/agent/{task_id}` 与 `/ws/v1/chat/threads/{thread_id}`
- Vite 代理后端：`/api/agent/ws/agent/{task_id}` 与 `/ws/v1/chat/threads/*`
- 支持参数：`last_event_seq`
- 支持恢复确认事件：`resume_ack`

说明：chat v1 专用 WS 已在当前阶段落地。

## 5. 运行配置

1. API 相关

- `VITE_AGENT_API_KEY`
- `VITE_AGENT_TENANT_ID`
- `VITE_AGENT_CLIENT_ID`

2. Vite

- 固定端口：1420
- 代理 `/api` 与 `/ws/agent`
