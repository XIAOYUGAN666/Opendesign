# ADR-009: Subtask Delegation Tool

Owner: OpenDesign Team
Status: Superseded by ADR-022
Last Updated: 2026-06-14
Review Due: 2026-06-30
Scope: backend

Current note: ADR-022 is the current Deep Agents clean core runtime decision. This ADR is retained as historical context.

## 背景

当前 Agent 已具备显式 LangGraph `StateGraph`、Tool Registry、Tool Hooks、RFEM HITL、Dlubal RAG 和 `todo_write` planning。`todo_write` 能维护长任务计划，但它不隔离上下文；复杂资料排查或跨工具调查仍可能把大量中间消息写回父会话，稀释父 Agent 对原始目标的注意力。

学习仓库 s06 的核心思想是：父 Agent 通过 `task` 委派一个可独立完成的子任务，子任务使用全新的 messages 上下文运行，最后只把结论返回给父 Agent。中间探索过程不污染父上下文，但工具权限和安全策略不能绕过。

## 决策

引入内置 `task` delegation tool：

- `task` 作为 `builtin/delegation` 工具进入 Tool Registry，默认启用。
- `task` 由 `backend/app/agent/tools/tasks.py` 实现。
- 子任务使用隔离的 messages：`SystemMessage(SUBTASK_SYSTEM_PROMPT)` + `HumanMessage(description)`。
- 子任务只返回最终摘要文本；父 graph state 不保存子任务中间 messages。
- 子任务最多运行 `DEFAULT_SUBTASK_MAX_TURNS = 8` 轮，超过后返回可读兜底。
- 子任务工具集只包含当前 state 启用、read-only、无需确认的工具。
- 子任务显式排除 `task` 和 `todo_write`，防止递归委派和把计划工具当执行器。
- Web 工具仍需要 thread 开关和本轮 intent；Dlubal/RFEM read tools 仍受对应 capability flag 控制。
- 子任务工具调用继续通过 `ToolNode` 执行，并复用 `ToolHookRegistry.awrap_tool_call`，不绕过现有 hook 边界。

## 取舍

优点：

- 保持当前显式 `StateGraph` 主线，不引入 LangChain `create_agent()` 作为主编排入口。
- 不引入 Deep Agents，也不照搬教学仓库的 bash/read/write/edit/glob 工具结构。
- 以 Tool Registry metadata 为准裁剪子任务工具，和现有 s02/s04 工具治理主线一致。
- 父上下文只接收结论，降低复杂调查对父 messages 的污染。

代价：

- 第一版是同步委派，父 Agent 会等待子任务完成。
- 第一版不开放高风险 RFEM 修改类工具；需要修改模型或外部系统状态时仍由父 Agent 显式调用并走 HITL。
- 子任务内部过程默认不在前端展开为独立子图 UI；当前通过普通 `task` tool call 观察入口和摘要。
- 子任务使用固定轮数上限，而不是持久任务系统、依赖图或后台任务。

## 后果

- `task` 不替代 `todo_write`：计划仍由 `todo_write` 维护，委派由 `task` 执行。
- 新增工具如果希望进入子任务，必须在 Tool Registry 中正确声明 `read_only`、`requires_flag` 与 `requires_confirmation`。
- 后续如需异步后台子任务，应按 s13 background tasks 另开 ADR，而不是扩展当前同步 `task` 工具。
- 后续如需持久任务依赖图，应按 Task System 决策推进，而不是把 `todo_write` 或 `task` 扩展成任务数据库。

## 回滚

1. 从 `build_tool_registry(...)` 移除 `build_task_tool(...)` 注册。
2. 从系统提示词移除 `task` 委派说明。
3. 删除 `backend/app/agent/tools/tasks.py` 和对应测试。
4. 同步移除本文档、架构文档和 AI 策略中的 `task` 描述。
