# 架构概览（当前运行态）

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-03
Review Due: 2026-06-15
Scope: cross-cutting

当前项目主线是 LangGraph Agent Server。本地 Web 前端通过 `@langchain/react` v1 `useStream` 直接连接 Agent Server v2 event streaming；后端 graph 使用显式 LangGraph `StateGraph`，并在同一个 Agent Server 上挂载 `backend/main.py` 提供本机管理 API。

## 1. 系统结构

```text
浏览器 / Tauri WebView
  └─ React + Vite
      ├─ ChatLayout
      │   ├─ @langchain/react useStream(transport="sse")
      │   ├─ thread history / run cancel / tool timeline
      │   ├─ right-side Persistent Task Board from agent_tasks
      │   ├─ Dlubal / RFEM / web capability toggles
      │   └─ RFEM high-risk approval respond()
      └─ Admin pages
          ├─ /admin/knowledge
          └─ /admin/mcp
                         │
                         ▼
LangGraph Agent Server（127.0.0.1:2024）
  ├─ graph id: agent
  ├─ langgraph.json -> backend/app/agent/graph.py:make_graph
  ├─ v2 event streaming
  └─ http.app -> backend/main.py:app
                         │
                         ▼
Explicit StateGraph
  ├─ 普通 agent/tool loop：agent -> ToolNode -> agent
  ├─ Knowledge Orchestrator：select sources -> retrieve -> grade -> rewrite/answer/no_answer
  ├─ Tool Registry：MCP / web / Dlubal tool metadata
  ├─ Prompt assembly：state/tools/skills/context/memory -> SystemMessages
  ├─ Error recovery：retry/backoff/reactive compact/output continuation
  ├─ Skill loading：backend/skills catalog + load_skill
  ├─ Persistent Task System：task_create/list/get/claim/complete + SQLite task graph
  ├─ Subtask delegation：task 隔离上下文同步子任务
  ├─ Tool selector：state flags + web intent subset
  ├─ RFEM tool policy：read/high risk + interrupt approval
  ├─ SQLite checkpoint：thread graph state
  └─ SQLite Store：结构化用户长期记忆
```

## 2. 主要通信

1. Chat streaming

- 前端入口：[src/components/ChatLayout.tsx](../../src/components/ChatLayout.tsx)
- Hook：`useStream({ apiUrl, assistantId, transport: "sse" })`
- 命令通道：`POST /threads/{thread_id}/commands`
- 事件流：`POST /threads/{thread_id}/stream/events`
- 取消运行：`stream.client.runs.cancel(threadId, runId, true, "interrupt")`
- RFEM 审批：`stream.respond({ type: "approve" | "reject" }, target)`

2. Auxiliary API

- 挂载入口：[backend/main.py](../../backend/main.py)
- 健康检查：`GET /health`
- 知识库管理：`/api/admin/knowledge/*`
- MCP 管理：`/api/admin/mcp/*`
- thread 能力开关持久化：`/api/threads/{thread_id}/capabilities`

3. Graph runtime

- Graph 配置：[langgraph.json](../../langgraph.json)
- Graph 工厂：[backend/app/agent/graph.py](../../backend/app/agent/graph.py)
- Agent Server schema/import 场景不加载远程工具；execution runtime 下通过 Tool Registry 装配工具。

## 3. 当前能力边界

已作为当前主线：

- LangGraph Agent Server v2 event streaming。
- 显式 LangGraph `StateGraph`，而不是单纯 `create_agent()`。
- `ToolNode` 执行工具调用。
- Tool Registry 统一描述 MCP、web search、Dlubal RAG 工具。
- 运行时系统提示词组装，按 state、实际绑定工具、skill catalog、context summary 与长期记忆生成多段 `SystemMessage`。
- 运行时错误恢复：429/529/timeout/5xx 重试、上下文超限 reactive compact、输出截断升级与续写。
- `backend/skills` 后端运行时技能目录与 `load_skill` 按需加载工具。
- Persistent Task System 持久任务图，支持跨会话任务、owner 认领与 `blocked_by` 依赖解锁。
- `task` 同步子任务委派，隔离子任务 messages，只返回摘要结论。
- Knowledge Orchestrator 多知识源编排；当前首个 source 是 Dlubal/RFEM Chroma 知识库。
- RFEM MCP 接入、高风险工具 interrupt 审批。
- SQLite checkpoint、SQLite Store 结构化长期记忆、SQLite admin store。
- Web 前端聊天页、历史会话、能力开关、工具 timeline 和本机 admin workbench。

不再作为当前主线：

- 自定义 FastAPI Chat Runtime：`/api/v1/chat/*`
- 自定义 WS 事件流：`/ws/v1/chat/*`
- old Agent Runtime：`/api/agent/*`、`/ws/agent/*`
- 前端 `runtimeClient`、`wsClient`、Zustand conversation store 主链路
- 管理端“模型配置/提示词版本/审计页”旧实现

## 4. 关键约束

- 当前 v2 streaming 依赖 `langgraph-api==0.9.0rc1` 与 `@langchain/react==1.0.4`。
- Windows 本地启动必须设置 `PYTHONUTF8=1` 和 `PYTHONIOENCODING=utf-8`。
- 不要安装 `langgraph-cli[inmem]`，该 extra 会把 `langgraph-api` 限制到 `<0.9.0`。
- Dlubal 知识库只有在 admin 状态为 `ready` 且 thread 开启 `dlubal_knowledge_enabled` 时才可用于回答。
- 运行时 skills 只从 `backend/skills` 加载；不要扫描 `.agents/.codex/.gemini` 等开发助手目录。
- RFEM 高风险工具会通过 LangGraph `interrupt()` 暂停，需要前端审批后继续。

## 5. 架构文档导航

1. 后端架构：`backend.md`
2. Web 前端：`frontend-web.md`
3. Desktop 壳层：`frontend-tauri.md`
4. 技术栈：`tech-stack.md`
5. 项目目录结构：`project-structure.md`
6. v2 streaming ADR：`../decisions/20260519-006-langgraph-agent-server-v2-streaming.md`
7. Tool Registry / RAG / RFEM ADR：`../decisions/20260601-007-tool-registry-and-agentic-rag.md`
8. Skill loading ADR：`../decisions/20260602-010-skill-loading.md`
9. System prompt assembly ADR：`../decisions/20260603-014-system-prompt-assembly.md`
10. Runtime error recovery ADR：`../decisions/20260603-015-runtime-error-recovery.md`
11. Persistent Task System ADR：`../decisions/20260603-016-persistent-task-system.md`

## 6. 运行入口

- 快速上手：[docs/tutorials/local-web-agent-quickstart.md](../tutorials/local-web-agent-quickstart.md)
