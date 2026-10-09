# 当前架构

最后核实：2026-09-24

OpenDesign 是由 Desktop Host、api-server、Agent Server 与 MCP Providers 协作的本地多进程系统。本页只记录当前职责与通信边界；产品边界见 [产品](../product.md)，长期演进见 [目标架构](target-architecture.md)。

## 运行单元与所有权

聊天附件遵循 [ADR 0016](adr/0016-use-local-chat-attachments.md)：API 拥有原件、引用和受限 MarkItDown 提取，Agent 拥有 Thread scope、临时模型输入和官方文件挂载，Frontend 通过 AttachmentAdapter 和 File/Image 呈现。原件处理与 Knowledge 摄取独立，Tauri lifecycle 不新增另一条通道。

| 单元                     | 拥有                                                                                                                                                                                                                     | 不拥有                                                                                        |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------- |
| Next.js Desktop Frontend | 用户意图、App Router/UI composition、assistant-ui presentation、知识库目录/摄取状态呈现、主题与安全 submission                                                                                                           | model/tool 执行、LangGraph state、Provider process、工程软件 state、Qdrant                    |
| Tauri Core               | Windows/webview permission、开发态 Agent/API child lifecycle、签名插件安装与 Provider lifecycle、loopback readiness、runtime reconcile、退出清理、原生 picker → API intent                                               | MCP config、Agent orchestration、checkpoint、tool schema、business transaction、工程 workflow |
| api-server               | Workspace / WorkspaceBinding aggregate、Knowledge catalog/ingestion/artifact/Qdrant、Thread workspace task/overlay、snapshot、短期 lease、ChangeSet/apply journal、本机 mutation、PostgreSQL transaction、私有路径/bytes | Agent thread/run/checkpoint、Tauri state、Provider/E2B lifecycle                              |
| Agent Server             | LangGraph graph/run、thread/checkpoint、middleware、Thread-scoped offline/online E2B lifecycle、generation mapping/reconciliation、profile transition/recovery                                                           | 本机路径/mutation、Provider package/process lifecycle、Desktop UI                             |
| MCP Provider             | 单个工程软件 API 的 typed tool contract、validation、session、risk annotation 与外部软件 error                                                                                                                           | Agent orchestration、业务数据、Desktop state、应用 lifecycle                                  |

跨单元只使用 runtime-validated Tauri IPC、LangGraph SDK/HTTP 与标准 MCP。禁止跨项目 import、私有文件通信、重复 schema 或复制权威 state。

