# 前端架构总览（Agent-only）

## 1. 当前形态

前端已切换为 Agent Runtime 工作台，不再承载 legacy chat 会话交互。

- Web 入口：`src/main.tsx` -> `src/App.tsx` -> `src/components/ChatLayout.tsx`
- 核心能力：execute/status/retry + ws 事件订阅 + resume

## 2. 关键模块

1. 页面与布局

- [src/components/ChatLayout.tsx](../../src/components/ChatLayout.tsx)
- [src/components/StatusBar.tsx](../../src/components/StatusBar.tsx)

2. Agent 功能层

- [src/features/agent/AgentRuntimePanel.tsx](../../src/features/agent/AgentRuntimePanel.tsx)
- [src/features/agent/api.ts](../../src/features/agent/api.ts)
- [src/features/agent/ws.ts](../../src/features/agent/ws.ts)

3. 运行时编排 Hook

- [src/hooks/useAgentRuntime.ts](../../src/hooks/useAgentRuntime.ts)

## 3. 协议

1. HTTP

- `POST /api/agent/execute`
- `GET /api/agent/{task_id}/status`
- `POST /api/agent/{task_id}/retry`

2. WebSocket

- 连接路径：`/ws/agent/{task_id}`（由 Vite 代理改写至后端 `/api/agent/ws/agent/{task_id}`）
- 支持 `last_event_seq` 续传
- 事件类型：`resume_ack`、`progress`、`heartbeat`、`result`、`error`

## 4. 开发约束

1. 不再新增/恢复 chat 会话型 UI。
2. 任务状态以 `useAgentRuntime` 为唯一入口。
3. 鉴权头通过 `src/features/agent/api.ts` 统一注入，允许 Vite 环境变量覆盖。
