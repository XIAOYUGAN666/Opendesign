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
      ├─ Agent API (execute/status/retry/cancel/history/config/ws)
      ├─ Orchestrator + Planner + Executor
      ├─ Error Policy + Queue Scheduler + Config Service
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

4. 取消

- `POST /api/agent/{task_id}/cancel`

5. 配置版本化

- `POST /api/agent/config/versions`
- `GET /api/agent/config/active`
- `POST /api/agent/config/{version_id}/rollback`
- `GET /api/agent/config/audit`

6. 事件流

- `WS /api/agent/ws/agent/{task_id}`（前端通过 `/ws/agent/{task_id}` 代理接入）

## 当前边界

1. 已保留

- Agent Runtime 生产主链路
- 无自动回退策略（失败后仅手动重试）
- 同会话串行队列与可取消当前任务

2. 已下线

- legacy chat 会话链路（`/api/sessions`、`/ws/chat/*`）

## 架构文档导航

1. 后端架构：`backend.md`
2. Web 前端：`frontend-web.md`
3. Desktop 壳层：`frontend-tauri.md`
4. 技术栈：`tech-stack.md`
5. 项目目录结构：`project-structure.md`

## 运行入口

- 启动与验收说明：[docs/tutorials/local-web-agent-quickstart.md](../tutorials/local-web-agent-quickstart.md)
