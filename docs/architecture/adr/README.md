# Architecture Decision Records

ADR 记录会长期约束系统边界的已接受决策；它们解释“为什么”，不替代当前代码和[架构总览](../overview.md)所证明的“现在是什么”。

| ADR                                                                    | 决策                                                | 状态     |
| ---------------------------------------------------------------------- | --------------------------------------------------- | -------- |
| [0001](0001-separate-desktop-agent-and-provider-runtime-boundaries.md) | 分离 Desktop、Agent Server 与 Provider 的运行时边界 | Accepted |
| [0002](0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md)   | 使用运行时 MCP discovery，并让 Provider 拥有 schema | Accepted |
| [0003](0003-project-workspace-api-ownership.md)                        | 由独立 Business API 拥有 Project 与 Workspace       | Accepted |
| [0004](0004-use-project-scoped-e2b-sandboxes.md)                       | 使用 Project-scoped E2B Sandbox                     | Superseded |
| [0005](0005-use-workspace-snapshots-and-changesets.md)                 | 使用 Workspace Snapshot 与可恢复 ChangeSet          | Accepted |
| [0006](0006-use-an-application-global-permission-profile.md)           | 使用 Application-global Permission Profile          | Accepted |
| [0007](0007-use-scoped-local-api-principals.md)                        | 使用 scoped local API principals                    | Accepted |
| [0008](0008-use-operator-managed-postgresql-for-phase-1.md)            | Phase 1 使用 operator-managed PostgreSQL            | Accepted |
| [0009](0009-enforce-project-bound-thread-metadata.md)                  | 由 Agent Server 强制 Project-bound Thread metadata  | Accepted |
| [0010](0010-use-bounded-workspace-sync-and-offline-e2b-runs.md)        | 使用有界 Workspace 同步与离线 E2B run               | Accepted |
| [0011](0011-use-qdrant-for-multimodal-knowledge-indexes.md)            | 使用 Qdrant 多模态知识索引                          | Accepted |
| [0012](0012-gate-model-tools-with-action-bound-permits.md)             | 使用 action-bound permit gate 约束模型工具          | Accepted |
| [0013](0013-use-tauri-hosted-plugin-runtime.md)                        | 使用 Tauri 托管插件安装与进程、Agent 直连 MCP       | Superseded |
| [0014](0014-use-managed-rhino-bridge-and-yak-lifecycle.md)             | 由 Tauri/Yak 管理 Rhino Bridge 与 Provider 生命周期 | Superseded |
| [0015](0015-use-thread-scoped-execution-environments.md)               | 使用 Thread-scoped 执行环境和对话工作副本            | Accepted |
| [0016](0016-use-local-chat-attachments.md) | 本地附件存储、官方扩展点和受限 MarkItDown | Accepted |
| [0017](0017-use-scoped-native-agent-http.md) | 连接绑定的原生 Agent HTTP 与统一线程加载 | Accepted |
| [0018](0018-use-gated-model-independent-web-tools.md) | 经过既有门禁的跨模型联网工具 | Accepted |
| [0019](0019-use-agent-owned-plugin-runtime.md) | Agent Server 管理官方插件，包负责本机软件设置 | Accepted |

只有影响长期职责、协议或数据/状态所有权的决策才新增 ADR。短期实现细节、任务计划和被替代的探索记录应留在 Git 历史。

- [ADR 0020 · 统一 Python 后端并保留两个运行进程](0020-use-one-python-backend-with-two-processes.md)
