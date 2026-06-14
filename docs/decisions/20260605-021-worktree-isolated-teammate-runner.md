# ADR-021: Worktree Isolated Teammate Runner

Owner: OpenDesign Team
Status: Superseded by ADR-022
Last Updated: 2026-06-14
Review Due: 2026-06-19
Scope: backend

Current note: ADR-022 is the current Deep Agents clean core runtime decision. This ADR is retained as historical context.

## 背景

ADR-020 让 Agent Teams 的 idle loop 能自动认领 Persistent Task System 中可开始的任务，但队友仍然只是协议与通知对象：它会 claim task，却不会在隔离工作区中执行任务。`s18_worktree_isolation` 的核心思想要求每个任务拥有独立 git worktree，并且队友工具调用必须落在绑定 worktree 的 cwd 内，避免主工作区被后台任务误改。

## 决策

在现有显式 `StateGraph` 架构内新增 worktree-isolated teammate runner，不迁移到 `create_agent()`，不引入 Deep Agents。

具体决策：

- `AgentTask` 新增 `worktree` 字段，状态扩展为 `failed`。
- 新增 `WorktreeManager`，负责 worktree name 校验、`git worktree add`、任务绑定、cwd 解析和事件 JSONL。
- 新增 `worktree_create` 与 `worktree_bind_task` builtin tools，作为父 Agent 创建/绑定隔离工作区的入口。
- 新增 `TeammateTaskRunner`。当 team idle loop 配置了 runner 时，只认领已绑定且 cwd 存在的任务；认领后用 `TeammateExecutionContext` 调用可替换 executor，并在完成/失败时更新 task 与 teammate 状态。
- 默认 executor 复用现有 `TaskExecutor` 子循环和 ToolNode hook，而不是新建另一套 agent 框架。
- 新增 `WorktreeCwdHook`。当 state 中存在 `execution_cwd` 时，所有声明 `cwd` 或 `working_directory` 参数的工具调用都会被强制指向绑定 worktree。

## 后果

收益：

- 队友从“会 claim 的协议对象”升级为能执行任务的 worker。
- worktree cwd 进入统一 execution context，子任务工具调用不绕过现有 ToolNode hook。
- 未绑定 worktree 的任务在 runner 模式下不会被自动认领，避免无隔离执行。

代价：

- 当前 runner 仍复用 `TaskExecutor` 的 read-only 工具裁剪；项目尚未新增通用 shell/file-edit 工具。
- 已有任务数据库会在首次连接时迁移 `worktree` 列；前端需要接受 `failed` 状态。
- worktree 删除、保留和脏工作区清理策略尚未作为工具暴露，后续应单独补齐。

## 回滚

- 停用 runner：构造 `AgentTeamManager` 时不传 `teammate_runner`，idle loop 会回到 ADR-020 的自动 claim 通知模式。
- 停用 worktree 工具：从 Tool Registry 移除 `build_worktree_tools(...)` 注册。
- 数据层无需回滚 `worktree` 列；旧代码可忽略该列。
