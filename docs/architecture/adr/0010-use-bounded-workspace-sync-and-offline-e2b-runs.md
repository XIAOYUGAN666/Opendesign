# ADR 0010：使用有界 Workspace 同步与离线 E2B run

> 本 ADR 的 transfer limits、路径/hash 校验、api-server 写回和禁止本机 fallback 仍有效；其 Project-wide lease、每次 run 新建并同步 kill 的生命周期已由 [ADR 0015](0015-use-thread-scoped-execution-environments.md) 修订。

## Context

ADR 0003 已确定 api-server 拥有本机 Project/Workspace aggregate，ADR 0004
确定 E2B 是唯一的文件与 shell execution provider，ADR 0005 确定以 immutable
snapshot 和可恢复 ChangeSet 往返。Phase 2 又已由 ADR 0007 与 ADR 0009 固定了
scoped principal 及不可变 Project-bound Thread metadata。

这些决策尚未规定 Phase 3 的 transport 上限、恢复状态、远端 generation 的正常
终止方式，或将本机私有内容交给 Agent/E2B 时的 exact boundary。没有这些约束，
完整 Workspace JSON/base64、host path、未清理的 generation、后台自动重放或将
beta pause 当正确性前提，都会扩张既有安全和所有权边界。

## Decision

Phase 3 将在不改变上述 owner 的前提下采用以下受限 offline execution contract。
本 ADR 接受该目标 contract；它不证明任何 Phase 3 runtime capability 已实现或
已接通。

### 有界内容与私有 transport

- sync policy version 1 仅纳入 regular file，最多 10,000 个文件；单文件最多
  32 MiB，snapshot 和 ChangeSet 内容各最多 512 MiB，UTF-8 relative path 最多
  1,024 bytes。排除 `.env`、私钥/credential cache、`.ssh`、`.git`、依赖和
  build/cache 目录，以及 symlink、junction、reparse entry、device、socket、named
  pipe 和 canonical Workspace root 之外的内容。
- api-server 以有序 case-folded manifest 创建 immutable snapshot。manifest page
  最多 64 项；Agent 每个文件传输 batch 最多 64 个文件且最多 16 MiB，最多 8 个
  并发 snapshot download。所有接收端重新验证 size、hash、path 与 policy；不信任
  client 声明的长度。
- `API_SERVER_DATA_DIR` 是只在 trusted startup 解析的 private root。opaque
  database-owned keys 只能位于
  `workspace-sync/snapshots/{snapshot_id}/{entry_id}.blob` 或
  `workspace-sync/changesets/{changeset_id}/{operation_id}.blob`。公开 response、
  error 与普通日志不得包含该 root、canonical Workspace root 或 resolved blob path。
- internal route 在 `/api/internal/v1` 下，使用既有 agent principal。metadata
  collection 与单项 raw bytes 分开传输：snapshot collection 分页返回 entry id、
  relative path、size、hash；单项 bytes 以 `Content-Length` 和 `ETag` 返回。ChangeSet
  先 stage ordered metadata，再对每项 add/modify 上传 raw bytes。不得将完整
  Workspace 或文件 bytes 放入 JSON/base64 payload。

### 本机提交与恢复

- `WorkspaceBinding.workspace_revision` 从正整数 1 开始。成功 apply 非空
  ChangeSet 时，在同一 transaction 中只递增一次；空结果完成 lease 而不递增。
  relink 或 binding-version change 使旧 binding 的 unresolved lease、snapshot、
  staged ChangeSet 与 generation mapping 失效。
- Agent 每 15 秒 heartbeat；api-server 在 90 秒后将未匹配 state/generation 的
  heartbeat 视为 stale。staged ChangeSet 的 retention 为 7 天。expiry 在 startup 与
  relevant readiness/export/apply operation 检查，不增加 task worker。
- `WorkspaceRunLease` 遵循
  `preparing -> active -> staging -> applying -> completed`，并可进入
  `interrupted`、`aborted` 或 `recovery_required`；`WorkspaceChangeSet` 遵循
  `staging -> ready -> applying -> applied`，并可进入 `conflicted`、`abandoned`、
  `expired` 或 `recovery_required`；`WorkspaceApplyJournal` 遵循
  `preparing -> applying -> committed`，或
  `preparing/applying -> rolling_back -> recovered`，以及 `recovery_required`。
  terminal state immutable；任何 interrupted、stale、applying、conflicted 或
  recovery-required Project 不是新 run 的 ready state。
