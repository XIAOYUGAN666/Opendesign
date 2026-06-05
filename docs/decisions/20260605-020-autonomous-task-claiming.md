# ADR-020: Autonomous Task Claiming

Owner: OpenDesign Team
Status: Accepted
Last Updated: 2026-06-05
Review Due: 2026-06-30
Scope: backend, frontend

## 背景

学习仓库 `s17_autonomous_agents` 的核心思想是：队友在空闲时不必等待 Lead 逐个分配任务，而是主动查看任务看板，认领 `pending`、无 owner、依赖已完成的任务；同时 shutdown 等协议消息必须优先处理。

OpenDesign 已经具备 Persistent Task System、Agent Teams、team protocol idle loop、Graph state streaming 和前端持久任务看板。本次应把 s17 的“自己看板，自己认领”思想接到现有 `StateGraph` 架构里，而不是改成 `create_agent()`、引入 Deep Agents，或照搬教学版文件结构。

## 决策

- 保持现有显式 LangGraph `StateGraph` 主线。
- 在 [backend/app/agent/runtime/task_system.py](../../backend/app/agent/runtime/task_system.py) 中新增 `AgentTaskStore.list_claimable_tasks()`，只返回 `pending`、无 owner、所有 `blocked_by` 依赖已完成的任务，并按创建时间稳定排序。
- `AgentTaskStore.claim_task(...)` 在原子事务内显式拒绝已有 owner 的 pending 任务，避免异常或旧数据被新 owner 覆盖。
- `AgentTeamManager` 可选持有 `AgentTaskStore`；未传入时团队运行时行为保持不变。
- `TeamIdleLoopService.process_once(...)` 继续优先消费 `shutdown_request`、plan approval response 和 permission approval response。若本轮未 shutdown 且存在 `task_store`，再尝试认领第一项可开始任务。
- auto-claim 成功后，任务进入 `in_progress`，owner 为队友名称；队友状态标记为 `active`；Lead inbox 收到 `task_claimed` 消息，作为 `team_notifications` 进入后续 prompt。
- idle loop 仍不消费普通 `task_assignment` 或 Lead message，避免抢走未来完整 teammate runner 的输入。
- 在 [backend/app/agent/nodes.py](../../backend/app/agent/nodes.py) 中新增 task snapshot 节点，把 Persistent Task System 当前快照刷新到 `agent_tasks` graph state。
- [backend/app/agent/graph.py](../../backend/app/agent/graph.py) 在入口和普通工具执行后接入 task snapshot 节点，使后台 auto-claim 能通过现有 v2 state stream 反映到前端任务看板。
- 运行时 `make_graph(...)` 使用同一个任务数据库路径初始化 task snapshot 与 team idle auto-claim。

## 取舍

优点：

- Lead 只需要创建任务和启动队友，空闲队友可自动认领已解锁任务。
- 复用现有 SQLite 任务图与 `BEGIN IMMEDIATE` 原子认领，不新增文件锁或另一套任务队列。
- 复用现有 team notification prompt 注入和前端 Task Board，不新增 UI 协议。
- shutdown 仍优先于 auto-claim，避免队友在关机请求后继续领活。

代价：

- 当前实现只做 autonomous claim，不实现完整多轮 LLM teammate runner。
- auto-claim 后任务不会自动完成；完成仍由后续队友执行器或父 Agent 工具调用 `task_complete`。
- 普通 teammate inbox 仍保留给未来执行器，不在 idle loop 中注入或处理。
- 第一版只认领第一项可开始任务，避免一个 idle tick 中批量占用任务。

## 后果

- 前端持久任务看板可观察后台认领后的 owner 与状态变化。
- 后续实现真实 teammate runner 时，应读取未消费普通 inbox，并在认领任务后进入受控 WORK 阶段；不应绕过 `TeamPermissionGate` 或 Tool Registry hooks。
- 后续 s18 worktree isolation 可把已认领的 task id 作为隔离工作目录或分支的绑定点。
- 如需生产级多进程部署，应继续保留当前 `claim_task` 语义，并将 SQLite 存储迁移到服务端管理的持久存储或 Postgres。

## 回滚

1. 从 [backend/app/agent/runtime/team.py](../../backend/app/agent/runtime/team.py) 移除 `AgentTeamManager.task_store` 与 idle loop auto-claim 逻辑。
2. 从 [backend/app/agent/nodes.py](../../backend/app/agent/nodes.py) 移除 task snapshot node。
3. 从 [backend/app/agent/graph.py](../../backend/app/agent/graph.py) 移除 `task_store` 参数、task snapshot 接线和 `make_graph(...)` 中的 task store 共享。
4. 从 [backend/app/agent/runtime/task_system.py](../../backend/app/agent/runtime/task_system.py) 移除 `list_claimable_tasks()`；可保留 owner 防覆盖检查作为数据安全修复。
5. 删除本文档和对应测试。
