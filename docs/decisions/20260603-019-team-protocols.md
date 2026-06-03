# ADR-019: Team Protocols

Owner: OpenDesign Team
Status: Accepted
Last Updated: 2026-06-03
Review Due: 2026-06-30
Scope: backend, frontend

## 背景

`s16_team_protocols` 在 s15 队友通信层之上加入结构化协议：请求和响应共享 `request_id`，运行时记录 `pending -> approved/rejected` 状态，并在消费 inbox 时先按消息类型路由协议响应，再把消息注入给 Lead。

OpenDesign 已经有 LangGraph `StateGraph`、SQLite Agent Teams runtime、Tool Registry、RFEM HITL 和前端运行事件面板。本次应把 s16 的协议思想加到现有团队通信层，而不是改成 `create_agent()`、引入 Deep Agents，或照搬教学版线程结构。

## 决策

- 保持现有 LangGraph `StateGraph` 主线。
- 在 [backend/app/agent/runtime/team.py](../../backend/app/agent/runtime/team.py) 中扩展 `team_messages.metadata_json`，并新增 `team_protocol_requests` 表。
- 新增 `TeamProtocolRequest`，字段包含 `request_id`、`type`、`sender`、`target`、`status`、`payload`、`response_content` 和时间戳。
- `AgentTeamManager.collect_notifications(...)` 在格式化通知前路由 `*_response` 消息，并通过 `request_id` 更新协议状态。
- 支持两类协议：
  - `shutdown_request` / `shutdown_response`
  - `plan_approval_request` / `plan_approval_response`
- 支持 `permission_approval_request` / `permission_approval_response`，用于队友高风险动作的权限冒泡。
- 新增父 Agent 工具：`team_request_shutdown`、`team_request_plan`、`team_review_plan`。
- 新增父 Agent 工具：`team_review_permission`，用于回复队友冒泡的高风险权限请求。
- `AgentTeamManager` 可启用 teammate idle mailbox loop；队友注册后会启动长期后台轮询，只消费协议消息，不吞掉普通任务消息。
- idle loop 收到 `shutdown_request` 后回复 `shutdown_response`，标记队友 `completed` 并停止自身。
- `team_request_plan` 只向队友发送 `plan_request`；真正的 `plan_approval` 协议记录由 `submit_plan(...)` 运行时能力创建，供后续真实队友执行器复用。
- Graph state 新增 `team_protocols`，由 team notification 节点和 team tools 刷新。
- `team_protocols` 进入系统提示词独立 section，不追加到 `messages`。
- 前端 Run Events Panel 只读展示协议 request id、类型、双方和状态。

## 取舍

优点：

- 请求和响应可追踪，不再依赖松散文本。
- 类型校验避免 `shutdown_response` 误批准 `plan_approval`。
- `team_check_inbox` 和 graph 自动收件路径复用同一协议路由逻辑。
- 协议状态通过已有 v2 graph state stream 进入前端，不新增 HTTP 协议。
- 继续复用现有 Tool Registry 和 LangGraph `Command(update=...)` 模式。
- teammate idle loop 只消费协议消息，因此不会把普通 `task_assignment` 或 Lead 消息从未来执行器手里抢走。
- 高风险 teammate 动作先变成 `permission_approval` 请求，未审批前不会执行。

代价：

- 当前 idle loop 是 mailbox/protocol loop，不是完整的多轮 LLM teammate runner。
- permission bubbling 当前提供请求-响应门控和不执行保障，不自动恢复并执行原高风险动作。
- 用户审批仍由现有 RFEM HITL `interrupt()` / resume 负责；队友协议只处理队友之间的 request-response。
- `team_request_plan` 是“要求提交计划”的消息，不直接创建 approval request。

## 后果

- 后续如果实现完整队友执行器，应在 LLM turn 后复用当前 idle mailbox loop，并通过 `TeamPermissionGate` 拦截高风险工具。
- 如果未来要做 teammate permission bubbling，应接入现有 `ToolHookRegistry` / `PermissionPolicy`，不要让队友绕过父 Agent 的用户审批。
- 前端协议面板是观测面，不提供手动审批按钮；审批仍由 Agent 工具 `team_review_plan` / `team_review_permission` 执行。

## 回滚

1. 从 [backend/app/agent/runtime/team.py](../../backend/app/agent/runtime/team.py) 移除 `team_protocol_requests` 与消息 metadata 路由。
2. 从 [backend/app/agent/tools/team.py](../../backend/app/agent/tools/team.py) 移除 `team_request_shutdown`、`team_request_plan`、`team_review_plan`、`team_review_permission`。
3. 从 [backend/app/agent/state.py](../../backend/app/agent/state.py)、[backend/app/agent/nodes.py](../../backend/app/agent/nodes.py) 和 [backend/app/agent/prompting.py](../../backend/app/agent/prompting.py) 移除 `team_protocols`。
4. 从前端移除 `team_protocols` normalizer 与 Run Events Panel 展示。
5. 删除本文档和对应测试。
