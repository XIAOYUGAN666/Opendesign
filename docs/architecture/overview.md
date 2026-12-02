# 当前架构

知识库文档/分块管理沿 Frontend → API HTTP；原件通过 API scoped asset → Native 保存，手工图片通过 Native → API 私有 intake → public asset ID。Frontend 保留同一个主侧栏/API lifecycle；Business API 管理目录、原件修订、PostgreSQL 发布和 Qdrant 写端。知识子智能体使用官方 SDK 直连 Qdrant 读端，按发布快照检索，再通过定位读取接口回读同版原文。Tauri 管理原生选择、保存和校验传输。合同与验证范围见[API 架构](../../apps/backend/docs/api.md)及 [Desktop 架构](../../apps/desktop/docs/architecture.md)。

Windows 本机执行边界核实于 2026-12-02。

OpenDesign 是由 Desktop Host、api-server、Agent Server 与 MCP Connectors 协作的本地多进程系统。本页只记录当前职责与通信边界；产品边界见 [产品](../product.md)，长期演进见 [目标架构](target-architecture.md)。

## 运行单元与所有权

聊天附件遵循 [ADR 0016](adr/0016-use-local-chat-attachments.md)：API 拥有原件、引用和受限 MarkItDown 提取，Agent 拥有 Thread scope、临时模型输入和官方文件挂载，Frontend 通过 AttachmentAdapter 和 File/Image 呈现。原件处理与 Knowledge 摄取独立，Tauri lifecycle 不新增另一条通道。

| 单元                     | 拥有                                                                                                                                                                                                                     | 不拥有                                                                                        |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------- |
| Next.js Desktop Frontend | 用户意图、App Router/UI composition、assistant-ui presentation、知识库目录/摄取状态呈现、主题与安全 submission                                                                                                           | model/tool 执行、LangGraph state、connector process、工程软件 state、Qdrant                    |
| Tauri Core               | Windows 与 WebView 权限、Agent/API/Windows runner 进程与回环连接、原生选择器与退出回收                                                                                                                                        | Agent orchestration、checkpoint、tool schema、business transaction |
| Agent Server             | 模型、Graph、Thread、checkpoint、审批、权限快照与工具规则。通过私有 MCP 请求 Windows runner 执行                                                                                                                               | 本机目录解析、Windows 进程和回执、业务数据库 |
| Business API             | 目录绑定、项目目录、聊天附件和知识库的业务数据                                                                                                                                                                              | 模型、审批和进程生命周期 |
| MCP Connector            | 单个工程软件 API 的 typed tool contract、validation、session、risk annotation 与外部软件 error                                                                                                                           | Agent orchestration、业务数据、Desktop state、应用 lifecycle                                  |

跨单元只使用 runtime-validated Tauri IPC、LangGraph SDK/HTTP 与标准 MCP。禁止跨项目 import、私有文件通信、重复 schema 或复制权威 state。

