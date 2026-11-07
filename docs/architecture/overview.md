# 当前架构

知识库文档/分块管理沿 Frontend → API HTTP；原件通过 API scoped asset → Native 保存，手工图片通过 Native → API 私有 intake → public asset ID。Frontend 保留同一个主侧栏/API lifecycle；API 是目录、修订、发布、删除及 Qdrant application owner。Tauri 仅拥有选择/保存和校验传输，Agent 不访问私有路径或直连向量库。合同与验证范围见[API 架构](../../apps/backend/api-server/docs/architecture.md)及 [Desktop 架构](../../apps/desktop/docs/architecture.md)。

最后核实：2026-09-24

OpenDesign 是由 Desktop Host、api-server、Agent Server 与 MCP Connectors 协作的本地多进程系统。本页只记录当前职责与通信边界；产品边界见 [产品](../product.md)，长期演进见 [目标架构](target-architecture.md)。

## 运行单元与所有权

聊天附件遵循 [ADR 0016](adr/0016-use-local-chat-attachments.md)：API 拥有原件、引用和受限 MarkItDown 提取，Agent 拥有 Thread scope、临时模型输入和官方文件挂载，Frontend 通过 AttachmentAdapter 和 File/Image 呈现。原件处理与 Knowledge 摄取独立，Tauri lifecycle 不新增另一条通道。

| 单元                     | 拥有                                                                                                                                                                                                                     | 不拥有                                                                                        |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------- |
| Next.js Desktop Frontend | 用户意图、App Router/UI composition、assistant-ui presentation、知识库目录/摄取状态呈现、主题与安全 submission                                                                                                           | model/tool 执行、LangGraph state、connector process、工程软件 state、Qdrant                    |
| Tauri Core               | Windows/webview permission、开发态 Agent/API child lifecycle、签名插件安装与 connector lifecycle、loopback readiness、runtime reconcile、退出清理、原生 picker → API intent                                               | MCP config、Agent orchestration、checkpoint、tool schema、business transaction、工程 workflow |
| api-server               | Workspace / WorkspaceBinding aggregate、Knowledge catalog/ingestion/artifact/Qdrant、Thread workspace task/overlay、snapshot、短期 lease、ChangeSet/apply journal、本机 mutation、PostgreSQL transaction、私有路径/bytes | Agent thread/run/checkpoint、Tauri state、connector/E2B lifecycle                              |
| Agent Server             | LangGraph graph/run、thread/checkpoint、middleware、Thread-scoped offline/online E2B lifecycle、generation mapping/reconciliation、profile transition/recovery                                                           | 本机路径/mutation、connector package/process lifecycle、Desktop UI                             |
| MCP Connector            | 单个工程软件 API 的 typed tool contract、validation、session、risk annotation 与外部软件 error                                                                                                                           | Agent orchestration、业务数据、Desktop state、应用 lifecycle                                  |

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
                  ├─ children → page.tsx (/)
                  │   └─ MyAssistant → assistant-ui Thread
                  └─ @sidepanel → layout.tsx → page.tsx
                      └─ SidePanelHeader + scoped read-only Thread

