# ADR-017: Background Task Execution

Owner: OpenDesign Team
Status: Accepted
Last Updated: 2026-06-03
Review Due: 2026-06-30
Scope: backend

## 背景

学习仓库 `s13_background_tasks` 的核心思想是：慢工具不应阻塞 Agent 主循环。模型显式请求后台执行后，工具先返回占位结果，真实执行在后台继续；完成后以独立通知注入后续模型上下文。

OpenDesign 当前主线是显式 LangGraph `StateGraph`，工具执行集中在 `ToolNode.awrap_tool_call`，并已有 `task` 子任务委派、Persistent Task System、SQLite checkpoint/store 和前端运行状态面板。这里需要吸收 s13 的执行策略，而不是照搬教学版 bash/线程结构。

## 决策

- 保持现有 `StateGraph`，不迁移到 LangChain `create_agent()`，不引入 Deep Agents。
- 不新增本地 shell/bash 工具；第一版只允许内置 `task` 子任务通过 `run_in_background=true` 后台执行。
- 新增 [backend/app/agent/runtime/background_tasks.py](../../backend/app/agent/runtime/background_tasks.py)，提供 `BackgroundTaskStore` 与 `BackgroundTaskManager`。
- 后台任务写入 SQLite `background_tasks` 表，状态为 `running`、`completed`、`failed`。
- `ToolHookRegistry.awrap_tool_call` 在 pre-tool hooks 完成后检查 `run_in_background`，命中时立即返回占位 `ToolMessage`，并用 `asyncio.create_task(...)` 执行真实工具调用。
- 后台执行前会移除 `run_in_background` 控制参数，避免污染原工具业务参数。
- 新增 graph state 字段 `background_tasks` 与 `background_notifications`。
- `_build_graph(...)` 在入口和普通工具执行后接入 `background_notifications_*` 节点，收集完成通知并刷新 state 快照。
- 完成通知以 `<task_notification>` 文本进入系统提示词 section，而不是追加到 `messages`，避免干扰 `latest_user_text`、知识源路由和前端用户消息展示。
- 新增 `OPENDESIGN_BACKGROUND_TASK_DB`，默认 `.langgraph_api/opendesign-background-tasks.sqlite`。
- 前端 Run Events Panel 只读展示 `stream.values.background_tasks`。

## 取舍

优点：

- 慢的独立子任务不会阻塞父 Agent 继续推理。
- 后台执行仍经过现有 ToolNode hook 边界，不绕过权限和参数编辑逻辑。
- 通知注入适配当前 LangGraph 架构，不污染聊天消息序列。
- 前端复用现有 v2 event streaming state 投影，不新增聊天协议。

代价：

- 第一版不支持停止后台任务、重启后恢复正在运行的进程、输出文件追踪或停滞看门狗。
- 后台任务是当前 Python 进程内的 `asyncio.Task`；服务重启后 running 任务不会自动恢复。
- 目前只支持 `task`，不支持 MCP/RFEM 高风险写工具后台化。

## 后果

- 后续如要支持 shell 命令、MCP 慢操作或取消能力，必须先新增风险评估和测试，不应直接扩大 `BACKGROUND_ENABLED_TOOLS`。
- s14 cron scheduler 可复用 `BackgroundTaskStore` 的状态/通知格式，但应另建调度入口。
- 前端应继续把 `background_tasks` 当只读运行观测，不把它等同于 Persistent Task System。

## 回滚

1. 从 [backend/app/agent/graph.py](../../backend/app/agent/graph.py) 移除 `background_notifications_*` 节点和 manager 注入。
2. 从 [backend/app/agent/tools/hooks.py](../../backend/app/agent/tools/hooks.py) 移除 `background_task_manager` 分支。
3. 删除 [backend/app/agent/runtime/background_tasks.py](../../backend/app/agent/runtime/background_tasks.py)。
4. 从 [backend/app/agent/tools/tasks.py](../../backend/app/agent/tools/tasks.py) 移除 `run_in_background` 参数。
5. 从前端移除 `background_tasks` 归一化和 Run Events Panel 展示。
