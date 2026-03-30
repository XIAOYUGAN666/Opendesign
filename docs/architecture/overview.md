# 架构概览（当前运行态）

## 系统结构

```
浏览器（Web UI）
  └─ React + Vite
      ├─ Agent 控制台: /api/agent/* + /ws/agent/*
      └─ Chat 模块:    /api/v1/chat/*
                      │
                      ▼
本地 FastAPI（Python）
  ├─ Agent Runtime（既有主链路）
  │   ├─ execute/status/retry/cancel/history/config/ws
  │   └─ TaskRepository + state.store
  └─ Chat Runtime v1（Spec 005 US1/US2）
      ├─ sessions/runs/status
      ├─ GraphRuntime(planning -> tool_call -> synthesis)
      └─ run_state_store + event_stream + citations
```

## 主要通信

1. Agent Runtime

- `POST /api/agent/execute`
- `GET /api/agent/{task_id}/status`
- `POST /api/agent/{task_id}/retry`
- `POST /api/agent/{task_id}/cancel`
- `WS /api/agent/ws/agent/{task_id}`

2. Chat Runtime v1

- `POST /api/v1/chat/sessions`
- `POST /api/v1/chat/sessions/{thread_id}/runs`
- `GET /api/v1/chat/sessions/{thread_id}/runs/{run_id}`

## 当前边界

1. 已保留

- Agent Runtime 生产主链路（execute/status/retry/ws）
- 无自动模型回退策略（失败后显式重试）
- 会话串行与可取消任务控制

2. 新增（Spec 005 已完成）

- chat v1 最小闭环（会话创建、运行创建、结果轮询）
- 多轮上下文注入（thread 历史消息拼装）
- final answer + citations 聚合返回

3. 仍未恢复

- 旧 legacy chat 路径（`/api/sessions`、`/ws/chat/*`）

## 架构文档导航

1. 后端架构：`backend.md`
2. Web 前端：`frontend-web.md`
3. Desktop 壳层：`frontend-tauri.md`
4. 技术栈：`tech-stack.md`
5. 项目目录结构：`project-structure.md`

## 运行入口

- 启动与验收说明：[docs/tutorials/local-web-agent-quickstart.md](../tutorials/local-web-agent-quickstart.md)
