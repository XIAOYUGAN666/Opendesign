# ADR 0009：由 Agent Server 强制 Project-bound Thread metadata

> 本 ADR 的 Phase 2 `E2B_UNAVAILABLE` run gate 已由 [ADR 0015](0015-use-thread-scoped-execution-environments.md) 取代；Project binding、runtime principal 与 Thread metadata 所有权仍然有效。

## Context

Phase 1 已让独立 api-server 拥有 Project、primary WorkspaceBinding 和安全的
display data，但 Agent Server 的 Thread 仍需要一个可以被服务端验证的 Project
归属约束。仅由 Desktop 在创建请求中约定 `project_id` 会允许伪造、重试漂移或
在首条消息后重新绑定；把 Thread migration 放入 Tauri 或 api-server 也会跨越
LangGraph Thread/Store 的所有权边界。

Phase 2 还没有 E2B execution plane。创建或选择 Project 因而不能被解释为可以
执行本地文件或 shell 操作；UI 和 Agent Server 必须共享同一个明确的拒绝原因。

## Decision

1. **Project binding 是服务端强制的 Thread invariant。** UI 创建 `agent` Thread
   必须提交 `project_id`、`workspace_binding_version`、`archived=false` 和稳定的
   client UUID。Agent Auth 通过只对 Agent 可见的 `agent-internal` api-server
   contract 验证 Project active、primary binding available 且版本仍是 current。
   创建后，UI 只能更新 `title` 与 `archived`；Project binding 不可添加、删除或
   改变。稳定重试必须读取并重新验证服务端已保存的 binding。
2. **运行时信任边界使用五个 scoped principal。** api-server 分为 public、
   tauri-internal、agent-internal；Agent Server 分为 ui、migration。每个
   Desktop application lifetime 生成不同的内存 token。WebView 只获得 api
   public 与 Agent ui token，内部 token 不进入 WebView、IPC DTO、日志或错误。
3. **Migration 属于 Agent Server。** migration 只通过官方 Thread SDK 和官方
   Store 读取/写入 Thread 与 migration record。Tauri 只在 API 与 Agent ready 后
   触发一次幂等 route；api-server 只负责确保 `legacy-default` system Project
   和验证 binding，不读取 LangGraph storage。
4. **Phase 2 run admission 固定关闭（历史决定，已被 ADR 0015 取代）。** 当时即使
   Project binding 有效，Agent Server 仍拒绝 UI create-run/run/resume，安全错误码为
   `E2B_UNAVAILABLE`。当前 run 先验证 Project/binding/profile；只有文件或 shell 工具
   实际需要工作区时才要求 E2B，不增加本机执行 fallback。
5. **Sidebar 是 projection。** api-server catalog 拥有 Project；assistant-ui
   runtime 拥有 Thread list、active Thread、pagination、archive 和 selection。
   Desktop sidebar 只从官方 Thread store 的 `custom.projectId` 投影分组，不建立
   第二份 Thread fetch、缓存或消息状态。

## Considered and rejected

- **Frontend-only metadata convention：** rejected；恶意或过期客户端可以伪造
  Project，服务端无法保证创建、重试和 run 的一致性。
- **Tauri 写 Thread database：** rejected；Tauri 不拥有 LangGraph storage，且会
  绕过官方 Thread SDK 与 Agent Server authorization。
- **api-server 拥有 Thread migration：** rejected；api-server 不应读取或复制
  checkpoint、messages、title 或 archive state。
- **暂时允许 local execution：** rejected；这会把 linked folder 的路径和宿主
  权限变成 Phase 3 sandbox 的不安全替代品。

## Consequences

Agent Server 需要一个官方 Auth object、明确的 ui/migration handlers、API binding
validation client 和安全 migration Store record。Desktop 必须在首发前选择 Project，
并在 API、Agent、binding 或 execution readiness 不满足时 fail closed。历史 Thread
可以保持可读，但缺少 Project metadata 的记录在 migration 完成前是只读的。

代价是首次发送路径增加一次 binding contract 和一个不可绕过的 Phase 2 disabled
状态；收益是 Project identity、Thread ownership、migration 和 execution denial
均有唯一 owner，且未来可以在不改变 Thread metadata 的情况下接入 E2B。

## Rollback boundary

本 ADR 只约束 Phase 2 的 metadata、principal、migration 和 run-admission boundary。
若锁定版本的官方 LangGraph Auth 无法表达这些 handlers，必须回到本 ADR 和计划
重新评审，不得以 URL 正则 middleware、私有 `langgraph_api` import 或数据库直写
替代。E2B、WorkspaceSnapshot、WorkspaceRunLease、ChangeSet 和 approval profile
仍属于后续 ADR/Phase，不因本决策变成当前能力。

## Status

Accepted — 2026-09-10
