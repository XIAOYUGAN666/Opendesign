# ADR 0003：由独立 Business API 拥有 Project 与 Workspace

## Context

Project catalog、Workspace 绑定、本机私有路径、snapshot、write lease、changeset 与回写事务是跨 Thread 的业务和本机数据。LangGraph 只拥有 Thread、run、checkpoint 与 interrupt；Tauri 只知道原生文件夹选择和本机进程；Frontend 只需要安全展示与用户意图。

若把 Project 数据放进 Thread metadata、Frontend storage、Tauri state 或 Agent Server，会产生多个权威来源，并让模型运行边界直接接触本机私有路径和回写事务。

## Decision

未来独立 `apps/backend` 是 Project 与 Workspace aggregate 的唯一权威 owner。

- api-server 拥有 Project catalog、一个 active primary WorkspaceBinding、canonical local root、snapshot、WorkspaceRunLease、changeset、conflict detection 与 recoverable apply journal。
- Desktop 只经 public business HTTP API 读取安全 display data；Tauri 经窄、typed IPC 接收目录选择，并把 raw path 直接提交给受信任的 api-server internal endpoint。
- LangGraph Thread metadata 只保存不可变 `project_id` 和 binding version 引用，不保存本机路径、snapshot、sandbox id 或 permission profile。
- Agent Server 通过受控 internal HTTP/SDK contract 取得 opaque snapshot、lease 和 changeset 能力；不 import api-server package，也不直接写本机 Workspace。
- api-server、Agent Server 和每个 Provider 保持独立依赖、lock、environment、database 与测试。

## Consequences

收益：

- 本机路径、业务事务和并发冲突只有一个事实源。
- Thread/checkpoint 与 Project CRUD 可以独立演进。
- Frontend、Tauri 与 Agent Server 的权限表面保持窄且可测试。
- Workspace apply 可以失败恢复，而不把模型或远端 sandbox 当成本机提交者。

成本：

- 需要新的独立 deployable unit、认证后的 local HTTP contract 和 migration。
- Project-bound run 需要在 api-server lease 与 LangGraph run 之间做显式协调。
- 跨单元失败必须保留 owner/category，不能依赖进程内事务。

## Rejected alternatives

- 把 Project catalog 存进 LangGraph checkpoint 或 Thread metadata：不能安全承担跨 Thread CRUD 和本机路径。
- 让 Agent Server 直接保存或修改本机 Workspace：混淆 Agent runtime 与业务/本机同步 owner。
- 让 Frontend 或 Tauri 直接访问 business database：绕过业务验证与事务边界。
- 让后端项目互相 import 或共享 Python runtime：绕过 deployable-unit contract。

## Evidence

- [Phase 0B compatibility closure](https://github.com/XIAOYUGAN666/Opendesign/blob/0e52981b257d09407c97ff9e038227abf64cf095/docs/superpowers/plans/2026-09-09-project-workspace-sandbox-approval-phase-0b-compatibility-closure.md)
- [Current status](../../status.md)
- [Testing contract](../../development/testing.md)

兼容性门禁证明所需官方边界可用；`apps/backend` 仍未实现，本 ADR 不构成生产能力声明。

## Status

Accepted — 2026-09-09
