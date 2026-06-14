# ADR-008: TodoWrite Planning Tool

Owner: OpenDesign Team
Status: Superseded by ADR-022
Last Updated: 2026-06-14
Review Due: 2026-06-30
Scope: backend/frontend

Current note: ADR-022 is the current Deep Agents clean core runtime decision. This ADR is retained as historical context.

## 背景

当前 Agent 已具备 Tool Registry、Tool Hooks、RFEM HITL 和 Dlubal RAG，但长任务仍缺少可观察的计划状态。复杂实现、调试或重构任务如果只依赖模型上下文，容易在多轮工具调用后丢失原始步骤。

## 决策

引入内置 `todo_write` planning tool：

- 工具默认启用，归类为 `builtin/planning`。
- 工具不执行外部动作，只维护当前 LangGraph thread 的 todo state。
- todo item 只包含 `content` 和 `status`，状态限定为 `pending`、`in_progress`、`completed`。
- 工具返回 LangGraph `Command(update=...)`，写入 `agent_todos` 并重置 `todo_rounds_since_update`。
- 模型节点在连续非 todo 工具轮次后注入 reminder，提醒模型更新计划。
- 前端 Run Inspector 从 `stream.values.agent_todos` 展示 Current Plan。

## 取舍

优点：

- 保持显式 `StateGraph`，不引入 Deep Agents。
- 计划状态随 checkpoint 按 thread 保存，不需要新的数据库表。
- 前端能直接看到模型的当前计划，便于调试和用户监督。
- `todo_write` 作为普通 LangChain tool 进入现有 registry，不破坏 s02/s04 的工具治理主线。

代价：

- 当前是平铺 todo 列表，不支持依赖图、ownership、并发锁或跨 thread 持久任务。
- reminder 是轻量启发式，只提醒更新计划，不强制模型必须调用工具。
- Current Plan 依赖 `values` 投影，前端不会单独持久化计划。

## 后果

- 新增长任务能力时，应优先复用 `agent_todos`，不要新增并行的前端-only task list。
- 后续如果需要依赖图、任务拆分或持久化任务系统，应作为新的 Task System 决策推进，而不是扩展 `todo_write` 成复杂任务管理器。

## 回滚

1. 从 `build_tool_registry(...)` 移除 `todo_write`。
2. 从 `AgentState` 移除 `agent_todos` 与 `todo_rounds_since_update`。
3. 移除模型节点的 todo reminder。
4. 移除 Run Inspector 的 Current Plan 区域。
