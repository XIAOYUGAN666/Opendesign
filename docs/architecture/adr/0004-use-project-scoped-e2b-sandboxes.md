# ADR 0004：使用 Project-scoped E2B Sandbox

> 本 ADR 的 Project-scoped generation 决定已由 [ADR 0015](0015-use-thread-scoped-execution-environments.md) 取代。E2B 仍是文件与 shell execution provider；不回退本机执行。

## Context

OpenDesign 需要让 Agent 执行文件操作和 Linux shell，同时不能把用户 Windows 主机、任意本机路径或 credential 暴露给模型执行环境。一个 Project 的多个 Thread 共享同一 Workspace，但不同 Project 的数据、生命周期与成本必须隔离。

Deep Agents 官方支持 E2B backend，E2B SDK 提供 create、connect、is_running、kill、文件传输和明确的 network creation mode。Phase 0B 还验证了当前账户的 bounded concurrency、timeout、offline/online、可选 pause 与清理行为。

## Decision

E2B 是 v1 唯一文件与 shell execution provider，并由 Agent Server 编排为 Project-scoped current sandbox generation。

- 一个 Project 同时最多有一个 current generation；同一 Project 的可写 run 由 WorkspaceRunLease 串行化，不同 Project 可独立并行。
- 每次 run 都从本机权威 snapshot 刷新 `/workspace`；E2B 工作副本不是事实源。
- Agent Server 使用官方 `e2b.AsyncSandbox` 管理 create/connect/is_running/kill，并把官方 `langchain_e2b.AsyncE2BSandbox` 交给 Deep Agents；不实现自定义 sandbox protocol。
- `ask_user` 与 `auto_review` 创建显式 offline generation；`full_access` 创建 online generation。网络姿态变化通过 quiesce、kill-confirm 和新 generation 完成。
- v1 正确性采用 kill/recreate；beta pause 仅在版本、账户和 live test 均支持时作为优化。
- 所有 running、paused、unknown 或 orphan generation 都有显式 cleanup owner；secret 不进入 sandbox。
- E2B 不可用时 fail closed，不回退 LocalShellBackend、FilesystemBackend host execution 或自研 Windows runner。

## Consequences

收益：

- Agent 文件与 shell 执行和 Windows host 隔离。
- Project 数据、network posture、generation 与 cleanup 可审计。
- 使用官方 provider lifecycle 和 Deep Agents adapter，避免第二套协议。
- sandbox 丢失时可以从本机 snapshot 重建，而不是信任远端残留状态。

成本：

- hosted compute 需要账户、credential、额度和持续清理。
- Windows-only toolchain 与 GUI 软件不能在 E2B Linux 环境运行。
- Workspace 需要显式上传、下载、hash、冲突和大小限制。
- 长时间 human interrupt 必须有 timeout、pause 或恢复产品流程。

## Rejected alternatives

- 自研 Windows sandbox、restricted token、ACL、Firewall 或 Execution Host：安全和维护边界过大。
- E2B 失败后自动回退本机 shell：真实安全姿态会与 UI 承诺不一致。
- 每 Thread 一个 sandbox：同一 Project 的 Workspace 和依赖会分叉。
- 全应用共享一个 sandbox：不同 Project 数据和清理边界混杂。
- 把 beta pause 当成正确性前提：账户和版本能力可能变化。

## Evidence

- [Phase 0B compatibility closure](https://github.com/XIAOYUGAN666/Opendesign/blob/0e52981b257d09407c97ff9e038227abf64cf095/docs/superpowers/plans/2026-09-09-project-workspace-sandbox-approval-phase-0b-compatibility-closure.md)
- [E2B live testing contract](../../development/testing.md#e2b-hosted-compatibility显式-opt-in)
- [Current status](../../status.md)

Phase 3 offline Project/E2B composition 与 Phase 5 profile-bound online generation rotation
已通过 deterministic/live E2B 和真实 Tauri WebView 验收；online generation 仍只在
`full_access` 下按 create-time posture 使用，并在完成、异常、退出与 reconcile 后
kill-confirm，不构成通用 hosted web 或 Windows host execution。

## Status

Superseded for sandbox scope and lifecycle by [ADR 0015](0015-use-thread-scoped-execution-environments.md); E2B provider and no-host-fallback decisions remain.
