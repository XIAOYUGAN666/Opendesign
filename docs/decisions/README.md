# Decisions

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: cross-cutting

本目录保存 ADR（Architecture Decision Record）。ADR 记录历史决策和取舍，不等同于当前实现说明。当前运行态以最新 ADR、`docs/architecture/*`、`docs/reference/*` 和代码为准。

## 当前主线 ADR

- `20260519-006-langgraph-agent-server-v2-streaming.md`：Accepted；继续采用 LangGraph Agent Server v2 event streaming。
- `20260611-022-deep-agents-clean-core.md`：Accepted；当前 agent runtime 主线，采用 Deep Agents clean core。
- `20260615-024-backend-modular-monolith.md`：Accepted；当前后端目录、模块依赖和 Agent Server 资源边界。
- `20260617-025-assistant-ui-chat-runtime.md`：Accepted；当前聊天前端 runtime/primitives 主线，采用 assistant-ui + LangChain `useStream` adapter。

## 仍然部分适用的历史 ADR

- `20260321-001-tech-stack.md`：技术栈原则保留；AI 编排层已更新为 Deep Agents + LangChain + LangGraph。
- `20260327-002-runtime-architecture.md`：单轨 agent runtime 原则保留；旧 execute/status/retry/ws 链路已被 Agent Server v2 + Deep Agents 取代。
- `20260328-003-model-and-tool-strategy.md`：模型降级和工具治理原则保留；具体执行由 Deep Agents middleware、tool groups、MCP snapshot 与官方 HITL 承担。
- `20260601-007-tool-registry-and-agentic-rag.md`：RAG、tool metadata 和风险治理思想保留；旧 ToolNode 主链路已被 Deep Agents middleware / `interrupt_on` 取代。

## 已取代的历史 ADR

这些 ADR 保留为历史记录；其中 ADR-004 至 ADR-021 的运行主线已被 ADR-022 取代，ADR-023 的目录决策已被 ADR-024 取代：

- `20260330-004-chat-v1-runtime-layer.md`
- `20260515-005-chat-runtime-mainline.md`
- `20260601-008-todo-write-planning.md`
- `20260602-009-subtask-delegation.md`
- `20260602-010-skill-loading.md`
- `20260602-011-knowledge-orchestrator.md`
- `20260602-012-context-compaction.md`
- `20260603-013-long-term-memory.md`
- `20260603-014-system-prompt-assembly.md`
- `20260603-015-runtime-error-recovery.md`
- `20260603-016-persistent-task-system.md`
- `20260603-017-background-task-execution.md`
- `20260603-018-agent-teams.md`
- `20260603-019-team-protocols.md`
- `20260605-020-autonomous-task-claiming.md`
- `20260605-021-worktree-isolated-teammate-runner.md`
- `20260614-023-agent-coordinator-package-layout.md`：目录决策已被 ADR-024 取代。

## 新增 ADR 建议

1. 使用模板：`../templates/adr-template.md`
2. 文件命名：`YYYYMMDD-序号-标题.md`
3. 每条 ADR 只记录一个核心决策，并包含背景、权衡与回滚路径。
