# ADR 0012：使用 action-bound permit gate 约束模型工具

## Context

ADR 0006 已将 permission profile 定义为 Agent Server-owned、application-global 的
持久记录，但没有冻结 profile snapshot、模型 tool call、human/reviewer 决定和真实
side effect 之间的精确边界。若 Thread metadata、run input、checkpoint update、模型
文本或 WebView payload 能够写入这些值，或直接以一次 reviewer/human 决定调用工具，
就会产生 client-controlled policy、跨代 sandbox replay 或重放时重复 side effect。

ADR 0002 保持 MCP Provider 为 schema 和外部 side effect owner，ADR 0004 和 ADR 0010
保持 api-server 为 Workspace snapshot、lease、ChangeSet 与本机 apply owner。它们不
提供 application-global profile admission、一次性 execution permit 或 ambiguous
dispatch 的 fail-closed 语义。

## Decision

Phase 4 在不改变 api-server、E2B 或 Provider ownership 的前提下，采用 action-bound
permission gate。

- Agent Server 是 `ApplicationPermissionProfile`、冻结的 profile/revision、normalized
  action identity、reviewer terminal result、Thread approval grant、single-use execution
  permit 以及 execution-attempt claim 的唯一 owner。它们不来自 Frontend、Tauri、Thread
  metadata、runConfig、checkpoint input 或模型内容。
- 新 Project run 先取得 admission ticket，冻结 profile/revision，才可取得 Workspace
  lease 或创建/连接 E2B generation。Ask/Auto mutation 在 Store commit 期间关闭新 admission，
  不重写已有 ticket；Store 不可用或写入不确定时保持 fail closed。
- 所有 model-visible built-in file/execute、application 和已注册 MCP action 都先 canonical
  normalize，再经过 hard deny、pure policy、human/automatic review、checkpointed permit 和
  immediate execution gate。Deep Agents filesystem permissions 只是文件路由的纵深防御，
  不承担 execute、custom tool 或 MCP 授权。
- side-effecting handler 前必须持久写入 execution-attempt claim。claim 写入失败时调用零次；
  已有 `claimed`/`unknown` attempt 返回 `EXECUTION_RESULT_UNKNOWN`，不盲目 retry。这是最多
  一次 dispatch attempt 边界，不是对外部软件的 exactly-once 保证。
- Ask interrupt 只接受服务端保持的 ordered action batch 与 `deny | once | thread` response。
  `thread` 将服务端签发、精确匹配 Thread/Project/binding/generation/profile revision/policy
  schema/descriptor 的 grant 和当前一次 permit 一同 durable checkpoint；任何不匹配或 failed
  checkpoint 都不得调用 handler。
- `full_access` 保留为合法 stored/type 和 pure policy input。Phase 4 production transition
  与 Send 对任何涉及它的请求都 fail closed，直到 Phase 5 证明 online generation rotation
  与 kill-confirm；Desktop 只能展示禁用选项，不能确认或伪造该姿态。
- Tauri 只持有独立的 memory-only control credential，向 Agent Server 三个固定 profile
  route 发起无状态代理请求；WebView 只接收 typed record/error DTO。Frontend 的 selector
  是同一 authority mirror 的呈现，不写 localStorage、不改变 Thread、不进入 run config。
- Phase 6 的 human resume 只接受当前 checkpoint 的 strict schema-v1
  `approval_required` interrupt 和 real interrupt id。浏览器只回传 ordered
  `interrupt_id + decisions(tool_call_id, option_id)`；它不回传 action hash、descriptor、
  grant、permit、profile、Project、generation、state update 或 `goto`。auth-first
  boundary 以当前 pending state 验证完整 response set，resumed graph 再次验证并在同一
  durable update 中写入 explicit denial、optional server-held exact descriptor grant 和
  current permit。无效、过期、partial、reordered 或 duplicate response 保留 barrier，零 handler。
- Pending `ask_user` approval only resumes an exact retained offline context. It may reconnect
  the matching Project binding, interrupted lease/snapshot/mapping and generation after
  admission linearization, but must never acquire a lease, capture a snapshot, create a
  generation or seed a Workspace. An old Ask context may continue after an Ask ↔ Auto
  change without rewriting its revision; Full/online, closed admission or any identity
  mismatch fails closed. The process-local request claim is not distributed CAS; durable
  grant/permit/execution-attempt state remains the crash boundary.

## Consequences

收益：

- policy、grant、permit 和 execution audit 都可归属到一个可验证的 Agent Server boundary。
- 自动 reviewer 的 approved/denied/failed/timed_out/aborted terminal outcomes 都不会静默
  降级为人工批准或重复调用工具。
- profile change、Project relink、generation rotation 或 policy revision 自动使旧 grant
  失效，无需把更宽的权限写回历史 checkpoint。

成本：

- 需要 protected control route、single-process admission coordination、durable state update
  和 execution journal；其跨 worker CAS 仍是未来能力。
- approval resume 必须重连 checkpoint 所绑定的 exact offline E2B generation，不能为恢复
  创建新 generation 或自动 replay。
- Phase 4 不提供 Approval Card/user-facing resume，MCP/RFEM production execution 或 online
  full-access execution；这些分别保留给后续阶段和其验证门。

## Rejected alternatives

- 依赖 Deep Agents file permission 作为全部工具的 gate：其范围不涵盖 execute、custom tool
  或 MCP。
- 把 reviewer failure 转为 human approval：系统故障不是用户授权。
- 以 shell prefix、glob、regex、模型语义相似度或 global allow list 表示持久 grant：范围
  不能稳定绑定到 canonical action identity。
- handler 后再记录 execution：无法在 checkpoint/store failure 下保证 zero dispatch。
- 让 Tauri 或 Frontend 保存 profile、control token、grant/permit 或直接访问 Store：违反
  Server-owned authority boundary。

## Evidence

- [ADR 0002](0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md)
- [ADR 0004](0004-use-project-scoped-e2b-sandboxes.md)
- [ADR 0006](0006-use-an-application-global-permission-profile.md)
- [ADR 0010](0010-use-bounded-workspace-sync-and-offline-e2b-runs.md)
- [Phase 4 implementation plan](../../superpowers/plans/2026-09-11-project-permission-profile-approval-execution-gate-phase-4.md)

This ADR accepts the boundary and does not itself prove a Phase 4 runtime
implementation, a connected Approval Card, online generation or MCP/RFEM
production execution.

## Status

Accepted — 2026-09-11