项目目录采用统一身份。UI 文案为“项目”，代码、HTTP、metadata 与数据库为 Workspace。`WorkspaceBinding` 表示目录绑定。API 的 `isListed` 控制列表展示，Agent 保留原会话绑定与执行权限。Frontend 把未列出目录的会话投影至“未分组”。本机目录路径由 Tauri 私有解析并提供给 Windows 执行器。用户查看路径使用专用的 `get_workspace_display` IPC。 [Desktop 架构](../../apps/desktop/docs/architecture.md#项目目录与编辑) · [API 架构](../../apps/backend/docs/api.md#workspace-身份与列表可见性) · [Agent 架构](../../apps/backend/docs/agent.md#目录绑定)

## Desktop 当前路径

```text
Tauri v2
  └─ Next.js App Router static export (out/)
      └─ src/app/layout.tsx
          ├─ ThemeProvider + TitleBar
          └─ ApiServerProvider → MyAssistantProvider → SidebarProvider
              ├─ AppSidebar → New / Knowledge / Plugins / assistant-ui Thread List
              ├─ src/app/knowledge/page.tsx → /knowledge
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
Agent Server ── standard MCP ──> connector
```

`(chat)` 把 `@sidepanel` 及其回退限定在公开的 `/` 路由。`src/app` 保存布局、页面、回退、全局样式和就近测试。交互组件与业务代码位于 `src/components`、`src/features`、`src/hooks` 和 `src/lib`。

`Builder::setup` 启动 FastAPI 和随包的 Windows runner，再向 Agent 提供已验证的本机连接。Agent 使用仓库固定的 Python 环境启动 LangGraph，以 `/ok` 探测是否就绪。应用退出时先关闭 Agent 并保存当前状态，再回收执行器和 API。

## Frontend 与 lifecycle boundary

Windows Agent HTTP 的网络字节由 Tauri 受控转发，协议与权威状态仍由官方 SDK 和 Agent Server 拥有；请求绑定当前 lifecycle 连接及调用窗口，禁代理、重定向和通用目的地址，取消读取不取消任务。浏览器开发保留浏览器 HTTP。边界扩展及维护代价见 [ADR 0017](adr/0017-use-scoped-native-agent-http.md)。

`src/lib/backend/lifecycle/agent-server-lifecycle.ts` 负责 `retry/getStatus/subscribe` Tauri command/event 的 typed validation 和 E2E client selection；`src/lib/backend/lifecycle/use-agent-server-lifecycle.ts` 负责页面可见的 selecting、booting、readiness、ready、failed 和显式 retry 状态。它们不在 React mount/refresh 时启动进程、不执行 model/tool、不监督进程，也不保存远端 thread/checkpoint 副本。

`src/features/chat/MyAssistant.tsx` 在 lifecycle ready 后使用已校验的 `apiUrl` 与 `assistantId` 创建唯一的官方 assistant-ui LangGraph runtime。它导出的 `MyAssistantProvider` 包裹全局侧边栏与 route content，`MyAssistant` 只渲染官方 Thread；`src/features/chat/threads/thread-list-adapter.ts` 实现官方 remote thread adapter seam，将 `metadata.title` 和 `metadata.archived` 映射到 assistant-ui title/status，而不是另一套 runtime。`app-title-bar.tsx` 与 `app-sidebar.tsx` 拥有全局标题栏和主导航；`features/chat/components/` 拥有对话与产物区域叶子；`components/ui/` 和 `components/assistant-ui/elements/` 是官方生成源。

Phase 2 的 Workspace-bound Thread 边界继续有效：api-server 提供 `agent-internal`
runtime-binding validation，Agent Server 通过官方 Auth 保护不可变 Workspace metadata，
Desktop 只投影同一个 assistant-ui Thread store。Thread-scoped lifecycle 将执行隔离绑定到
`Workspace + thread_id + binding + permission/network posture + template fingerprint`：纯回答不
同一 Thread 可复用符合条件的热实例，不同 Thread 永不复用活实例。api-server 为每个 Thread
写回本机 Workspace。安全结算后的离线实例由 Agent 后台按测量出的 idle grace 回收；前端
readiness 只投影当前 Thread 的冲突/恢复状态，不显示沙箱管理入口。

## Windows 本机执行与权限

Tauri 启停随应用交付的执行器，并按项目 ID 和版本为它解析本机目录。Agent 在逻辑运行准入时冻结权限与规则。两种审批档位共用 MXC 策略，完全访问使用当前 Windows 用户令牌。前端负责发送区选择、开启提示、审批卡和权限设置。权限和绑定的细节见 [ADR 0021](adr/0021-local-execution-and-permission-profiles.md)。

## 状态与错误边界

- assistant-ui/React：message、composer、attachment 和 run presentation。
- Tauri：开发态 Agent/API child process、readiness、port、原生 folder/knowledge-file picker、启动期 runtime reconcile 与退出清理；同时管理签名插件 Host、通用插件资源生命周期、connector process、统一软件连接状态和 Agent attachment。Rhino Yak/Bridge 不授予 Tauri 启动或停止 Rhino 的职责。
- Connector：工程软件 session、tool contract、software adapter state 与真实软件 error。

错误由实际 owner 表达并转换为安全边界 DTO。不得泄露 secret、raw command、environment value、control token 或不必要 local path；timeout、disconnect 或 unknown result 后向 owner 重新查询。Tauri app lifetime 只在内存中生成 API public、Tauri internal、API agent、Agent UI 和 Agent runtime 五类 token；仅 API public 与 Agent UI token 可经受控 connection DTO 到达 WebView，其余 token 与 raw workspace path 留在 trusted boundary。

## 当前 MCP 链

Agent Server 持有官方市场、签名包安装、配置和 Thread MCP 会话。Desktop 使用认证 HTTP 管理插件。Tauri 插件入口只负责安全输入，工程软件检测、依赖、组件和连接由签名包实现。详见[官方插件交付](plugin-delivery.md)。

## 已知缺口

- Settings 尚未实现；Frontend Workspace 与 Knowledge catalog、picker/URL intake、progress/retry/delete 和 Workspace-thread sidebar projection 已实现。Knowledge 原生验收已有后续证据，各项成熟度以[当前状态](../status.md)为准。
- Thread List 已接入 LangGraph thread API，并使用 `metadata.title` 持久化标题；会话重命名/删除已有 UI 接线。Approval Card/user resume 已接通官方 hooks 与 Agent-owned sync resume boundary；完整归档/恢复操作路径与真实 Artifact data/preview 仍缺失。Frontend 不建立私有恢复协议或第二份会话 state。
- Rhino v0.1.0 production signing/publication/anonymous refetch 已验证；仍未验证真实 Tauri WebView 安装、Rhino/Grasshopper 操作与进程/文件/网络 trace。本轮真实 model 仅证明一个有界 Phase 3 文件任务，不构成通用模型质量证据。RFEM 的既有生产与实时证据单独记载，不由 Rhino deterministic integration 替代。

详见 [当前状态](../status.md)、[Desktop 架构](../../apps/desktop/docs/architecture.md) 和 [目标架构](target-architecture.md)。

联网 Search/Fetch 由 Agent Server 的既有 tools 参数 owner 通过固定 HTTPS 接口执行；Desktop 只提交冻结前的意图并呈现标准结果，无新增搜索 runtime unit。参见 [ADR 0018](adr/0018-use-gated-model-independent-web-tools.md)。
