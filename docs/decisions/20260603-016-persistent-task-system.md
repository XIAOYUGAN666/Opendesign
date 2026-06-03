# ADR-016: Persistent Task System

Owner: OpenDesign Team
Status: Accepted
Last Updated: 2026-06-03
Review Due: 2026-06-30
Scope: backend

## 背景

学习仓库 `s12_task_system` 的核心思想是：大目标不能只靠当前会话里的 todo list 管理。需要一个可跨会话恢复的任务图，每个任务有独立 ID、状态、owner 和 `blocked_by` 依赖，只有依赖全部完成后才能被认领。

OpenDesign 已有两套相关但不同的能力：

- `todo_write`：维护当前 LangGraph thread 的执行计划。
- `task`：同步启动隔离上下文子任务，只把摘要返回父 Agent。

两者都不是持久任务图。ADR-008 与 ADR-009 已明确要求后续持久依赖图按新的 Task System 决策推进，不把 `todo_write` 或 `task` 扩展成任务数据库。

## 决策

新增独立 Persistent Task System：

- 新增 [backend/app/agent/runtime/task_system.py](../../backend/app/agent/runtime/task_system.py)，实现 `AgentTaskStore`、`AgentTask` 与 SQLite `agent_tasks` 表。
- 新增 [backend/app/agent/tools/task_system.py](../../backend/app/agent/tools/task_system.py)，提供 `task_create`、`task_list`、`task_get`、`task_claim`、`task_complete` 五个 LangChain tools。
- 每个任务包含 `id`、`subject`、`description`、`status`、`owner`、`blocked_by`、`created_at`、`updated_at`。
- 状态机为 `pending -> in_progress -> completed`。
- `task_claim` 使用 SQLite `BEGIN IMMEDIATE` 事务做原子认领；依赖缺失或未完成时返回 blocked，不修改任务。
- `task_complete` 只允许完成 `in_progress` 任务，并返回刚被解锁的下游任务 ID。
- 工具执行返回 LangGraph `Command(update=...)`，同时写入 `ToolMessage` 和当前 `agent_tasks` 快照。
- Tool Registry 将五个工具归类为 `builtin/task_system`，默认启用。
- `task_list` 与 `task_get` 是 read-only；`task_create`、`task_claim`、`task_complete` 会修改本地任务库。
- Subtask delegation 显式排除 Task System 工具，避免子任务污染父级任务图。
- 新增 `OPENDESIGN_TASK_SYSTEM_DB`，默认 `.langgraph_api/opendesign-tasks.sqlite`。

保持当前显式 LangGraph `StateGraph`，不改为 LangChain `create_agent()`，也不引入 Deep Agents。

## 取舍

优点：

- 明确区分当前计划、子任务委派和持久任务图。
- SQLite 原子事务足以支撑本地多工具调用和未来多 agent 认领。
- 工具仍通过现有 Tool Registry、ToolNode 和 hooks 边界运行。
- `agent_tasks` 快照进入 graph state，便于后续前端看板或运行观测接入。

代价：

- 第一版不实现环检测，只按 `blocked_by` 做依赖完成检查；创建环会导致相关任务无法自然解锁。
- 第一版不提供 release/unassign 路径，异常中断后的任务重置留给后续 s13/s15/s17 相关能力。
- 第一版不新增前端任务看板；前端仍只展示 `todo_write` Current Plan。
- 任务库是本地 SQLite，不是多用户生产级调度系统。

## 后果

- 后续 background tasks、agent teams、autonomous agents 或 worktree isolation 应优先挂靠 Task System 的任务 ID。
- 新增任务系统 UI 时，应读取 `agent_tasks` 或通过辅助 API 查询 SQLite store，不应复制一套前端-only task list。
- 新工具若进入 Task System，必须继续遵守 Tool Registry metadata 和 subtask exclusion 边界。
- 如需并发更强的生产部署，应将 SQLite store 迁移到 server-managed persistent store 或 Postgres，并保留当前工具语义。

## 回滚

1. 从 [backend/app/agent/tools/registry.py](../../backend/app/agent/tools/registry.py) 移除 `build_task_system_tools(...)` 注册。
2. 删除 [backend/app/agent/tools/task_system.py](../../backend/app/agent/tools/task_system.py)。
3. 删除 [backend/app/agent/runtime/task_system.py](../../backend/app/agent/runtime/task_system.py)。
4. 从 [backend/app/agent/state.py](../../backend/app/agent/state.py) 移除 `agent_tasks`。
5. 从 [backend/app/runtime/config.py](../../backend/app/runtime/config.py) 移除 `OPENDESIGN_TASK_SYSTEM_DB` 配置。
6. 删除 Task System 测试与本文档。
