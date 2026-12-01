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
- 新 Project run 读取版本化默认策略并冻结为 EffectiveRunContext，才可按需取得工作区资源。设置保存只做 Store revision CAS，不等待清理或活动 run。已有任务和待审批任务继续使用原策略；立即撤销活动联网能力需要另行取消任务并确认停止。
- 所有 model-visible built-in file/execute、application 和已注册 MCP action 都先 canonical
  normalize，再经过 hard deny、pure policy、human/automatic review、checkpointed permit 和
  immediate execution gate。Deep Agents filesystem permissions 只是文件路由的纵深防御，
  不承担 execute、custom tool 或 MCP 授权。
- side-effecting handler 前必须持久写入 execution-attempt claim。claim 写入失败时调用零次；
  已有 `claimed`/`unknown` attempt 返回 `EXECUTION_RESULT_UNKNOWN`，不盲目 retry。这是最多
  一次 dispatch attempt 边界，不是对外部软件的 exactly-once 保证。
- HumanInTheLoopMiddleware 拥有条件 interrupt、有序 approve/reject 与拒绝反馈。应用仅通过公开 hook 提供安全展示副本，再恢复 checkpoint 中原始参数；不支持 edit/respond。每次运行由已解析 MCP catalog 生成 interrupt_on，执行前仍重验实际工具身份和硬性禁止规则。
- “本对话允许”通过有界 grant_requests 请求服务端验证当前 interrupt 和私有 pending action 后签发。标准决定与服务端生成 grant 使用官方 Command resume/update 持久提交。schema-v2 action/grant 按 Thread/Project/binding/profile revision/descriptor 约束，不依赖可回收的 sandbox generation；旧无版本格式不再读取。
- Tauri 只持有独立的 memory-only control credential，向 Agent Server 三个固定 profile
  route 发起无状态代理请求；WebView 只接收 typed record/error DTO。Frontend 的 selector
  是同一 authority mirror 的呈现，不写 localStorage、不改变 Thread、不进入 run config。
- 公开审批协议直接采用官方 HITL action_requests/review_configs 和 decisions，真实 interrupt ID 位于官方 resume target。本地服务端重新读取完整 pending 集合，拒绝 stale、partial、duplicate 和客户端状态注入；对照公开 DTO 的安全 args 和私有身份后才能形成 permit。
- Pending approval 通过同一 Thread 的冻结上下文和 durable task/draft 恢复；默认设置后来变为 Full Access 不会批准它，也不阻断原离线策略的恢复。重建环境必须使用原权限并再次核对 Project binding。execution-attempt journal 防止未知副作用自动重放。

## Consequences

收益：

- policy、grant、permit 和 execution audit 都可归属到一个可验证的 Agent Server boundary。
- 自动 reviewer 的 approved/denied/failed/timed_out/aborted terminal outcomes 都不会静默
  降级为人工批准或重复调用工具。
- 新运行的 profile revision、Project relink 或 policy revision 自动使旧 grant
  失效，无需把更宽的权限写回历史 checkpoint。

成本：

- 需要 protected control route、single-process settings/resume coordination、durable state update
  和 execution journal；其跨 worker CAS 仍是未来能力。
- 安全展示 adapter 和 Thread grant 是产品扩展，标准 HITL 只负责暂停和决定；两者须分别测试。
- 本地 dev checkpoint 不提供生产硬杀/断电 durability 或多 worker CAS 保证。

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

- [官方 Human-in-the-loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)
- [官方 Deep Agents HITL](https://docs.langchain.com/oss/python/deepagents/human-in-the-loop)


- [ADR 0002](0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md)
- [ADR 0004](0004-use-project-scoped-e2b-sandboxes.md)
- [ADR 0006](0006-use-an-application-global-permission-profile.md)
- [ADR 0010](0010-use-bounded-workspace-sync-and-offline-e2b-runs.md)
- [Phase 4 implementation plan](https://github.com/XIAOYUGAN666/Opendesign/blob/0e52981b257d09407c97ff9e038227abf64cf095/docs/superpowers/plans/2026-09-11-project-permission-profile-approval-execution-gate-phase-4.md)

This ADR accepts the boundary and does not itself prove a Phase 4 runtime
implementation, a connected Approval Card, online generation or MCP/RFEM
production execution.

## Status

Accepted — 2026-09-11；2026-09-27 按用户决定改用新运行默认策略、官方 HITL 与 durable draft 恢复。
