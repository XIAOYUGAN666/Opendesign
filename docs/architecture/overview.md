# 架构概览（当前运行态）

## 系统结构

```
浏览器（Web UI）
  └─ React + Vite
      ├─ HTTP: /api/agent/*
      └─ WS:   /ws/agent/*
               │
               ▼
本地 FastAPI（Python）
  └─ Agent Runtime
      ├─ Agent API (execute/status/retry/ws)
      ├─ Orchestrator + Planner + Executor
      ├─ Model Router (OpenAI/Anthropic/Gemini)
      └─ Task/State Store (SQLite + memory)
```

## 主要通信

1. 任务执行

- `POST /api/agent/execute`

2. 任务状态

- `GET /api/agent/{task_id}/status`

3. 重试

- `POST /api/agent/{task_id}/retry`

4. 事件流

- `WS /api/agent/ws/agent/{task_id}`（前端通过 `/ws/agent/{task_id}` 代理接入）

## 当前边界

1. 已保留

- Agent Runtime 生产主链路

2. 已下线

- legacy chat 会话链路（`/api/sessions`、`/ws/chat/*`）

## 运行入口

- 启动与验收说明：[docs/RUN_GUIDE.md](../RUN_GUIDE.md)
