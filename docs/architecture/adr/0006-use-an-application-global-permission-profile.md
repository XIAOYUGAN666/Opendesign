# ADR 0006：使用 Application-global Permission Profile

## Context

OpenDesign 需要“请求批准”“帮我批准”“完全访问权限”三档体验，同时保持 E2B、Workspace、MCP 和 Provider 的硬边界。若把档位保存在 Thread metadata、checkpoint、runConfig 或 Frontend localStorage，不同 Thread 会争夺全局安全姿态，也允许客户端覆盖执行策略。

LangGraph Store、middleware、durable interrupt/checkpoint 与 assistant-ui interrupt transport提供了实现扩展点，但不会替应用定义档位、持久 grant scope 或执行授权。

## Decision

permission profile 是 Agent Server-owned、application-global、跨重启持久化的单一记录。

- 记录只包含 `ask_user | auto_review | full_access`、revision、schema version 与更新时间；首次初始化和显式 reset 使用 `ask_user`。
- 新用户任务开始时冻结 profile/revision；Thread、Project、checkpoint 和 runConfig 不得覆盖全局值。
- `ask_user` 与 `auto_review` 使用相同 offline E2B 和 Workspace 范围，只替换 reviewer；reviewer 失败或超时不执行，也不自动转人工。
- `full_access` 只取消已连接 E2B/工具范围内的普通审批并使用 online generation；它不授予整个 Windows 主机访问权，hard deny、path/network/schema/MCP/Provider validation 永远保留。
- “在本对话中允许”写入 Agent Server-owned ThreadApprovalGrant，不成为第四档 profile。grant 只匹配服务端签发的 typed descriptor，并绑定 Thread、Project、binding、sandbox generation、profile revision 与 action identity。
- `once` permit 只消费一次；profile/rebinding/generation/policy 变化使旧 Thread grant 失效。
- mutation 使用受保护的单 writer/admission control contract；普通 Store/state API、Frontend payload 和模型输出不能旁路写入。

## Consequences

收益：

- 所有 Thread 显示和使用同一权威安全档位。
- reviewer decision、human interrupt、execution permit 与持久 Thread grant 的职责清晰。
- 切换 full access 可以与 E2B network generation rotation 协调并 fail closed。
- assistant-ui 只呈现服务端允许的 option，不成为授权事实源。

成本：

- 需要受保护 control route、Tauri 无状态 proxy、revision conflict 和启动恢复。
- profile transition 必须与 run admission、lease、pending interrupt 和 sandbox cleanup 串行协调。
- Thread grant 需要 durable checkpoint、descriptor versioning、撤销和 replay 防护。

## Rejected alternatives

- profile 存在 Thread metadata、checkpoint 或 runConfig：违背 application-global 语义并允许客户端覆盖。
- 把 `allow-always` 直接解释为永久全局授权：assistant-ui 不拥有 persistence 或真实 scope。
- reviewer failure 自动切成人工批准：把系统故障伪装成用户授权问题。
- 旧 `skip` 自动迁为 `full_access`：旧值未明确授权 E2B 全网与新工具范围。
- 以 shell prefix、glob、regex 或模型相似度持久授权：范围不可稳定审计。

## Evidence

- [Phase 0B compatibility closure](https://github.com/XIAOYUGAN666/Opendesign/blob/0e52981b257d09407c97ff9e038227abf64cf095/docs/superpowers/plans/2026-09-09-project-workspace-sandbox-approval-phase-0b-compatibility-closure.md)
- [Assistant-ui interrupt compatibility tests](../../../apps/desktop/tests/e2e/compatibility/langchain-interrupts.spec.ts)
- [Current status](../../status.md)

Phase 5 已用 deterministic/live E2B、permission gate 与真实 Tauri WebView 验证三档 profile、
online generation rotation、eager-kill 与 persistent risk visual；Approval Card/user resume
仍尚未实现，详见 [当前状态](../../status.md) 与 [Phase 5 checklist](../../../apps/desktop/tests/e2e/permission-profile-phase5-tauri-checklist.md)。

## Status

Accepted — 2026-09-09
