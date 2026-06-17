# Superpowers Plans and Specs

Owner: OpenDesign Team
Status: Historical records
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: implementation process

本目录保存 Superpowers 工作流产生的计划和设计规格。它们记录“当时准备怎么做”和“当时为什么这么设计”，不是当前运行态 API 或架构的唯一事实源。

当前项目事实以这些文档为准：

- `../architecture/overview.md`
- `../architecture/backend.md`
- `../architecture/frontend-web.md`
- `../reference/api-chat-runtime.md`
- `../reference/ai-strategy.md`
- `../reference/configuration.md`
- `../decisions/20260611-022-deep-agents-clean-core.md`
- `../decisions/20260615-024-backend-modular-monolith.md`
- `../decisions/20260617-025-assistant-ui-chat-runtime.md`

## 当前已落地主线

`plans/2026-06-11-opendesign-deep-agents-clean-core-implementation.md`、`specs/2026-06-11-opendesign-deep-agents-clean-core-design.md`、`plans/2026-06-17-assistant-ui-chat-refactor.md` 和 `specs/2026-06-16-assistant-ui-chat-refactor-design.md` 对应的实施已经落地为当前主线：

- 后端通过 `backend/app/agent/graph.py` 暴露 LangGraph graph。
- graph 由 `backend/app/agent/coordinator/factory.py` 中的 `create_deep_agent` coordinator 工厂构建。
- 共享 tool catalog、MCP/web tools 和通用 tool policy 位于 `backend/app/agent/capabilities`。
- 产品功能位于 `backend/app/modules`，历史 plan/spec 中的旧包路径不代表当前目录。
- 前端通过 assistant-ui primitives 和 `@assistant-ui/react-langchain useStreamRuntime` 接入官方事件流。
- MCP、attachments、subagents、todos、HITL 和 memory 均通过 Deep Agents / LangChain / LangGraph 官方能力或 middleware 实现。

## 阅读规则

- 需要了解当前系统怎么运行时，先看 `../architecture/*` 和 `../reference/*`。
- 需要了解某次实施的任务拆分、验收命令或历史取舍时，再看本目录下的 plan/spec。
- 旧 plan/spec 中提到的自研 streaming、旧 ToolNode 主循环、`todo_write`、`load_skill`、`compact`、`agent_tasks`、team 协议、右侧 Agent State panels、`McpThreadDialog` 或旧附件 draft UI 属于历史方案；当前后端主线以 ADR-022 为准，当前聊天前端主线以 ADR-025 为准。
