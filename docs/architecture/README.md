# Architecture

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: cross-cutting

本目录描述当前系统如何运行。当前主线是 Deep Agents clean core，而不是旧的显式 StateGraph agent loop。

当前文档：

- `overview.md`：系统总览、模块边界和运行数据流
- `backend.md`：LangGraph Agent Server、Deep Agents graph、MCP、HITL、memory 和附件 backend
- `frontend-web.md`：React Web 工作台、assistant-ui runtime/primitives、MCP storage bridge 和附件 adapter
- `frontend-tauri.md`：Desktop 壳层架构
- `tech-stack.md`：当前依赖栈和版本边界
- `project-structure.md`：当前目录结构说明

维护建议：

1. 改动 `backend/app/agent/*`、`backend/app/modules/*`、`src/features/chat/*` 或 `langgraph.json` 时同步更新本目录。
2. 旧 ADR 可保留历史背景，但当前态说明必须以本目录为准。
3. 不要新增自研 streaming 协议文档；前端 UI 以 assistant-ui primitives 为准，底层事件流由 `@assistant-ui/react-langchain` 包装 `@langchain/react useStream`。
