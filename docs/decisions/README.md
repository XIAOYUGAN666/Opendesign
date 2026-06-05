# Decisions

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-05
Review Due: 2026-06-15
Scope: cross-cutting

本目录用于保存 ADR（Architecture Decision Record），记录关键技术与架构决策。

当前文档：

- `20260321-001-tech-stack.md`
- `20260327-002-runtime-architecture.md`
- `20260328-003-model-and-tool-strategy.md`
- `20260330-004-chat-v1-runtime-layer.md`（Superseded）
- `20260515-005-chat-runtime-mainline.md`（Superseded）
- `20260519-006-langgraph-agent-server-v2-streaming.md`（Accepted，当前运行主线）
- `20260601-007-tool-registry-and-agentic-rag.md`（Accepted，当前工具治理、Dlubal RAG 与 RFEM HITL 主线）
- `20260601-008-todo-write-planning.md`（Accepted，当前 TodoWrite 规划状态主线）
- `20260602-009-subtask-delegation.md`（Accepted，当前同步子任务委派工具主线）
- `20260602-010-skill-loading.md`（Accepted，当前后端运行时技能按需加载主线）
- `20260602-011-knowledge-orchestrator.md`（Accepted，当前多知识源编排主线）
- `20260602-012-context-compaction.md`（Accepted，当前长会话上下文压缩主线）
- `20260603-013-long-term-memory.md`（Accepted，当前结构化长期记忆主线）
- `20260603-014-system-prompt-assembly.md`（Accepted，当前运行时系统提示词组装主线）
- `20260603-015-runtime-error-recovery.md`（Accepted，当前运行时错误恢复主线）
- `20260603-016-persistent-task-system.md`（Accepted，当前持久任务图主线）
- `20260603-017-background-task-execution.md`（Accepted，当前后台任务执行主线）
- `20260603-018-agent-teams.md`（Accepted，当前 Agent Teams 通信与队友观测主线）
- `20260603-019-team-protocols.md`（Accepted，当前 Agent Teams 请求-响应协议主线）
- `20260605-020-autonomous-task-claiming.md`（Accepted，当前队友空闲自动认领持久任务主线）
- `20260605-021-worktree-isolated-teammate-runner.md`（Accepted，当前 worktree 隔离 teammate runner 主线）

新增 ADR 建议：

1. 使用模板：`../templates/adr-template.md`
2. 文件命名：`YYYYMMDD-序号-标题.md`（例如 `20260329-004-observability-strategy.md`）
3. 每条 ADR 只记录一个核心决策，并包含背景、权衡与回滚路径
