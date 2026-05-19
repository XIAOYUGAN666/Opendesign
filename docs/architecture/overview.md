# 架构概览（当前运行态）

当前项目已收敛为 Chat Runtime v1 主线：`/api/v1/chat/*` 是唯一运行时入口。旧 `/api/agent/*`、`/ws/agent/*`、task repository 和 assistant runtime 兼容层已经删除。

## 系统结构

```
浏览器（Web UI）
  └─ React + Vite
      └─ Chat Runtime client: /api/v1/chat/* + /ws/v1/chat/*
                         │
                         ▼
本地 FastAPI（Python）
  ├─ Chat Runtime v1（产品主线）
      ├─ sessions/runs/status
      ├─ LangGraph StateGraph(agent_turn)
      ├─ LangChain create_agent + MultiServerMCPClient(mcp.json)
      └─ run_state_store + event_stream + tool calls + citations
```

## 主要通信

1. Chat Runtime v1（主线）

- `POST /api/v1/chat/sessions`
- `POST /api/v1/chat/sessions/{thread_id}/runs`
- `POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/cancel`
- `GET /api/v1/chat/sessions/{thread_id}/runs/{run_id}`

## 当前边界

1. 已保留并作为唯一主线

- Chat Runtime v1 产品主链路（sessions/runs/status/ws）
- 无自动模型回退策略（失败后显式重试）
- thread/run 级取消、重试、事件流、审计与配置

2. 已完成（Spec 005）

- chat v1 最小闭环（会话创建、运行创建、结果轮询）
- 多轮上下文注入（thread 历史消息拼装）
- MCP 工具由 `mcp.json` 配置并交给 LangChain agent 自主选择
- final answer + citations 聚合返回

3. 已下线

- 旧 legacy chat 路径（`/api/sessions`、`/ws/chat/*`）
- 旧 Agent Runtime 路径（`/api/agent/*`、`/ws/agent/*`）

## 架构文档导航

1. 后端架构：`backend.md`
2. Web 前端：`frontend-web.md`
3. Desktop 壳层：`frontend-tauri.md`
4. 技术栈：`tech-stack.md`
5. 项目目录结构：`project-structure.md`

## 运行入口

- 启动与验收说明：[docs/tutorials/local-web-agent-quickstart.md](../tutorials/local-web-agent-quickstart.md)
