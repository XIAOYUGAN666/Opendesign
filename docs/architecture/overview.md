# 架构概览（当前运行态）

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-20
Review Due: 2026-06-15
Scope: cross-cutting

当前项目已切换为 LangGraph Agent Server 主线。前端不再调用自定义 `/api/v1/chat/*`、`/ws/v1/chat/*`、旧 `/api/agent/*` 或自研 REST/WS runtime，而是通过 `@langchain/react` v1 的 `useStream` 直接连接本地 LangGraph Agent Server。

## 系统结构

```text
浏览器（Web UI）
  └─ React + Vite
      └─ @langchain/react useStream
          ├─ POST /threads/{thread_id}/commands
          └─ POST /threads/{thread_id}/stream/events
                         │
                         ▼
LangGraph Agent Server（127.0.0.1:2024）
  ├─ graph id: agent
  ├─ langgraph-api==0.9.0rc1
  ├─ FF_V2_EVENT_STREAMING=true
  └─ backend/app/agent/graph.py:make_graph
      └─ Explicit LangGraph StateGraph
          ├─ model_factory(provider:model)
          ├─ SQLite checkpoint
          ├─ SQLite long-term memory store
          ├─ model retry / optional fallback
          ├─ tool selection before bind_tools
          └─ MultiServerMCPClient(backend/mcp.json)
```

## 主要通信

1. 前端应用

- 入口：`http://127.0.0.1:1420/`
- 主要组件：[src/components/ChatLayout.tsx](../../src/components/ChatLayout.tsx)
- Hook：`useStream({ apiUrl, assistantId, transport: "sse" })`

2. Agent Server

- API 文档：`http://127.0.0.1:2024/docs`
- OpenAPI：`http://127.0.0.1:2024/openapi.json`
- Graph 配置：[langgraph.json](../../langgraph.json)
- Graph 入口：[backend/app/agent/graph.py](../../backend/app/agent/graph.py)

3. v2 event streaming

- 命令通道：`POST /threads/{thread_id}/commands`
- 事件流：`POST /threads/{thread_id}/stream/events`
- 旧稳定接口 `/threads/{thread_id}/runs/stream` 不再作为当前前端主路径。

## 当前边界

1. 已保留并作为唯一主线

- LangGraph Agent Server
- `@langchain/react` v1 `useStream`
- 显式 LangGraph `StateGraph` agent/tool loop
- MCP 工具只通过 `backend/mcp.json` 加载
- Markdown 消息渲染、历史会话列表、运行中取消与工具调用状态面板

2. 已下线或不再使用

- 自定义 FastAPI Chat Runtime API：`/api/v1/chat/*`
- 自定义 WS 事件流：`/ws/v1/chat/*`
- legacy chat：`/api/sessions`、`/ws/chat/*`
- old Agent Runtime：`/api/agent/*`、`/ws/agent/*`
- 前端 `runtimeClient`、`wsClient`、Zustand conversation store 主链路

3. 已知约束

- v2 event streaming 当前依赖 `langgraph-api==0.9.0rc1`，属于 RC 版本。
- 本地 Windows 启动必须设置 `PYTHONUTF8=1`，否则 RC 包读取 OpenAPI 资源时可能触发 GBK 解码错误。
- `langgraph-cli[inmem]==0.4.26` 会把 `langgraph-api` 限制到 `<0.9.0`，因此当前依赖使用 `langgraph-cli==0.4.26` + 显式 `langgraph-api==0.9.0rc1` + `langgraph>=1.2.0` + `langchain-core>=1.4.0` + `langgraph-runtime-inmem==0.29.0.dev3`。
- 图状态默认持久化到 SQLite checkpoint，用户维度长期记忆默认持久化到 SQLite Store；若 Agent Server thread 元数据被清理，前端仍会清理 stale thread 并切到新线程。

## 架构文档导航

1. 后端架构：`backend.md`
2. Web 前端：`frontend-web.md`
3. Desktop 壳层：`frontend-tauri.md`
4. 技术栈：`tech-stack.md`
5. 项目目录结构：`project-structure.md`
6. v2 streaming ADR：`../decisions/20260519-006-langgraph-agent-server-v2-streaming.md`

## 运行入口

- 快速上手：[docs/tutorials/local-web-agent-quickstart.md](../tutorials/local-web-agent-quickstart.md)