项目目录采用统一身份：UI 文案为“项目”，代码、HTTP、metadata 与数据库为 Workspace。`WorkspaceBinding` 只表示目录绑定。API 的 `isListed` 控制列表展示，Agent 保留原会话绑定与执行权限；Frontend 把未列出目录的会话投影至“未分组”。完整路径展示是受限例外：仅 Tauri principal 的内部 `workspace-display` → `get_workspace_display` IPC → 当前悬浮卡片；不进入普通目录响应、Agent、模型、日志或前端存储。具体文件职责见 [Desktop 架构](../../apps/desktop/docs/architecture.md#项目目录与编辑)、[API 架构](../../apps/backend/api-server/docs/architecture.md#workspace-身份与列表可见性) 与 [Agent 架构](../../apps/backend/agent-server/docs/architecture.md#workspace-身份)。

## Desktop 当前路径

```text
Tauri v2
  └─ Next.js App Router static export (out/)
      └─ src/app/layout.tsx
          ├─ ThemeProvider + TitleBar
          └─ ApiServerProvider → MyAssistantProvider → SidebarProvider
              ├─ AppSidebar → New / Knowledge / Plugins / assistant-ui Thread List
              ├─ src/app/(knowledge)/knowledge/page.tsx → /knowledge
              └─ src/app/(chat)/layout.tsx
                  ├─ children → (conversation)/layout.tsx → page.tsx (/)
                  │   └─ MyAssistant → assistant-ui Thread
                  └─ @artifact → layout.tsx → page.tsx
                      └─ ArtifactHeader + ArtifactEmpty

MyAssistantProvider ── official useStreamRuntime + LangGraph SDK/HTTP ──> Agent Server
Tauri Builder::setup ──> local development api-server child ── validated URL only ──> Agent Server child
React ── lifecycle status subscription/query + explicit retry IPC ──> Tauri
Tauri native folder/knowledge-file picker ── internal authenticated HTTP intent ──> api-server
Frontend ── authenticated safe readiness/recovery HTTP ──> Agent Server control app
Tauri ── memory-only runtime principal + fixed reconcile route ──> Agent Server
Agent Server ── typed metadata/raw-byte HTTP ──> api-server Workspace sync
Agent Server ── official AsyncE2BSandbox, profile-bound offline/online /workspace ──> E2B
Agent Server ── standard MCP ──> Provider
```

`(chat)` 是 Route Group，`@artifact` 是 Parallel Route slot；它们只组织 composition，不改变公开 `/` URL。`src/app` 只保存 layouts、pages、global CSS 和就近 tests，其他应用代码位于 `src/components`、`src/hooks` 和 `src/lib`。

开发态 bootstrap 顺序是：Tauri `Builder::setup` 先固定启动 `apps/backend/api-server`，在 loopback `/ok` 返回必需的 `ok=true`、`service=api-server`、`schemaVersion=1` 后把经校验的 URL 与 agent principal 注入 Agent Server child；API 失败时 Agent Server 仍可启动，但 Workspace execution fail closed。随后启动 `apps/backend/agent-server` 的固定 `uv run langgraph dev`，优先 `127.0.0.1:2024`、冲突时回退 ephemeral port，并按 LangGraph `/ok` 探测。Agent ready 后，Tauri 使用独立 runtime principal 调用固定 `/workspace-runtime/reconcile`。插件由用户显式启动；Tauri 校验已安装 artifact、从 Credential Manager 读取密钥并用匿名管道启动 Provider，再以 Host snapshot/renew/drain route 连接 Agent。应用退出按 Provider、Agent Server、API Server 顺序清理。

## Frontend 与 lifecycle boundary

`src/lib/agent-server/agent-server-lifecycle.ts` 负责 `retry/getStatus/subscribe` Tauri command/event 的 typed validation 和 E2E client selection；`src/hooks/use-agent-server-lifecycle.ts` 负责页面可见的 selecting、booting、readiness、ready、failed 和显式 retry 状态。它们不在 React mount/refresh 时启动进程、不执行 model/tool、不监督进程，也不保存远端 thread/checkpoint 副本。

`src/components/MyAssistant.tsx` 在 lifecycle ready 后使用已校验的 `apiUrl` 与 `assistantId` 创建唯一的官方 assistant-ui LangGraph runtime。它导出的 `MyAssistantProvider` 包裹全局侧边栏与 route content，`MyAssistant` 只渲染官方 Thread；`src/lib/agent-server/thread-list-adapter.ts` 实现官方 remote thread adapter seam，将 `metadata.title` 和 `metadata.archived` 映射到 assistant-ui title/status，而不是另一套 runtime。`app-title-bar.tsx` 与 `app-sidebar.tsx` 拥有全局标题栏和主导航；`components/chat/` 拥有对话与产物区域叶子；`components/ui/` 和 `components/assistant-ui/elements/` 是官方生成源。

Phase 2 的 Workspace-bound Thread 边界继续有效：api-server 提供 `agent-internal`
runtime-binding validation，Agent Server 通过官方 Auth 保护不可变 Workspace metadata，
Desktop 只投影同一个 assistant-ui Thread store。Thread-scoped lifecycle 将执行隔离绑定到
`Workspace + thread_id + binding + permission/network posture + template fingerprint`：纯回答不
创建 E2B；首次 workspace tool 调用时才打开该 Thread 的 task/lease 并惰性创建或连接实例。
同一 Thread 可复用符合条件的热实例，不同 Thread 永不复用活实例。api-server 为每个 Thread
保存私有 Workspace overlay；提交在短文件锁内按路径 hash 校验并通过 ChangeSet/journal
写回本机 Workspace。安全结算后的离线实例由 Agent 后台按测量出的 idle grace 回收；前端
readiness 只投影当前 Thread 的冲突/恢复状态，不显示沙箱管理入口。

## Phase 5 permission 与 online generation

Phase 5 在不改变 api-server、Tauri 或 Provider ownership 的前提下，接通三档
application-global profile：`ask_user`/`auto_review` 只创建显式 offline E2B generation，
`full_access` 只创建显式 online generation。Agent Server 在 create 前持久化 generation
reservation 与非敏感 correlation marker；网络姿态变化先关闭 admission，检查 ticket、lease
与 generation，完成 kill-confirm 后才提交 profile。online generation 在完成、异常、取消、
unexpected interrupt、退出 Full Access 与 startup reconcile 后都 eager-kill，不能作为 idle
或 approval generation 复用；cleanup ambiguity 保留旧 profile 并进入 recovery-required。

Frontend/Tauri 只呈现严格 authority snapshot、transition/recovery 状态和 warning/risk visual，
不持有 profile、permit、generation 或 credential。Full Access 仍经过 hard deny、normalization、
action-bound permit、execution-attempt claim 与 Workspace scope；MCP/RFEM、Windows host、
Approval Card/user resume 仍属于未实现的后续能力。

## 状态与错误边界

- assistant-ui/React：message、composer、attachment 和 run presentation。
- Agent Server/LangGraph：thread、run、checkpoint、Runtime Context、model call、tool registry、Thread-scoped offline/online E2B generation、profile admission/transition、interrupt/resume 与自动生命周期 reconciliation。
- Tauri：开发态 Agent/API child process、readiness、port、原生 folder/knowledge-file picker、启动期 runtime reconcile 与退出清理；同时管理签名插件 Host、RFEM/Rhino sibling package lifecycle、Provider process 和 Agent attachment。Rhino Yak/Bridge 不授予 Tauri 启动或停止 Rhino 的职责。
- api-server：Workspace / WorkspaceBinding identity、Knowledge catalog/job/version/deletion、immutable artifacts、Qdrant index、Workspace task/overlay、snapshot、短期文件操作 lease、staged ChangeSet、apply journal、本机 mutation、PostgreSQL state 与安全 API error。
- Provider：工程软件 session、tool contract、adapter state 与真实软件 error。

错误由实际 owner 表达并转换为安全边界 DTO。不得泄露 secret、raw command、environment value、control token 或不必要 local path；timeout、disconnect 或 unknown result 后向 owner 重新查询。Tauri app lifetime 只在内存中生成 API public、Tauri internal、API agent、Agent UI 和 Agent runtime 五类 token；仅 API public 与 Agent UI token 可经受控 connection DTO 到达 WebView，其余 token 与 raw workspace path 留在 trusted boundary。

## 当前 MCP 链

Agent Server 通过 `langchain-mcp-adapters` 在 runtime 发现工具；Provider 以 MCP SDK 声明 schema、description、annotation 和软件 error。Rhino 的平铺包 `apps/backend/plugins/rhino/rhino_mcp/` 包含 70 tools、4 resources、2 prompts、authenticated managed Streamable HTTP、Bridge framing/auth 与 contract validation；Provider 全量测试为 `386 passed`，Ruff、mypy 和锁检查通过。Rhino-loaded native Bridge 按 McNeel 当前 Rhino 8 Windows 指引 multi-target `net48;net8.0`，native deterministic suite 为 `45 passed`；Tauri Yak/Bridge/Provider lifecycle、Agent attachment 与 Desktop UI 的确定性代码/测试均已接入。Agent final full suite 为 `579 passed, 43 skipped, 1 warning`；前一轮一个 Phase 0 profile-persistence 用例失败，单测与随后完整复跑通过。Release artifact 双构建摘要一致并经独立 verifier 接受；Rhino v0.1.0 已由独立 `rhino-publisher-v1` key 签名，发布至[中性公开仓库](https://github.com/XIAOYUGAN666/rhino-mcp-releases/releases/tag/plugin-rhino-v0.1.0)，并从匿名下载的 archive/catalog 完成摘要与生产签名复验，签名条目已进入 bundled catalog。真实 Tauri WebView、Rhino/Grasshopper 载入与操作及真实 cleanup 仍未验证，自动测试不能替代真实软件 E2E。当前逐项证据在 [Rhino checklist](../../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md)。

Desktop 另有一个开发态调试例外：`tauri-plugin-mcp-bridge` 仅在 debug build 注册，绑定 `127.0.0.1` 的 9223+ WebSocket，并由本机 `npx -y @hypothesi/tauri-mcp-server` 客户端连接。它只检查和自动化正在运行的 Tauri WebView/IPC/backend，不拥有 Agent Server MCP discovery、Provider lifecycle、tool schema 或业务 state；release build 不启用该 bridge。

Phase 6 的真实 Tauri 验收另使用 debug-only temporary Agent state seam：只有经验证的 `%TEMP%\\opendesign-phase6-agent-<run-id>` 直接子目录和其中的 config 才能改变 Agent CWD；该 seam 不读取或覆盖仓库 `.langgraph_api`。验收结果与限制记录在 Desktop approval checklist 中。

## 已知缺口

- Settings 尚未实现；Frontend Workspace 与 Knowledge catalog、picker/URL intake、progress/retry/delete 和 Workspace-thread sidebar projection 已实现。Knowledge 原生验收已有后续证据，各项成熟度以[当前状态](../status.md)为准。
- Thread List 已接入 LangGraph thread API，并使用 `metadata.title` 持久化标题；会话重命名/删除已有 UI 接线。Approval Card/user resume 已接通官方 hooks 与 Agent-owned sync resume boundary；完整归档/恢复操作路径与真实 Artifact data/preview 仍缺失。Frontend 不建立私有恢复协议或第二份会话 state。
- Rhino v0.1.0 production signing/publication/anonymous refetch 已验证；仍未验证真实 Tauri WebView 安装、Rhino/Grasshopper 操作与进程/文件/网络 trace。本轮真实 model 仅证明一个有界 Phase 3 文件任务，不构成通用模型质量证据。RFEM 的既有生产与实时证据单独记载，不由 Rhino deterministic integration 替代。
- Phase 3 offline Workspace read/write、Phase 4–5 application-global profile/permit gate/online generation rotation 与 Phase 6 Approval Card/user resume 已接通；Phase 6 于 2026-09-14 按受控生命周期边界完成，real Tauri 验证 Ask deny/once/thread、受控重启 hydration/same-generation reconnect 与快速重复提交，real reviewer 和 offline+online E2B gate 保留各自证据。任意硬杀、断电或主机崩溃下的最新 checkpoint 保证属于独立 production-persistence 范围，需要 PostgreSQL-backed、production-like Agent Server persistence/lifecycle 验收。MCP/RFEM production execution、Windows host execution 与后台 task worker 仍未实现。真实 busy transition 未在 WebView 强制，deterministic integration tests 覆盖该边界。

详见 [当前状态](../status.md)、[Desktop 架构](../../apps/desktop/docs/architecture.md) 和 [目标架构](target-architecture.md)。
