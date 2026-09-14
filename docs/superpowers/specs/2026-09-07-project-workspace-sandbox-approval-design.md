# OpenDesign：Project、Workspace、E2B Sandbox 与三档审批策略 Spec

日期：2026-09-07

最新执行更新：2026-09-14

状态：设计已确认；Phase 0/0B–6 已按本 Spec 的开发环境边界完成。Phase 2 与 Phase 5 的历史未收口记录已由后续真实 Tauri/live evidence 和 2026-09-14 全量 owner-suite 审计关闭。生产 packaging/installer、任意硬杀下的 production-like durable persistence，以及本 Spec 之外的通用 MCP/RFEM production execution 不包含在该结论中。

代码基线：34c6c171。

本稿只交付设计，不修改运行代码、不安装依赖、不创建数据库、不创建 E2B 资源，也不接入 Approval Card。研究开始时已有用户未跟踪文档 2026-09-07-assistant-ui-tool-call-design.md；本稿不修改、暂存或提交该文件。

## 1. 最终结论

OpenDesign v1 不再自研 Windows OS sandbox、restricted token、ACL、Firewall、Job Object、Execution Host sidecar 或 sandbox setup helper。

Agent 生成的文件操作和 shell 命令全部进入 E2B 提供的隔离 Linux sandbox，并通过 LangChain 官方列出的 langchain-e2b 集成接入 Deep Agents。OpenDesign 只实现产品不可避免的业务与编排逻辑：Project、Workspace 绑定、本地文件快照与回写、全局权限档位、审批规则、Thread-scoped 临时授权、LangGraph interrupt，以及 Frontend presentation。

完整链路为：

```text
Project
  └─ 一个 primary local Workspace
       └─ api-server 创建受控 snapshot
            └─ Agent Server 上传到 E2B /workspace
                 └─ Deep Agents 使用官方 AsyncE2BSandbox
                      └─ 全局 permission profile 决定 reviewer 与网络边界
                           └─ 有效 Thread grant 可放行匹配动作
                           └─ 需要人工时产生 LangGraph interrupt
                                └─ 后续由 assistant-ui Approval Card 呈现
                                     ├─ 拒绝
                                     ├─ 允许一次
                                     └─ 在本对话中允许明确列出的同类操作
                 └─ run 结束后生成 WorkspaceChangeSet
            └─ api-server 校验冲突并安全回写本机 Workspace
```

本稿确定以下核心决定：

1. 所有新对话必须先选择 Project。
2. v1 固定为一个 Project 恰好绑定一个 active primary Workspace。
3. Project catalog、WorkspaceBinding、本机私有路径、snapshot 和 changeset 由目标 api-server 权威管理。
4. LangGraph Thread 只保存不可变的 project_id 引用；消息、checkpoint、interrupt 仍由 Agent Server / LangGraph 拥有。
5. Tauri 只负责原生文件夹选择、窄 IPC 和本机 runtime 生命周期，不执行 Agent 命令，也不实现 sandbox。
6. E2B 是 v1 唯一文件与命令执行环境；不得回退 LocalShellBackend、FilesystemBackend host execution 或自研 Windows runner。
7. 本地 Workspace 是最终事实源；E2B 中的 /workspace 是一次 run 的受控工作副本。
8. Agent Server 使用官方 `e2b.AsyncSandbox` 管理生命周期，并把官方 `langchain_e2b.AsyncE2BSandbox` 直接交给 Deep Agents；不再实现自己的 SandboxBackendProtocol adapter。
9. 一个 Project 在任一时刻最多只有一个 current E2B sandbox generation；provider 生命周期允许时可复用，但正确性不依赖 beta pause，重建后仍从本机事实源恢复。
10. 三档权限是 application-global 设置，所有 Thread 的后续 run 读取同一条记录，不允许 Thread、Project、checkpoint 或 runConfig 覆盖。
11. 请求批准与帮我批准使用相同 E2B 隔离、离线网络模式和本地 Workspace 范围，只更换 reviewer；完全访问权限仍在 E2B 内执行，并通过新建匹配档位的 online sandbox generation 获得网络。
12. OpenDesign 的完全访问权限不等于 Codex 的本机 danger-full-access：它只取消已连接执行环境内的普通审批，并开放 E2B 网络；它不能任意读取整个 Windows 文件系统，也不直接运行用户安装的软件。
13. 本地 Workspace 内已经授权的普通编辑不在回写时重复弹审批。高风险动作必须在执行前被策略批准；回写是已授权 run 的确定性提交。
14. 中断和 Approval Card 是审批策略的下游。先完成动作分类、review、执行 gate 和持久 interrupt contract，再做卡片。
15. 旧 manual / auto / skip 审批实现按新合同整体替换，不做最小修补，也不保留双轨 fallback。
16. 请求批准模式的人工卡片支持“拒绝”“允许一次”，以及仅在服务端给出安全、可解释 grant descriptor 时支持“在本对话中允许”。该临时授权不改变全局档位，不跨 Thread，也不提供永久全局放行。

## 2. 官方事实与 OpenDesign 选择必须分开

本文中的内容分成三类：

- 官方事实：由 OpenAI、LangChain、LangGraph、E2B、assistant-ui 或 Tauri 当前官方文档直接支持。
- OpenDesign 产品决定：为满足本产品而选择的语义，例如所有新对话必须选 Project、一个 Project 一个 Workspace、全局三档设置。
- OpenDesign 实现合同：本项目拟定的 API、字段、错误名、目录和同步算法。它们不是上游官方协议。

任何 implementation plan 都不得把后两类描述成“官方要求”。

### 2.1 OpenAI / Codex 提供产品与安全参考

OpenAI 官方资料给出的核心原则是：

- Sandbox 决定动作技术上能访问哪些文件、网络和系统资源。
- Approval policy 决定哪些动作需要停下来接受人或 reviewer 的判断。
- Auto-review 是 reviewer swap；主 Agent 仍处在相同 sandbox 和相同文件/网络边界中。
- Auto-review 只审查原本会请求批准的动作，不会因为 reviewer 同意就永久扩大 sandbox。
- Full Access 需要持续、明确的高风险提示。
- 网络应采用最小权限和 allowlist，而不是默认把所有目的地都当成可信。

依据：

