# ADR 0005：使用 Workspace Snapshot 与可恢复 ChangeSet

> 本 ADR 的快照、路径校验与 journaled apply 边界继续有效；执行隔离、对话 overlay 和提交锁粒度由 [ADR 0015](0015-use-thread-scoped-execution-environments.md) 修订。

## Context

E2B 中的 `/workspace` 是远端 Linux 工作副本，而用户仍可能在本机编辑真实工程。直接 mount、直接覆盖或把远端目录当成事实源都会绕过本机边界，并在并发修改、路径差异和部分失败时造成不可恢复的数据损坏。

## Decision

本机 Workspace 始终是权威事实源；每个 Project Thread 使用 immutable base snapshot、私有 overlay 和显式校验的 ChangeSet 往返其独立 E2B 工作副本。远端执行期间不持有贯穿模型轮次的 Project 写锁；api-server 仅在 snapshot capture 或文件提交的短临界区串行化本机访问。

- api-server 在 workspace tool 首次使用前校验 Project/binding、排除敏感/不可支持项、拒绝 reparse entry，并按内容 hash 创建有序 base manifest 与 Thread overlay。
- Agent Server 只取得 relative path、bytes 和 opaque snapshot/lease id，将 snapshot 上传到 E2B `/workspace`。
- run 后由 Agent Server 枚举结果、下载新增/修改 bytes 并构建 changeset；远端 manifest 仍视为不受信任输入。
- api-server 在 apply 前重新校验 path、file type、size、binding version 与逐路径基础 hash；若 Project revision 前进但提交路径未变，可继续合并，不同来源修改同一路径时 fail closed 为 conflict。
- 新内容先进入同 volume staging；单文件 atomic replace，删除先移入 recovery area，并用 durable apply journal 提供 changeset-level 可恢复提交。
- cancel、失败或未获授权的 run 不回写；无法确认 apply 状态时锁定 Project 为 recovery_required。

## Consequences

收益：

- 远端执行不能直接写用户目录。
- 用户并发编辑不会被 silent last-write-wins 覆盖。
- path traversal、Windows reserved name、case collision 和 partial apply 有明确失败语义。
- E2B 可以自动清理或丢失，而 sealed overlay、staged result 和本机恢复仍由 api-server 管理。

成本：

- 大 Workspace 的枚举、hash 和文件传输会产生延迟与带宽成本。
- 必须维护排除规则、大小限制、staging quota、retention 和 recovery UX。
- 多文件提交只能承诺可恢复，不能宣称跨文件原子事务。

## Rejected alternatives

- 把本机 Workspace 直接挂载给远端环境：暴露 host 数据并绕过提交边界。
- 让 Agent Server 或模型直接写本机文件：失去 business validation 和 conflict owner。
- 把 E2B `/workspace` 当唯一事实源：无法可靠合并本机编辑和远端生命周期。
- changeset 冲突时弹普通 Approval Card 强制覆盖：用户批准不能修复 optimistic concurrency。

## Evidence

- [Phase 0B compatibility closure](https://github.com/XIAOYUGAN666/Opendesign/blob/0e52981b257d09407c97ff9e038227abf64cf095/docs/superpowers/plans/2026-09-09-project-workspace-sandbox-approval-phase-0b-compatibility-closure.md)
- [Original Project/Workspace/E2B Spec](https://github.com/XIAOYUGAN666/Opendesign/blob/0e52981b257d09407c97ff9e038227abf64cf095/docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md)
- [Current status](../../status.md)

数据流已落地到 api-server snapshot、Thread workspace task/overlay、ChangeSet 和 apply journal。该层的真实 PostgreSQL 并发及崩溃恢复验收状态见[当前状态](../../status.md)。

## Status

Accepted — 2026-09-09
