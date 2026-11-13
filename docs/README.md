# 文档地图

本页将问题路由到长期事实源。当前行为只能由代码、配置和测试证明；路线图和历史记录不能证明某项能力已经存在。

## 按问题查找事实源

| 问题                                               | 事实源                                                                                                                                                                                                                                     |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 产品是什么、服务谁、明确不做什么？                 | [产品](product.md)                                                                                                                                                                                                                         |
| 现在能做什么、成熟度如何、限制是什么？             | [当前状态](status.md)，并追溯其中链接的代码、配置和测试                                                                                                                                                                                    |
| 运行单元如何通信、状态归谁？                       | [当前架构](architecture/overview.md) 和最近的模块架构文档                                                                                                                                                                                  |
| 最终系统希望演进成什么结构？                       | [目标架构](architecture/target-architecture.md)，不得把 target 当作当前实现                                                                                                                                                                |
| 当前 Business API 如何使用、边界和后续目标是什么？ | [当前状态](status.md)、[api-server 架构](../apps/backend/api-server/docs/architecture.md)、[目标 API Server](architecture/target-api-server.md)                                                                                            |
| 为什么保留一项长期架构边界？                       | [ADR](architecture/adr/README.md)                                                                                                                                                                                                          |
| 如何安装、运行、验证和排障？                       | [开发环境](development/setup.md)、[测试](development/testing.md)、[故障排查](development/troubleshooting.md)                                                                                                                               |
| 接下来要解决什么结果？                             | [路线图](roadmap.md)                                                                                                                                                                                                                       |
| 前端怎么组成、界面按什么规则设计、先改什么？       | [Desktop 入门](../apps/desktop/docs/README.md#从哪里开始理解前端)、[Design System](../apps/desktop/docs/design-system.md)、[工程规范](../apps/desktop/docs/frontend-engineering.md)、[前端改进路线](roadmap.md#desktop-前端设计与工程改进) |
| 哪些面向用户的变化尚未发布？                       | [Changelog](CHANGELOG.md)                                                                                                                                                                                                                  |
| 旧任务或提交做了什么？                             | Git 历史，而不是长期实现流水账                                                                                                                                                                                                             |
| 修改前应遵循什么规则？                             | 根目录 [AGENTS.md](../AGENTS.md)，再阅读最近的作用域说明                                                                                                                                                                                   |
| 文档应该放在哪里、何时更新或删除？                 | [文档治理](governance.md)                                                                                                                                                                                                                  |

## 长期仓库文档

| 区域       | 文档                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 仓库入口   | [README.md](../README.md)、[AGENTS.md](../AGENTS.md)、[文档地图](README.md)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| 产品与交付 | [产品](product.md)、[当前状态](status.md)、[路线图](roadmap.md)、[Changelog](CHANGELOG.md)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| 当前架构   | [架构总览](architecture/overview.md)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| 目标架构   | [目标架构](architecture/target-architecture.md)、[目标 API Server](architecture/target-api-server.md)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| 决策       | [ADR 索引](architecture/adr/README.md)、[ADR 0001](architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md)、[ADR 0002](architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md)、[ADR 0003](architecture/adr/0003-project-workspace-api-ownership.md)、[ADR 0004](architecture/adr/0004-use-project-scoped-e2b-sandboxes.md)、[ADR 0005](architecture/adr/0005-use-workspace-snapshots-and-changesets.md)、[ADR 0006](architecture/adr/0006-use-an-application-global-permission-profile.md)、[ADR 0007](architecture/adr/0007-use-scoped-local-api-principals.md)、[ADR 0008](architecture/adr/0008-use-operator-managed-postgresql-for-phase-1.md)、[ADR 0009](architecture/adr/0009-enforce-project-bound-thread-metadata.md)、[ADR 0010](architecture/adr/0010-use-bounded-workspace-sync-and-offline-e2b-runs.md)、[ADR 0011](architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md)、[ADR 0012](architecture/adr/0012-gate-model-tools-with-action-bound-permits.md)、[ADR 0013](architecture/adr/0013-use-tauri-hosted-plugin-runtime.md)、[ADR 0014](architecture/adr/0014-use-managed-rhino-bridge-and-yak-lifecycle.md) |
| 开发       | [开发环境](development/setup.md)、[测试](development/testing.md)、[故障排查](development/troubleshooting.md)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| 治理       | [文档治理](governance.md)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |

## 长期模块文档

| 模块          | 入口与架构                                                                                                                                                                                                                                                                                                                                    |
| ------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Desktop Host  | [Desktop README](../apps/desktop/README.md)、[Desktop 文档入口](../apps/desktop/docs/README.md)、[Desktop 架构](../apps/desktop/docs/architecture.md)、[Frontend 工程规范](../apps/desktop/docs/frontend-engineering.md)、[Tauri 工程规范](../apps/desktop/docs/tauri-engineering.md)、[Design System](../apps/desktop/docs/design-system.md) |
| Agent Server  | [Agent Server 入口](../apps/backend/agent-server/docs/README.md)、[Agent Server 架构](../apps/backend/agent-server/docs/architecture.md)、[参数适配说明](../apps/backend/agent-server/app/agent/params/README.md)                                                                                                                             |
| Business API  | [api-server 架构](../apps/backend/api-server/docs/architecture.md)、[api-server 范围规则](../apps/backend/api-server/AGENTS.md)                                                                                                                                                                                                               |
| MCP Providers | [Provider 入口](architecture/plugin-delivery.md)、[Provider 架构](architecture/plugin-delivery.md)、[RFEM Provider](https://github.com/XIAOYUGAN666/opendesign-plugins/tree/main/plugins/dlubal-rfem)                                                                                                                                                        |

模块编辑规则位于对应目录：[Desktop](../apps/desktop/AGENTS.md)、[Frontend](../apps/desktop/src/AGENTS.md)、[Tauri](../apps/desktop/src-tauri/AGENTS.md)、[Agent Server](../apps/backend/agent-server/AGENTS.md)、[api-server](../apps/backend/api-server/AGENTS.md) 和 [Plugin Providers](architecture/plugin-delivery.md)。

## 文件路径索引

以下完整路径同时是自动文档门禁的登记表：

- [docs/product.md](product.md)
- [docs/status.md](status.md)
- [docs/roadmap.md](roadmap.md)
- [docs/CHANGELOG.md](CHANGELOG.md)
- [docs/governance.md](governance.md)
- [docs/architecture/overview.md](architecture/overview.md)
- [docs/architecture/target-architecture.md](architecture/target-architecture.md)
- [docs/architecture/target-api-server.md](architecture/target-api-server.md)
- [docs/architecture/adr/README.md](architecture/adr/README.md)
- [docs/architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md](architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md)
- [docs/architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md](architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md)
- [docs/architecture/adr/0003-project-workspace-api-ownership.md](architecture/adr/0003-project-workspace-api-ownership.md)
- [docs/architecture/adr/0004-use-project-scoped-e2b-sandboxes.md](architecture/adr/0004-use-project-scoped-e2b-sandboxes.md)
- [docs/architecture/adr/0005-use-workspace-snapshots-and-changesets.md](architecture/adr/0005-use-workspace-snapshots-and-changesets.md)
- [docs/architecture/adr/0006-use-an-application-global-permission-profile.md](architecture/adr/0006-use-an-application-global-permission-profile.md)
- [docs/architecture/adr/0007-use-scoped-local-api-principals.md](architecture/adr/0007-use-scoped-local-api-principals.md)
- [docs/architecture/adr/0008-use-operator-managed-postgresql-for-phase-1.md](architecture/adr/0008-use-operator-managed-postgresql-for-phase-1.md)
- [docs/architecture/adr/0009-enforce-project-bound-thread-metadata.md](architecture/adr/0009-enforce-project-bound-thread-metadata.md)
- [docs/architecture/adr/0010-use-bounded-workspace-sync-and-offline-e2b-runs.md](architecture/adr/0010-use-bounded-workspace-sync-and-offline-e2b-runs.md)
- [docs/architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md](architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md)
- [docs/architecture/adr/0012-gate-model-tools-with-action-bound-permits.md](architecture/adr/0012-gate-model-tools-with-action-bound-permits.md)
- [docs/architecture/adr/0013-use-tauri-hosted-plugin-runtime.md](architecture/adr/0013-use-tauri-hosted-plugin-runtime.md)
- [docs/architecture/adr/0014-use-managed-rhino-bridge-and-yak-lifecycle.md](architecture/adr/0014-use-managed-rhino-bridge-and-yak-lifecycle.md)
- [docs/architecture/adr/0015-use-thread-scoped-execution-environments.md](architecture/adr/0015-use-thread-scoped-execution-environments.md)
- [docs/development/setup.md](development/setup.md)
- [docs/development/testing.md](development/testing.md)
- [docs/development/troubleshooting.md](development/troubleshooting.md)
- [apps/desktop/README.md](../apps/desktop/README.md)
- [apps/desktop/docs/README.md](../apps/desktop/docs/README.md)
- [apps/desktop/docs/architecture.md](../apps/desktop/docs/architecture.md)
- [apps/desktop/docs/design-system.md](../apps/desktop/docs/design-system.md)
- [apps/desktop/docs/design-system-foundations.md](../apps/desktop/docs/design-system-foundations.md)
- [apps/desktop/docs/design-system-components.md](../apps/desktop/docs/design-system-components.md)
- [apps/desktop/docs/frontend-engineering.md](../apps/desktop/docs/frontend-engineering.md)
- [apps/desktop/docs/tauri-engineering.md](../apps/desktop/docs/tauri-engineering.md)
- [apps/backend/api-server/docs/architecture.md](../apps/backend/api-server/docs/architecture.md)

- [docs/architecture/adr/0016-use-local-chat-attachments.md](architecture/adr/0016-use-local-chat-attachments.md)
- [docs/architecture/adr/0017-use-scoped-native-agent-http.md](architecture/adr/0017-use-scoped-native-agent-http.md)

## 状态用语

只使用以下标签描述实现成熟度：

| 标签           | 使用条件                                       |
| -------------- | ---------------------------------------------- |
| 已实现并接通   | 代码存在，位于当前产品路径中，且有可执行验证。 |
| 已实现但未接通 | 组件代码和测试存在，但当前用户路径尚未使用。   |
| 部分实现       | 已有重要部分，但仍存在实质性限制。             |
| 未实现         | 没有可验证的实现，只有缺口或预期结果。         |

不得用路线图条目、建议目录或旧设计记录作为实现证据。

## 更新触发条件

| 变化                                       | 更新最近的事实源                    |
| ------------------------------------------ | ----------------------------------- |
| 用户、问题、价值、原则或产品边界变化       | 产品；若预期结果也变化则同步路线图  |
| 能力成熟度或验证证据变化                   | 当前状态                            |
| 运行时职责、协议、状态所有权或失败边界变化 | 系统/模块架构；仅长期决策才新增 ADR |
| 前置条件、配置、启动、验证或可重复诊断变化 | 开发指南及所属模块 README           |
| 新增、改变、修复、移除或加固面向用户的行为 | Changelog                           |
| 不改变边界、行为和操作方式的内部重构       | 通常无需更新长期文档                |

## 文档工作流

1. 将变化归类为产品、状态、架构、操作、决策、发布或内部实现。
2. 用所属代码、配置和测试核实当前主张。
3. 只更新最近的长期事实源；必要时补充其入口导航。
4. 保持当前事实、缺口和预期结果相互分离。
5. 在仓库根目录运行：

```powershell
pwsh -NoProfile -File scripts/check-docs.ps1
```

Git 保存历史。应从工作树删除过时、重复和已完成的任务文档，而不是建立 archive 目录；确有历史调查需要时再从 Git 取回。活动 Spec 和 Plan 是临时工作记录，已接受的决策与操作事实进入长期文档后即应移除。

- [docs/architecture/plugin-delivery.md](architecture/plugin-delivery.md)

- [docs/architecture/adr/0018-use-gated-model-independent-web-tools.md](architecture/adr/0018-use-gated-model-independent-web-tools.md)
- [docs/architecture/adr/0019-use-agent-owned-plugin-runtime.md](architecture/adr/0019-use-agent-owned-plugin-runtime.md)
