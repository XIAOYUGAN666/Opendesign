# Desktop 当前架构

知识库在既有静态 `/knowledge` 和主侧栏右侧组合卡片目录、库文档及完整原文/分块 reader，使用同一 API lifecycle。Frontend 经 KnowledgeClient 提交目录/修订/状态/资产请求，本机选图和原件保存经窄 Tauri IPC；后台事实归 API/PostgreSQL。实现见 [页面](../src/features/knowledge/components/knowledge-page.tsx)、[reader](../src/features/knowledge/components/reader/document-reader.tsx)及[验证说明](../../../docs/development/testing.md#知识库管理与分块修订验证)。

知识库正文搜索和诊断复用 Agent 的连接与原生 HTTP 传输，结果按已发布修订带回原文定位。目录、配置、编译产物及原件与预览由 Business API 提供。同版引用从原件元数据恢复阅读器，PDF 使用原页坐标，结构化预览使用文档、工作表、幻灯片或网页位置。实现见 [检索客户端](../src/features/knowledge/knowledge-search-client.ts)和[引用阅读器](../src/features/knowledge/components/reader/reference-reader.tsx)。

同一 API 连接和知识库内，刷新期间及可重试错误后保留最近成功读取的详情。页面区分超时并提供重试，切换知识库或连接后清除上一份详情。

文档删除提交后重新读取文档目录。当前操作的受理、清理完成与失败通过通知呈现，失败通知提供按文档重试。

最后核实：2026-10-29

前端文档复核：2026-11-04（核对 source/config/test；原生验收范围和限制见现行设计规范及清单）。前端改进顺序见[路线图](../../../docs/roadmap.md#desktop-前端设计与工程改进)，视觉与验收目标见 [Design System](design-system.md)。

本文只记录 `apps/desktop` 当前代码、配置和可执行验证。跨 deployable unit 的职责见仓库 [架构总览](../../../docs/architecture/overview.md)，长期演进方向见 [目标架构](../../../docs/architecture/target-architecture.md)。

## 项目目录与编辑

UI 中“项目”对应唯一业务实体 `Workspace`；`WorkspaceBinding` 仅表示本地目录绑定。前端完整目录 `byId` 服务于已有会话，`listedWorkspaces` 服务于侧边栏及新草稿选择。隐藏入口只更新 `isListed`，不清除远端 Thread 绑定；未列出的项目会话投影至“未分组”，重新添加同一目录恢复原分组。

| 代码路径（相对 `apps/desktop/src`）                                                                            | 职责                                            |
| -------------------------------------------------------------------------------------------------------------- | ----------------------------------------------- |
| `features/workspaces/components/workspace-thread-tree.tsx`                                                     | 项目与未分组会话、线程操作和分页                |
| `features/workspaces/components/workspace-group-header.tsx`                                                    | 项目行、悬停菜单、重命名/删除弹窗和三行悬浮卡片 |
| `features/workspaces/components/workspace-picker.tsx`、`workspace-preflight-bar.tsx`                           | 草稿选择及状态，不显示目录来源标签              |
| `features/workspaces/components/create-workspace-dialog.tsx`、`workspace-recovery-action.tsx`                  | 新建、同目录恢复及失效目录重连                  |
| `features/workspaces/hooks/use-workspace-catalog.ts`、`use-workspace-actions.ts`                               | 完整目录、可见目录及服务器确认后的编辑同步      |
| `features/workspaces/hooks/use-workspace-selection.ts`、`use-workspace-execution-readiness.ts`                 | 草稿选择、不可变会话绑定和运行就绪              |
| `features/workspaces/workspace-selection-store.ts`、`workspace-thread-projection.ts`、`workspace-send-gate.ts` | 选择状态、分组投影和发送门禁                    |
| `features/workspaces/workspace-contract.ts`、`workspaces-client.ts`                                            | `/api/v1/workspaces` DTO、校验与 HTTP           |
| `features/workspaces/workspace-runtime-contract.ts`、`workspace-runtime-client.ts`                             | `/workspace-runtime` 运行契约与 HTTP            |
| `features/workspaces/desktop-client.ts`                                                                        | 原生目录选择及完整路径展示的 typed IPC          |

`app-sidebar.tsx` 组合目录和 Thread store；`MyAssistant.tsx` 拥有唯一聊天 runtime；`thread-list-adapter.ts` 读写 `workspace_id` metadata。名称去首尾空白并限制 1–120 个字符，重命名不操作目录。悬浮卡片使用 `createdAt` 的本机时区和只存在于组件内存中的完整路径；路径只经 `get_workspace_display` IPC 读取，不进入普通目录 DTO、模型上下文或持久化存储。

## 线程加载与 Agent 传输

`MyAssistant.tsx` 在唯一 assistant-ui Runtime 内拥有页面加载协调器，侧栏及插件入口统一进入 `loading / ready / failed`。协调器只保存目标身份与读取进度，不复制消息或任务状态。历史 hydration 与结束意图读回并行；必要审批核对完成才展示内容。隐藏页面不会卸载读取 owner，有效空线程正常进入空态。只读加载总期限为十秒，切换丢弃旧结果，失败页仅允许显式重读；运行、审批及结束请求不由重试重放。复用官方 Remote Thread List 默认保留已访问 Runtime 的行为，不在每次离开时 detach，也不引入额外消息缓存或 LRU。快速读取直接完成；持续超过 150 毫秒才显示加载页。恢复确认前已加载的目标内容保持不可交互，确认后启用操作。重读使用官方公开 `STREAM_CONTROLLER` 的原位 hydrate，保留 Composer 草稿及附件，不停止或重放任务。

Windows Tauri 的所有 Agent clients 共享连接级 `lib/backend/transport/http-transport.ts` fetch 适配器，官方 SDK 保持协议 owner。`src-tauri/src/backend/agent/http_transport.rs` 的创建/发送/读取/取消 IPC 只转发当前 Agent 连接的网络字节，绑定窗口和 generation，强制 loopback、`no_proxy` 及禁止重定向。二进制按需读取和 AbortSignal 回收传输，不取消服务端任务；失败不静默回退到浏览器。DTO/Schema 由 Rust 生成，使用 `pnpm run check:agent-http-contracts` 检查。职责扩展及代价见 [ADR 0017](../../../docs/architecture/adr/0017-use-scoped-native-agent-http.md)。

当前 WebView 记住同一 Agent 连接最近完成加载的远端对话 ID。运行时重新挂载时，经统一的只读加载入口恢复该选择。显式新建对话会清除记录。

## 分类工具呈现

`MyAssistant.tsx` 在原 `AssistantRuntimeProvider` 通过官方 `AuiConfig/Tools` 安装 `elements/tool-ui/toolkit.ts` 的 backend render-only toolkit。内置工具按类别复用 renderer；官方显式 tool UI 的优先级保持。`tool-fallback-router.tsx` 只处理未匹配调用：有精确、按调用冻结的 MCP 注释时使用 `mcp-tool-ui.tsx`，其他调用使用通用 Fallback。通用详情沿用同一工具行和可折叠卡片，调用参数与返回结果分区显示。长 JSON 按滚动位置高亮附近代码行，完整内容可滚动和复制，媒体沿用预览组件。原审批、Todo、Task 和只读子会话 owner 不迁移。

`tool-ui/` 保存应用 renderer、纯展示派生与窄 context；官方 `terminal-block.tsx`、`code-diff.tsx`、`syntax-highlighter.tsx` 保持在 `elements/`。工具组使用官方 Group parts，手动选择按 Thread、logical run、branch、task、source 与首 call 身份保存；实际消息和状态仍由官方 runtime 管理。源响应封口且组内全部 terminal 后自动收起，手动选择优先。已断开的历史 running 不持续闪光。

编辑 diff 只消费通过生成 schema 校验、完整身份匹配且有界的 `ToolMessage.artifact` 前后像；纯前端差分计算限时 100ms，不读取当前文件补历史。不支持、证据冲突或超限时保留原执行结果并说明差异不可用。它不确认本机项目写回；Workspace ChangeSet/apply 仍是原 owner。

## 主动提问呈现

两个主动提问工具共用 `elements/tool-ui/user-input-tool-ui.tsx` 的专属组件。工具行沿用现有折叠框架，展开显示问题、选项和可用的答题结果。聊天底部的卡片用于预设答案、自填及显式跳过，收起后可重新打开。原有 Lexical Composer 在待答期间切换为单行布局，权限、上下文和模型显示为图标，附件与输入草稿仍由原 Composer 管理。等待式问题暂停普通发送，可从原工具栏结束任务。异步问题与普通 Composer 独立提交。 [提问 UI](../src/components/assistant-ui/elements/tool-ui/user-input-tool-ui.tsx) · [Composer](../src/components/assistant-ui/elements/thread.aui.tsx)

`features/chat/components/user-input-presentation.tsx` 在唯一 Runtime 中消费官方 interrupt 与 UI 状态。等待式用官方 respond，异步式用现有 Agent 控制客户端提交同轮回答。界面保留按题目索引的输入草稿，确认后的回答从 checkpoint 投影为聊天气泡。 [Runtime 接线](../src/features/chat/components/user-input-presentation.tsx)

## Composer 引用

`MyAssistant.tsx` 从现有技能与插件 clients 投影当前可用候选；异步结果绑定 connection 与目录快照，旧连接响应不再提供候选。`thread.aui.tsx` 组合官方 mention adapter、Trigger Popover、Lexical 输入及 DirectiveText，主输入与编辑输入各有独立 Trigger Root。选择只改变草稿，发送仍由唯一 `useStreamRuntime` 完成，原文以 `messages[].content` 进入 LangGraph；不增加 selected 字段、引用 Provider 或前端权威 Agent state。

技能候选要求 installed、synced、enabled；插件要求 attached、工具查询成功且至少一个工具 enabled 且非 block。菜单打开时重新读取目录；输入字符不触发业务目录查询。后端在模型请求时再次确认引用身份，执行权限仍由原门禁拥有。确定性 fixture 不证明真实 Tauri、Provider 或模型遵从性。

加号菜单读取共享插件和 Skills 目录，修改全局启用偏好。`@` 引用插件，`/` 选择技能与 MCP 会话状态。

`usePackageSkillReferences(connection)` 将 Host 的包级技能引用与当前 Agent 确认状态对账，供 `MyAssistant` 使用；连接替换或摘要不一致时不展示旧引用。

## 功能可用状态与恢复

前端从功能模块获取连接中、可用或暂不可用的状态与恢复动作。对话、项目、知识检索、插件提示使用功能名称。目录与阅读器根据各自连接继续工作，检索暂不可用时保留目录和阅读入口。

两套生命周期在 Rust 的 backend/ 下协调，共用 Python 后端路径，分别保持认证与就绪条件。对话初始化失败且依赖未就绪时，已有的重试命令先恢复依赖，再恢复对话。浏览器开发模式的重试执行连接探测。HTTP、IPC 命令和事件结构延续现有契约。

## 运行拓扑

```text
Tauri v2
  └─ loads Next.js App Router static export from out/
      └─ src/app/layout.tsx (Root Layout)
          ├─ ThemeProvider (next-themes)
          ├─ TitleBar (2.5rem)
          └─ ApiServerProvider (Workspace/Knowledge/attachment)
              └─ PluginRuntimeProvider (Host snapshot/operation projection)
                  └─ MyAssistantProvider
                      └─ SidebarProvider
                          ├─ AppSidebar (fixed below TitleBar, 16rem/3rem icon collapse)
                          └─ SidebarInset
                              ├─ (chat)/layout.tsx
                              │   ├─ page.tsx (implicit children slot)
                              │   │   └─ MyAssistant → assistant-ui Thread
                              │   └─ @sidepanel/layout.tsx → page.tsx / default.tsx
                              │       └─ SidePanelHeader + scoped read-only Thread
                              ├─ knowledge/layout.tsx → page.tsx → KnowledgePage
                              └─ plugins/layout.tsx
                                  ├─ page.tsx → PluginsPage → CatalogHeader
                                  └─ skills/page.tsx → SkillsPage → CatalogHeader

MyAssistantProvider ── useStreamRuntime + RemoteThreadListAdapter ──> Agent Server
Workspace/Knowledge/attachment clients ── authenticated public HTTP ──> API Server
Tauri Builder::setup ──> local development API Server child ── validated URL only ──> Agent Server child
React lifecycle client/hook ── status subscription/query + explicit retry IPC ──> Tauri
React Workspace readiness hook ── authenticated safe control HTTP ──> Agent Server
Tauri Agent lifecycle ── memory-only runtime principal + startup reconcile ──> Agent Server
PluginsPage ── typed plugin IPC ──> Tauri PluginManager ── shared Host + sibling packages ──> RFEM / Rhino connector
Tauri Rhino package ── Yak install/recovery + authenticated local Bridge session ──> user-started Rhino 8
Agent Server ── standard MCP discovery / execution admission ──> attached connector
PluginsPage ── authenticated fixed plugin-runtime HTTP ──> Agent Server
SkillsPage ── typed package IPC ──> Tauri PluginManager ── signed packages / trusted local copies
Composer ── package references + authenticated skill-runtime status ──> Agent Server
Tauri Agent lifecycle ── private skill snapshot before ready ──> Agent Server
Browser dev at localhost:3000 ── /ok + LangGraph SDK assistant search ──> Agent Server at 127.0.0.1:2024
Trusted local MCP client (npx -y @hypothesi/tauri-mcp-server) ── localhost WebSocket 9223+ ──> debug-only Tauri MCP bridge
```

`next.config.mjs` 使用 `output: "export"` 与 `images.unoptimized: true`。Tauri development URL 是 `http://localhost:3000`，production `frontendDist` 是 `../out`；当前不运行 Next Node server，因此不使用依赖服务器 runtime 的 route handler、server action、middleware 或运行时图片优化。

Tauri application setup 在每个 Desktop process lifetime 中启动一次 `apps/backend` 的固定 Uvicorn child，`/ok` 返回必需的 `ok=true`、`service=api-server`、`schemaVersion=1` 后把 loopback API URL 与受限 agent principal 注入随后启动的 Agent Server；API Server 启动失败时仍会启动 Agent child，依赖 API Server 的状态同步失败时 Desktop 保持未就绪。API data directory、database URL、Tauri internal principal 和原始路径不会进入 Agent Server 或 WebView。Agent Server 直接运行仓库 `.venv` 的 `python -m langgraph_cli dev`（仓库环境内的官方 `langgraph dev` 入口），由 Tauri 持有 CLI 进程树并传入官方 `--no-reload`，避免插件包解压时写入的 Python 文件触发 Agent 重启。Windows MCP SDK 启动子进程时会同步解析可执行文件，桌面开发启动使用官方 `--allow-blocking` 允许该 SDK 路径；目录写入、归档下载写盘和签名验证在工作线程执行。修改 Agent 源码后重启桌面端，已保存数据仍由原持久层读取。优先 loopback port `2024`，被占用时回退到 OS 分配的 loopback ephemeral port，并按 LangGraph `/ok` 返回必需的 `ok=true`。Agent ready 后，Tauri 用独立 runtime principal 调用固定 reconcile route；只有 readiness 与 reconcile 都成功才发布 ready。退出时先给 Agent 最多三十秒完成优雅 persistence shutdown，失败时报告并回收进程树，最后清理 API。React mount/refresh 只订阅状态，不触发正常启动；只有用户明确点击重试时才调用 retry。对话页遇到 Agent 状态同步失败且 API Server 失败时，经两个现有 lifecycle client 依次重试 API Server 和 Agent Server，API 重试成功后才提交 Agent 重试。

## App Router 组合

- `src/app/layout.tsx` 是唯一 Root Layout，声明 `html`、`body`、metadata、global CSS、`ThemeProvider` 和全局 Desktop shell。
- `src/app/(chat)/layout.tsx` 接收 `children` 与 `@sidepanel`，组合唯一 UI provider 和官方 shadcn 双栏／Sheet。空 Thread 隐藏右栏；非空 Thread 按开闭偏好展示。宽度与只读边界见本节下文。
- `TitleBar` 位于全局 `SidebarProvider` 之上；`AppSidebar` 使用 shadcn `Sidebar` 的 `collapsible="icon"`，固定在标题栏下方，展开宽度为 `16rem`、收起宽度为 `3rem`。
- `MyAssistant.tsx` 导出的 `MyAssistantProvider` 使用 `use-agent-server-lifecycle.ts` 观察 lifecycle；ready 后只创建一个带 `RemoteThreadListAdapter` 的官方 `useStreamRuntime`，同时提供给 `AppSidebar` 与对话页面。
- `(chat)/layout.tsx` 与 `(chat)/page.tsx` 是服务端路由入口，分别把插槽和主区交给聊天功能组件。`chat-layout.tsx` 拥有主区标题栏、视口与宽窄布局。`ChatHeader` 在连接可用且 Thread 非空时读取官方 active thread state。`chat-page.tsx` 在连接可用后挂载 `MyAssistant`。
- `@sidepanel/layout.tsx` 组合只读标题、关闭按钮与详情；`sidepanel-content.tsx` 仅负责 scoped 绑定和空／读取状态，不复制聊天 renderer。
- `(chat)` 将 `@sidepanel` 限定在 `/`。完整加载时，未命中的主区回退到对话页面，未命中的右侧栏回退为空内容。`knowledge/` 与 `plugins/` 直接映射到 URL 路径段。
- `plugins/layout.tsx` 以静态 Link 提供“插件／技能”二级导航；`plugins/page.tsx` 与 `plugins/skills/page.tsx` 分别形成 `/plugins`、`/plugins/skills`。两页使用唯一 `MyAssistantProvider` 与 SidebarProvider。卡片进入带面包屑的包详情页面，单项技能在弹窗中预览 Markdown；纯技能包显示在技能目录。
- `(knowledge)/knowledge/page.tsx` 在静态 `Suspense` 边界内组合 `KnowledgePage` 并形成 `/knowledge`；可恢复选择只使用已校验的 `?base=<uuid>`。`ApiServerProvider` 是 Workspace 与 Knowledge 共用的唯一 API lifecycle owner，Knowledge route 不创建 assistant runtime、API state 副本或 Qdrant client。

主聊天让 `spawn_agent`、`start_knowledge_task` 与原生 `task` 共用子智能体分组和角色行，按 Thread、父消息和工具调用 ID 原地更新。角色行先使用调用中已知的名称和任务说明，任务记录确认后可展开往来。收到主智能体追加指令、子智能体复核交付或确认回传事件时，角色行自动展开。标题栏列出当前会话的子任务。侧栏复用 `ChatTranscript`，按连接、父 Thread、子实例和逻辑轮核对活动。主智能体领取结果与子智能体完成分别记录。知识证据提供同版原件链接。断连时按原 transport Run 和最后事件位置续接，游标不可用时读取 Thread checkpoint 和服务端任务记录。历史只读，已确认终态优先于迟到事件。

主子往来行左列固定显示主智能体，右列显示子智能体角色名，箭头指向实际接收方。智能体路径只用于判断方向。准备结果等子会话活动显示在右列。

收到服务端当前根轮的 `canSteer` 后，主 Composer 可以提交补充指令。请求以 Thread、逻辑轮及消息 ID 去重。确认回执只清除已提交版本，连接变化、迟到回执和提交失败保留草稿。委派审批与可补充的根 Composer 同时可用。失效提示按服务端提供的 interrupt ID 更新。声明 `canPause` 的根轮在同一按钮位置呈现暂停、继续和补充，以 Agent Server 的安全边界回执确认暂停。继续保留逻辑轮和运行身份，暂停期间接收新补充时由服务端继续原轮。旧运行的停止动作使用官方 SDK。

子代理使用 assistant-ui LangChain runtime 的 subagent/subgraph discovery 和 view，在同一父 AI 消息活动区显示“知识库研究员 · 子代理”卡片；它与工具步骤相邻，但语义仍是独立子代理，不以通用 handoff 元素替代真实 graph 状态。2026-09-16 原生隔离手册单题观察到该卡片完成及父 AI 最终答案，[E3] 引用卡来自手册 PDF 第 24 页；Frontend 不自行映射 E 编号或构造页码。开发态权威 activity 完成边界缺失而 assistant-ui 消息流停止时，展示停止无期限计时并标注“状态未确认”，不将没有 completion 的运行显示为已结束；首次审批状态自读超时及重启后会话回放仍需另行验证。

## 所有权

| 单元                | 当前拥有                                                                                                                                                                      | 明确不拥有                                                                                                   |
| ------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Next/React Frontend | 用户输入、页面组合、assistant-ui presentation、线程列表、Knowledge catalog/job 呈现、插件配置意图与安全 readiness/recovery submission                                         | model/tool/E2B 执行、LangGraph/Workspace 权威 state、connector process、Qdrant                               |
| Tauri Core          | window permission、开发态 Agent/API lifecycle、插件信任/安装/credential/software detection/connector process、Rhino Yak/Bridge lifecycle、native folder/file picker、退出清理 | Agent orchestration、checkpoint、tool schema、engineering business transaction、Rhino application start/stop |
| api-server          | Workspace / WorkspaceBinding identity、Knowledge ingestion/artifact/Qdrant、snapshot、lease、ChangeSet、apply journal、本机 mutation、PostgreSQL                              | Tauri state、Agent thread/run/checkpoint、E2B lifecycle、Frontend composition                                |
| Agent Server        | graph/model run、thread/checkpoint、offline/online E2B session/mapping、版本化默认权限、middleware                                                                            | 本机路径/mutation、connector package/process lifecycle、Desktop UI                                           |
| MCP Connector       | 工程软件 API adapter、typed tool contract、validation、session、risk annotation、外部软件 error                                                                               | Agent orchestration、Desktop state、应用 lifecycle                                                           |

## Phase 6 Approval Card（已接通）

`features/chat/components/approval-presentation.tsx` 通过既有 `useStreamRuntime` 的公开
interrupt/respond hooks 读取当前 Thread。严格 parser 读取官方 JS SDK 的 `actionRequests/reviewConfigs` 与安全参数摘要；SDK 附带的 Python 字段别名不作为另一条读取路径。
loading 或未知 interrupt 不提供发送/批准控件。官方 registry `ApprovalCard` 保持通用，
产品 adapter 通过 generic `ViewportFooterInteraction` slot 替换 Composer/follow-up，
保留 transcript、滚动和 sidebar。单 action 立即提交，多 action 按原序收集，parallel
interrupts 一次 `respondAll`；无第二 runtime、直接 fetch、Tauri approval IPC 或持久化
approval store。`defaultHeaders` 按 UI access token memoize，避免 Ready rerender 因对象
identity 改变而重建 LangGraph Client/StreamController、隐藏已经 hydrate 的 Thread state。
组件和 deterministic browser 验证不等于真实 Tauri/model/E2B 产品验收。

当前 Card 由官方 `elements-approval-card` registry 重新导入，源码指纹与 ADS
样式桥登记在 `design-system/adoption.json`。产品 adapter 只传公开 props 和真实
decision callbacks；待提交期间通过原生 fieldset 禁用，不把本地点击当作运行成功。
Composer 区域只显示 Card，不增加全屏遮罩、结束任务、稍后处理或批量提交按钮。
工具错误由实际工具呈现；无法关联工具的 run/transport 错误由对应轮次的
`RunActivityHost` 经 `TranscriptFooter` 展示，不进入 Composer footer。

2026-09-13 的真实 Tauri follow-up 已在 debug-only 临时 Agent state seam 中验证 Ask
deny/once/thread、跨受控进程重启的 card/transcript hydration、同 generation resume、
服务端 Thread grant 与快速重复激活单提交；独立 live E2B gate 保留 hosted-provider 证据。
Phase 6 于 2026-09-14 按受控生命周期边界完成。任意硬杀、断电或主机崩溃时，本地开发
in-memory runtime 的最后 checkpoint file flush 仍无强保证；该能力属于独立的
production-persistence 范围，需要 PostgreSQL-backed、production-like Agent Server
persistence/lifecycle 验收，不由 Phase 6 的受控重启证据代替。
详见 `tests/e2e/approval-phase6-tauri-checklist.md`。

上述 2026-09 的重启记录是历史证据。当前冻结 Workspace scope 是进程内能力，
普通页面刷新可重新读取精确 pending；整个 Agent 进程重启后缺失 scope 时，旧
pending 可读但恢复必须拒绝，不能重建最新 scope 或代替原上下文。当前边界以
[Agent 架构](../../backend/docs/agent.md)为准。

单 interrupt 的 `respond` 显式传入当前公开 `interruptId`，因此 SDK 网络重试耗尽后
再次提交不依赖已被清空的隐式 target；服务器仍对当前 checkpoint 做完整校验。
请求完成不是动作执行成功，只有 runtime 清除 interrupt 才恢复 Composer。

## Assistant 过程与回复展示（代码已接通，联合验收待执行）

`MyAssistant.tsx` 保留唯一 `useStreamRuntime` / `AssistantRuntimeProvider`，在原 Thread 插槽装配
`chat/run-activity-presentation.tsx`、`chat/task-presentation.tsx` 与可选 `chat/source-presentation.tsx`。
官方 Run Activity、Reasoning、Tool Group / Tool Fallback 展示主过程；官方 Task Card 基础组件和
公开 scoped view／只读 primitives 展示原生委派，TaskTray 位于折叠区外，仅概览当前对话／分支
官方 runtime 提供的任务。通用任务组件不依赖子智能体名称、知识 schema 或业务 API。

`ToolFallback` 同时读取官方工具 `isError`、状态与结果，覆盖整轮已经 complete 但工具本身失败的情况。工具图片只从标准结果内容块解析，并以 Pydantic `MediaDeliveryArtifactV1` 生成的 JSON Schema 校验交付失败 artifact；原图/文字顺序复用现有 `Image.Root/Preview/Zoom`，不把 Base64 写入普通 JSON 文本。共享结果组件由主 Run Activity 与只读子任务 transcript 使用。合同由 Agent Server exporter 生成、Desktop 持有生成类型/schema；两侧不共享运行时代码或第二份消息 state。该确定性 UI/E2E 覆盖不证明真实 Provider 图像识别，也不替代 Windows Tauri/Rhino 验收。

实际消费者是 `MyAssistant.tsx` 的 `components.AssistantMessage: RootAssistantMessage` → `Segment` → `TaskGroupContent` → 官方 TaskCard 基础组件 → `TaskTranscript/ScopedTaskMessages`。`ThreadMessage` 优先选择该消息组件，不进入 `DefaultAssistantMessage` 的 TaskGroup 插槽；死注册与错误 mock 已删除。registry 高层 TaskGroup / bound TaskCard 仅暴露 group/part、className，私有 NestedMessage 缺少 reasoning／可选内容与动作插槽，因此保留公开最小组合：官方分组的原索引经 PartByIndex 维持原作用域；同一根 useLangChainStream 与 useLangChainSubagents 按真实 task call ID 提供详情 target；展开时才挂载官方 useMessages。转换调用公开 convertLangChainBaseMessage / useExternalMessageConverter，渲染由 ReadonlyThreadProvider / ThreadPrimitive.Messages / Parts 完成，原内容 renderer 与审批 owner 保持。useValues 的真实 ToolMessage.status 补充消息通道没有携带的工具错误字段，按同一 child call ID 读取，不推断业务成败。Context 只传官方 stream、snapshot map 与状态消息引用；没有应用 converter、消息累计器、任务状态或业务查询。其他 adapter／既有只读附加记录保留 Messages primitive 的单一渲染入口。TaskTray 继续读取 thread.tasks，RunActivity 接收最小权威标记投影。

2026-10-13 已证明触发边界：快速任务的自动 transcript 订阅可能在首次读取前被 terminal 暂停，或先收到完整快照后收到旧 replay。官方 ChatOpenAI＋HTTP I/O double、标准 dictionary SubAgent、纯公开 primitives、无应用装配／观测的对照仍可复现；同依赖改用官方 scoped 详情后连续 20 次通过。生产页面去除观测后的完整 11 例各重复 5 次，55 passed；知识成功、安全错误、inspector 的真实参数／返回与历史关联均覆盖。其余 owner 门禁见[联合验收清单](../tests/e2e/official-assistant-ui-tauri-checklist.md)。10 秒写盘不是该丢失的发布门槛；SDK、后端保护与并发配置均未为展示而修改。原生 Tauri、真实 Provider／知识服务仍是独立未完成门槛；旧运行兼容／切换验收开发阶段明确不适用。

根标记由 Agent Server 的 `run_activity.py` 提供，summary 可携带真实 `userMessageId`，使运行区从发送起固定在对应用户消息下方。首个服务端标记到达前，仅用官方 Runtime 的运行状态和用户消息创建时间显示本次发送的“已处理”计时，不制造助手消息或服务端运行事实。`RootUserMessage` 复用官方 UserMessage 与公开消息作用域；旧标记仍按真实 source identity 展示。已关联轮次的未分类原始内容暂放在该轮活动区，取消或失败后的未完成草稿也不作为最终回答；权威分类到达后再分离答案，不复制消息或按内容猜测阶段。同一用户消息重新生成时，只呈现当前 UI 事实中该用户消息的最新运行，避免重复标题。

运行及等待人工审批期间，整轮活动区展开且没有折叠按钮；确认终态后自动折叠为“用时”，用户可重新展开过程，最终回答保持在外部。分段 GroupedParts 使用 `indicator="never"`；折叠选择按 Thread／branch／logical run／terminal time 保存在局部 UI 状态。Runtime 停止不能代替根 terminal，缺失终态显示“状态待确认”，真实 transport error 显示失败，不伪造完成或终态耗时。

人工审批使用现有 shadcn/Base UI Dialog 和 ApprovalCard，当前可操作 interrupt 自动打开弹窗，仍经同一 interrupt/respond hooks 提交。稍后处理或 Escape 只关闭弹窗，保留待审批状态和重新打开入口；关闭弹窗后可正常切换线程，仍由官方 Runtime 处理。活动流期间不打开旧审批弹窗，恢复请求、失败重试及任务结束继续由既有 owner 校验。自动审批完全在 Agent Server 内完成，其内部模型输出不进入公开消息流，Desktop 不新增自动审查线路或状态卡。

审批只有 `ApprovalPresentation` 提交；对应根工具／task 通过公开组件省略重复动作，原生子会话
沿官方只读作用域。来源增强在装配层注册，仅展示后端已校验的真实 sources，不推导任务成败。

同一 Thread 新消息提交后，审批回读还须核对官方 checkpoint 中最新 human message 的 ID 与当前 Runtime 用户消息 ID。上一轮的 `next=[]`／空 interrupts 不能证明新 Run 已终止，也不能据此重建 Runtime、取消正在等待新审批的订阅；用户消息变化同时使此前回读失效。确认回读仍属旧用户消息时，局部同步提示暂时替代旧审批按钮和 Composer，等待官方新投影，不保留可操作的旧审批。消息 ID 由官方 LangChain adapter 提交并保留，不新增消息或审批 Store。当前轮身份一致后的审批核对及结束任务仍走原有官方 Runtime 与服务端安全门。

子任务的原生状态行、续流和只读侧栏见本页「聊天和只读子会话」的运行流程。

真实 Runtime 组件、合并来源、原生子会话、TaskTray、唯一审批和旧只读门禁已由 focused Jest 验证；
真实 Server / 浏览器联合验证、Windows Tauri、真实模型／知识服务仍需分别记录，不能互相代替。

## Phase 4–5 profile control（已接通）

[ADR 0012](../../../docs/architecture/adr/0012-gate-model-tools-with-action-bound-permits.md) 规定且当前 deterministic suite 已覆盖：Tauri 持有一枚与 UI/runtime token 不同的 memory-only Agent control credential，并以固定 GET/PUT/reset request 无状态代理 application-global permission profile。Tauri 不缓存 profile、不持有 grant/permit、不访问 LangGraph Store，也不拥有 review 或 tool execution policy。WebView 只能得到安全 typed DTO/error。

Frontend 在 `MyAssistantProvider` 下以一个 global authority mirror 向每个新建或活动 Thread 供应同一 profile record；`features/permissions/components/permission-profile-selector.tsx` 是直接产品组件，`thread.aui.tsx` 保持 generic，`MyAssistant.tsx` 仍是唯一 runtime/provider owner。profile、revision、grant、action、sandbox identity 不进入 `runConfig` 或 localStorage。Full Access 先经过可取消、presentation-only warning，再显示持久高风险视觉；保存只影响新运行；已有任务和待审批任务保留冻结权限。加载、保存及权威读取失败期间暂停新消息，保存失败后一律重新读取，成功后恢复 ready 并显示保存未确认提示；重新读取不发起第二次写入。真实 Tauri WebView、真实 reviewer/E2B 与 deterministic gate 已验证 Phase 5；Approval Card/user resume 已由 Phase 6 接通。

`full_access` 的 online E2B generation、kill-confirm 和下一次运行的 generation rotation 由 Agent Server 所有；Tauri 只代理固定 typed control commands，Frontend 不读取或持有 sandbox id、credential、raw path 或 generation state。默认策略变更不触发清理；online 任务结束后的回收仍由 Agent owner 负责。旧 Phase 5 实机证据保留为历史记录，不证明当前新运行默认语义的全部外部软件路径。

跨单元只使用 runtime-validated Tauri IPC、LangGraph SDK/HTTP 和标准 MCP；Frontend 不保存远端消息/checkpoint 的第二权威副本。

## Lifecycle boundary

`src/lib/backend/lifecycle/agent-server-lifecycle.ts` 是 lifecycle client selection 的窄边界，只保留 `retry/getStatus/subscribe` contract，并对 Tauri response/event 做 runtime validation。选择顺序固定为：Tauri runtime 永远使用 typed IPC；非 Tauri 的有效 Playwright E2E 配置使用既有 deterministic seam；非 Tauri、`NODE_ENV=development` 且 `NEXT_PUBLIC_BROWSER_DEV=1` 与严格 loopback URL 有效时使用 browser client；其余普通浏览器返回不可重试的“浏览器完整模式未启用”错误，绝不调用 Tauri IPC。

`browser-agent-server-lifecycle.ts` 只连接一个已运行的 Agent Server：在固定三秒预算内请求 `${url}/ok`，再经 `@langchain/langgraph-sdk` 搜索 graph/name 为 `agent` 的 assistant。它不启动、停止、监管、轮询进程，`subscribe` 是空取消函数，`retry` 只重做探测。浏览器 client-only 错误为 `browserDevelopmentUnavailable`、`browserAgentServerUnavailable` 和 `browserAgentServerUnexpectedResponder`；它们不在 Rust IPC DTO 中，Tauri response 仍只能解析现有 public categories。主 Agent Server `langgraph.json` 的 CORS 只允许 `http://localhost:3000`、禁用 credentials；CORS 不是身份认证。

`src/lib/backend/lifecycle/use-agent-server-lifecycle.ts` 将 client selection、当前 lifecycle snapshot、失败和显式 retry 转为共享 provider 可呈现状态；mount/refresh 不发启动命令，它也不拥有 process supervision 或复制 Agent Server state。production connection 由 Tauri 校验后交给 `MyAssistantProvider`，Playwright 与 browser development mode 才能使用显式 loopback connection。

Agent Server 持有官方市场、安装、配置、Skills 和 Thread MCP。Tauri 只处理固定 Agent/API 进程及凭据输入。详情使用 Agent 管理 HTTP，安装、设置和授权均在插件页完成。

签名插件和技能包的技能列表与 Markdown 预览通过窄 IPC 读取；技能选择由包记录持有，更新保留仍存在的技能选择，新技能默认开启。关闭包保留单项选择。新快照只包含已选择且包已开启的技能；本机候选需整包信任。实现与定向测试不能替代实际 Tauri WebView 和正式签名市场的验收。

Release 下载读取操作系统代理；origin 固定且只允许一跳 credential-free CDN 跳转，请求不带凭据，解压前校验签名长度与 SHA-256。固定 loopback Agent/API/control client 显式绕过系统代理，避免本机 bearer-auth control 请求经过外部代理。`downloadFailed`、`downloadRejected` 与 `artifactMismatch` 保持为独立安全错误类别。Frontend command 不接受 URL、路径、命令、环境或任意 tool input；connector tool schema 来自标准 MCP discovery，而不是 Tauri 维护的私有 tool contract。

开发态还注册 `tauri-plugin-mcp-bridge` 作为本机调试通道：仅在 debug build 启用，WebSocket 绑定 `127.0.0.1`，从 9223 开始寻找可用端口；`tauri.conf.json` 的 `withGlobalTauri` 与 `mcp-bridge:default` capability 是该通道与 WebView 通信所需的配置。它只提供 UI/IPC/window/backend inspection 与 automation，不接管 Agent Server 的 MCP discovery、connector process 或 tool schema；不应在 release build 中启用，也不替代真实业务边界。

## Phase 1–3 Workspace boundary

`src-tauri/src/backend/api/` 只监督固定 API child、生成每次 app lifetime 的 public/internal/agent principal、执行必需字段 `/ok` probe，并公开 `retry_api_server` / `get_api_server_status` 的安全 DTO。`src-tauri/src/workspace/` 只在 Rust 侧调原生 folder picker；选中后它以 Tauri internal principal 调用一次 folder-intent HTTP route，WebView 仅能收到安全 intent summary，不能得到 `PathBuf`、token 或 API endpoint。`build.rs` 与 `capabilities/default.json` 仅给 `main` window 五个 app commands：Agent retry/status、API retry/status 和 `pick_workspace_folder`；没有 dialog JS open、filesystem、HTTP、shell 或 general process permission。

Frontend 已通过 `features/workspaces/` 的 public client 接入 Workspace catalog，通过 `features/workspaces/components/workspace-*` 提供 managed/linked create、native picker、relink、selection 与 empty-Thread preflight；Workspace picker 使用 Base UI Combobox，只有“新建项目”入口，项目顺序保持 catalog 原序，选中项在原位高亮，超出固定高度时列表滚动。dialog 以零或一个安全 folder intent 决定默认位置的 managed create 或 linked create，managed create 需要名称，linked create 使用所选文件夹的安全 display name，relink 不创建新 Workspace；不可用 managed Workspace 的 relink 会在保留 Workspace identity 的前提下迁移为 linked binding。`WorkspacePreflightBar` 只作为初始空 Thread 的 Composer footer 注入：白色 Composer 在上，项目栏作为稍后移的低强调承托层在下，只显示项目选择、类型和紧凑恢复操作；不可发送原因由 Send 的可访问说明承载。对话开始后移除该 footer。`use-workspace-selection.ts` 只保存 Workspace/binding identity，不保存 message、checkpoint 或 raw path。`app-sidebar.tsx` 将官方 assistant-ui Thread store 投影为按 Workspace 分组的树，仍由官方 Thread List primitive 负责选择、分页和归档。

## Phase 2 Thread 与 Phase 3 运行边界

`features/chat/threads/thread-list-adapter.ts` 创建或验证 Thread 时要求不可变的 `workspace_id` 与 `workspace_binding_version` metadata；stable retry 先重新读取远端 metadata 和 API runtime binding，验证一致后才绑定当前 Workspace。UI principal 不能重指派 Workspace，message、checkpoint、title 与 archive 继续由 Agent Server 拥有。

Thread List 的标题与正文状态分别由 LangGraph thread metadata 和 checkpoint 提供。页面级加载协调器等待历史与必要的审批、结束回执读取；有效空 Thread 正常显示空态，不根据标题推断消息丢失。已访问 Thread 复用官方 Runtime；重试优先使用官方控制器原位 hydration，保留草稿和附件，不重发运行或审批。Frontend 不从列表中的缓存 `values` 拼接对话，也不覆盖 Agent Server 状态。现有开发态 in-memory 持久化仍不能提供生产级 durability。

聊天界面展示当前对话路径。已发送的用户消息可以编辑并重新提交，编辑栏提供「取消」和「发送」。Desktop 不提供历史分支读取、计数或切换。编辑沿用官方 Runtime 的检查点提交，仅改变对话后续运行，已执行的外部工程操作仍以工程软件中的实际状态为准。

本 app lifetime 内的五类 token 只存在于相应内存/受控 child environment：API public token（Frontend Workspace API）、Tauri internal token（native folder intent）、API agent token（Agent → api-server sync）、Agent UI token（Frontend → Agent Thread/control）和 Agent runtime token（Tauri startup reconcile）。它们的值不进入日志、配置或文档；只有 API public 与 Agent UI token 可经受控 connection DTO 到达 WebView，raw workspace path 只在 Rust/API internal boundary 内流动。

`use-workspace-execution-readiness.ts` 在 Workspace 与 immutable Thread metadata 一致后，通过认证 Agent control API 查询当前 Thread 的安全 readiness；响应只覆盖 binding、该 Thread 的 busy/conflict/apply recovery 等可行动状态。纯对话不等待 E2B readiness，E2B credential/provider/Template 只在首次文件或 shell tool 调用时由 Agent 判断。production client 不读取 Playwright fixture marker。Agent Server 内部负责 Thread task、snapshot/overlay、profile-bound offline 或 online E2B 及 ChangeSet；Frontend 不接收 canonical path、blob key、lease、sandbox ID 或 runtime credential。Composer 不显示沙箱创建、关闭、恢复或清理入口；需要用户决定的同 Thread 文件冲突仍使用现有导出/恢复操作。2026-09-11 的真实 Tauri WebView 已验证：一次人工 native picker 后可连续完成两次 Workspace 文件写回，Workspace footer 只在初始空 Thread 出现，已有对话不残留 warning、shadow 或 selector；新的 Thread-scoped lifecycle 尚无真实 Tauri 验收，完整证据见 `tests/e2e/workspace-execution-tauri-checklist.md`。

## assistant-ui 与产品区域

`src/features/chat/MyAssistant.tsx` 是唯一创建 LangGraph `useStreamRuntime` 和官方 `AssistantRuntimeProvider` 的应用边界。文件中的 `MyAssistantProvider` 按 `apiUrl + assistantId` memoize `RemoteThreadListAdapter`，将同一个 runtime 提供给全局侧边栏和对话区域；`MyAssistant` 只渲染官方 `components/assistant-ui/elements/thread.aui.tsx`。`src/features/chat/threads/thread-list-adapter.ts` 只是 assistant-ui 官方 `RemoteThreadListAdapter` extension point 的 LangGraph SDK 映射，不是第二个 runtime；Agent Server 仍然拥有远程 thread/checkpoint 权威状态。

adapter 只将 LangGraph `metadata.title` 映射为 assistant-ui thread title，并将 `metadata.archived` 映射为 `regular`/`archived`，不改写 LangGraph `Thread.status`。`新对话…` 仅是无标题 UI fallback，不会保存到远端。新 thread 使用 assistant-ui 的自动命名操作；已加载、有消息、未运行且无标题的旧 thread 在打开时通过同一官方操作补名。已有 `metadata.title` 不覆盖，也不读取已废弃的品牌字段。

对话叶子保持：

```tsx
export function MyAssistant() {
  return <Thread />;
}
```

`src/components/app-sidebar.tsx` 使用官方 `ThreadListPrimitive.New`；`features/workspaces/components/workspace-thread-tree.tsx` 通过官方 `ThreadListPrimitive.Items` 呈现同一 Thread store 的 Workspace 分组，当前线程高亮来自 assistant-ui active state。每个 Workspace folder 的展开状态和已加载 Thread 的完整预览状态、最近 Workspace 选择与每个 remote thread 的 Composer model/reasoning 选择都是 localStorage UI 偏好，不是 Agent state；后者只保存 remote ID、model ID 与 effort，当前选择作为下一次消息的 `runConfig.custom` 发送。

`src/components/app-title-bar.tsx` 负责全局窗口标题栏 UI，`src/lib/desktop/window.ts` 提供跨组件复用的 Tauri 窗口能力；聊天 header、Task 呈现与 Workspace 组合位于 `features/chat/components/`，右侧只读子会话位于其 `sidepanel/`。`SidebarHeader`、`ChatHeader` 和 `SidePanelHeader` 使用 `h-12`；Thread 内容列最大 `50rem`，主 Composer 使用 `20rem` 理想最小宽度和 `48rem` 最大宽度，并在可用宽度不足时随对话区域安全收缩。`SidePanelProvider` 拥有按连接／Thread 隔离的选中 Task 和视图偏好，只把开关偏好持久化；它不复制权威 Agent 状态。宽窗使用可调整面板，窄窗使用 Sheet；选中子会话通过既有 Task 呈现读取，只读内容不提供发送或审批入口。此侧栏不代表通用产物编辑或持久化能力。

## 验证边界

Jest 覆盖 Root Layout、nested layouts/pages、global/chat leaves、主题、lifecycle client/hook、Workspace catalog/selection/preflight、execution readiness/recovery、AppSidebar、RemoteThreadListAdapter 和 `MyAssistantProvider` 的单一 runtime composition；browser lifecycle tests 覆盖严格 loopback URL、`/ok`、assistant query、三秒超时、错误 responder、retry、Tauri 优先级与错误类别。Rust tests 覆盖 retry、并发 in-flight、API-then-Agent setup、runtime reconcile、token/path redaction、picker cancel 和退出清理。标准 Playwright 使用确定性 LangGraph fixture 验证 UI/thread 行为；browser-mode `workspace-execution.spec.ts` 以独立 api-server temporary database/data dir 和 Agent fixture 覆盖真实 HTTP snapshot/lease/ChangeSet/recovery wiring。Composer footer 的空/非空条件及最终产品写回另由 real Tauri checklist 验证。`apps/desktop/public/` 只作为可选静态资源目录，不属于当前 Phase 3 E2E 门禁。

自动化与 fixture 验证不证明通用 model 质量、真实 RFEM/Rhino 软件行为、生产 MCP tool execution 或 production installer。Approval Card/user resume 已接通，并有独立的 Phase 6 受控生命周期证据；不能据此外推任意硬杀恢复。Rhino 的确定性插件管理用例不证明真实 Tauri WebView、Yak 安装、Bridge 在 Rhino 内载入或 Grasshopper 操作；其真实系统边界以 Rhino checklist 和当前 status 为准。Workspace execution 已演进为 Thread-scoped lifecycle，当前成熟度和真实验收限制以[当前状态](../../../docs/status.md#对话级执行环境与自动生命周期部分实现)为准，历史 Phase 3/5 记录不证明新边界已完整复验。

## 内嵌任务计划

`components/assistant-ui/elements/todo-list.tsx` 在同一个文件保留工具历史所用的 `TodoList` 和 Composer 所用的 `TodoListCard`。卡片通过现有 `useStreamRuntime` 下的 `useLangChainState("todos")` 订阅当前线程的 graph state，校验官方 `content/status` 输出并将 `pending/in_progress/completed` 转为列表的 `pending/active/done`。文本与重复项序号用于 React row key，展开状态只属于当前卡片。

`thread.aui.tsx` 在普通 Composer 上方居中显示任务卡，卡片宽度为 Composer 的 90%，间距使用 `--ds-space-050`。`ThreadViewportControl` 保持箭头和等待指示器居中。卡片使用 Base UI Collapsible，默认展开，列表同时最多显示六项并可滚动。收起时单行显示当前任务或完成摘要，超出宽度时显示省略号，只有未完成任务正在运行时显示 Spinner。history hydration 期间隐藏旧值，空计划隐藏卡片，完成后仍可查看。工具活动、审批与恢复由各自的呈现 owner 负责。

## 相关文档

- [Frontend 工程规范](frontend-engineering.md)
- [Design System](design-system.md)
- [Tauri 工程规范](tauri-engineering.md)
- [仓库当前状态](../../../docs/status.md)
- [测试](../../../docs/development/testing.md)

## 插件展示资源

当前已安装制品的签名展示资源经 Agent HTTP 返回，外链使用现有系统浏览器入口。

Frontend 复用唯一插件 runtime、官方引用 adapter 和 `iconMap`，不改变工具资格或运行状态。已安装插件展示随安装更新生效，市场新版不会提前替换本机图标。旧包和坏图保留通用图标；没有截图图库或插件提示词功能。发行候选和正式市场仍分别验收。

右侧栏开闭、选择、滚动与折叠归 `SidePanelProvider`；仅开闭 boolean 使用 `chat.sidepanel-visibility.v1` 持久化。调用发现与实时会话沿用 assistant-ui 官方 [subagent discovery / scoped views](https://www.assistant-ui.com/docs/runtimes/langchain#subagent-and-subgraph-discovery)、`useMessages(stream, target)` 和原生 `part.messages`。终态会话从 Agent Server Store 读取 native messages，通过官方 converter 交给同一 `ReadonlyThreadProvider`。Run Activity 使用真实起止时间和调用身份；有限读取在 effect cleanup 后忽略迟到响应，由连接生命周期统一负责 transport 取消。

内容容器达到 56rem 使用可调 60/40 双栏，最小宽度 24/22rem；更窄使用同一详情内容的 Sheet。关闭或切换只影响展示，不提交、停止或恢复运行。文件、终端、浏览器仍不在本轮实现范围。

### 子智能体历史恢复

异步角色的任务列表和子会话通过 Agent Server 的类型化控制 API 读取。主会话、标题栏和右侧栏共用已确认的任务 ID。角色名来自定义，任务名来自本次委派。`@` 选择器使用角色定义的名称与描述；点击小眼睛或标题栏任务行打开同一只读 `ChatTranscript`。知识子任务在运行时显示已发生的工具调用及返回，完成后可拖动同一侧栏内的分隔线调整交付区高度。结论按证据编号链接到对应来源，来源按页打开固定版本原文，也可用原文位置及分块 ID 在只读阅读器中定位解析分块。阅读器仅突出该版本返回且身份一致的分块。角色审批在主会话复用现有卡片并携带对应子 Run 和 interrupt；右栏复用主聊天的只读工具状态。

子智能体的真实起止时间、终态与完整只读会话由 Agent Server 写入官方 Store 的 `task-sessions/<thread UUID>` 展示投影，按 logical run 与 tool-call ID 隔离。前端经官方 SDK 只读搜索摘要、按需读取所选会话，响应使用 Python 导出的 schema 校验，并核对 connection、Thread、当前分支 source/run 和调用身份。SDK discovery 只负责发现调用和实时 namespace，不用其重新生成的时间计算历史耗时。

主标题栏的任务列表和只读子会话使用服务端记录的子任务起止时间，复用主会话的计时格式。运行中显示「已处理」，完成后以结束时间固定显示「用时」。委派行和工具行一样只标出运行、待审批或异常等状态，成功时省略状态文字。没有可靠时间时留空，缺少终态时显示未确认。完整会话继续使用同一只读 `ChatTranscript`；运行时使用官方 scoped messages，结束后使用 Store 中保存的 native messages。运行状态仍复用 `ThreadItemLoader`，不会向子智能体提交消息或恢复执行。

### 目录查询与安装操作投影

## 联网 Composer 意图

搜索来源、网页摘录与聊天 Markdown 的 HTTP(S) 外链经同一 Desktop adapter 交由 Tauri Opener 和系统默认浏览器打开。主 WebView 只允许当前应用来源的顶层导航，并拒绝创建网页弹窗。Windows 标题栏右键使用系统窗口菜单，普通区域使用当前内容范围的「全选」，消息编辑器提供中文剪切、复制、粘贴文本和全选；应用菜单由原有组件管理。

现有 MyAssistant owner 提供模型和联网意图；主/编辑 Composer 各只有一个合并配置写入点。Base UI 分组加号菜单上方上传、下方功能开关，开关由桌面应用根 Provider 共享，现有和新建对话的下一次发送均使用同一值。应用启动默认关闭，不持久化。正在运行的请求沿用发送时冻结的值。Frontend 不持有搜索 Key，不复制 pending authority；生成 artifact 经官方转换器呈现，Markdown 禁止自动图片请求。

停止操作先经官方 SDK 查询绑定会话中唯一 running/pending Run，核对 Thread/Run 身份并等待标准取消确认，再执行官方 runtime 清理。该读取只服务当前停止意图，不保存第二份运行状态；歧义、失败、切换会话或连接后的过期响应不能触发其他 Run 的取消。按钮沿用 Composer primitive 和既有样式，未确认的停止显示安全错误，不能以界面 idle 推断服务端取消。

Composer 的上下文 Ring 由当前官方 LangChain Runtime 读取主 Agent 的 `context_usage` 及请求活动，Desktop 使用生成契约校验后呈现。Ring 位于模型选择左侧，切换选项后保留最近一次用量，随下一次正式请求更新。弹窗使用最近一次主模型调用的厂商总量和标称窗口计算已用比例，明细只显示同一次调用的输入和输出。已用量和明细以 K 为单位，使用约数符号和一位小数。非零且低于 0.1K 时显示 `<0.1K`。弹窗使用设计系统的大圆角和浮层阴影。单色条的竖线将后台压缩触发值换算到标称窗口刻度。现有活动列表中的「压缩上下文」显示可滚动、可复制的实际摘要。