MyAssistantProvider ── official useStreamRuntime + LangGraph SDK/HTTP ──> Agent Server
Windows SDK fetch ── scoped create/send/read/cancel IPC ──> Tauri reqwest ── direct loopback ──> Agent Server
Tauri Builder::setup ──> local development api-server child ── validated URL only ──> Agent Server child
React ── lifecycle status subscription/query + explicit retry IPC ──> Tauri
Tauri native folder/knowledge-file picker ── internal authenticated HTTP intent ──> api-server
Frontend ── authenticated safe readiness/recovery HTTP ──> Agent Server control app
Tauri ── memory-only runtime principal + fixed reconcile route ──> Agent Server
Agent Server ── typed metadata/raw-byte HTTP ──> api-server Workspace sync
Agent Server ── official AsyncE2BSandbox, profile-bound offline/online /workspace ──> E2B
Agent Server ── standard MCP ──> connector
```

`(chat)` 是 Route Group，`@artifact` 是 Parallel Route slot；它们只组织 composition，不改变公开 `/` URL。`src/app` 只保存 layouts、pages、global CSS 和就近 tests，其他应用代码位于 `src/components`、`src/hooks` 和 `src/lib`。

开发态 bootstrap 顺序是：Tauri `Builder::setup` 先固定启动 `apps/backend/api-server`，在 loopback `/ok` 返回必需的 `ok=true`、`service=api-server`、`schemaVersion=1` 后把经校验的 URL 与 agent principal 注入 Agent Server child；API 失败时 Agent Server 仍可启动，但 Workspace execution fail closed。随后启动 `apps/backend/agent-server` 的固定 `uv run langgraph dev`，优先 `127.0.0.1:2024`、冲突时回退 ephemeral port，并按 LangGraph `/ok` 探测。Agent ready 后，Tauri 使用独立 runtime principal 调用固定 `/workspace-runtime/reconcile`。已启用或被用户显式连接的插件由 Host 校验制品、读取密钥并用匿名管道启动 connector；首次、120 秒周期及手动连接均由同一个 Host 控制器发起，再通过 Host snapshot 发布 Agent 可用性。应用退出按 connector、Agent Server、API Server 顺序清理。

## Frontend 与 lifecycle boundary

Windows Agent HTTP 的网络字节由 Tauri 受控转发，协议与权威状态仍由官方 SDK 和 Agent Server 拥有；请求绑定当前 lifecycle 连接及调用窗口，禁代理、重定向和通用目的地址，取消读取不取消任务。浏览器开发保留浏览器 HTTP。边界扩展及维护代价见 [ADR 0017](adr/0017-use-scoped-native-agent-http.md)。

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

Phase 5 在不改变 api-server、Tauri 或 connector ownership 的前提下，接通三档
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
- Tauri：开发态 Agent/API child process、readiness、port、原生 folder/knowledge-file picker、启动期 runtime reconcile 与退出清理；同时管理签名插件 Host、通用插件资源生命周期、connector process、统一软件连接状态和 Agent attachment。Rhino Yak/Bridge 不授予 Tauri 启动或停止 Rhino 的职责。
- api-server：Workspace / WorkspaceBinding identity、Knowledge catalog/job/version/deletion、immutable artifacts、Qdrant index、Workspace task/overlay、snapshot、短期文件操作 lease、staged ChangeSet、apply journal、本机 mutation、PostgreSQL state 与安全 API error。
- Connector：工程软件 session、tool contract、software adapter state 与真实软件 error。

错误由实际 owner 表达并转换为安全边界 DTO。不得泄露 secret、raw command、environment value、control token 或不必要 local path；timeout、disconnect 或 unknown result 后向 owner 重新查询。Tauri app lifetime 只在内存中生成 API public、Tauri internal、API agent、Agent UI 和 Agent runtime 五类 token；仅 API public 与 Agent UI token 可经受控 connection DTO 到达 WebView，其余 token 与 raw workspace path 留在 trusted boundary。

## 当前 MCP 链

官方插件源码、独立 connector 环境、Skills、Bridge 和发行工具属于独立 [opendesign-plugins](https://github.com/XIAOYUGAN666/opendesign-plugins) 仓库。主程序从唯一官方 Stable 市场获取已批准的 `published/` 视图，实际安装使用签名 Release binding；已安装插件不依赖源码 checkout。

Tauri Host 拥有签名、下载、安全解压、journal、凭据、原生例程、connector 进程、统一软件连接状态与 Agent attachment。它只保留必要的 Windows 软件检测、Yak、Bridge pipe 和进程树适配，不维护每个插件的工具注册逻辑。Agent Server 使用官方 MCPAdapter 真实发现 callable；签名预览支持未连接时配置权限，但不产生工程连接或执行工具。

新逻辑 Run 冻结插件、工具、普通权限、非敏感配置及 revision 和 Skills；审批恢复保持同一配置。硬限制、凭据失效和断连仍实时有效。Host 与 Agent 的现有维护准入保护活动 Run、审批暂停和未结工程操作，不能用旧 journal 代替授权，也不能在 unknown 时重放工程动作。

RFEM 0.1.1、Rhino 0.1.15 与正式市场序号 1 已公开并通过匿名下载和生产 Host 验签／安装复验。安装、连接与原生激活分离；RFEM 缺 Key 保持已安装并阻止工程调用，Rhino 未运行时等待激活。真实工程验收、当前退役进度和检查限制见[当前状态](../status.md)，详细边界见[插件交付架构](plugin-delivery.md)。

## 已知缺口

- Settings 尚未实现；Frontend Workspace 与 Knowledge catalog、picker/URL intake、progress/retry/delete 和 Workspace-thread sidebar projection 已实现。Knowledge 原生验收已有后续证据，各项成熟度以[当前状态](../status.md)为准。
- Thread List 已接入 LangGraph thread API，并使用 `metadata.title` 持久化标题；会话重命名/删除已有 UI 接线。Approval Card/user resume 已接通官方 hooks 与 Agent-owned sync resume boundary；完整归档/恢复操作路径与真实 Artifact data/preview 仍缺失。Frontend 不建立私有恢复协议或第二份会话 state。
- Rhino v0.1.0 production signing/publication/anonymous refetch 已验证；仍未验证真实 Tauri WebView 安装、Rhino/Grasshopper 操作与进程/文件/网络 trace。本轮真实 model 仅证明一个有界 Phase 3 文件任务，不构成通用模型质量证据。RFEM 的既有生产与实时证据单独记载，不由 Rhino deterministic integration 替代。
- Phase 3 offline Workspace read/write、Phase 4–5 application-global profile/permit gate/online generation rotation 与 Phase 6 Approval Card/user resume 已接通；Phase 6 于 2026-09-14 按受控生命周期边界完成，real Tauri 验证 Ask deny/once/thread、受控重启 hydration/same-generation reconnect 与快速重复提交，real reviewer 和 offline+online E2B gate 保留各自证据。任意硬杀、断电或主机崩溃下的最新 checkpoint 保证属于独立 production-persistence 范围，需要 PostgreSQL-backed、production-like Agent Server persistence/lifecycle 验收。MCP/RFEM production execution、Windows host execution 与后台 task worker 仍未实现。真实 busy transition 未在 WebView 强制，deterministic integration tests 覆盖该边界。

详见 [当前状态](../status.md)、[Desktop 架构](../../apps/desktop/docs/architecture.md) 和 [目标架构](target-architecture.md)。

联网 Search/Fetch 由 Agent Server 的既有 tools 参数 owner 通过固定 HTTPS 接口执行；Desktop 只提交冻结前的意图并呈现标准结果，无新增搜索 runtime unit。参见 [ADR 0018](adr/0018-use-gated-model-independent-web-tools.md)。