- api-server 在 mutation 前重新校验完整 staged result，使用 same-volume staging、
  single-file replace 与 durable journal。它只承诺 ChangeSet-level 可恢复提交，
  不承诺多文件原子性。冲突必须零本机覆盖，保留完整 staged result 以供 export 或
  abandon；journal ambiguity 必须锁定为 recovery_required，不能自动 apply。

### 离线 E2B lifecycle

- Agent Server 只在官方 graph factory 的 `threads.create_run` execution context
  获取新 execution resource。schema、graph、thread/state read 或 update 不能创建
  lease、sandbox 或其他远端 resource；factory topology 保持相同。公开
  `RunnableConfig` 的 thread/run identity 与 `ServerRuntime.store` 是唯一允许的
  factory identity/store extension point。锁定版本不在 factory config 中暴露可靠的
  retry/resume 标记，因此 factory 不猜测恢复意图，也不在看到同 Thread 时
  自动连接旧 generation。
- 每个 Project 的 current generation 与同 Project 单写 lease 绑定；不同 Project
  可并行。sandbox 默认以 `secure=true`、`allow_internet_access=false`、1,800 秒
  timeout 且无 injected env 创建。E2B、model、API、MCP 与 Provider secret 不进入
  sandbox；runtime MCP 和 web search 不参与 Phase 3 Project graph composition。
- Agent 使用官方 `AsyncSandbox` 与 `AsyncE2BSandbox`。完成、abort、cancel、
  error、conflict stage 后均 eager-kill exact generation；crash/restart 由认证的
  control route 通过官方 LangGraph SDK Store client 读取同一 mapping，并与
  api-server unresolved lease 做精确分类。reconcile 只能中断已失去运行
  owner 的 lease，或通过 generation CAS 清理可证明的孤儿/待清理实例；
  绝不 auto-resume、auto-apply 或 replay execution。连接原 generation 与收集
  结果只能由经认证的用户显式 recovery action 触发。E2B unavailable 时
  fail closed，不使用 local fallback。

## Consequences

api-server 保持 snapshot、lease、staged result、journal 和本机 mutation 的唯一
owner；Agent Server 仅在 offline `/workspace` 中 seed、execute、收集 delta 并调用
typed internal HTTP contract；Tauri 仅为 Agent runtime reconciliation principal 提供
memory-only credential；Desktop 仅消费安全 readiness/recovery result。

这一边界增加有界 transfer、hash、lease、journal 与 explicit recovery 的实现和测试
成本，但让 remote result、provider timeout、local mutation 与 process crash 都有
fail-closed owner。它也要求 deterministic PostgreSQL/fake-provider、opt-in live E2B
及真实 Tauri WebView evidence，任何一项都不能由 browser fixture 替代。

## Rejected alternatives

- E2B beta pause：Phase 3 不把账户或 beta capability 当作正确性前提；正常路径
  eager-kill，pause 留给独立后续阶段。
- `update_network` 或 online generation：本阶段固定 deny sandbox egress；动态网络
  变更和 profile-driven generation rotation 留给后续阶段。
- LocalShell、host filesystem backend、Docker bind mount、自定义 sandbox protocol
  或 Windows execution host：会让 Agent 直接获得本机路径/执行权，或复制官方
  provider contract。
- base64/JSON Workspace payload：无法在每个 raw body 上施加独立 length/hash/
  cancellation boundary，且扩大内存与日志泄露面。
- api-server 管理 Agent host path、E2B generation cleanup 或 tool replay：会破坏本机
  Workspace/远端生命周期 owner 边界，或把不确定外部副作用当成可重试的 exactly-once
  operation。E2B generation 的后台回收改由 Agent Server 按 ADR 0015 管理；api-server
  仍只回收自己拥有的过期私有 overlay/blob。

## Evidence

- [ADR 0003](0003-project-workspace-api-ownership.md)
- [ADR 0004](0004-use-project-scoped-e2b-sandboxes.md)
- [ADR 0005](0005-use-workspace-snapshots-and-changesets.md)
- [ADR 0007](0007-use-scoped-local-api-principals.md)
- [ADR 0009](0009-enforce-project-bound-thread-metadata.md)
- [Phase 3 implementation plan](https://github.com/XIAOYUGAN666/Opendesign/blob/0e52981b257d09407c97ff9e038227abf64cf095/docs/superpowers/plans/2026-09-10-project-workspace-e2b-offline-execution-phase-3.md)

Task 1 of the Phase 3 plan characterizes the supported factory/runtime interfaces
in an isolated fixture. It is not evidence of production Workspace or E2B
execution.

## Status

Accepted for bounded sync and offline posture; sandbox scope and retention are superseded by [ADR 0015](0015-use-thread-scoped-execution-environments.md).