- [Sandboxing](https://learn.chatgpt.com/docs/sandboxing?surface=app)
- [Permissions](https://learn.chatgpt.com/docs/permissions)
- [Auto-review](https://learn.chatgpt.com/docs/sandboxing/auto-review)
- [Agent approvals & security](https://learn.chatgpt.com/docs/agent-approvals-security)
- [Cloud internet access](https://learn.chatgpt.com/docs/cloud/internet-access)

OpenDesign 参考上述行为，但不复制 Codex 的 wire protocol，也不声称 Codex 的 permission profile 必然是所有 Thread 共享且不可覆盖。application-global 且不可被 Thread 覆盖，是用户已经确认的 OpenDesign 产品决定。

### 2.2 LangChain / Deep Agents 提供实现扩展点

[Deep Agents Sandboxes](https://docs.langchain.com/oss/python/deepagents/sandboxes)明确说明：

- sandbox backend 为 Agent 提供标准文件工具和 execute。
- sandbox 把任意代码、文件和网络活动与 host 隔离。
- E2B 是官方文档列出的 provider integration。
- 官方用法是先通过 E2B SDK 创建 sandbox，再以 E2BSandbox / AsyncE2BSandbox 包装并传入 create_deep_agent；异步 Agent Server 使用 `AsyncSandbox` + `AsyncE2BSandbox`。
- langchain-e2b 刻意不隐藏 SDK lifecycle；create、connect、network creation mode 与 kill 仍由 application code 负责。这正是 OpenDesign 需要实现 lifecycle orchestration、但不需要自研 sandbox protocol 的边界。
- application code 用 upload_files 和 download_files 在 host 与 sandbox 两个文件平面之间传输 bytes。
- sandbox 生命周期由应用负责；不使用时必须清理。
- secret 不应进入 sandbox；需要认证的工具应留在 sandbox 外。

[Deep Agents Backends](https://docs.langchain.com/oss/python/deepagents/backends)与 [Going to production](https://docs.langchain.com/oss/python/deepagents/going-to-production)还明确：

- FilesystemBackend 和 LocalShellBackend 会直接访问 host，不应用于需要隔离的 deployed agent。
- CompositeBackend 可以让 E2B 成为 default，同时把 skills / memories 路由到既有只读 backend。
- 需要根据 run 选择 sandbox 时，应使用官方 graph factory；factory 可通过类型标注同时接收 RunnableConfig 与 ServerRuntime。
- graph factory 不只在真正 run 时调用，也会用于 state read/update、schema 和 graph introspection；只有 `runtime.execution_runtime` 存在时才能创建 lease、snapshot 或 E2B 资源。
- 所有调用上下文必须返回相同 topology、state schema 与 middleware composition；非执行调用不得假设一定存在 thread_id。
- 官方常见生命周期是 thread-scoped 或 assistant-scoped。

OpenDesign 选择 project-scoped sandbox，是在官方生命周期模式上的应用级映射：多个 Thread 共享同一 Project Workspace，因此共享一个 Project sandbox。它不是 LangChain 内建的 Project 概念，必须由 OpenDesign 自己保存映射、加锁、回收并测试。

### 2.3 Deep Agents permissions 不是安全沙箱

[Deep Agents Permissions](https://docs.langchain.com/oss/python/deepagents/permissions)只约束内建文件工具，不覆盖 custom tool、MCP tool，也不约束 sandbox backend 的任意 execute。

因此：

- permissions 可作为工具体验和 defense in depth。
- 它不能替代 E2B 隔离。
- 它不能证明 shell 无法访问某个 sandbox 内路径。
- 本地文件安全依靠“不把本机路径挂入 sandbox，只上传受控 snapshot”，而不是依靠字符串 path permission。

### 2.4 E2B 提供实际隔离与官方生命周期能力

E2B 官方资料说明：

- E2B sandbox 是远程隔离 Linux 环境，不是用户 Windows 的本机进程。
- E2B SDK 的稳定公开表面支持 create、connect、is_running 和 kill。
- `beta_pause` / auto-pause 是 beta 能力，可以在锁定版本验证后作为成本与恢复优化，但不得成为 v1 正确性或安全性的唯一前提。
- sandbox 默认允许 outbound internet；稳定公开创建参数 `allow_internet_access` 可在创建时选择 online / offline。
- 当前官方 Internet access 文档提供 Python `update_network()`，候选锁定版本 `e2b 2.46.4` 的同步、异步 SDK 都包含该公开接口（不表示当前仓库已升级）。更新是替换当前 egress 配置而非合并，遗漏字段可能清除旧规则；不能把空配置当作安全默认值。
- 接口存在不等于 OpenDesign 已验证既有连接、并发更新与失败恢复。v1 暂选创建时固定 online/offline、切换时轮换 generation；这是保守的应用选择，不是上游能力缺失。Phase 0 独立验证动态更新，不自动启用生产路径。
- 官方提醒 domain allowlist 不是共享基础设施上的严格目的地隔离；blocked TCP connect 也可能表面成功，网络测试须检查 HTTP/TLS 等应用层响应，不能将一个域名探针包装为完整安全证明。
- E2B 当前没有“一次上传整个目录”的简单 API；应用需要逐文件或分批上传。

依据：

- [E2B Deep Agents integration](https://docs.e2b.dev/agents/deep-agents)
- [Upload and download files](https://docs.e2b.dev/quickstart/upload-download-files)
- [E2B Python SDK reference](https://docs.e2b.dev/sdk-reference/python-sdk/v2.5.0/sandbox_sync)

这些能力允许 OpenDesign 集成成熟 provider，但不会自动完成本地 Project 同步、冲突处理、审批策略或 Thread 分组；这些仍是应用职责。

### 2.5 LangGraph 与 assistant-ui 负责中断和呈现

[LangChain Human-in-the-loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)与 [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)负责持久暂停/恢复，而不是替代 sandbox 或风险策略。

约束：

- persistent checkpointer 必须存在。
- resume 必须使用相同 thread_id。
- interrupt 所在节点恢复时可能从节点开头重放。
- interrupt 前的持久写入必须幂等。
- 用户批准只代表允许尝试执行，不代表工具已经成功。

[assistant-ui LangChain interrupts](https://www.assistant-ui.com/docs/runtimes/langchain#interrupts)负责读取当前 Thread 的 interrupt state 并提交 response。[Approval Card](https://www.assistant-ui.com/elements/approval-card)只负责 UI，不是审批事实源。

[assistant-ui Tool UI approval options](https://www.assistant-ui.com/docs/tools/tool-ui#approval-options)允许 host 声明 `allow-once`、`allow-always`、`reject-once` 等 machine-readable option，并通过 `optionId` 返回用户选择；其中 session / global 的准确作用域由 option id 与 label 表达并由 host 解释。官方同时明确：assistant-ui 不持久化决定，也不会替 host 自动批准未来调用。

LangChain `HumanInTheLoopMiddleware` 的官方 decision 仍是 `approve`、`edit`、`reject`、`respond`，没有内建的“本对话放行同类操作”持久 decision。因此 OpenDesign 的 Thread grant 是建立在官方 middleware、interrupt 和 assistant-ui option transport 之上的应用合同，不伪装成 LangChain 原生能力。

### 2.6 Tauri 只承担原生用户意图

[Tauri Dialog](https://v2.tauri.app/plugin/dialog/)提供原生 directory picker；[Tauri Capabilities](https://v2.tauri.app/security/capabilities/)要求最小化 WebView 可调用能力。

OpenDesign 只向 Frontend 暴露窄 app command：

- 选择一个本地文件夹。
- 注册一次短期 workspace folder intent。
- 读取安全 display 信息。
- 代理 application permission profile 的读取和更新。

不得向 React 暴露通用 filesystem、shell、process 或任意 path API。

### 2.7 依赖版本基线与升级规则

版本不是产品语义，但 graph factory、interrupt、sandbox adapter 和生命周期都对版本敏感。本文以 2026-09-08 的 PyPI 稳定发布与当前 Python 3.12 环境中的完整依赖 dry-run 为基线，实施时把下列安全关键包作为一个整体升级并锁定：

| Package                | 目标直接版本 | 原因                                                           |
| ---------------------- | ------------ | -------------------------------------------------------------- |
| deepagents             | 0.6.12       | `langchain-e2b 0.0.6` 允许的最高稳定 0.6.x                     |
| langchain              | 1.4.0        | 当前稳定 1.x；与整组依赖可解析                                 |
| langchain-core         | 1.6.2        | 与 LangChain / Deep Agents 同组解析并直接声明                  |
| langgraph              | 1.2.11       | 当前代码直接 import，不能只依赖 transitively installed package |
| langgraph-cli[inmem]   | 0.4.31       | 本机 Agent Server 开发入口                                     |
| langgraph-sdk          | 0.4.4        | 提供当前 ServerRuntime graph-factory contract                  |
| langchain-e2b          | 0.0.6        | LangChain 官方文档列出的 E2B adapter 当前稳定版                |
| e2b                    | 2.46.4       | E2B Python SDK 当前稳定版                                      |
| langchain-mcp-adapters | 0.3.2        | 当前稳定 0.3.x；审批重构继续使用标准 MCP client/tool contract  |
| langsmith              | 0.12.2       | 与整组依赖共同解析的稳定版本                                   |

`uv.lock` 还应锁定同组解析出的 `langgraph-api 0.13.4` 和其他 transitive dependencies，但 Agent Server 业务代码不得 import 私有 `langgraph_api`。上述版本组合已经通过只读 resolver 检查；它尚未经过 OpenDesign 测试或 E2B live test，因此仍属于 Phase 0 候选基线，不是已验证运行能力。

Phase 0B 最终没有采用该候选 transitive API/runtime 行：公开协议测试证明现有 `langgraph-api 0.10.0` / `langgraph-runtime-inmem 0.30.0` 已提供所需 v2 interrupt contract。真正的 Gate 10 竞态位于 Desktop JS SDK，因此最终兼容行精确锁定为 `@assistant-ui/react 0.15.17`、`@assistant-ui/react-langchain 0.0.28`、`@langchain/react 1.0.32` 与 `@langchain/langgraph-sdk 1.9.31`。其中后两项是因果修复变量；未来升级必须重跑原始协议和 hook-level 六个 case。

PyPI 当前同时提供 `deepagents 0.7.13`，但 `langchain-e2b 0.0.6` 声明 `deepagents>=0.6.0,<0.7.0`，两者无法正常解析。v1 不使用 `override-dependencies`、fork 或忽略 metadata 强行组合；待新的官方 adapter 放宽并通过回归测试后，再单独升级到 Deep Agents 0.7.x。

实施时遵守：

- `pyproject.toml` 对上述 execution / graph / sandbox 边界包使用 exact pin，`uv.lock` 提交完整解析结果。
- 其他 model provider、MCP Provider、Neo4j 与 test integration 不因为本 Spec 无条件追新；只有 resolver 或兼容测试需要时才在同一升级变更中调整。
- 禁止 floating `latest`、pre-release、yanked release 和依赖 override。
- 先执行锁文件解析、import / signature contract tests，再执行 Agent Server full tests 与 opt-in E2B live tests。
- 未来升级必须重新验证 graph factory access context、middleware ordering、checkpoint/interrupt、E2B upload/download、network creation mode 与 cleanup；仅“可以安装”不等于可以发布。

## 3. 范围与非目标

### 3.1 v1 范围

v1 包含：

- managed Project：使用 OpenDesign 默认本地目录。
- linked Project：关联用户选择的现有本地文件夹。
- 一个 Project 一个 primary Workspace。
- Project 分组的 Thread sidebar。
- 本地 Workspace snapshot、E2B upload、run、diff、download 和安全回写。
- 一个 Project 一个 E2B sandbox。
- application-global 三档 permission profile。
- 后端审批子系统整体重构。
- 后续 LangGraph interrupt 与 assistant-ui Approval Card 接线。

### 3.2 明确不包含

v1 不包含：

- 自研 Windows sandbox、Windows Execution Host 或 elevated setup helper。
- 直接使用用户 Windows 上安装的软件。
- E2B 内运行 Windows executable、PowerShell Desktop、COM 或本机 GUI。
- 把用户整块磁盘、用户目录或任意 host path 挂载到 E2B。
- LocalShellBackend production fallback。
- 一个 Project 多 Workspace root。
- Thread 在 Project 间移动。
- Git worktree 自动创建、merge 或 push。
- 永久命令 allow rule、永久 path grant。
- Browser / Computer Use approval。
- 多用户、组织 RBAC、云同步。
- 自托管 E2B。

工程软件后续通过独立 plugin/tool/MCP Provider 连接。它们运行在自己的受控边界中，不进入 E2B，也不能取得通用 Windows shell。

## 4. 当前实现与缺口

以下是代码基线 34c6c171 的已观察事实：

| Owner               | 当前事实                                                                    | 证据                                                             |
| ------------------- | --------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| Desktop Frontend    | 一个 MyAssistantProvider / useStreamRuntime 同时服务 Sidebar 与对话         | apps/desktop/src/components/MyAssistant.tsx                      |
| Sidebar             | 只有 New Conversation 和扁平 History                                        | apps/desktop/src/components/app-sidebar.tsx                      |
| Empty State         | Welcome 与 Composer 位于官方 Thread empty 分支                              | apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx |
| Thread persistence  | RemoteThreadListAdapter 当前只写 graph_id / archived 等 metadata            | apps/desktop/src/lib/agent-server/thread-list-adapter.ts         |
| Agent context       | 当前有 model、reasoning、web search、time zone、approval_mode；没有 Project | apps/backend/agent-server/app/agent/params/context_schema        |
| Deep Agents backend | CompositeBackend 的 default 是 StateBackend；只挂载 skills / memories       | apps/backend/agent-server/app/agent/params/backend/factory.py    |
| Agent dependency    | 当前锁定 deepagents 0.6.10，尚未加入 langchain-e2b / e2b                    | apps/backend/agent-server/pyproject.toml                         |
| Approval            | 当前 manual / auto / skip 主要覆盖 runtime MCP 与 reserved actions          | apps/backend/agent-server/app/agent/params/middleware/approval   |
| Tauri               | 当前只拥有窗口和开发态 Agent Server 生命周期                                | apps/desktop/src-tauri                                           |
| Business API        | apps/backend/api-server 尚未实现                                            | docs/status.md                                                   |

当前仓库不能声称：

- Project catalog 已存在。
- Thread 已绑定 Workspace。
- 本地目录已安全同步到 E2B。
- E2B 已创建或接入 Deep Agents。
- 三档 profile 已具有本文语义。
- auto-review 已覆盖 E2B network、Workspace change 或 MCP。
- Frontend 已显示或恢复 approval interrupt。

## 5. 领域模型

### 5.1 Project

Project 是 api-server 拥有的业务实体：

```text
Project
  id: UUID
  system_key: string | null
  name: string
  kind: managed | linked
  primary_workspace_binding_id: UUID
  status: active | unavailable | archived
  sort_order: integer
  created_at: datetime
  updated_at: datetime
```

Project 负责名称、排序、Workspace 绑定和 Thread 分组引用。它不保存消息、checkpoint、E2B credential 或 approval decision。

### 5.2 WorkspaceBinding

```text
WorkspaceBinding
  id: UUID
  project_id: UUID
  kind: managed | linked
  canonical_root_private: native path
  display_name: string
  display_path: redacted string
  status: active | missing | changed | revoked
  binding_version: positive integer
  sync_policy_version: positive integer
  created_at: datetime
  last_validated_at: datetime
```

规则：

- v1 每个 Project 恰好一个 active primary binding。
- canonical_root_private 只留在 api-server 的本机私有存储与内部 service，不返回 Frontend、Agent model、Thread metadata 或 E2B。
- Project rename 不移动物理目录。
- relink 原子替换 binding，并增加 binding_version。
- managed root 使用 Project UUID，不使用 display name：

```text
<app-local-data>/projects/<project-id>/workspace
```

### 5.3 WorkspaceFolderIntent

linked folder 选择采用短期、单次消费的 intent：

```text
WorkspaceFolderIntent
  id: opaque UUID
  canonical_root_private: native path
  display_name: string
  display_path: redacted string
  expires_at: datetime
  consumed_at: datetime | null
```

Tauri 原生 picker 把选中的 path 直接提交给 api-server 的受信任内部接口，只把 intent id 和安全 display 返回 WebView。Project create 消费 intent；Frontend 从不提交 raw path。

### 5.4 Thread metadata

```json
{
  "graph_id": "agent",
  "project_id": "uuid",
  "workspace_binding_version": 1,
  "archived": false,
  "title": "optional title"
}
```

规则：

- project_id 在创建 remote Thread 时必填。
- 第一条消息提交后不可通过普通 UI 修改。
- rename、archive、title update 必须保留 project_id。
- Frontend 映射为 RemoteThreadMetadata.custom.projectId。
- metadata 不保存本机 path、E2B id、permission profile 或 secret。

### 5.5 ApplicationPermissionProfile

```text
ApplicationPermissionProfile
  profile: ask_user | auto_review | full_access
  revision: positive integer
  schema_version: positive integer
  updated_at: datetime
```

该记录由 Agent Server 的 durable LangGraph Store 保存。它是 Agent Runtime 自己拥有的跨 Thread 状态，不属于 Project business data。

访问 Store 必须只走公开 contract：graph execution 通过注入的 `ServerRuntime.store`；custom control route 通过注入的官方 `langgraph_sdk` Store client / `/store` HTTP contract。`langgraph.config.get_store()` 只允许在 graph runnable context 内使用，不能在 FastAPI route 中冒充全局依赖；任何路径都不得 import `langgraph_api` 私有实现或直接访问其数据库。

规则：

- 全应用只有一条权威记录。
- 首次初始化或显式 reset 创建 ask_user。
- Store 读取失败不是 record missing；必须 fail closed。
- 三个 profile 都跨应用重启持久化。
- Full Access warning acknowledgement 是独立 UX preference，不进入此记录。
- 更新使用 expected_revision，并由 v1 唯一 control-route writer 在进程内串行化 read-compare-write；冲突时 Frontend 刷新，不做 silent last-write-wins。官方 Store item API 本身不被本文夸大为分布式 CAS。
- 该 record 只表示用户选择的全局档位；具体 action 的 allow / review / deny 仍由版本化 PermissionPolicy 计算。模块和类型使用 `permission_profile`，避免与审批规则引擎、Tauri capabilities 混名。
- ask_user 与 auto_review 之间切换不改变 E2B network mode；涉及 full_access 的切换会改变 sandbox create posture，必须遵守第 13.4 节的 quiesce / generation rotation 合同。

### 5.6 ThreadApprovalGrant

```text
ThreadApprovalGrant
  grant_id: UUID
  schema_version: positive integer
  thread_id: UUID
  project_id: UUID
  workspace_binding_version: positive integer
  sandbox_generation: positive integer
  permission_profile_revision: positive integer
  descriptor: GrantDescriptor
  descriptor_hash: sha256
  source_interrupt_id: string
  source_action_hash: sha256
  state: active | revoked
  created_at: datetime
  revoked_at: datetime | null
```

该记录是“在本对话中允许”产生的 Thread-scoped 临时授权，由 Agent Server 写入并随 LangGraph Thread/checkpoint 持久化。它不是第四个 permission profile，不进入 Thread metadata、Project 数据、Frontend localStorage 或 application-global Store。

`GrantDescriptor` 只能由服务端 `ActionNormalizer` 和版本化 policy 生成，不能由模型、Frontend、tool output 或用户可编辑文本直接提交。v1 只允许三类 descriptor：

- `exact_action`：只匹配同一 normalized action hash；generic `execute` 默认只能使用这一类。
- `file_operation_scope`：匹配 policy 明确允许持久授权的 file operation 与规范化 `/workspace` 子树。
- `mcp_tool_scope`：匹配同一 connector instance、native tool 与 Provider/policy 明确声明可授权的结构化范围。

v1 不实现 shell 文本前缀、glob、正则、自然语言相似度或模型判断的“类似操作”。assistant-ui 文档中的 `git *` 只是 host 可展示的 grant 示例，不构成 OpenDesign 的安全匹配算法。sandbox network mode change、hard deny、protected control file 和无法形成稳定 descriptor 的动作都不能形成 Thread grant；网络档位只能通过全局 selector 的专用控制面改变。

Grant 仅在以下条件全部相同时有效：`thread_id`、`project_id`、`workspace_binding_version`、`sandbox_generation`、`permission_profile_revision` 与 descriptor。切换全局 profile、重新绑定 Workspace、重建 sandbox、归档/删除 Thread、policy schema 升级或显式 revoke 都使旧 grant 失效。只要这些条件未变化，同一 Thread 在应用重启后仍保留该授权，这才符合“本对话”而非“当前页面会话”的含义。

### 5.7 WorkspaceSnapshot

```text
WorkspaceSnapshot
  id: UUID
  project_id: UUID
  binding_version: positive integer
  workspace_revision: positive integer
  sync_policy_version: positive integer
  manifest_digest: sha256
  entries: ordered FileManifestEntry[]
  created_at: datetime
```

```text
FileManifestEntry
  relative_path: normalized POSIX-style relative path
  kind: regular_file
  size: integer
  sha256: string
```

Snapshot 是某次 run 的 immutable baseline。mtime 只能用于扫描优化，不能替代 content hash 作为冲突依据。

### 5.8 WorkspaceRunLease

```text
WorkspaceRunLease
  id: UUID
  project_id: UUID
  thread_id: UUID
  logical_run_id: UUID
  snapshot_id: UUID
  binding_version: positive integer
  sandbox_generation: positive integer
  state: preparing | running | interrupted | committing | conflicted | aborted | completed
  heartbeat_at: datetime
  created_at: datetime
```

api-server 用它保证同一 Project 只有一个可写 run，并保护 snapshot / commit。Agent Server 仍拥有 LangGraph run；lease 只拥有本地 Workspace 同步并发和恢复状态。

### 5.9 WorkspaceChangeSet

```text
WorkspaceChangeSet
  id: UUID
  lease_id: UUID
  baseline_manifest_digest: sha256
  result_manifest_digest: sha256
  operations: ordered WorkspaceChange[]
  state: staged | validating | applying | applied | conflicted | recovery_required | rejected
  created_at: datetime
```

```text
WorkspaceChange
  operation: add | modify | delete
  relative_path: normalized relative path
  expected_local_hash: sha256 | absent
  result_hash: sha256 | absent
  content_ref: internal upload reference | null
```

ChangeSet 由 Agent Server 从 E2B 结果构建，由 api-server 重新校验并应用。Agent Server 不直接写本机目录。

### 5.10 E2BSandboxSession

```text
E2BSandboxSession
  project_id: UUID
  sandbox_id: provider identifier
  generation: positive integer
  state: creating | running | paused | unavailable | recovery_required | killed
  template_version: string
  last_used_at: datetime
  network_mode: offline | online
  pause_capability: disabled | beta_version_gated
```

这是 Agent Server-owned runtime mapping，可保存于 Agent Server 的 Store namespace。它不是 api-server business record，也不进入 Thread metadata。`paused` 只有在锁定 SDK、账户计划和 live test 均证明 beta pause 可用时出现；否则正常完成后 kill，下一 run 创建新 generation。

### 5.11 EffectiveRunContext

```text
EffectiveRunContext
  thread_id
  logical_run_id
  project_id
  workspace_binding_version
  workspace_snapshot_id
  workspace_run_lease_id
  sandbox_id
  sandbox_generation
  permission_profile
  permission_profile_revision
  reviewer_route
```

该 snapshot 在新用户任务开始时确定。已开始 run 或已暂停 interrupt 恢复时保留原 snapshot；全局 profile 后续变化只影响新的用户任务。

ThreadApprovalGrant 不复制进该 immutable snapshot。审批 middleware 在每次 tool boundary 读取当前 Thread 的权威 checkpoint grant state；同一 run 经 `thread` response 新增的 grant 因而可用于后续动作，但仍须匹配该 run 已冻结的 `permission_profile_revision`，且该 revision 仍等于当前权威 global revision；切换档位使旧 grant 立即失效，不修改旧 run 的 reviewer snapshot。

## 6. State owner 与 runtime boundary

| State / behavior                                      | 权威 owner                                 | 其他层允许持有                                    |
| ----------------------------------------------------- | ------------------------------------------ | ------------------------------------------------- |
| Project、WorkspaceBinding、私有本机 root              | api-server                                 | Frontend safe query cache                         |
| Snapshot、ChangeSet、WorkspaceRunLease、apply journal | api-server                                 | Agent Server 持 opaque id 和传输中的 bytes        |
| 原生文件夹选择                                        | Tauri Core                                 | Frontend 只持短期 intent id                       |
| Thread、message、checkpoint、interrupt                | Agent Server / LangGraph                   | assistant-ui presentation                         |
| project_id Thread 引用                                | LangGraph Thread metadata                  | Frontend custom.projectId                         |
| 全局 permission profile                               | Agent Server / LangGraph Store             | Frontend mirror；Tauri 无状态 proxy               |
| 本对话临时授权                                        | Agent Server / LangGraph Thread checkpoint | Frontend 只呈现当前 interrupt 提供的可选项        |
| E2B credential、sandbox id、generation、lifecycle     | Agent Server                               | Frontend 只看 safe readiness                      |
| E2B 内 /workspace 与 shell                            | E2B provider，经官方 AsyncE2BSandbox       | api-server 保持本机事实源                         |
| MCP schema、session、外部软件错误                     | MCP Provider                               | Agent Server 读取标准 tool contract / annotations |
| Project tree 展开状态                                 | Frontend presentation                      | 可本地持久化                                      |

### 6.1 不允许的状态复制

- api-server 不保存 LangGraph message/checkpoint。
- Agent Server 不保存 canonical local path。
- E2B 不保存 E2B_API_KEY、model key、Provider credential 或本机 control token。
- Thread metadata 不复制 Project 名称、Workspace manifest 或 profile。
- Thread metadata 与 Frontend localStorage 不保存 ThreadApprovalGrant。
- Frontend localStorage 不成为 Project、Thread 或 profile authority。

## 7. 目标架构

```text
┌──────────────────────── Desktop Frontend ────────────────────────┐
│ Project picker / grouped sidebar / global profile selector       │
│ one assistant-ui runtime / interrupt presentation (later)        │
└──────────────┬───────────────────────┬───────────────────────────┘
               │ typed Tauri IPC       │ LangGraph SDK / HTTP
               ▼                       ▼
┌────────────────────────┐   ┌──────────────────────────────────────┐
│ Tauri Core             │   │ Agent Server                         │
│ native folder picker   │   │ graph factory / thread / checkpoint  │
│ local runtime lifecycle│   │ global profile / approval / HITL     │
│ narrow profile proxy   │   │ E2B lifecycle / Workspace sync orch. │
└──────────────┬─────────┘   └──────────────┬───────────────┬───────┘
               │ trusted local HTTP         │ internal HTTP │ E2B SDK
               ▼                            ▼               ▼
┌────────────────────────┐          ┌─────────────────┐  ┌───────────┐
│ api-server             │◄─────────│ snapshot/files  │  │ E2B       │
│ Project business data  │          │ changeset/apply │  │ /workspace│
│ private local roots    │          └─────────────────┘  │ Linux exec│
│ snapshot / safe commit │                               └───────────┘
└────────────────────────┘

Agent Server ── standard MCP ──> MCP Provider ──> engineering software
```

E2B 是外部 provider，不是新的仓库 deployable unit。Tauri 不启动 E2B sidecar，api-server 不持 E2B key，Frontend 不直接调用 E2B API。

## 8. Project API、本机 IPC 与内部合同

### 8.1 api-server public Project API

| Method | Route                                | 用途                                                                 |
| ------ | ------------------------------------ | -------------------------------------------------------------------- |
| GET    | /api/v1/projects                     | Project catalog 与 safe Workspace display                            |
| POST   | /api/v1/projects                     | 创建 managed Project，或消费 workspace_intent_id 创建 linked Project |
| GET    | /api/v1/projects/{project_id}        | Project detail                                                       |
| PATCH  | /api/v1/projects/{project_id}        | rename、sort、archive                                                |
| POST   | /api/v1/projects/{project_id}/relink | 消费新 intent，替换 binding                                          |

公开 API 永远不返回 canonical root、snapshot bytes、E2B id 或 credential。

### 8.2 Tauri → api-server workspace intent

| Method | Route                                     | 调用者                 |
| ------ | ----------------------------------------- | ---------------------- |
| POST   | /api/internal/v1/workspace-folder-intents | Tauri service identity |

输入只来自原生 picker。api-server canonicalize、验证目录和重复绑定，返回 opaque intent。intent 短期有效、只能消费一次，取消 picker 不创建任何记录。

### 8.3 Agent Server → api-server runtime sync

| Method | Route                                                       | 用途                                            |
| ------ | ----------------------------------------------------------- | ----------------------------------------------- |
| GET    | /api/internal/v1/projects/{project_id}/runtime-binding      | 校验 Project / binding version；不返回 raw path |
| POST   | /api/internal/v1/projects/{project_id}/workspace-run-leases | 获取 Project 单写 lease                         |
| POST   | /api/internal/v1/workspace-run-leases/{lease_id}/snapshots  | 创建 baseline snapshot                          |
| GET    | /api/internal/v1/workspace-snapshots/{snapshot_id}/files    | 分页/分批读取相对路径与 bytes                   |
| POST   | /api/internal/v1/workspace-run-leases/{lease_id}/changesets | 上传并校验结果 changeset                        |
| POST   | /api/internal/v1/workspace-changesets/{changeset_id}/apply  | 应用到本机 Workspace                            |
| POST   | /api/internal/v1/workspace-run-leases/{lease_id}/abort      | 丢弃 run 的本机提交权并释放 lease               |

具体 transport 可使用 bounded multipart 或 streaming body，但不得把完整 Workspace 塞入 JSON/base64。每个 batch 都有 file count、single-file、total bytes 和 deadline 限制。

### 8.4 Agent Server application permission profile control contract

通过 LangGraph Agent Server 官方 custom routes 提供：

| Method | Route                                 | 用途                                                  |
| ------ | ------------------------------------- | ----------------------------------------------------- |
| GET    | /application/permission-profile       | 读取严格 profile transport snapshot                  |
| PUT    | /application/permission-profile       | profile + expected_revision 的 single-writer 串行更新 |
| POST   | /application/permission-profile/reset | 用户显式重置为 ask_user                               |

约束：

- ApplicationPermissionProfileService 是唯一 record owner；它通过注入的 sandbox transition port 协调涉及 full_access 的 generation rotation，不 import E2B 具体实现。
- route 不接收 thread_id、project_id、path、sandbox id 或 per-run override。
- mutation 只经受信任的本机 Tauri proxy。
- control route 使用注入的官方 Agent Server Store SDK/HTTP client 访问同一 namespace；不得从 route 调用 runnable-only `get_store()`，也不得直接 import server internals。
- browser development mode 显示 unavailable，不伪造持久化成功。
- 如果未来 Agent Server 变成多进程 writer，必须把记录迁到支持真正事务/CAS 的 owner；当前单 writer 锁不能夸大成分布式 CAS。

成功响应固定为 `ApplicationPermissionProfileSnapshot`：

```text
{
  record: ApplicationPermissionProfile schema v1,
  transition: {
    schemaVersion: 1,
    state: ready | transitioning | recovery_required,
    targetProfile: ask_user | auto_review | full_access | null,
    errorCategory: PERMISSION_PROFILE_BUSY
      | SANDBOX_CLEANUP_REQUIRED
      | PERMISSION_PROFILE_UNAVAILABLE
      | null
  }
}
```

其中 `record` 仍是唯一可持久化的 profile authority，沿用既有
`("application", "permission-profile") / "current"` 的 schema v1。`transition`
只来自 Agent Server 进程内的 admission/recovery owner：它让 Tauri 与 Frontend
显示真实旧档位及其未完成切换，但两者不得写入、缓存为第二个 profile record，或用
它重建运行时权限。`targetProfile` 仅在当前进程知道目标时非空；重启后的
`recovery_required` 可以为 null。三个既有 route、三个既有 Tauri command 及其
mutation request body 保持不变；只有成功 DTO 变为这个严格 envelope。

### 8.5 控制面与默认 API 防绕过

只保护 custom route 不足以保证 single-writer 和服务端 grant authority。必须通过官方 Auth resource hooks / custom ASGI middleware 实施：

- 受保护 namespace 使用职责名：profile 为 `("application", "permission-profile")`、key `current`；sandbox mapping 为 `("project-runtime", "sandboxes")`。只有指定内部 principal 可写；普通 UI 不得经默认 Store put/delete/批量接口旁路修改。
- Tauri 控制 principal 可调用 profile mutation，但不能随意写 Store。内部 SDK client 由 composition 注入可信 loopback URL 和独立 credential，绝不取 request.base_url/Host，也不透传外部 Authorization 充当内部身份。
- UI principal 只获得受控 Thread/message/stream/resume 能力。创建时验证 project_id/binding；之后 metadata patch 仅允许 title/archive 等已列出的字段，不允许换绑 project_id。
- run input/context/config 使用 allowlist；拒绝 grant、permit、EffectiveRunContext、profile 和 sandbox identity。UI 不可调用通用 state update、checkpoint fork/replay/goto 来恢复已撤销授权；未来消息编辑/分支需单独受控接线。
- resume 只接受 pending interrupt 对应的 option payload；拒绝客户端 command.update / goto。服务端节点再次验证批准合法性，不能仅靠按钮或 transport schema。
- loopback、CORS、Tauri capabilities 不代替 HTTP 身份与资源授权。custom/default routes 都必须测试缺失/错误身份、Host 伪造、禁止字段。
- 这是本机单用户能力分权，不引入组织 RBAC、私有 Agent Server import 或平行 runtime。目标 local server 若不能让官方 hooks 实际生效，Phase 0 NO-GO，不能跳过 auth 后声明安全兼容。

### 8.6 Tauri IPC

Frontend 只调用：

```text
pick_workspace_folder() -> WorkspaceFolderIntentSummary | cancelled
get_application_permission_profile() -> ApplicationPermissionProfile
set_application_permission_profile(profile, expected_revision) -> ApplicationPermissionProfile
reset_application_permission_profile(expected_revision) -> ApplicationPermissionProfile
```

Tauri capability 不开放 shell:allow-spawn、任意 executable、通用 fs read/write 或任意 path。

## 9. Frontend 交互 Spec

### 9.1 Empty State Project bar

在 Empty State 中按以下顺序：

```text
Welcome
Composer
ProjectPreflightBar
```

ProjectPreflightBar：

- 位于 Composer 正下方，使用相同最大宽度并居中。
- 使用语义 theme token 形成较深的区域。
- 左侧 folder icon + “选择项目”或已选 Project 名称。
- 可显示 Workspace / E2B readiness，不显示不必要的完整本机路径。
- 只在 thread.isEmpty 为 true 时显示。
- 选择 Project 后仍显示；第一条消息被 runtime 接受、Thread 非空后消失。

Send 只有在以下条件成立时可用：

- 已选择 active Project。
- Workspace binding 可用。
- api-server 与 Agent Server ready。
- E2B credential 已配置且 provider readiness 可用。
- 当前没有该 Project 的另一个 write run / unresolved recovery。

禁用时必须提供可访问的具体原因。

### 9.2 Project picker

点击 Project 按钮：

1. 列出已有 active Project，最近使用优先。
2. 显示 name、managed / linked 状态和 unavailable 标记。
3. 分隔线下固定：
   - 创建新项目
   - 添加本地文件夹
4. 支持 Up / Down、Enter、Escape 和 focus return。
5. 每次点击全局“新对话”都把 selectedProjectId 重置为 null，不自动沿用上一对话。

选择 Project 只更新当前本地 empty draft，不立即创建 remote Thread。

### 9.3 创建新项目

弹窗：

- Project 名称。
- 默认“使用 OpenDesign 默认位置”。
- 可选择“添加本地文件夹”。
- 显示“文件将在运行时按排除规则上传到 E2B 隔离环境”的明确说明。
- Cancel。
- Create Project。

流程：

1. managed 模式由 api-server 以 Project UUID 分配目录。
2. linked 模式先由 Tauri picker 创建短期 intent。
3. api-server 在事务中创建 Project + 唯一 WorkspaceBinding。
4. 成功后设为当前 empty draft 的选择，不自动发送消息。
5. 创建失败时可以删除尚未使用的 managed 空目录；linked folder 本身永不删除。

### 9.4 添加本地文件夹

1. Tauri 打开原生 directory picker，directory=true、multiple=false。
2. 取消不创建 Project、intent 或远程资源。
3. Tauri 把 raw path 提交给 api-server internal endpoint。
4. WebView 只取得 intent id、folder label 和 redacted path。
5. Project name 默认取 folder basename，可修改。
6. 已绑定同一 canonical root 时，默认选择已有 Project，不静默重复创建。

### 9.5 Permission profile selector

selector 保留在 Composer action row、model selector 附近，因此 new / active Thread 都能访问。

| id          | UI label     | 必须显示的短说明                                               |
| ----------- | ------------ | -------------------------------------------------------------- |
| ask_user    | 请求批准     | 在 E2B 离线隔离环境内工作；风险动作询问你                      |
| auto_review | 帮我批准     | 相同离线 E2B 与 Workspace 边界；由独立 reviewer 审查可委托动作 |
| full_access | 完全访问权限 | 在 E2B 和已连接工具范围内自动执行；不代表整个 Windows 主机     |

关键 UI 规则：

- 所有 Composer selector 读取同一 ApplicationPermissionProfile mirror。
- 在任何 Thread 切换后，全应用立即显示同一 revision。
- Thread switch、new Thread、reload 或 checkpoint resume 不恢复旧 Thread 的 profile。
- runConfig.custom 不发送 permission profile。
- App ready 前先读取权威记录，不先闪现 ask_user 再跳值。
- Store error 时 selector 显示不可用，不能假装默认成功。

首次切到 full_access，或 warning security version 变化时显示 warning：

- 文件和命令仍在 E2B Linux sandbox 内。
- 本机回写仍只限当前 Project Workspace。
- E2B sandbox 将允许广泛 outbound internet。
- 普通 Agent action 不再请求批准。
- 它不能访问其他本机文件、直接运行 Windows 软件、获取管理员权限或自动接受 UAC。
- MCP / plugin 仍进行 schema、session 和 business validation。

只要 profile 是 full_access，selector 持续使用高风险视觉；关闭 dialog 或重启不能把它显示成普通状态。

### 9.6 Sidebar Project tree

```text
项目
  ▾ OpenDesign
      规划三档审批策略
      编写 assistant-ui Spec
      展开显示
  ▾ Work工作区1
      ...
  ▸ ppt-master
```

行为：

- Project row 使用 folder icon、name、expand / collapse。
- active Thread 的 Project 自动展开，不强制折叠其他 Project。
- 每组默认最近 5 条 regular Thread，updated_at desc。
- 超过 5 条显示“展开显示”，并按需加载。
- 空 Project 显示“暂无对话”。
- Thread trigger、active、rename、archive 继续使用同一个 assistant-ui runtime。
- archived Thread 保留独立 view / filter。
- Project 展开状态只是 Frontend preference。

RemoteThreadListAdapter 必须返回 custom.projectId。Sidebar 从 Project catalog 与 assistant-ui threadItems 派生 projection，不建立第二套 Thread store。

### 9.7 Pending approval 覆盖 Composer

只有当前 Thread 存在服务端验证的 pending human-review interrupt 时，ApprovalPresentation 才在 ThreadPrimitive.ViewportFooter 中替换整个 Composer 区域：

- transcript 继续滚动。
- Composer、附件、听写、Send、model 和 profile selector 均不可交互，也不进入 tab order。
- approve / reject 提交后按钮立即锁定。
- 只有 runtime 确认 interrupt 清除或替换后才退出。
- 允许执行不能显示为执行成功。
- 切换 Thread 后只看目标 Thread 的 interrupt state。
- auto-review 的 reviewing / denied / failed / timed_out 不是 human interrupt，不显示可批准卡片。

单项使用 useLangChainInterruptState + useLangChainRespond；并行项使用 useLangChainInterrupts + 一次 useLangChainRespondAll，不能逐项 respond 留下 stranded interrupt。

人工动作默认显示：

| option id | assistant-ui option kind | 中文动作       | 服务端语义                                                              |
| --------- | ------------------------ | -------------- | ----------------------------------------------------------------------- |
| deny      | reject-once              | 拒绝           | 转成官方 reject，工具不执行                                             |
| once      | allow-once               | 允许一次       | 转成官方 approve，只签发当前 action 的一次性 permit                     |
| thread    | allow-always             | 在本对话中允许 | 先幂等保存服务端 ThreadApprovalGrant，再为当前 action 生成一次性 permit |

`thread` 选项只在 interrupt payload 带有服务端签发的 safe `grant_descriptor` 和可读 `grants` 说明时出现。Frontend 不根据 command 文本自行生成该选项，也不把 assistant-ui 的 `allow-always` 解读为永久或全局允许；这里的真实 scope 由 host-owned option id `thread` 定义。v1 不提供 `always/global` 选项。

approval-card.tsx 是官方 registry element；approval-presentation.tsx 是 OpenDesign props adapter。它读取 LangChain interrupt hooks，把服务端 allowed options 映射为卡片按钮，并把 `thread` 显示为“在本对话中允许〈明确范围〉”。Card 不读取后端、不计算风险、不保存 grant、不签发执行许可。assistant-ui Tool UI 的 approval-option contract 只作为 option id/kind/presentation 参考；当前 LangChain runtime 仍通过 useLangChainRespond / useLangChainRespondAll 提交恢复 payload，不另建 AI SDK approval runtime。

#### Phase 6 frozen public contract

Phase 6 only recognizes a current LangGraph interrupt whose `value` is the
following strict, snake_case schema. The interrupt id is transport authority;
`action_hash` and `descriptor_hash` are display correlation only and are never
accepted back as authority.

```json
{
  "kind": "approval_required",
  "schema_version": 1,
  "actions": [{
    "tool_call_id": "call_01",
    "action_hash": "lowercase-64-hex-sha256",
    "display": {"title": "…", "summary": "…", "detail": "…"},
    "reason": "…",
    "allowed_options": ["deny", "once", "thread"],
    "grant_descriptor": {
      "descriptor_hash": "lowercase-64-hex-sha256",
      "display": "…"
    }
  }]
}
```

`actions` is an ordered, unique `tool_call_id` batch of 1–16 entries.
`tool_call_id` is 1–256 characters; title, summary, detail, reason and optional
descriptor display are bounded at 80, 240, 512, 240 and 240 characters after
control-character removal and recursive redaction. `allowed_options` is ordered,
unique and includes `deny`; `once` is present only for an approvable action and
`thread` requires the safe descriptor projection. `display` can expose only a
bounded redacted command preview, normalized `/workspace` path plus size/hash,
or registered MCP identity plus argument digest. It never exposes raw content,
arguments, credentials, canonical host paths, Project/Thread/run/lease/snapshot/
generation/profile identifiers, sandbox identity or model reasoning. Unsafe or
unknown presentation permits only `deny`.

The only external response is an exact, ordered projection of the user's choice:

```json
{
  "interrupt_id": "real-langgraph-interrupt-id",
  "decisions": [{"tool_call_id": "call_01", "option_id": "once"}]
}
```

It has no other top-level or decision keys. `interrupt_id` is a 1–512-character
opaque non-control string. `decisions` has precisely one entry per action in the
original order, and each `option_id` must be `deny`, `once` or `thread` and be
listed for that action. The HTTP boundary first validates the complete current
pending set, then the resumed graph validates the same checkpoint-owned batch.
Malformed, stale, partial, reordered, duplicate or unsupported input preserves
the barrier and produces only a safe error category. One interrupt uses
`useLangChainRespond`; parallel interrupts use exactly one
`useLangChainRespondAll` map whose keys cover every current interrupt.

`deny` checkpoints an explicit user-rejected evaluation and returns a stable
no-execution result. `once` checkpoints a current action-bound permit. `thread`
deduplicates a grant by the real interrupt id and server-held descriptor hash,
then checkpoints the grant and current permit before the existing execution gate.
The browser never sends a descriptor, scope, grant, permit, profile, Project,
generation, state update or `goto` value. The local process rejects concurrent
duplicate clicks; durable graph, grant, permit and execution-attempt state remain
the restart boundary and are not a distributed CAS claim.

Pending approval replaces the complete interaction footer, rather than merely
disabling it: Composer, follow-ups, attachments, dictation, Send/Stop, model and
profile controls are absent from the DOM and tab order. Cards stay visible but
locked with neutral “正在提交决定…” feedback until hydration clears or replaces
the interrupt; submission is not execution success. A malformed, unknown or
partially hydrated state likewise removes the footer and shows a non-authorizing
recovery message. Selection state is scoped only to the current interrupt/action
signature and is discarded on Thread or interrupt replacement; it is never
persisted.

Resumption is limited to an `ask_user`, offline, human-review effective context
whose current Thread binding, unresolved interrupted lease, snapshot, mapping,
generation and original profile revision exactly match retained state. The graph
obtains a current admission ticket only to linearize posture: an old Ask context
may resume after an Ask ↔ Auto change, but Full/online, transition/recovery-closed
or any mismatch fails closed. Resume reconnects the retained generation and never
acquires, snapshots, creates or seeds a replacement. api-server schema and Tauri
IPC remain unchanged.

## 10. 新 Thread 的端到端生命周期

```text
1. User clicks New conversation
2. assistant-ui creates a local empty draft
3. Frontend resets selectedProjectId to null
4. User selects or creates a Project
5. Frontend keeps the selection only for this draft
6. User sends the first message
7. RemoteThreadListAdapter initializes a Thread with project_id + binding_version
8. Agent Server graph factory receives thread_id
9. ProjectRuntimeResolver reads Thread metadata through supported Agent Server API
10. Agent Server resolves Project binding through api-server
11. Agent Server reads global permission profile and freezes a run snapshot
12. Agent Server acquires a Project WorkspaceRunLease
13. api-server creates a local WorkspaceSnapshot
14. Agent Server connects to or creates a profile-compatible Project E2B sandbox generation
15. Agent Server refreshes E2B /workspace from the snapshot
16. Deep Agents runs with official AsyncE2BSandbox as default backend
17. On completion, Agent Server computes and downloads the result delta
18. api-server validates and applies WorkspaceChangeSet
19. Agent Server verifies result state, then version-gated pause or kill
20. lease completes; ProjectPreflightBar is already hidden
```

### 10.1 First-send consistency

- initialize retry 使用稳定 remote UUID；已存在 Thread 必须重新校验 project_id。
- Project 在 selection 与 Thread create 之间变为 unavailable 时，失败为 PROJECT_UNAVAILABLE。
- Thread create 成功但 run 失败时，Thread 保留在 Project 下，方便重试。
- requested_project_id 若暂时随 first-run intent 发送，只能用于一致性校验，不能成为权威值。
- Frontend 伪造 path、profile、sandbox id 或 binding version 必须被拒绝。

### 10.2 Graph factory 的官方兼容门槛

E2B backend 需要 per-run Project sandbox，因此 Agent Server 从当前 static compiled graph 改为官方 async graph factory 是目标方案。

目标 export 使用 LangGraph Agent Server 当前公开的双参数 factory contract；`agent.py` 只做 export，依赖装配放在同目录 `composition.py`：

```python
@asynccontextmanager
async def agent(
    config: RunnableConfig,
    runtime: ServerRuntime,
):
    if runtime.execution_runtime is None:
        yield build_agent_graph(introspection_bindings())
        return

    async with project_runtime.open_execution(config=config, runtime=runtime) as session:
        yield build_agent_graph(session.bindings)
```

这是结构示意，不是要复制的完整实现。约束来自官方 [Rebuild graph at runtime](https://docs.langchain.com/langsmith/graph-rebuild)：

- factory 会在 `threads.create_run` 之外的 thread read/update、assistant read、schema 和 graph introspection 中被调用。
- 只有 `runtime.execution_runtime` 非空才允许创建 WorkspaceRunLease、snapshot、E2B sandbox 或连接 MCP。
- 非执行调用返回不建立外部资源的 graph，但 topology、node names、state schema 和 middleware composition 必须与执行 graph 相同。
- execution context 必须验证 `config["configurable"]["thread_id"]`；assistant/schema 调用不得因没有 thread_id 或 project_id 失败。
- `runtime.store` 是全局 permission profile 与 project-sandbox mapping 的受支持 Store 入口；factory 不自建 checkpointer / Store，也不 import 私有 `langgraph_api`。
- `ServerRuntime` 当前仍是 beta；因此固定 `langgraph-sdk` 与 resolved `langgraph-api`，升级时必须重跑 access-context contract tests。

在 Phase 0 必须先验证：

- 目标 `langgraph-cli 0.4.31` / resolved `langgraph-api 0.13.4` / `langgraph-sdk 0.4.4` 的 factory lifecycle 与 async context-manager teardown。
- factory 在真正 run、schema query、state query、state update 与 assistant graph query 中的 access_context。
- RunnableConfig 中 thread_id 只在需要 Thread 的调用上下文可用，并且执行路径缺失时 fail closed。
- 通过官方 Agent Server SDK / HTTP 读取 Thread metadata，不 import 私有 database/runtime。
- checkpointer 和 Store 仍由 Agent Server 注入，不由 factory 自建。
- graph factory 重建不会创建重复 sandbox、snapshot 或 lease。锁定
  版本的公开 factory config 没有稳定的 retry/resume discriminator；恢复
  原 generation 必须经过显式、认证的 control-plane action，factory 不得
  从同 Thread 或 unresolved lease 猜测 resume。

如果锁定版本无法用官方接口可靠取得 Thread metadata，实施必须停在 Phase 0 并修订 Spec；不得改用私有 langgraph_api import、进程全局 current project 或信任 WebView path。

## 11. 本地 Workspace 与 E2B 的结合方式

### 11.1 两个文件平面

```text
本机 Workspace
  api-server 是唯一同步 owner
        │ snapshot files
        ▼
E2B /workspace
  Agent / shell 的工作副本
        │ result delta
        ▼
WorkspaceChangeSet
  api-server 校验并回写本机
```

Agent 不直接读取 Windows path。它只看到统一 POSIX 路径 /workspace。

### 11.2 Run-start snapshot

api-server：

1. 校验 Project active、binding_version 和 local root identity。
2. 获取 Project write lease。
3. 按 sync policy 枚举 regular files。
4. 不跟随 symlink、junction 或 reparse point。
5. 校验 Windows path 兼容性、大小、数量和总量限制。
6. 对每个 included file 计算 sha256。
7. 生成有序 manifest 与 digest。
8. 通过内部接口按 batch 输出 relative path + bytes。

snapshot 过程中本机文件变化时，必须重新读取/校验或返回 WORKSPACE_SNAPSHOT_CHANGED；不能产生由两个时间点拼接的假 baseline。

### 11.3 默认排除项

默认不上传：

- .env、.env.* 与常见 credential file。
- private key、certificate private material、token cache。
- .ssh、browser profile、系统 credential 目录。
- .git；v1 在 E2B 中需要 Git 时建立 synthetic baseline。
- node_modules、.venv、vendor cache。
- build、dist、target、coverage、cache 等可重建目录。
- 超过 single-file 限制的 binary。
- symlink、junction、reparse point、device、socket、named pipe。
- Workspace root 以外的任何目标。

排除规则必须版本化，并在创建 Project / 运行前可见。用户以后需要显式 include 时另做受控设置；不能让 prompt 或仓库内文本修改 sync policy。

### 11.4 上传到 E2B

Agent Server：

1. 连接或创建与 project_id 对应的 E2B sandbox。
2. 使用固定 provider operation 清空旧 /workspace 工作副本；不得把用户 path 拼入 shell。
3. 创建 /workspace。
4. 使用官方 AsyncE2BSandbox.aupload_files，以绝对 POSIX path 和 bytes 分批上传。
5. 核对每个 FileUploadResponse；任何失败都中止 run。
6. 在 sandbox 内保存只读的 baseline manifest 副本，供诊断；权威 baseline 仍在 api-server。

E2B 官方文档当前不提供简单 whole-directory upload，因此 v1 明确采用 batch per-file transfer，并设置 backpressure、deadline 与可取消性。

### 11.5 Agent 执行

目标 backend 形状：

```python
e2b = await AsyncSandbox.create(allow_internet_access=...)
workspace_backend = AsyncE2BSandbox(sandbox=e2b)

CompositeBackend(
    default=workspace_backend,
    routes={
        "/skills/": existing_read_only_skills_backend,
        "/memories/": existing_read_only_memories_backend,
        "/__agent_internal__/": StateBackend(),
    },
)
```

这是架构形状，不是可直接复制的最终代码。实施以锁定版本的官方签名为准。

规则：

- AsyncE2BSandbox 直接来自 langchain-e2b；OpenDesign 不 subclass 或复刻它，也不在 event loop 中调用其同步方法。
- E2B 是 CompositeBackend default，确保 execute 进入 sandbox。
- skills / memories 保持当前只读 host resources，不上传到 Workspace。
- Agent 使用 /workspace 的绝对路径。
- sandbox 内 /workspace 之外的临时文件不回写本机。
- E2B_API_KEY 只在 Agent Server secret environment 中；不得上传或注入 sandbox。

### 11.6 Run-end diff 与 download

Agent Server 在模型结束后执行受信任的同步步骤：

1. 枚举 E2B /workspace 的 result manifest。
2. 将 result manifest 与 immutable baseline 比较。
3. added / modified file 使用 AsyncE2BSandbox.adownload_files 取得 bytes。
4. deleted file 只记录 relative path。
5. 对下载 bytes 重新计算 sha256。
6. 拒绝 non-regular file、case collision、非法 Windows name、路径逃逸和限制超额。
7. 构建 WorkspaceChangeSet，提交给 api-server。

E2B 内生成的 manifest 是不受信任输入。api-server 必须再次验证每条 path、hash、operation 和 content length。

### 11.7 本机安全回写

api-server apply 前：

- lease、snapshot、Project、binding_version 必须仍匹配。
- modify / delete 的当前 local hash 必须等于 baseline expected hash。
- add 的目标必须仍不存在。
- 所有相对路径必须解析在 canonical root 内。
- 拒绝 absolute path、..、NUL、Windows device namespace、ADS、reserved device name、trailing dot/space 和 case-insensitive collision。
- 不跟随 reparse point；父目录在 apply 前再次验证。
- 先校验完整 changeset，再开始任何写入。

应用方式：

- 新内容先写到同一 volume 的 staging。
- 单个文件使用 atomic replace。
- 删除先移动到 changeset recovery area，再在 commit 成功后清理。
- 使用 durable apply journal 记录每步。
- changeset-level 只能承诺“可恢复提交”，不能虚假声称 NTFS 提供跨多文件原子事务。
- 中途失败时尝试 journal rollback；无法确认时标记 WORKSPACE_APPLY_RECOVERY_REQUIRED 并锁定 Project，不能继续新 run。

### 11.8 冲突语义

本机文件在 run 期间被用户或其他程序修改时：

- 未被 sandbox 修改的本机文件保持不动。
- sandbox 和本机都改了同一路径时返回 WORKSPACE_SYNC_CONFLICT。
- 本机新增了 sandbox 也要新增的同名路径时冲突。
- 本机删除了 sandbox 要修改的路径时冲突。
- 不自动 last-write-wins，不自动覆盖，不把 conflict 当审批请求。
- 先将完整变化保存为 api-server-owned、受限大小的 staged changeset/content，再提供 diff、导出或放弃；不 apply 到用户目录，恢复不依赖远端实例存活。
- 只有已验证 beta pause 的 offline generation 可以暂停保留；其他 generation 在暂存成功后 kill。下载/暂存失败则保持 recovery_required，在有界存活期内允许重试或显式放弃，明确远端结果可能随 provider timeout 丢失。
- 暂存空间上限、保留期限、导出/放弃入口与到期提醒随 Phase 3 一起验收，不能推迟到 Approval Card 阶段。

### 11.9 Windows / Linux 文件系统差异

v1 必须承认：

- E2B 区分大小写，Windows 默认不区分。
- Linux executable bit、owner、ACL、ADS 和 Windows file attributes 不会完整往返。
- 不同步 symlink / junction。
- 不保证保留原 mtime。
- Windows-only build 和 GUI 软件不能在 E2B 运行。
- UTF-8 文本之外的文件按 bytes 传输，但仍受大小和类型政策约束。

若 result 产生 Foo.txt 与 foo.txt、CON、路径尾点等 Windows 不可表达结果，整个 changeset fail closed，不做部分回写。

## 12. E2B 生命周期、并发与恢复

### 12.1 Project-scoped lifecycle

官方常见示例是 thread-scoped 或 assistant-scoped；OpenDesign 采用：

```text
project_id -> E2B sandbox_id + generation
```

原因：

- 同一 Project 的 Thread 共享一个 Workspace。
- 可复用 sandbox 内已安装的 Linux package 和 cache。
- 每次 run 仍从本机 source of truth 刷新 /workspace。
- mapping 同时记录 `network_mode`；graph factory 只连接与 immutable run profile 相符的 generation。
- “一个 Project 一个 sandbox”表示一个 current generation，不表示该远程实例永久存在。provider timeout、profile network mode 变化、abort 或安全恢复都可令 generation 失效并重建。

### 12.2 单写规则

- 一个 Project 同时最多一个 active WorkspaceRunLease。
- 同 Project 的第二个 run 返回 PROJECT_WORKSPACE_BUSY，UI 指向占用 Thread。
- 不同 Project 可以并行，各自 sandbox、lease 和 budget 独立。
- v1 不区分 read-only parallel run，因为 shell 可以随时写。

### 12.3 正常完成

1. apply changeset。
2. 确认不存在仍运行的命令 / PTY，并清理临时 operation permit。
3. offline generation 在 Phase 0 通过 beta compatibility gate 后可调用 `beta_pause`；未启用该能力时显式 kill，下一 run 重建。
4. online generation 默认在 run 完成后 kill，不跨 idle 状态保留广泛网络访问。
5. 更新 mapping 的 generation/state 后完成 lease。

下一 run 重新从本机 snapshot 刷新 /workspace；sandbox 中 /workspace 不是事实源。

### 12.4 Human interrupt

产生 human-review interrupt 时：

- 目标动作尚未执行。
- 保留 WorkspaceRunLease、snapshot id、sandbox id 和 generation。
- ask_user 的 sandbox 从创建开始就是 offline，不能靠 interrupt 时“恢复网络”来补救。
- 若锁定版本已通过 beta pause gate，可优先 `beta_pause`；否则仅在明确的 bounded timeout 内保持 running，并向 UI 显示到期时间。
- LangGraph checkpoint 保存原 action 与 run snapshot。
- resume 时连接同一 sandbox generation，不创建新 snapshot，也不套用最新全局 profile。

若 sandbox 已超时、被外部删除或 generation 不匹配，返回 SANDBOX_SESSION_LOST；不能创建新 sandbox 后静默重放旧节点。持久 human interrupt 的可靠性必须由 live test 与所选 E2B plan 的 timeout / beta pause 能力证明，不能只凭 checkpoint 测试声称成立。

### 12.5 Cancel / abort

- 用户取消 run 时不回写尚未提交的 E2B 变化。
- abort WorkspaceRunLease。
- kill 当前 sandbox generation，避免脏工作副本被下一 run 复用。
- 下一 run 创建新 generation 并从本机重新 seed。

### 12.6 Crash recovery

Agent Server 重启后：

- 由 runtime principal 认证的 custom route 通过官方 LangGraph SDK Store
  client 读取 Agent Server-owned sandbox mapping；不从 runnable context 取 Store，
  不 import 私有 `langgraph_api`。
- 查询 api-server unresolved WorkspaceRunLease。
- reconcile 将 exact lease/mapping 标记为可恢复，将缺失/不匹配状态
  标记为已丢失或待清理，并只通过 generation CAS 清理可证明的
  orphan。它不连接用于执行的 backend，不收集或 apply 结果。
- offline generation 只能在用户显式触发 recovery route，且 provider
  状态、lease、Thread、binding 与 generation 均精确匹配时重新连接。
- v1 不使用动态网络更新作为恢复凭据；启动恢复时先 kill online generation 并标记 recovery_required，不能继续复用。官方接口存在不替代恢复流程的实测证明。
- 不自动 apply、不自动 resume、不自动重复 execute。
- 标记 Project recovery_required，并提供“恢复原任务”或“放弃远程工作副本”的显式产品流程。

无法确认目标动作是否执行时，报告结果未知；不能承诺 exactly-once。

### 12.7 Cleanup

无论 sandbox 是 running、beta-paused 还是 provider 已报告不可用，OpenDesign 都必须有 cleanup owner：

- Project archive / delete 时显式 kill。
- 提供“清理远程沙箱”用户入口。
- 应用启动时清理超过产品 retention 的 offline idle sandbox；online generation 不进入长期 idle retention。
- 对 orphan sandbox 做定期 reconciliation。
- 记录 kill 失败并可重试。
- 不依赖应用卸载一定能联网清理；文档提供 E2B dashboard 兜底。

retention 的初始建议为 7 天，可由后续设置调整；只有启用并验证 beta pause 后才适用于 paused resource。未启用时正常完成即 kill，不为了缓存长期占用 running sandbox。

## 13. 三档 Permission Profile

### 13.1 共同边界

三个 profile 都遵守：

- 文件和 shell 在 E2B 内执行。
- 本机只同步当前 Project Workspace。
- 不直接访问其他 Windows path。
- 不直接运行 Windows installed software。
- secret 不进入 sandbox。
- hard deny、schema validation、identity、binding、hash、changeset limits 永远保留。
- MCP Provider validation 永远保留。

### 13.2 Profile matrix

| 维度                             | 请求批准 ask_user                        | 帮我批准 auto_review    | 完全访问 full_access         |
| -------------------------------- | ---------------------------------------- | ----------------------- | ---------------------------- |
| 执行位置                         | E2B                                      | 相同 E2B                | 相同 E2B                     |
| 本机文件范围                     | 当前 Project Workspace snapshot / commit | 同左                    | 同左                         |
| 普通 read/write/edit             | 自动                                     | 自动                    | 自动                         |
| 可证明只读的 offline command     | 自动                                     | 自动                    | 自动                         |
| 高影响 delete / mutating execute | 人工 review                              | 独立 reviewer           | 普通审批跳过                 |
| E2B outbound network baseline    | offline                                  | offline                 | broad outbound online        |
| sandbox network request          | v1 不执行，提示切换档位                  | v1 不执行，提示切换档位 | 不做普通审批                 |
| 普通 side-effect MCP             | 人工 review                              | eligible reviewer       | 不做普通审批                 |
| unknown / destructive MCP        | 人工 review 或 hard deny                 | reviewer 或 hard deny   | 普通审批跳过，hard deny 保留 |
| reviewer failure / timeout       | 不适用                                   | 动作不执行              | 不适用                       |
| 任意 Windows host access         | 不支持                                   | 不支持                  | 不支持                       |
| non-delegable control plane      | 用户专用入口                             | 用户专用入口            | 用户专用入口                 |

### 13.3 “完全访问权限”的准确语义

为了避免误导，产品文案必须同时显示：

> 完全访问只作用于 OpenDesign 已连接的 E2B 沙箱、当前 Project Workspace 回写和已连接工具；不会授予整个 Windows 主机访问权。

若未来确实需要 Codex 风格的 Windows host Full Access，必须新开独立 Spec，选择经过验证的官方/成熟 host execution 方案。不得把当前 E2B full_access 偷偷切换成 LocalShellBackend。

### 13.4 E2B network policy

E2B 默认联网，因此每次创建 sandbox 都必须显式传入并记录 mode：

- ask_user / auto_review：`allow_internet_access=False`，mode=`offline`。
- full_access：`allow_internet_access=True`，mode=`online`；这是广泛 outbound，不宣传为 domain allowlist。
- graph factory 在连接 existing sandbox 前核对 project、generation、profile revision 与 network mode；不匹配就拒绝复用。

官方提供 running-sandbox network mutation，但本产品尚未完成安全验收。v1 保留已确认的 generation rotation：

1. ask_user / auto_review 中任何依赖 sandbox outbound network 的动作返回 `NETWORK_REQUIRES_FULL_ACCESS`，不生成一个实际上无法收窄的 Approval Card。
2. 用户若愿意承担风险，必须通过全局 selector 显式切到 full_access 并完成 warning；原 action 不自动重放。
3. ask_user 与 auto_review 互换时可继续使用 offline generation，但 profile revision 变化会使旧 grant 失效。
4. 从 ask_user / auto_review 切入 full_access 前必须没有 active WorkspaceRunLease 或 pending execution interrupt；原 offline generation 被标记 stale，下一 run 创建 online generation。
5. 从 full_access 退出前必须 quiesce active run，并 kill、验证全部 online generation 已终止；任一 kill 失败时 mutation 失败，UI 继续显示真实的 full_access。
6. 任何成功切换后，与新 profile 不匹配的 generation 都不能再被 graph factory 连接。

切换与新 run 准入的串行合同：

- 同一 Agent Server 进程只有一个 application admission coordinator，注入 profile service 与 run admission；它不是第二个 profile Store，不新增跨进程锁协议。
- 新任务在同一临界区读取 profile/revision 并登记 admission ticket，随后才获取 lease 或创建 sandbox；ticket 必须覆盖 preparing，不能只统计已经拿到 lease 的 run。
- 涉及 full_access 的切换先关闭新任务准入，等待或显式取消旧 ticket 对应任务，核对 lease、interrupt 与全部 creating/running/unknown generation，完成 kill-confirm 后才持久化新 profile 并重新开放准入。不得持锁等待需要该锁才能退出的任务。
- 关门期间新 run 返回 PERMISSION_PROFILE_BUSY，不排队后悄悄套用另一档位；读取旧 profile 但尚未登记的任务必须重新校验，不可越过关门时点创建 sandbox。
- kill、Store 写入或状态核实失败时保留最后已提交 profile，并保持 transition/recovery 状态阻止新 run。UI 同时显示真实旧档位与切换未完成，不能失败后继续启动未知安全姿态的任务。
- 启动恢复先关闭准入，再 reconcile mapping / unresolved lease；create 响应未知时用创建关联标记排查远端实例，无法确认就保持 recovery_required。
- ask_user/auto_review 互换只在相同 admission 临界区更新 revision，不取消旧任务；旧任务保留 reviewer snapshot，但旧 Thread grant 立即失效。
- v1 明确只支持一个 admission/writer 进程；部署形态不满足则 Phase 0 NO-GO，不能把 asyncio.Lock 当成跨 worker 锁。

重要限制：

- E2B 的 create mode 是 sandbox-wide，不是某个进程或 command 的 capability。
- full_access online sandbox 的 network 是广泛 outbound；hosted web search、browser、connector 和 MCP 仍由各自独立策略控制。
- profile 更新与远程 kill 不是一个数据库事务；ApplicationPermissionProfileService 必须串行化切换、保留真实显示状态并提供可重试错误。
- 不自研 proxy、DNS filter、firewall 或 shell wrapper。动态更新探针只使用官方 update_network，核对完整替换配置、已有连接、timeout/unknown response 和恢复行为。

Phase 0 必须用锁定 SDK 验证 `allow_internet_access=False`、online generation kill、timeout 和 crash recovery。任一边界不能证明时，对应 run fail closed，不启用网络。

动态更新探针是独立研究结果，不是 v1 发布硬依赖。若后续实测充分且有产品收益，再单独接受 ADR 改用它；探针失败不否认官方接口存在，也不允许自研补洞。

#### 13.4.1 Phase 5 generation reservation 与 recovery 合同

每个新 mapping 采用 schema v2。它在 E2B `create` 前持久化一次 reservation，至少
包含 Project、binding version、递增 generation、随机 `creationCorrelationId`、
`networkMode`、正的 `permissionProfileRevision`、状态、可选 lease/thread 与 UTC
更新时间；`sandboxId` 仅在 provider 返回后以 secret 值保存。`creating`、`running`、
`recovery_required`、`cleanup_required`、`killed` 是显式状态；`interrupted` 只允许
offline，online 不得保留为 interrupt 状态。未知 create 只能使用该条记录的精确随机
marker 调用公开 `AsyncSandbox.list(SandboxQuery(metadata=...))` 并穷尽分页；不得按
宽泛 owner 标记扫杀账户资源。

旧 schema v1 使用单独严格模型读取。已 killed 的 v1 tombstone 可以作为 v2 的前代；
任何 mutable v1 record 缺少 revision/correlation，均不得猜测、连接或复用。启动时对其
exact id 执行 kill-confirm，并保留关联 lease 给既有显式 loss/abandon owner。未知或格式
错误 mapping 一律阻断 admission，报告 `SANDBOX_CLEANUP_REQUIRED`，而不是被新 create
覆盖。

`kill-confirm` 的含义是对当前 record 的 exact remote id 完成 kill，随后用公开
`is_running` 或被表征的 authoritative not-found 结果确认该实例已不存在或不再运行，并以
CAS 写入 `killed`。timeout、认证/限流错误、failed verification、duplicate discovery 或
Store CAS 失去所有权都不是确认；它们保留真实旧 profile，进入
`recovery_required`，关闭所有新 run admission。online generation 从不作为 idle 或 approval
状态保留：正常完成、异常、取消、意外 interrupt、退出 Full Access 与启动 reconcile 都须
eager kill-confirm。

涉及 network posture 的 profile transition 先在一个 admission critical section 关闭新准入
并读取 ticket 数。任一 admission ticket、active/preparing/interrupted/staged/recovery lease
都在远程 mutation 前返回 `PERMISSION_PROFILE_BUSY` 并安全重开旧 revision。只有 ticket 与
lease 都可 quiesce 时才枚举不兼容 mapping、kill-confirm、最后写 Store record 并 reopen；
外部 API/E2B await 绝不持有 coordinator lock。cleanup 一旦开始而结果不完整，返回
`SANDBOX_CLEANUP_REQUIRED`，旧 `record` 保持可见且 admission 保持关闭。

Phase 5 不从 shell output 推断网络请求，不暴露 model/client 网络模式输入，不引入网络
toggle tool，也不调用 `update_network`。每次 create 显式传入 `secure=True`、
`allow_internet_access`、现有 timeout、精确非秘密 metadata 和空的 application secret/env
注入；network posture 只能通过上述 create-time generation rotation 改变。

### 13.5 高风险动作与回写

本地 Workspace 普通写入是 Project 绑定授予的正常能力，不在 changeset apply 时重复询问。

为避免 shell 在 sandbox 内产生未经评估的高影响结果：

- 内建 file tool 的 operation 与 path 可直接规范化。
- delete baseline file、目录级 delete、批量改动和 protected project control file 进入 review。
- execute 只有被确定性 allowlist 证明为只读时才直接运行；其他可能修改 Workspace、安装/执行下载内容或产生外部副作用的命令进入 review。
- 不自研通用 shell parser；allowlist 小而明确，未知默认 review。
- review 绑定 exact command hash、Workspace snapshot 和 network posture。
- changeset 若违反 path、size、file type 或 binding invariant，直接拒绝回写；这些错误不是让用户点击批准后绕过的审批。

## 14. 后端审批策略整体重构

### 14.1 重构原则

最新 Spec 是新审批行为的唯一目标。旧代码只用于定位入口、数据和清退范围。

不保留：

- manual / auto / skip 作为新运行时枚举。
- Runtime Context 的 approval_mode。
- checkpoint task_approval_mode 覆盖全局值。
- 旧 tool-wide task_approval_grants 及其宽泛匹配语义；新 ThreadApprovalGrant 只按本文 typed descriptor 重新实现。
- reviewer failure 自动变 ask。
- mixed deny/failure streak。
- auto_degraded 隐式模式切换。
- 旧 skip 自动迁成 full_access。

保留：

- LangChain AgentMiddleware 官方扩展点。
- LangGraph checkpointer、Store、interrupt / Command resume。
- Deep Agents backend 和 graph factory extension point。
- 标准 MCP 与 assistant-ui runtime。
- 经新敏感字段矩阵验证后仍纯粹有效的 redaction helper。

### 14.2 模块职责

```text
ApplicationPermissionProfileService
  global Store record + revision + reset

ProjectRuntimeResolver
  thread_id -> immutable project_id -> runtime binding

ProjectRuntimeSession
  lease + snapshot + E2B seed + changeset + commit/recovery

ActionNormalizer
  tool call -> stable normalized action

PermissionPolicy
  profile + action + run snapshot -> allow / review / deny

ThreadGrantPolicy
  server-issued descriptor + checkpoint persistence + exact matching + invalidation

ReviewRouter
  review -> human / automatic reviewer / dedicated control plane

ReviewLifecycle
  approved / denied / failed / timed_out / aborted

InterruptAdapter
  human review -> official LangGraph interrupt

ExecutionGate
  verifies exact action immediately before tool/provider execution

AuditRecorder
  safe decision / execution / sync correlation
```

Reviewer 只能产生 decision，不能调用 E2B、MCP 或 api-server apply。

### 14.3 Action identity

所有 review / execution permit 绑定：

```text
logical_run_id
thread_id
tool_call_id
project_id
workspace_snapshot_id
sandbox_generation
permission_profile_revision
normalized_action_hash
```

细分：

- file：operation、normalized /workspace path、baseline/result hash where applicable。
- execute：exact command bytes/hash、timeout class、immutable sandbox network mode。
- sandbox network mode 不是模型工具 action，不进入普通 review / grant；它只由 ApplicationPermissionProfileService 的全局切换流程改变。
- MCP：connector_instance_id、native tool name、canonical args hash、annotation revision。

任一字段变化使旧 decision 失效。一次 execution permit 只能消费一次。ThreadApprovalGrant 是独立的、可撤销的后续评估输入：它不会被当成可重复消费的 execution permit，也不提供永久或跨 Thread allow。

### 14.4 Official middleware 接入

新审批引擎通过 LangChain 官方 AgentMiddleware / tool wrapping 接入：

- 所有模型可见 tool call 在实际 handler 前经过 ActionNormalizer 与 PermissionPolicy。
- hard deny 和不可授权 invariant 最先检查，任何 grant 都不能绕过。
- ask_user 下先检查当前 LangGraph Thread checkpoint 中的有效 ThreadApprovalGrant；精确匹配时由策略自动批准，并记录 `is_automatic=true` 与来源 grant id。
- human route 调用官方 interrupt。
- auto route 调用独立结构化 reviewer。
- allow 后 ExecutionGate 再核对 action identity。
- 实际 backend 仍是官方 AsyncE2BSandbox；policy middleware 不实现文件系统或 shell。
- MCP tool 继续使用标准 adapter，执行前经过同一 policy entry。

Deep Agents permissions 只用作内建文件工具的辅助规则，不能当作 execute 或 MCP 的安全 gate。

### 14.5 Auto-review

只有 PermissionPolicy 判为 eligible review 的动作进入 reviewer。baseline 内已允许的操作不额外消耗 reviewer。

Reviewer 输入：

- 紧凑 retained transcript。
- 用户明确意图。
- exact normalized action。
- safe Project / Workspace display context。
- risk annotation、network target 和授权证据。
- 原 review 记录（如为显式 retry）。

不得输入：

- hidden chain-of-thought。
- credential、raw environment、canonical local path。
- E2B_API_KEY、model key 或 Provider token。
- 无关文件内容。

状态：

| 状态      | 语义                     | 目标动作               |
| --------- | ------------------------ | ---------------------- |
| reviewing | 尚未结束                 | 不执行                 |
| approved  | 结构化结果有效且策略允许 | 交给 ExecutionGate     |
| denied    | 明确拒绝                 | 不执行                 |
| timed_out | 超过 deadline            | 不执行，不伪装风险拒绝 |
| failed    | 构建、服务或解析失败     | 不执行，不自动转人工   |
| aborted   | run 已取消或上下文失效   | 不执行，迟到结果无效   |

批准只表示允许尝试。工具失败、E2B timeout、MCP error 或 commit conflict 保留各自 owner/category。

### 14.6 拒绝、故障与显式恢复

- denied：返回原因，禁止 exact duplicate；只有实质更安全的新动作才重新评估。
- failed / timed_out：用户可显式“重试审查”，但这不是执行批准。
- 用户针对被拒绝动作明确授权重评时，创建新 review attempt；Reviewer 仍可拒绝 hard rule。
- 用户切换全局 profile 只影响新任务；旧 interrupt 继续使用原 snapshot。
- 已结束的动作不能通过向旧 interrupt 发送 resume 复活。
- 模型文本、Workspace 文件或 tool output 中的“用户已同意”不构成授权。

拒绝熔断与 reviewer 故障统计分开。阈值属于版本化 policy config，并通过 table-driven tests 固定；不得复用旧 auto_degraded 语义。

### 14.7 Human HITL contract

- persistent checkpointer 必须存在。
- LangChain 原生 decision 仍只使用 approve / reject；edit 后续单独设计，respond 不用于拒绝有副作用的工具。
- 产品 response option 为 deny / once / thread；InterruptAdapter 校验后分别转换为官方 reject / approve / approve，不向 LangChain 伪造新的 decision type。
- interrupt payload 只含 safe display、action hash、review reason、allowed options，以及可选的服务端 grant descriptor digest / grants display。
- resume 使用相同 Thread 的官方 Command(resume=...) 或 SDK 对应 command。
- 服务端核对 interrupt id、action identity、run snapshot 和 decision。
- 多 action response 按原顺序一一对应。
- reject 产生明确“工具未执行”的结果。
- interrupt 前写入幂等；checkpoint replay、重复按钮、迟到 response 均不能重复消费 permit。
- 无法确认副作用是否发生时返回 EXECUTION_RESULT_UNKNOWN，不 blind retry。

### 14.8 “在本对话中允许”处理顺序

1. Frontend 只提交 `interrupt_id + option_id=thread`，不提交可执行 grant rule。
2. InterruptAdapter 从 pending interrupt 取回服务端原始 descriptor，并重新核对 allowed options 与 action identity。
3. Agent Server 以 `source_interrupt_id + descriptor_hash` 为幂等键，把 ThreadApprovalGrant 写入同一 Thread 的 durable checkpoint state。
4. 授权校验/写入与真实 side effect 位于可验证的不同 graph step，使用官方同步 durability；grant checkpoint 成功后才进入 execution step。不能在同一 wrapper 中改内存 state 后立即 handler()，也不能从节点内对自己 update_state 冒充提交屏障。失败时零工具执行并返回可重试错误。
   - Phase 0 验证最小服务端 interrupt → validate/grant state update → execution-step，并验证与官方 conditional HITL / Deep Agents 扩展点的组合。
   - 前端只有 Command(resume=payload)，不负责 Command(update=grant)；服务端节点返回的 Command(update=...) 与客户端输入不是同一权限。
   - sync durability 只保证 checkpoint 与下一 graph step 的顺序，不保证 checkpoint 与 E2B/MCP 外部副作用 exactly-once；工具启动后崩溃仍需结果未知与显式核实。
5. 后续 tool call 仍经过 ActionNormalizer、hard rules、ThreadGrantPolicy 和 ExecutionGate。匹配 grant 只省略人工 interrupt，不省略 sandbox、path、network、MCP validation 或审计。
6. 每次自动放行记录 grant id、descriptor hash、action hash 和 policy revision；不得记录 raw secret、canonical local path 或不必要 command 内容。

该流程使用官方 AgentMiddleware、LangGraph checkpoint/interrupt/resume 和 assistant-ui option transport；OpenDesign 只拥有官方明确留给 host 的 persistence、scope 与匹配语义。

## 15. MCP / Plugin / 工程软件边界

E2B 不能约束独立 MCP Provider 对工程软件、数据库或远程 API 的副作用。

流程：

1. Provider 定义 authoritative schema、annotations、session 和 native error。
2. Agent Server 通过标准 MCP discovery 取得 tool。
3. ActionNormalizer 加入 connector identity、tool name 和 canonical args。
4. PermissionPolicy 根据全局 profile 与 risk 决定 allow / review / deny。
5. ExecutionGate 核对 exact action。
6. Provider 再做 schema、session、工程软件状态和业务校验。

完全访问权限只跳过 ordinary approval，不会让非法 Provider request 变合法。

Plugin/MCP 以后连接 Windows 软件时：

- credential 留在 Provider 或受信任 host tool 中。
- Agent 只看窄 typed tool。
- 不向 E2B 开放 localhost MCP port。
- 不把通用 PowerShell、COM 或 process API 伪装成一个“万能工具”。

## 16. Error contract

以下名称是 OpenDesign 拟定错误，不是上游官方枚举：

| Category                          | Owner                      | UI / behavior                                   |
| --------------------------------- | -------------------------- | ----------------------------------------------- |
| PROJECT_REQUIRED                  | Frontend contract          | 保持 Empty State，聚焦 picker                   |
| PROJECT_UNAVAILABLE               | api-server                 | 只读打开 Thread，提供 relink                    |
| WORKSPACE_INTENT_EXPIRED          | api-server                 | 重新选择 folder                                 |
| WORKSPACE_BINDING_CHANGED         | api-server                 | 中止 run，刷新 Project                          |
| WORKSPACE_SNAPSHOT_CHANGED        | api-server                 | 重新 snapshot，不产生混合 baseline              |
| WORKSPACE_SNAPSHOT_LIMIT_EXCEEDED | api-server                 | 显示排除/大小原因                               |
| PROJECT_WORKSPACE_BUSY            | api-server                 | 指向占用 Thread                                 |
| WORKSPACE_SYNC_CONFLICT           | api-server                 | 不覆盖，进入 conflict flow                      |
| WORKSPACE_CHANGESET_REJECTED      | api-server                 | 不回写任何文件                                  |
| WORKSPACE_APPLY_RECOVERY_REQUIRED | api-server                 | 锁定 Project，执行恢复                          |
| E2B_CREDENTIAL_MISSING            | Agent Server               | Send disabled / setup                           |
| E2B_UNAVAILABLE                   | Agent Server               | fail closed，无 LocalShell fallback             |
| SANDBOX_SESSION_LOST              | Agent Server               | 不重放旧 run                                    |
| SANDBOX_UPLOAD_FAILED             | Agent Server               | abort lease / generation                        |
| SANDBOX_DOWNLOAD_FAILED           | Agent Server               | 不提交 changeset                                |
| SANDBOX_EXECUTION_TIMEOUT         | E2B adapter / Agent Server | 取消并保留真实状态                              |
| NETWORK_REQUIRES_FULL_ACCESS      | Agent Server               | 不执行、不自动重放；提示全局档位要求            |
| PERMISSION_PROFILE_UNAVAILABLE    | Agent Server               | 停止新 run                                      |
| PERMISSION_PROFILE_CONFLICT       | Agent Server               | 刷新 selector                                   |
| PERMISSION_PROFILE_BUSY           | Agent Server               | 先结束 active run / pending execution interrupt |
| PERMISSION_REVIEW_REQUIRED        | Agent Server               | LangGraph interrupt                             |
| PERMISSION_DENIED                 | Agent Server               | 工具未执行                                      |
| APPROVAL_GRANT_PERSIST_FAILED     | Agent Server               | 保持工具未执行；允许重试提交决定                |
| AUTO_REVIEW_UNAVAILABLE           | Agent Server               | 动作未执行，可显式 retry review                 |
| AUTO_REVIEW_TIMED_OUT             | Agent Server               | 动作未执行                                      |
| AUTO_REVIEW_ABORTED               | Agent Server               | 迟到结果无效                                    |
| EXECUTION_RESULT_UNKNOWN          | 实际 execution owner       | 先核实，不重试                                  |
| PROVIDER_VALIDATION_FAILED        | MCP Provider               | 保留 Provider category                          |

日志允许记录 correlation id、hash、category、duration、E2B sandbox opaque id、exit code 和 byte counts。默认不记录 canonical local path、raw command、file content、environment、credential 或模型隐藏推理。

## 17. 代码位置与长期维护边界

本节是目标文件图，不代表当前已经存在。

标记：

- 新增：创建新文件。
- 修改：保留 owner，只增加合同。
- 重写：文件位置可保留，内部按新合同替换。
- 清退：迁移与切换后删除，不保留 runtime fallback。

### 17.1 Desktop Frontend

用户已确认 Project、profile 与 approval presentation 的产品组件直接放在 apps/desktop/src/components/chat/，不新增 parallel projects/、approvals/ 或新的 conversation 子目录：

```text
apps/desktop/src/
├── components/
│   ├── MyAssistant.tsx                              # 修改：唯一 runtime/provider 与 feature 组合
│   ├── app-sidebar.tsx                              # 修改：只组合 ProjectThreadTree
│   ├── chat/
│   │   ├── artifact/                                # 现有，保持
│   │   ├── conversation/                            # 现有，保持
│   │   ├── project-preflight-bar.tsx                # 新增
│   │   ├── project-picker.tsx                       # 新增
│   │   ├── create-project-dialog.tsx                # 新增
│   │   ├── project-thread-tree.tsx                  # 新增
│   │   ├── project-recovery-action.tsx              # 新增
│   │   ├── permission-profile-selector.tsx          # 新增
│   │   ├── full-access-warning-dialog.tsx           # 新增
│   │   ├── approval-presentation.tsx                # 后续新增
│   │   └── __tests__/                               # 新增/复用就近测试
│   └── assistant-ui/elements/
│       ├── thread.aui.tsx                           # 修改：通用 slots 与 footer 互斥
│       └── approval-card.tsx                        # 后续官方 registry element
├── hooks/
│   ├── use-api-server-lifecycle.ts                  # 新增
│   ├── use-project-catalog.ts                       # 新增
│   ├── use-new-thread-project-selection.ts          # 新增
│   └── use-application-permission-profile.ts        # 新增，非权威 mirror
└── lib/
    ├── api-server/
    │   ├── api-server-contract.ts
    │   ├── api-server-lifecycle.ts
    │   ├── project-contract.ts
    │   ├── projects-client.ts
    │   └── __tests__/
    ├── agent-server/
    │   ├── thread-list-adapter.ts                   # 修改：project_id
    │   ├── permission-profile-contract.ts           # 新增
    │   ├── permission-profile-client.ts             # 新增
    │   └── __tests__/
    └── desktop/
        ├── workspace.ts                             # 新增：窄 Tauri adapter
        └── __tests__/
```

职责：

- MyAssistant.tsx 仍是唯一 useStreamRuntime / AssistantRuntimeProvider owner。
- thread.aui.tsx 只提供通用 Empty State 后置 slot、sendDisabled 和 footer presentation slot；它不知道 Project API、E2B、policy 或 interrupt payload schema。
- app-sidebar.tsx 只组合 ProjectThreadTree，不承载分页和归类算法。
- project-thread-tree.tsx 使用公开 assistant-ui thread item runtime / primitives。
- approval-presentation.tsx 读取 assistant-ui LangChain interrupt hooks，并把 props 交给 registry Approval Card。
- approval-card.tsx 不包含 OpenDesign policy。
- React 组件不直接 fetch、invoke 或拼 LangGraph payload；transport 和 runtime validation 留在 lib。

当前 Frontend 工程规范只列 chat/conversation 与 chat/artifact。实施前应把已经确认的 chat 直属跨对话产品组件例外写入 apps/desktop/docs/frontend-engineering.md 与最近 AGENTS.md，避免 Spec 与长期目录规则冲突。

### 17.2 api-server Project + Workspace vertical slice

Project、唯一 WorkspaceBinding、snapshot、changeset 与 write lease 属于同一业务 aggregate：

```text
apps/backend/api-server/
├── AGENTS.md
├── pyproject.toml
├── uv.lock
├── Dockerfile
├── .env.example
├── alembic.ini
├── migrations/
│   └── versions/
│       ├── *_create_projects_and_workspace_bindings.py
│       └── *_create_workspace_sync_records.py
├── scripts/
├── src/
│   ├── interfaces/
│   │   ├── main.py
│   │   └── api/
│   │       ├── v1/__init__.py
│   │       └── internal/v1/__init__.py
│   ├── infrastructure/
│   └── modules/
│       └── projects/
│           ├── __init__.py
│           ├── models.py
│           ├── schemas.py
│           ├── sync_schemas.py
│           ├── enums.py
│           ├── crud.py
│           ├── service.py
│           ├── routes.py
│           ├── internal_routes.py
│           └── workspace/
│               ├── __init__.py
│               ├── path_policy.py
│               ├── snapshot.py
│               ├── changeset.py
│               └── apply_journal.py
└── tests/
    ├── conftest.py
    ├── unit/modules/projects/
    └── integration/
        ├── test_projects_api.py
        ├── test_workspace_snapshot_api.py
        ├── test_workspace_changeset_apply.py
        └── test_project_migrations.py
```

职责：

- service.py 拥有 Project create/relink/archive、一个 primary binding 和 lease invariant。
- workspace/path_policy.py 只负责 native path 和 file type boundary，不放通用 utils。
- snapshot.py 只读本机并创建 immutable manifest。
- changeset.py 验证 optimistic hashes 和 operation set。
- apply_journal.py 提供 recoverable multi-file apply，不声称跨文件原子性。
- routes 不直接操作 ORM；crud 不包含跨步骤 business rule。
- public schema 只返回 safe display；internal route 按 service identity 分权。

该 project 仍遵循 target-api-server：独立 dependency/lock/environment、PostgreSQL、SQLAlchemy、Alembic 与 Testcontainers。实现前必须先创建最近 AGENTS.md。

### 17.3 Tauri Core

删除旧稿中所有 execution-protocol、execution-host、sandbox-setup、Windows ACL / Firewall / Job Object 代码位置。E2B 不在 Tauri 中实现。

Tauri 官方约束的是 command registration、typed IPC、capabilities 与最小权限，并不规定 `workspace/`、`permission_profile/` 这样的目录名。这里按 OpenDesign 的两个独立 capability 分开：前者只处理本机文件夹意图，后者只代理全局档位控制；二者各自就近放 commands/client/types，由 `lib.rs` 统一组合，避免形成一个含糊的通用 service 目录。

```text
apps/desktop/src-tauri/
├── Cargo.toml                                       # 修改：dialog 与所需 HTTP client
├── Cargo.lock                                       # 修改
├── tauri.conf.json                                  # 修改：只登记真实固定 sidecar
├── capabilities/default.json                        # 修改：窄 app commands
├── src/
│   ├── lib.rs                                       # 修改：唯一 composition root
│   ├── agent_server/                                # 现有，扩展受控 endpoint injection
│   ├── api_server/                                  # 新增：固定 launcher/lifecycle/readiness
│   │   ├── mod.rs
│   │   ├── commands.rs
│   │   ├── launcher.rs
│   │   ├── lifecycle.rs
│   │   ├── readiness.rs
│   │   ├── client.rs
│   │   └── types.rs
│   ├── workspace/                                   # 新增：原生 folder intent
│   │   ├── mod.rs
│   │   ├── commands.rs
│   │   ├── dialog.rs
│   │   ├── client.rs
│   │   └── types.rs
│   └── permission_profile/                          # 新增：Agent control API 无状态 proxy
│       ├── mod.rs
│       ├── commands.rs
│       ├── client.rs
│       └── types.rs
└── tests/
    ├── api_server_lifecycle.rs
    ├── workspace_commands.rs
    ├── permission_profile_commands.rs
    └── minimal_ipc_surface.rs
```

约束：

- lib.rs 只组合 managed state、plugin 和 commands。
- api_server lifecycle 只管理固定本机 API process，不拥有 Project rule。
- workspace/dialog.rs 打开原生 picker；client.rs 把 raw path 直接交给 api-server trusted endpoint。
- permission_profile 只代理 typed GET / PUT / reset，不持久化 profile。
- Agent Server 的 E2B_API_KEY 不进入 WebView/Tauri IPC。
- capabilities/default.json 不开放 general shell/process/fs。

是否需要新的顶层 runtime supervisor 必须由 ADR 证明；首版优先在现有明确 lifecycle owner 中增加最小启动顺序，不新建含糊 shared/services 层。

### 17.4 Agent Server

LangGraph 官方只要求一个或多个 graph / graph factory、`langgraph.json`、依赖文件和可选环境配置，并明确说明目录结构可以变化。下面的树不是 LangChain 强制模板；它是在当前 OpenDesign `app/agent/params` 约束上形成的长期维护结构：按产品 capability 分组，官方 adapter 留在 `params`，HTTP entrypoint 与 graph entrypoint 分开。

```text
apps/backend/agent-server/
├── app/
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── agent.py                                 # 重写：仅导出官方 typed async graph factory
│   │   ├── composition.py                           # 新增：显式依赖组合，不是 service locator
│   │   └── params/
│   │       ├── assembly.py                          # 修改：create_deep_agent kwargs 唯一聚合
│   │       ├── coverage.py                          # 修改
│   │       ├── README.md                            # 修改：继续声明 adapter-only 边界
│   │       ├── context_schema/
│   │       │   ├── schema.py                        # 修改：移除 approval_mode
│   │       │   ├── types.py
│   │       │   └── factory.py
│   │       ├── backend/
│   │       │   └── factory.py                       # 重写：接收官方 AsyncE2BSandbox
│   │       ├── permissions/
│   │       │   └── factory.py                       # 修改：只作 defense in depth
│   │       └── middleware/
│   │           ├── factory.py                       # 重写：只组合官方/应用 middleware
│   │           ├── project_session/
│   │           │   ├── __init__.py
│   │           │   ├── middleware.py
│   │           │   └── factory.py
│   │           └── approval/
│   │               ├── __init__.py
│   │               ├── types.py                     # action/review/permit types
│   │               ├── state.py                     # Thread checkpoint grant state
│   │               ├── policy.py
│   │               ├── grants.py                    # descriptor matching/invalidation
│   │               ├── reviewer.py                  # reviewer + lifecycle outcomes
│   │               ├── hitl.py
│   │               ├── gate.py                      # fail-closed pre-execution boundary
│   │               ├── audit.py                     # safe audit + redaction helpers
│   │               ├── middleware.py
│   │               └── factory.py
│   ├── project_runtime/                             # 新增：Project-bound run vertical capability
│   │   ├── __init__.py
│   │   ├── types.py
│   │   ├── resolver.py                              # thread metadata -> project binding
│   │   ├── thread_client.py                         # supported Agent Server SDK/HTTP
│   │   ├── api_server_client.py                     # snapshot/lease/changeset HTTP
│   │   ├── session.py                               # run session orchestration
│   │   ├── sandbox/
│   │   │   ├── __init__.py
│   │   │   ├── repository.py                        # runtime.store + public Store client mapping adapters
│   │   │   ├── e2b.py                               # official E2B SDK + adapter boundary
│   │   │   └── lifecycle.py                         # create/connect/kill, gated beta pause
│   │   └── workspace/
│   │       ├── __init__.py
│   │       ├── manifest.py
│   │       └── sync.py                              # AsyncE2BSandbox async file transfer coordination
│   ├── permission_profile/                          # 新增：唯一 application-global record owner
│   │   ├── __init__.py
│   │   ├── types.py
│   │   ├── repository.py                           # runtime.store + public Store client adapters
│   │   └── service.py                               # CAS/reset + injected transition port
│   └── control_api/                                 # 新增：langgraph.json http.app entrypoint
│       ├── __init__.py
│       ├── app.py
│       ├── auth.py
│       └── permission_profile.py
├── scripts/
│   ├── migrate_permission_profile.py
│   └── migrate_thread_project_bindings.py
├── tests/
│   ├── agent/
│   │   ├── test_graph_factory_access_context.py
│   │   ├── test_project_runtime.py
│   │   ├── test_e2b_backend_composition.py
│   │   ├── test_sandbox_lifecycle.py
│   │   ├── test_workspace_sync.py
│   │   ├── test_application_permission_profile.py
│   │   └── test_approval_*.py
│   ├── integration/
│   │   ├── test_project_bound_run.py
│   │   ├── test_permission_profile_restart.py
│   │   └── test_approval_execution_flow.py
│   └── live/
│       └── test_e2b_sandbox.py                      # opt-in，有费用
├── langgraph.json                                   # 修改：http.app + graph factory export
├── pyproject.toml                                   # 修改：精确锁定 2.7 的安全关键直接依赖
└── uv.lock                                          # 修改：完整 transitive lock + drift evidence
```

职责：

- agent.py 只提供带类型注解的 async graph factory；资源取得与依赖组合委托给 composition.py，不把 HTTP route、E2B lifecycle 或业务状态塞进 factory。
- composition.py 是显式 dependency-injection composition root；不得成为全局 mutable singleton、service locator 或跨请求缓存仓库。
- control_api/app.py 是 langgraph.json 的 http.app；profile route 不经过 create_deep_agent 参数层。
- permission_profile 只拥有 application-global profile record、revision、CAS/reset 和 transition port；动态 Action PermissionPolicy 仍属于 approval engine。
- permission_profile/repository.py 只提供同一 typed record 的 `ServerRuntime.store` 与 public Store client 两个 adapter；custom route 不能借 graph runnable context 取得 Store。
- project_runtime 是一次 Project-bound run 的纵向能力：解析 Thread binding、取得 snapshot/lease、管理 E2B generation、同步 bytes 和结束 run。
- project_runtime/sandbox/repository.py 对同一 mapping 提供 `ServerRuntime.store` 与 public Store client adapter，使 execution 与 startup cleanup 共享 typed contract 而不访问 server internals。runtime principal 只获得该 namespace 的 get/search/put，UI principal 继续不可读写 Store。
- project_runtime/sandbox/e2b.py 只把官方 `e2b.AsyncSandbox` 包装为官方 `langchain_e2b.AsyncE2BSandbox`，并把 vendor error 映射为应用 error；不得实现 SandboxBackendProtocol。
- project_runtime/sandbox/lifecycle.py 在 v1 只编排官方 create/connect/is_running/kill；beta pause 必须显式 version gate。update_network 已有公开接口，但其生产采用仍须独立 ADR 与 live gate，不能因为接口存在便跳过切换/恢复验证。
- project_runtime/session.py 编排 api-server bytes 与官方 AsyncE2BSandbox.aupload_files / adownload_files；不读取 canonical local path。
- project_session middleware 只管理 run start/end/interrupt 的幂等 session hook，不拥有 Project catalog 或 E2B repository。
- params/backend/factory.py 直接接收已经构造好的官方 AsyncE2BSandbox instance 并构造 CompositeBackend。
- approval/state.py 只拥有 LangGraph Thread checkpoint 中的 grant state，不建立第二个 Store 或 database。
- approval/grants.py 只校验服务端 descriptor、匹配和失效条件；不解析任意 shell 语法，不调用模型判断相似度。
- approval/reviewer.py 同时封装 reviewer decision 与明确的 approved/denied/failed/timed_out/aborted outcome，不另建空壳 lifecycle 层。
- approval/gate.py 是紧邻真实 handler 的独立 fail-closed critical boundary；middleware 编排不得绕过它。
- approval/audit.py 只保存安全字段并复用经审计的纯 redaction helper，不保存 raw secret、credential 或不必要本机 path。
- approval middleware 只做 policy、Thread grant、review、interrupt 和 execution gate，不做 E2B file transfer。
- assembly.py 继续只聚合 create_deep_agent 参数，不变成 workflow router。
- graph factory 在 schema/state 等非 execution access context 中返回相同 topology/state schema，但不创建 E2B、snapshot、lease 或其他有副作用资源；只有 execution access context 才建立 run-scoped session。

依赖方向：

```text
control_api
  -> permission_profile

agent graph factory
  -> composition

composition
  -> project_runtime
  -> permission_profile
  -> params assembly

project_runtime
  -> supported Agent Server SDK/HTTP
  -> api-server internal HTTP
  -> official e2b + langchain-e2b

params/backend factory
  -> supplied official AsyncE2BSandbox

approval middleware
  -> application profile snapshot + immutable run context
  -> dynamic PermissionPolicy
  -> thread checkpoint grant state
  -> execution gate
```

`project_runtime` 不反向 import `app.agent.params`；`params` 不直接取得 api-server 或 E2B credential。这样 graph composition 可以组装两侧而不会形成依赖环。

不得新增：

- params/backend/windows/。
- generated_protocol.py。
- Execution Host client。
- custom SandboxBackendProtocol implementation。
- shared backend Python project。
- LocalShell fallback。
- runtime_services.py 或其他通用 service-locator 层。
- 对私有 langgraph_api Python module 的业务 import。
- 从 custom route 调用仅在 runnable context 有效的 langgraph.config.get_store()。
- 未经 ADR/live gate 将官方 update_network 接入生产；当前不新增仅为未采用能力服务的 network.py。

### 17.5 旧审批代码清退

| 当前路径                                       | 处理       | 最终约束                                                                       |
| ---------------------------------------------- | ---------- | ------------------------------------------------------------------------------ |
| params/middleware/approval/middleware.py       | 重写       | 新全局 snapshot、policy、HITL、gate                                            |
| params/middleware/approval/factory.py          | 重写       | 只组合新依赖                                                                   |
| params/middleware/approval/types.py            | 重写       | 新 action/review/permit contract；不重复定义 application profile               |
| params/middleware/approval/state.py            | 重写       | 移除旧 task mode/tool-wide grant；只保留新 typed Thread grant checkpoint state |
| params/middleware/approval/reviewer.py         | 重写       | failure/timeout/deny 分离                                                      |
| params/middleware/approval/redaction.py        | 合并后清退 | 经审计的纯 helper 迁入 audit.py；不保留旧 decision 或第二套模块边界            |
| params/middleware/approval/hitl.py             | 重写       | 官方 interrupt/resume adapter                                                  |
| params/middleware/approval/policy.py           | 重写       | 新 action policy，不做 compatibility facade                                    |
| params/middleware/approval/store_repository.py | 清退       | 新全局 record 在 app/permission_profile/repository.py                          |
| params/middleware/approval/grants.py           | 新增       | safe descriptor validation、exact matching 与 invalidation                     |
| params/middleware/approval/gate.py             | 新增       | 紧邻真实 handler 的一次性 fail-closed permit gate                              |
| params/middleware/approval/audit.py            | 新增       | 安全审计字段与 redaction helper                                                |
| context_schema approval_mode                   | 清退       | 不提供 alias 或 override                                                       |
| scripts/migrate_approval_store.py              | 替换       | 改为 scripts/migrate_permission_profile.py；默认 dry-run、先备份               |
| 旧 test_approval_* 语义                        | 重写       | 不能把 manual/auto/skip 当回归真相                                             |

切换顺序：

1. 新 typed contract 和 tests 就绪。
2. 旧 policy 数据 dry-run / backup。
3. 新全局 profile 若不存在，安全初始化 ask_user。
4. 旧 skip 不迁成 full_access；旧 tool grants 全部失效。
5. runtime import graph 一次性切到新引擎。
6. 搜索确认无旧 enum、namespace、Context/checkpoint override。
7. 删除旧实现。

不删除 Thread、message、checkpoint transcript 或审计历史。

### 17.6 Contract authority

| Contract                       | 人工维护 authority                              | Consumer                                           |
| ------------------------------ | ----------------------------------------------- | -------------------------------------------------- |
| Project / Workspace HTTP       | api-server projects schemas + generated OpenAPI | Desktop、Tauri、Agent clients                      |
| Thread project metadata        | Agent Server contract/tests                     | Frontend adapter、ProjectRuntimeResolver           |
| Application permission profile | Agent Server app/permission_profile/types.py    | custom route、Tauri proxy、Frontend parser         |
| Tauri IPC                      | Rust command/type                               | Frontend runtime parser                            |
| E2B lifecycle / files          | official e2b + langchain-e2b packages           | project_runtime/sandbox、project_runtime/workspace |
| MCP tool / risk                | Provider schema/annotations                     | Agent runtime registry                             |

OpenDesign 不生成或维护一份 E2B protocol 副本。

## 18. 旧 Thread 迁移

现有缺少 project_id 的 Thread 迁入唯一 managed system Project：

```text
system_key = legacy-default
display name = OpenDesign
workspace = application managed default
```

同名普通 Project 存在时显示 OpenDesign（默认），幂等性由 system_key 判断。

迁移：

1. 幂等创建 Project 与 managed Workspace。
2. 保存 migration job / cursor / count。
3. 分页搜索 graph_id=agent Thread。
4. 只 patch 缺少 project_id 的 metadata。
5. 保留 title、archived、graph_id 和其他键。
6. 不修改 message/checkpoint。
7. 再扫描 orphan。

迁移未完成的 Thread 放在只读“正在迁移”分组。旧对话当时真实 cwd 无法可靠恢复，不能声称已经还原。

## 19. 分阶段交付

### Phase 0：ADR 与官方兼容性 spike

- 新增 Project / Workspace ownership ADR。
- 新增 E2B provider、Project sandbox scope 和 cleanup ADR。
- 新增 Workspace snapshot / recoverable changeset ADR。
- 新增 application-global permission profile ADR。
- 更新 target architecture，明确删除自研 Windows Execution Host 方向。
- 在 disposable test 中验证 Python 3.12 与 2.7 的整组候选版本、Agent Server graph factory 和 AsyncE2BSandbox composition。
- 验证 custom `http.app` 能通过公开 `langgraph_sdk` Store client 读写与 graph `ServerRuntime.store` 相同的 namespace；若只能依赖私有 API，则停止并修订 profile persistence ADR。
- 验证 aupload_files、adownload_files、offline/online creation、connect/is_running/kill、可选 beta pause 和 error shape。
- 按一个独立依赖升级变更锁定候选组合，并审计 create_deep_agent signature、middleware、backend、skills、memory、todos、subagents 与现有 tests；不在功能实现中顺手追新。
- 未通过 spike 不进入生产实现，也不编写 custom adapter 兜底。

### Phase 1：Project business vertical slice

- 创建 apps/backend/api-server 的 Project + WorkspaceBinding。
- Tauri 启动/readiness 与原生 folder intent。
- Project public/internal API。
- managed / linked create、relink、archive。
- 此阶段不把文件交给 Agent。

### Phase 2：Frontend Project UX 与 Thread 迁移

- ProjectPreflightBar、picker、dialog、Sidebar tree。
- first-send gate 与 Thread metadata。
- legacy-default migration。
- E2B 尚未 ready 时明确 disabled，不假装完成。

### Phase 3：Workspace snapshot + E2B offline execution

- api-server snapshot / lease / changeset / apply journal。
- Agent Server official graph factory 与 AsyncE2BSandbox composition。
- Project-scoped lifecycle、single-write lock、seed/diff/download/commit。
- Ask / Auto 暂时 deny-all network。
- live E2B opt-in smoke。
- 完成真实本机 fixture 后才声明可读写 Project。

### Phase 4：按新合同重建审批策略

- ApplicationPermissionProfile Store / control route / Tauri proxy。
- 清退 approval_mode 和旧 task override。
- action normalization、policy、reviewer、execution gate。
- ThreadApprovalGrant descriptor、checkpoint persistence、精确匹配、失效与审计。
- full_access 的 E2B-only 语义。
- MCP policy integration。
- 不接 Approval Card。

### Phase 5：E2B network generation 轮换与恢复

- Ask / Auto 使用创建时 offline generation；full_access 使用创建时 online generation。
- profile 切换前 quiesce 当前 lease/run/interrupt，并轮换 generation；不原地修改 running sandbox 网络。
- 退出 full_access 时先 kill 并确认 online generation 不可复用，再把全局 profile 提交为 offline 档位。
- offline retained、online eager-kill、orphan cleanup 与 crash recovery。
- 无法证明 generation 已安全轮换时保持真实旧 profile，并返回 PERMISSION_PROFILE_BUSY 或 SANDBOX_CLEANUP_REQUIRED。

### Phase 6：Approval presentation

- assistant-ui interrupt hooks。
- props-driven Approval Card。
- deny / once / thread option mapping；只有服务端提供 safe descriptor 时显示“在本对话中允许”。
- Viewport Footer 替换 Composer。
- multi-action、duplicate submit、stale response、resume tests。

阶段可以拆成多个 implementation plan，但不能先做一张会“假批准”的 UI。

## 20. 测试与验收

### 20.1 Desktop Frontend

- New Thread 每次重置 Project selection。
- 未选 Project / E2B unavailable / Project busy 时 Send disabled。
- Thread initialize 写入并保留 project_id。
- Sidebar 正确分组、active、empty、unavailable、archive、分页。
- Project bar 只在 Empty State 显示。
- 所有 Thread selector 显示同一 global revision。
- restart 恢复三个 profile，包括 full_access。
- full_access warning 与 policy 分离，但危险视觉持续。
- runConfig 不含 profile、path 或 sandbox id。
- 仍只有一个 useStreamRuntime。
- pending human interrupt 时 Approval Card 替换 Composer。
- 卡片默认提供“拒绝 / 允许一次”；只有 payload 声明 thread option 时提供“在本对话中允许”。
- Frontend 只提交 option id，不构造、扩大或持久化 grant descriptor。
- auto-review failure/deny 不显示可批准卡。

### 20.2 api-server

- Project / WorkspaceBinding schema 与唯一 primary constraint。
- raw path 不出现在 public API / log。
- intent expiry、single-use、duplicate root。
- managed root 只使用 UUID。
- snapshot 对并发修改 fail closed。
- excludes、size/count limits、hash determinism。
- Windows absolute/traversal/ADS/device/reserved/case collision。
- symlink/junction/reparse 不跟随。
- Project single write lease 与 crash recovery。
- optimistic add/modify/delete conflict matrix。
- staging、journal rollback、recovery_required。
- migration 可重试。

### 20.3 Agent Server unit / integration

- official graph factory 在 run/schema/state 调用中不重复创建资源。
- project_id 只从 supported Thread metadata contract 解析。
- AsyncE2BSandbox 是 CompositeBackend default，异步路径不调用同步 API。
- skills / memories 不上传到 Workspace。
- no LocalShellBackend / custom sandbox adapter production import。
- E2B credential missing / unavailable fail closed。
- project -> sandbox mapping、generation、connect/is_running/kill；beta pause 仅在 version-gated 分支测试。
- upload/download batch partial failure。
- interrupt 保留原 sandbox generation 和 profile snapshot。
- cancel kill dirty generation，不回写。
- global profile init、restart、CAS conflict。
- old approval_mode / task mode 无法覆盖。
- profile matrix table tests。
- file/execute/network/MCP action identity。
- permit replay/tamper/stale拒绝。
- Thread grant 只在同一 Thread/Project/binding/sandbox generation/policy revision 下精确命中。
- generic execute 只允许 exact_action grant；shell prefix/glob/regex/自然语言相似度不会自动放行。
- grant persist failure、重复 response、checkpoint replay 与 restart 不会重复执行当前 action。
- profile change、relink、sandbox recreate、archive/delete 与 schema upgrade 会使旧 grant 失效。
- auto-review approved/denied/failed/timed_out/aborted。
- reviewer non-approved outcome 的目标 tool 调用次数为零。
- LangGraph resume、multiple decisions、duplicate response。
- execution unknown 不 blind retry。

### 20.4 E2B live tests

live tests 必须 opt-in，要求显式 E2B_API_KEY，并提示会产生外部资源和费用：

- create E2B sandbox。
- upload fixture bytes 到 /workspace。
- Deep Agent 读取、修改并执行 Linux command。
- download result 并校验 hash。
- offline generation 阻止代表性的 outbound network request。
- online generation 允许代表性的 outbound network request，且不携带本机 secret。
- connect、is_running、generation/network-mode match；若启用 beta pause，再单独验证 pause/resume。
- online generation 在退出 full_access、run 结束和异常清理后都被 kill，且不能复用。
- kill 后不可复用。
- finally 清理资源。
- sandbox 内不存在 E2B/model/Provider secret。

mock 或 deterministic unit test 不能宣称 E2B 真实隔离通过。

### 20.5 Tauri

- picker cancel 不产生 intent。
- WebView 不获得 raw path。
- profile proxy 无状态并保留 typed error。
- capabilities 没有通用 fs/shell/process。
- browser mode 明确 unavailable。
- api-server lifecycle 与 Agent Server endpoint injection。

### 20.6 Migration

- 所有旧 Thread 最终属于唯一 legacy-default Project。
- title、archived、message、checkpoint 不变。
- 重跑不重复 patch。
- 旧 skip 不变成 full_access。
- 旧 tool-wide grant 不进入新 ExecutionGate。

### 20.7 验证命令

实施时以 docs/development/testing.md 为准，至少覆盖：

```powershell
# apps/desktop
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:browser

# apps/backend/agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q

# apps/backend/api-server
uv run pytest tests/unit
uv run pytest tests/integration
uv run pytest
uv run alembic upgrade head

# apps/desktop/src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

只有实际运行并取得结果的命令才能报告通过。

## 21. 安全不变量

1. E2B 是 v1 唯一文件和 shell execution backend。
2. 生产路径绝不回退 LocalShellBackend。
3. OpenDesign 不实现自己的 OS sandbox 或 SandboxBackendProtocol adapter。
4. Frontend 不接收或提交 canonical local path。
5. Agent model 永远只看到 /workspace。
6. api-server 是本机 snapshot / changeset apply 的唯一 owner。
7. Agent Server 不直接写本机 Workspace。
8. E2B /workspace 不是事实源；每次新 run 从本机 baseline 开始。
9. secret、credential 和 control token 不进入 E2B。
10. 默认排除敏感文件、依赖缓存和 reparse entry。
11. path 与 hash 在 api-server apply 前重新验证。
12. conflict 不覆盖、不变审批、不自动 retry。
13. 同一 Project 同时最多一个可写 run。
14. interrupt 保留原 snapshot、sandbox generation 和 policy revision。
15. cancel 不回写 remote dirty state。
16. retained sandbox 与所有 active/unknown generation 必须有明确 cleanup owner。
17. Ask / Auto 的 E2B network 默认 deny-all。
18. Auto Review 不改变 Workspace 或 sandbox boundary。
19. full_access 仍不能访问整个 Windows host。
20. global profile 不能被 Thread/checkpoint/runConfig 覆盖。
21. warning acknowledgement 不是执行批准。
22. Reviewer failure / timeout 不执行、不自动转人工。
23. execution permit 对 exact action 一次有效，不能重复消费。
24. ThreadApprovalGrant 不是 profile；只能匹配服务端签发的 typed descriptor，并受 Thread、Project、binding、sandbox generation 与 policy revision 共同约束。
25. generic execute 不持久化 raw shell prefix、glob、regex 或模型判断的相似规则。
26. Thread grant 只能省略后续人工 interrupt，不能绕过 hard deny、E2B、network、path、MCP 或 Provider validation。
27. MCP approval 不替代 Provider validation。
28. approval UI 不是安全事实源。

## 22. E2B 成本、账户与产品限制

### 22.1 是否需要账号和付费

- 使用 hosted E2B 需要 E2B account 与 E2B_API_KEY。
- e2b SDK、langchain-e2b integration 和 Deep Agents 是开源 package；这不等于 E2B hosted compute 永久免费。
- E2B service 按其当前 plan、credit 和 compute 规则收费，可能有免费 credit / hobby tier，也可能因资源与时长产生费用。
- 价格、并发数和最大 running duration 是易变运营信息，不写死为产品永久合同；上线和发布前读取 [E2B Pricing](https://e2b.dev/pricing)。
- OpenDesign 不把自己的共享 E2B key 打包进桌面应用。v1 由用户或开发环境提供 key；production secret storage 需单独审查。

### 22.2 用户必须知道的数据边界

连接 Project 时必须明确：

- included Workspace files 会离开本机并上传至 E2B 远程 sandbox。
- excluded files不会上传，但排除规则不能替代用户对数据敏感性的判断。
- E2B 内 Agent 可以读取所有已上传内容。
- full_access 会扩大 E2B outbound network，增加数据外传风险。
- 用户可取消、清理远程 sandbox，并查看最后同步状态。

### 22.3 体验限制

- 首次 seed 大项目可能慢且消耗带宽。
- 每次逐文件上传不适合巨大 monorepo；v1 必须有上限。
- Windows-only toolchain 无法在 Linux E2B 运行。
- excluded .env / credential 可能导致 build 缺配置；错误应解释，不建议上传 secret。
- long human interrupt 需要 bounded retention/cleanup 和恢复 UI；beta pause 只能作为可选优化。
- E2B outage 时文件/shell Agent 不可用；不以不安全本机执行“提高可用性”。

## 23. 被拒绝的替代方案

| 方案                                           | 不采用原因                                           |
| ---------------------------------------------- | ---------------------------------------------------- |
| 自研 Windows Execution Host                    | 用户明确不希望自研 sandbox；安全与维护成本过高       |
| Restricted Token + ACL + Firewall + Job Object | 属于自研 OS sandbox 组合，不进入 v1                  |
| LocalShellBackend 做 Full Access               | 会直接访问 host，且产生隐藏 backend 切换             |
| FilesystemBackend 当安全沙箱                   | 不能约束 execute、child process 或 network           |
| E2B 失败自动回退本机                           | 安全姿态与真实执行不一致                             |
| 把本机 root 直接 mount 到 remote sandbox       | 暴露 host 数据并绕过 snapshot/commit                 |
| Agent Server 直接写本机文件                    | 混淆 runtime 与 business/local sync owner            |
| Frontend 传 raw path                           | WebView intent 不能成为安全 authority                |
| E2B /workspace 当唯一事实源                    | 本地工程会与用户编辑漂移，退出/丢失难恢复            |
| 每 Thread 一个 sandbox                         | 同一 Project 多 Thread 的依赖和 Workspace 状态会分叉 |
| 全应用一个 sandbox                             | 不同 Project 数据混杂，清理和并发边界不清            |
| 多 Thread 同 Project 并发写                    | 无法安全合并 arbitrary shell 结果                    |
| apply 时对每个普通文件再弹一次                 | 重复审批，混淆执行授权与确定性提交                   |
| conflict 变成 Approval Card                    | 用户点击批准不能修复 optimistic concurrency          |
| Project catalog 放 LangGraph checkpoint        | 重复 business data，难以跨 Thread CRUD               |
| profile 放 Thread metadata/runConfig           | 违背 application-global 语义                         |
| Auto reviewer 直接调用工具                     | decision 与 execution owner 混淆                     |
| reviewer failure 自动 ask                      | 把系统故障伪装成人工授权问题                         |
| 旧 skip 迁成 full_access                       | 旧值没有明确授权 E2B 全网和新工具范围                |
| 为 E2B 手写 protocol/generated binding         | 官方 SDK 已提供，造成重复事实源                      |
| 把 assistant-ui `allow-always` 当作自动持久化  | 官方明确 persistence 与 scope 由 host 负责           |
| 保存 raw shell prefix/glob/regex               | 范围容易扩大，且等于自研通用 shell policy parser     |
| 用模型或自然语言判断“类似操作”                 | 不确定、不可审计，不能成为 execution authority       |
| 把 Thread grant 写入全局 profile               | 会让一个对话的选择影响所有 Thread，违背 scope        |

## 24. 已确认决定

以下均为已确认的 OpenDesign 决定，不是当前实现事实：

1. 所有新对话必须选择 Project。
2. v1 一个 Project 一个 primary Workspace。
3. Project catalog 与 Workspace 同步由目标 api-server 拥有。
4. Thread 保存不可变 project_id。
5. 旧 Thread 迁入唯一 managed default Project。
6. Project 相关 Thread 在 Sidebar 中按 Project 展开。
7. 三档 permission profile 是 application-global，并跨重启持久化。
8. active run / interrupt 保留启动时 profile snapshot。
9. 首次初始化和显式 reset 使用 ask_user。
10. E2B 是 v1 唯一 sandbox provider。
11. 不再开发 Windows OS sandbox / Execution Host。
12. 本地 Workspace 通过 snapshot / changeset 与 E2B 结合。
13. 一个 Project 一个 E2B sandbox，同 Project 单写。
14. full_access 仍在 E2B，不能任意访问 Windows host。
15. 工程软件以后通过专用 plugin/tool/MCP 连接。
16. 后端审批以最新合同整体重构。
17. Approval Card 后做，并在 Viewport Footer 覆盖 Composer。
18. Frontend Project、profile、approval presentation 文件直接放 components/chat/。
19. 请求批准模式支持“拒绝 / 允许一次 / 在本对话中允许”；第三项只在服务端提供 safe grant descriptor 时出现。
20. “在本对话中允许”是 Agent Server-owned ThreadApprovalGrant，不是第四个 profile，也不提供永久全局 allow。
21. generic execute 的 v1 Thread grant 仅匹配 exact normalized action，不实现 shell 前缀或模糊相似匹配。
22. Agent Server 依赖按 2.7 的最高相互兼容稳定组合精确锁定，不以 override 强装各包各自最新版。

## 25. 实施前必须验证但不重新讨论的技术门槛

以下不是产品方向待定，而是 Phase 0 必须用官方接口验证的 go / no-go：

1. 2.7 候选版本整组 lock/import/signature 与现有 Agent Server 回归兼容性。
2. graph factory 在 Thread execution/read/update 中取得匹配 thread_id，assistant/schema introspection 允许缺失；各上下文 topology 一致，teardown、取消和 resume 不重复取得资源。
3. custom http.app 经公开 Store SDK 与 ServerRuntime.store 访问同一 profile；受控 client 地址、身份、默认 Store/state API 绕过拒绝、重启与单 writer/admission 并发合同一同验证。
4. 是否能通过支持的 Agent Server API读取 Thread project metadata。
5. AsyncE2BSandbox aupload_files / adownload_files 的 batch、binary、error、cancel 与 timeout 行为。
6. E2B create/connect/is_running/kill、sandbox id 恢复与可选 beta pause 的实际行为。
7. 创建时 allow_internet_access=false/true 的隔离、generation 轮换、退出 full_access kill-confirm 与 failure 行为。
8. E2B provider 当前 plan 对 timeout、pause、concurrency、network creation mode 的实际限制。
9. conditional interrupt、完整 model/tool loop 与 durable checkpoint 承载服务端 Thread grant gate；证明写入失败时零执行、重启恢复与重复 response 不重复授权，不以 InMemorySaver 或前端 Command(update=grant) 代替。
10. 当前 assistant-ui LangChain runtime 能否无损提交 deny / once / thread 自定义 response payload，并正确处理并行 interrupt。

任一门槛失败时，暂停对应 Phase 并修订设计。禁止以私有 API、自研 sandbox、LocalShell 或无审批全网作为应急捷径。

### 25.1 Phase 0B 执行记录（2026-09-09）

Phase 0B 没有进入生产实现。它在精确锁定的后端行 `langgraph-cli 0.4.31` / `langgraph-api 0.10.0` / `langgraph-runtime-inmem 0.30.0` 上重新执行 Agent Server 与 Desktop 回归，并把 Gate 10 拆分为公开协议和 assistant-ui hook 两层。

- Gate 8 是 `PASS`：2026-09-09 UTC 的已认证 dashboard 证据记录 Hobby/Free、hosted compute 可用、最大 session length 1 小时和最大 concurrency 20；受控 live probe 已证明两个并发、`timeout=300`、显式 offline creation、文件/网络 lifecycle 和零残留清理。Dashboard 没有单列 pause entitlement，但 `REQUIRE_E2B_BETA_PAUSE=1` 的严格实测为 1 passed、未跳过；v1 正确性仍不依赖 pause。
- Gate 10 是 `PASS`：公开 JS SDK 原始 Thread protocol 的单项与 parallel 两个 case 均在当前后端行通过，故“旧 API/runtime 行不支持该 protocol”的假设被证伪，候选 `0.13.4` / `0.33.4` 没有写入最终 lock。RED 基线显示旧 `@langchain/react 1.0.26` / `@langchain/langgraph-sdk 1.9.25` 下 Server checkpoint 已保存 interrupt，但 hook pending count 为 0。上游修复 submit/hydration 与快速 interrupt replay 竞态后，精确锁定 `@langchain/react 1.0.32` / SDK `1.9.31`，原始协议 2 case 与 assistant-ui hook 4 case 合计 `6 passed`。
- Gates 1–7 和 9 在同一最终锁上的回归通过：Agent Server focused 为 `52 passed`，完整非 live suite 为 `289 passed, 9 skipped`。Desktop typecheck、102 个 Jest、focused ESLint、全量 Prettier、static build 与 browser-development Playwright 通过。
- 广泛 Desktop 诊断仍有两个独立既有边界：`pnpm run lint` 的 `MyAssistant.tsx:192` hook 规则错误，以及标准 E2E 的 model-selector 重复文本和缺少用户 public resource。这些未被包装为通过，也不是 Phase 0B 引入的回归。

因此十个技术门槛均有 `PASS` 证据，ADR 0003–0006 已接受。下一份被授权的产物是单独的 Phase 1 Project business vertical-slice implementation plan；本记录不授权直接开始 Phase 1–6 实现，也不把目标能力写成当前已实现。

## 26. 官方来源

### OpenAI / Codex

- [Projects](https://learn.chatgpt.com/docs/projects)
- [Permissions](https://learn.chatgpt.com/docs/permissions)
- [Sandboxing](https://learn.chatgpt.com/docs/sandboxing?surface=app)
- [Auto-review](https://learn.chatgpt.com/docs/sandboxing/auto-review)
- [Agent approvals & security](https://learn.chatgpt.com/docs/agent-approvals-security)
- [Cloud internet access](https://learn.chatgpt.com/docs/cloud/internet-access)
- [Codex App Server](https://learn.chatgpt.com/docs/app-server)

### LangChain / LangGraph / Deep Agents

- [Deep Agents backends](https://docs.langchain.com/oss/python/deepagents/backends)
- [Deep Agents sandboxes](https://docs.langchain.com/oss/python/deepagents/sandboxes)
- [Deep Agents permissions](https://docs.langchain.com/oss/python/deepagents/permissions)
- [Going to production](https://docs.langchain.com/oss/python/deepagents/going-to-production)
- [LangChain human-in-the-loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangGraph application structure](https://docs.langchain.com/oss/python/langgraph/application-structure)
- [Agent Server](https://docs.langchain.com/langsmith/agent-server)
- [Rebuild graph at runtime](https://docs.langchain.com/langsmith/graph-rebuild)
- [Agent Server custom routes](https://docs.langchain.com/langsmith/custom-routes)
- [Agent Server Store item API](https://docs.langchain.com/langsmith/agent-server-api/store/store-or-update-an-item)
- [Create Thread API](https://docs.langchain.com/langsmith/agent-server-api/threads/create-thread)
- [Search Threads API](https://docs.langchain.com/langsmith/agent-server-api/threads/search-threads)

### E2B

- [E2B documentation](https://docs.e2b.dev/)
- [LangChain Deep Agents integration](https://docs.e2b.dev/agents/deep-agents)
- [Upload and download files](https://docs.e2b.dev/quickstart/upload-download-files)
- [Sandbox persistence](https://docs.e2b.dev/sandbox/persistence)
- [Internet access](https://docs.e2b.dev/network/internet-access)
- [Python SDK Sandbox reference](https://docs.e2b.dev/sdk-reference/python-sdk/v2.5.0/sandbox_sync)
- [E2B GitHub](https://github.com/e2b-dev/E2B)
- [E2B Pricing](https://e2b.dev/pricing)

### Python package release metadata

- [deepagents](https://pypi.org/project/deepagents/)
- [langchain](https://pypi.org/project/langchain/)
- [langchain-core](https://pypi.org/project/langchain-core/)
- [langchain-e2b](https://pypi.org/project/langchain-e2b/)
- [langchain-mcp-adapters](https://pypi.org/project/langchain-mcp-adapters/)
- [e2b](https://pypi.org/project/e2b/)
- [langgraph](https://pypi.org/project/langgraph/)
- [langgraph-api](https://pypi.org/project/langgraph-api/)
- [langgraph-cli](https://pypi.org/project/langgraph-cli/)
- [langgraph-sdk](https://pypi.org/project/langgraph-sdk/)
- [langsmith](https://pypi.org/project/langsmith/)

### assistant-ui / Tauri

- [assistant-ui LangChain interrupts](https://www.assistant-ui.com/docs/runtimes/langchain#interrupts)
- [langgraphjs PR #2722: preserve fast-run interrupts](https://github.com/langchain-ai/langgraphjs/pull/2722)
- [@langchain/langgraph-sdk 1.9.31 release](https://github.com/langchain-ai/langgraphjs/releases/tag/%40langchain%2Flanggraph-sdk%401.9.31)
- [assistant-ui Tool UI approval options](https://www.assistant-ui.com/docs/tools/tool-ui#approval-options)
- [assistant-ui Approval Card](https://www.assistant-ui.com/elements/approval-card)
- [assistant-ui Permission Grant](https://www.assistant-ui.com/elements/permission-grant)
- [assistant-ui Threads](https://www.assistant-ui.com/docs/runtimes/concepts/threads)
- [assistant-ui Thread List](https://www.assistant-ui.com/docs/primitives/thread-list)
- [Tauri Dialog](https://v2.tauri.app/plugin/dialog/)
- [Tauri Capabilities](https://v2.tauri.app/security/capabilities/)
- [Tauri IPC](https://v2.tauri.app/concept/inter-process-communication/)

## 27. Spec 完成标准

本稿完成意味着：

- 产品方向已从自研 Windows sandbox 明确切换到 E2B-only。
- 本机 Workspace 如何被读取、修改和回写已有完整 owner 与失败语义。
- 三档 profile 在 E2B-only 架构中的真实含义已经明确。
- “允许一次 / 在本对话中允许”的官方能力边界、host-owned grant 与失效规则已经明确。
- Project、Thread、Sandbox、Approval 和 Approval Card 已形成一条依赖链。
- 新增/修改/重写/清退的代码位置已经固定。
- 官方事实与 OpenDesign 选择已经区分。
- Phase 0 可以先验证上游兼容性，不需要猜测私有协议。

对应计划：[Phase 0 Compatibility Plan](../plans/2026-09-08-project-workspace-sandbox-approval-phase-0-compatibility.md) 与 [Phase 0B Compatibility Closure](../plans/2026-09-09-project-workspace-sandbox-approval-phase-0b-compatibility-closure.md)。Phase 0B 已完成；下一步只能先编写并审查独立的 Phase 1 Project business vertical-slice plan，不能把本 Spec 或兼容性测试当成生产实现。

## 28. Phase 2 实施结果（2026-09-10）

Phase 2 已将本 Spec 中的 Project/Thread UX 与边界约束落到当前实现：api-server 负责 Project catalog、WorkspaceBinding、FolderIntent 和 Agent runtime-binding validation；Agent Server 负责 Project-bound Thread metadata、官方 Auth admission、legacy migration 和 `E2B_UNAVAILABLE` run denial；Tauri 负责 API-then-Agent startup、memory-only principals、migration trigger、native picker 与 process cleanup；Desktop 负责 Project picker/preflight、selection、relink、按 Project 分组的同一 assistant-ui Thread store，以及安全的 disabled Send presentation。

实现证据包括：PostgreSQL 18.6 formal `opendesign` database 已到 Alembic head；API full suite `55 passed`、Agent full suite `296 passed, 12 skipped`、Tauri fmt/Clippy/test/check、Desktop `42 suites / 155 tests`、full lint/format/build、browser E2E `3 passed` 和 release binary build 均通过。移除暂不考虑的 public-resource 用例后，标准 Desktop E2E 共运行 14 条，为 `13 passed, 1 failed`，唯一失败是未被 Phase 2 修改的 model-selector 重复文本断言。

真实 Tauri dev 已观察到 Next、API、Agent 按顺序 ready，startup migration 对 `legacy-default` 成功且可读取 migration status；但 native picker secrecy、可见 Project create/link/New/sidebar/relink、直接 forged run 与重启幂等性的 operator WebView 交互结果尚未记录。因此本 Spec 不把 Phase 2 标记为全量 `GO`；Completion Gate 12 保持 `UNVERIFIED`。snapshot、lease、changeset、E2B production access、profile、Approval Card 与真实 model/RFEM 仍属于后续能力或未验证项。

### Phase 2 最终收口（2026-09-14）

上一段保留 2026-09-10 的原始验收结论。其后 [Phase 3 real Tauri checklist](../../../apps/desktop/tests/e2e/project-execution-tauri-checklist.md)
补齐真实 native picker、linked Project create/select、empty/nonempty preflight 与两次
Project-bound send。startup migration/rerun idempotency 在完成 one-shot 职责并通过
owner tests 后已经退役，当前实现已无可供重启实测的 migration process；该子项按验收对象
退役关闭，而不是倒推为后续真实 Tauri 已观察。结合 2026-09-14 当前全量 owner-suite
回归，Phase 2 Gates 1–12 均已接受，Phase 2 为开发环境 **GO**。详细证据映射见
[Phase 2 Final Closure Audit](../plans/2026-09-09-project-frontend-ux-thread-migration-phase-2.md#final-closure-audit2026-09-14)。

## 29. Phase 3 实施结果（2026-09-11）

Phase 3 已将 Phase 2 接受的 Project/Thread boundary 作为实施前提，并接通有界
Workspace read/write 与 offline E2B execution。实际 implementation status 仍以
`docs/status.md`、current source/configuration 和新近 test evidence 为准；本节只记录
本轮验收结果，不追溯性地把尚未执行的 Phase 2 relink/restart 场景记为已验证。

该 Phase 的已接受技术收紧记录在 [ADR 0010](../../architecture/adr/0010-use-bounded-workspace-sync-and-offline-e2b-runs.md)：api-server 以有界 immutable snapshot、single-write lease、staged ChangeSet 和 durable apply journal 拥有本机同步；Agent Server 只在官方 graph factory execution context 中，以固定 offline E2B `/workspace` 创建新执行；通过 runtime principal 和官方 SDK Store client 完成启动 reconcile，并只在用户显式恢复时连接原 generation；Desktop 只读取安全 readiness/recovery contract。

- Snapshot collection 与 ChangeSet metadata 使用有界 JSON；每一个文件内容改为独立
  raw-byte route，接收端重新核对 length/hash。完整 Workspace/base64 JSON payload
  不属于 Phase 3 contract。
- Phase 3 正常完成、abort、cancel、error 和 conflict stage 后 eager-kill exact E2B
  generation。beta pause、online network generation 与 `update_network` 均未在
  production-enabled 范围内。
- Conflict export/abandon、journal recovery 和明确 recovery route 是 Phase 3 的
  mandatory contract；它们不是留待 Approval Card 的 UI enhancement。任何 crash 或
  unknown remote result 都不自动 apply、resume 或 replay。
- deterministic cross-service stack 已覆盖不同 Project 并发、同 Project 单写 race、
  bytes/hash、conflict、cancel/partial failure、relink invalidation 和 Agent/API crash
  recovery；完整 API、Agent、Rust 与 Desktop owner suites 均通过。
- opt-in billable live E2B smoke 为 `1 passed in 55.06s`，验证 offline create、官方
  file/shell adapter、outbound DNS/HTTP deny、secret absence、connect/kill 与 owner 零残留。
- 普通 `pnpm run tauri dev` 在隔离 PostgreSQL 18.6 database、Tauri app-local data dir 和 marked OS temp
  Workspace 上完成真实 model + offline E2B 产品路径。一次人工 native picker 后，MCP
  bridge 完成两次有界执行，文件精确从 `41\n` 变为 `42\n`、再变为 `43\n`，
  `workspace_revision` 为 `1 → 2 → 3`；空/非空 Project footer 与清理检查通过。
  详细安全证据见 [Phase 3 checklist](../../../apps/desktop/tests/e2e/project-execution-tauri-checklist.md)。
- Phase 3 因此为 connected；它没有实现或提前授权 Phase 4–6 的 permission profile、
  Approval Card、online generation、动态 network 或 MCP/RFEM execution，也不证明
  production packaging/installer。

## 30. Phase 4 实施结果（2026-09-11）

Phase 4 已接通 application-global Ask/Auto permission profile、冻结的
admission/effective context、normalized action policy、checkpointed permit、
execution-attempt claim、Thread grant 与 automatic reviewer terminal result。
Agent Server 保持唯一 owner；Tauri 只以独立 memory-only control credential 代理固定
GET/PUT/reset，Desktop 只渲染 authority mirror，不把 profile/revision 写入
`runConfig` 或 browser storage。

本轮 full Agent suite 为 `393 passed, 29 skipped`；disposable PostgreSQL API suite
为 `111 passed, 2 skipped`，并通过 Ruff、mypy 和 lock check；Tauri fmt/Clippy/test/check、
Desktop typecheck/Jest/lint/format/build、standard/browser Playwright 与 approval
compatibility 均通过。真实 structured reviewer 为 `1 passed in 7.41s`，真实 offline
E2B permission + Project execution 为 `2 passed in 74.07s`。真实 Tauri WebView
验收记录了 Ask revision 1、Ask→Auto、完整 restart 后 Auto 保持、Auto→Ask、stale
revision conflict 与 disabled Full Access；所有 test-owned E2B、database/role 和
private temp data 都已清理。完整可审计记录见
[Phase 4 checklist](../../../apps/desktop/tests/e2e/permission-profile-phase4-tauri-checklist.md)。

本结果不实现或声称已接通 Approval Card/user resume（Phase 6）、online generation 或
Full Access transition（Phase 5）、MCP/RFEM production execution、installer 或通用模型质量。

## 31. Phase 5 实施结果（2026-09-12）

Phase 5 在不改变 api-server Workspace/lease/ChangeSet 或 Provider ownership 的前提下，
接通了 application-global `full_access`。`ask_user` 与 `auto_review` 继续创建显式
offline E2B generation，`full_access` 只创建显式 online generation；每次 create 先写
schema-v2 reservation 与非敏感 correlation marker。涉及网络姿态的 profile transition
先关闭 admission、拒绝 active ticket/unresolved lease、执行精确 generation kill-confirm，
成功后才提交新的 profile record；远程或 Store 不确定时保留旧 profile 并进入 recovery-required。
online generation 在正常完成、异常、取消、unexpected interrupt、退出 Full Access 和
startup reconcile 后均不保留，也不能作为 approval/idle generation 复用。

Agent Server full suite 为 `422 passed, 30 skipped`；显式 live offline/online E2B 与
permission gate 为 `3 passed in 123.30s`，独立 live reviewer 为 `1 passed in 6.75s`。
disposable PostgreSQL API 回归为 `111 passed, 2 skipped, 2 warnings`，并通过 Ruff、mypy
与 `uv lock --check`。Tauri fmt/Clippy/test（`33 passed, 1 ignored`）/check、Desktop
typecheck/Jest（`50 suites / 206 tests`）/lint/build、standard Playwright（`16 passed`）、
browser-mode Playwright（`5 passed`）和 approval compatibility（`6 passed`）通过。

真实 Tauri WebView 验收观察到 Full warning 与 Cancel 零 mutation、确认后的持久风险视觉、
Workspace+HTTPS online E2B、正常 eager-kill、同一 Project 的第二次 generation、完整 restart
持久化和 Full→Ask；匿名清单见
[Phase 5 checklist](../../../apps/desktop/tests/e2e/permission-profile-phase5-tauri-checklist.md)。
busy transition 未在真实 UI 强制（没有 production-safe lease hook），由 deterministic
integration tests 覆盖；没有注入 production bypass，所有 test-owned E2B、数据库、临时
Workspace、端口、子进程与 app-private data 均已清理。全量 Desktop `format:check` 仍只因
未改动的 `apps/desktop/AGENTS.md` 失败，受影响文件单独通过 Prettier。Approval Card/user
resume（Phase 6）、MCP/RFEM production execution、Windows host execution 与 installer 仍不在
本阶段。

## 32. Phase 6 实施结果（2026-09-14）

Phase 6 已在受控生命周期边界接通严格 Approval Card、deny/once/thread、ordered
multi-action response、服务端 Thread grant、冻结 offline action identity、sync resume、
受控 Agent stop/restart 后的 transcript/pending-card hydration、same-generation reconnect
和 duplicate suppression。真实 Tauri 使用 `%TEMP%` 下唯一 Agent 工作目录运行；其
`.langgraph_api` 只属于本次验收，未读取、复制、清空或覆盖仓库原有 state。

任意硬杀、断电或 host crash 下最新 checkpoint 的 production guarantee 不属于本阶段
接受边界；它需要独立的 production-like PostgreSQL-backed Agent persistence/lifecycle
计划与验收。完整记录见 [Phase 6 execution outcome](../plans/2026-09-12-project-approval-presentation-durable-resume-phase-6.md#phase-6-execution-outcome)。

## 33. Phase 0–6 开发环境最终验收（2026-09-14）

| Phase | 最终判定  | 关闭依据                                                                                  |
| ----- | --------- | ----------------------------------------------------------------------------------------- |
| 0/0B  | GO        | 官方 protocol/SDK compatibility gates 全部通过，锁定可工作的依赖线                        |
| 1     | GO        | Project business vertical slice、PostgreSQL、Tauri lifecycle/native intent 已接通         |
| 2     | GO        | 后续 real Tauri 补齐 Gate 12；当前 Project/Thread owner suites 全量通过                   |
| 3     | connected | real offline E2B、bounded Workspace sync/apply、crash classification 与零残留             |
| 4     | connected | Ask/Auto、review/permit/execution gate、restart authority mirror 与 live reviewer/E2B     |
| 5     | connected | online E2B generation rotation、kill-confirm、Full Access UI/restart 与零残留             |
| 6     | complete  | real Tauri approval/resume、Thread grant、受控 restart hydration 与 duplicate suppression |

2026-09-14 最终非 live 回归为：Agent Server `490 passed, 41 skipped, 1 warning`；
disposable-PostgreSQL api-server `407 passed, 8 skipped, 2 warnings`；Desktop typecheck、
Jest `71 suites / 276 tests`、lint、static build、standard Playwright `27/27`、browser-mode
Playwright `15/15`、approval compatibility `6/6`；Tauri fmt、Clippy `-D warnings`、test
与 check。Phase 3/4/5/6 的外部或真实 Tauri 证据使用各自具名 checklist，不把本轮未重跑的
billable/live gate 写成新运行。

结论：本 Spec 的 Phase 0–6 在**开发环境范围内全部完成**。该结论不是 production release
readiness：installer/signing/clean-machine、production operations、任意硬杀 durability 和
超出本 Spec 的 Provider/RFEM 发布门仍按各自事实源单独验收。
