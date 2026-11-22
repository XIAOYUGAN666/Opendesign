# Desktop Frontend 工程规范

基础主题与字体由 [设计系统 Foundations](design-system-foundations.md) 及其同源生成资产维护。`pnpm run generate:design-system -- --check` 检查派生漂移，`pnpm run check:design-system -- --phase foundations` 检查来源／正文／字体接线；这些静态检查不替代浏览器与原生验证。基础层可用、共享组件可用、业务页面已迁移分别记录，页面不得另维护一份 token 值或字体栈。

## 统一线程读取

主侧栏“新对话”仅在聊天路由 `/` 且 assistant-ui 的当前 Thread 为新 Thread 时选中；切到知识库或插件页时清除其选中样式与 `aria-current`，不改变共享 Runtime 的当前 Thread。选中状态直接组合路由与官方 Thread store，不额外持久化。

页面只使用现有唯一 Runtime 内的加载协调器呈现 `loading / ready / failed`；侧栏和插件导航统一经过它。历史 hydration、结束回执及必要审批核对分别保留 owner，并行读取后才展示。隐藏内容不卸载读取逻辑；有效空线程不根据标题推断失败。只读总期限十秒，迟到结果校验 attempt/Thread 身份，失败后显式重读，不重发 run、审批或结束操作。SDK 将 state 404 当作可创建的 missing thread，因此页面还观察同一请求的安全状态元数据，将历史 Thread 的 404 送入统一失败页，不额外重复读取消息。

Windows 所有 Agent clients 复用同一连接级原生 fetch 适配器，官方 SDK 保留协议处理；浏览器开发用浏览器 fetch。离开 Thread 不停止后台运行，使用官方 Remote Thread List 默认保留已访问 Runtime 的行为，不自定义“常用”判定或 LRU。普通切换复用历史，超过 150 毫秒才显示加载页；确认前目标内容不可交互。原位重读使用官方公开 controller hydrate，保留草稿和附件，不重挂载 Runtime。原生字节传输及其权限限制见 [ADR 0017](../../../docs/architecture/adr/0017-use-scoped-native-agent-http.md)。

当前 SDK 的首次 hydration promise 不会随同 ID 重读重置。读取中切走后再次进入，页面等待目标 controller 就位，再原位修复被取消的读取；仅保存该 controller 周期的读取完成证明，不保存消息或 checkpoint。证明要求实际 state 2xx、SDK 解码完成且未出现新错误；同读取窗口的任一非 2xx 均拒绝证明，避免 SDK 特殊处理的 404 在下次切回时变为成功。controller、Thread、promise 或错误身份变化后重新核对。

最后文档复核：2026-10-07（核对 source/config/test 入口，未重新执行产品验收）

本文适用于 `apps/desktop/src/**`。Frontend 使用 Next.js App Router static export，由 Tauri 加载 `out/`；它负责用户意图、页面组合、assistant-ui presentation 与安全的 approval/resume submission，不拥有 model/tool、Agent state 或 process lifecycle。视觉、界面状态与设计稿验收由 [Design System](design-system.md) 拥有；后续工作顺序见[前端改进路线](../../../docs/roadmap.md#desktop-前端设计与工程改进)。

## 知识库管理与阅读

库内侧栏显示库名、文件数、创建日期和库级操作。「返回知识库」回到总览，四个栏目共用该导航。文件列表的「解析」显示 Business API 随文档返回的生效切分模板，点击打开该文档的模板设置。已发布修订使用其他模板时，单元格同时标明已发布模板；设置变更后须重新处理文档才能发布新结果。

`knowledge-page.tsx` 组合总览、库文档和 reader；`use-knowledge-catalog/detail/ingestions/chunks` 读取同一 KnowledgeClient。pending/error 按稳定目标 ID 管理；换 connection/库/文档后忽略旧结果，离开只 abort 读取，后台取消必须提交 cancel intent。TS/AJV 及 Native 合同由 API routers/Pydantic 生成，不保留旧确认字段。

完整原文独立于分块选择/筛选；缺 bbox 只定位页。PDF.js worker/CMaps/字体/WASM 与锁定依赖同版，由 `prepare:knowledge-assets` 和 prebuild 复制；HTML 清理后在空 sandbox/CSP 中显示，媒体只用授权响应的临时 Blob URL 并释放。Office 无合格完整派生预览时提供不可用和原件下载。分块无必填标题，现有类型/来源/图片不可变，编辑字段来自服务器。Jest/浏览器 fixture 不能代替 Windows 或在线验收。

分块行以稳定 chunk ID 保持节点身份，不能用每次发布变化的 version ID 作为 React key。读取资产仍使用当前行的 version scope。窄窗口保留双栏和主侧栏，在阅读区域内水平滚动使两侧工具栏可达；页码跟随完整来源的独立滚动，不依赖分块筛选。

## 聊天附件接线

唯一 runtime `MyAssistant.tsx` 显式注册官方 `adapters.attachments`。`use-chat-attachment-adapter.ts` 负责本地上传/封存/撤销和异步 owner 校验，草稿和消息由 assistant-ui 管理。选择器打开时捕获 Thread，切换后的结果不能误绑；粘贴使用 DOM File 和公开 Composer API，保留文本/IME。

`use-attachment-resource.ts` 使用当前 connection 鉴权读取、校验 hash、管理 Blob URL 生命周期；图片加载预览，文档先取 metadata、点击官方 File.Download 后才取原件。不把 bearer、临时 URL 或原件写入消息。现有 UserFilePart 组合官方 File/Image；主／编辑 Composer 都使用官方入口，编辑粘贴明确调用消息自己的 `aui.message().composer()`。不新增附件组件目录或消息 converter。`pnpm run check:attachment-contracts` 检查生成契约 drift。Chrome 测试不能代表 Windows WebView picker/clipboard/拖放验收，已执行项见[原生清单](../tests/e2e/chat-attachments-tauri-checklist.md)。

## Composer 引用组合与兼容边界

官方安装的 `composer-trigger-popover.aui.tsx`、`directive-text.aui.tsx`、`directive-text.tsx` 位于 `components/assistant-ui/elements/`；Lexical 直接从 `@assistant-ui/react-lexical` 导入。`thread.aui.tsx` 内调用 `unstable_useMentionAdapter({ items, includeModelContextTools: false })`，`/` 与 `@` 都使用 Directive 行为和默认 formatter。`MyAssistant.tsx` 提供 items、loading/error 与 refresh 窄 props，组件不请求 Host/Agent。主／编辑 Composer 使用公开 `submitMode`、表单 preventDefault 和 Send disabled 一致处理发送门禁，保留 runtime 的 model runConfig。

两个触发器通过官方 `matcher` 识别紧邻完整技能或插件 directive 的下一个引用，无须在胶囊后输入空格；其他位置继续遵循默认的空白边界。匹配器同时服务完整草稿与 Lexical 当前文本节点，发送文本仍由官方 formatter 序列化。连续引用的浏览器回归使用独立 TypeScript 路径配置和模拟目录，不代表真实 Host、模型或 Tauri 验收。

锁文件基线为 React package 0.15.22、react-langchain 0.0.33、Core 0.3.21、Store 0.3.15、react-lexical 0.2.15、Lexical peers 0.51.0；Core/Store 必须单实例。Jest 中实际 formatter 用 Node ESM 导出兼容 fixture；消息展示的组件测试 mock Lexical，真实输入交互由 Playwright 验证，不能把 mock 结果当作上游键盘证据。

主 Composer 的发送按钮使用官方 `ComposerPrimitive.Send` 的 `render` 扩展组合已安装 `composer.tsx` 的官方 `ComposerSend`。官方 runtime 的 `composer.canSend` 与现有业务 gate 派生其 `idle` 展示：空草稿、仅空白文字或其他不可发送状态使用官方灰色空闲态，启用时使用官方深色发送态，深色主题、图标与动效直接复用组件。实际禁用与发送仍由 `ComposerPrimitive.Send` 管理；不自定义颜色/动效，不修改共享 `inkButton`、停止按钮或官方组件 source。附件可发送性、Enter 与 IME 沿用现有官方 runtime/输入组件；真实组合回归见 `tests/e2e/composer-send-state.spec.ts`。

用户已确认保留官方 0.2.15 的复制粘贴限制：粘贴保留完整 directive 文本与 ID，但不自动恢复胶囊；未增加本地 clipboard 插件。

用户另外批准在已安装的 Popover 内补充展示滚动：官方 scope 的 `highlightedIndex/items` 变化后，对当前 `[data-highlighted]` 行调用 `scrollIntoView({ block: "nearest", inline: "nearest" })`。Items 官方包装层参与 flex 高度约束，标题固定、列表内部滚动。没有新增键盘处理或高亮状态。

官方默认 directive 格式不提供完整 Markdown code/quote/escape 保护；附件若转换为来源不明 text block，也不能宣称与用户正文完全隔离。当前 runtime 已注册附件 adapter，语音仍未注册；控件按实际 capability gate 显示，原生附件、语音与 IME 的验收必须逐项记录，见[附件清单](../tests/e2e/chat-attachments-tauri-checklist.md)。Lexical 的输入标签与官方 listbox 保留，但 0.2.15 的 ContentEditable 未透传触发菜单 active-descendant/controls，完整读屏关联仍属上游兼容缺口，不另造 Lexical 插件。

Playwright 可用 `E2E_FRONTEND_PORT` 指定独立前端端口，夹具同步扩展仅测试环境的 CORS。测试 Next 输出在 `.next/e2e`；`NEXT_DIST_DIR` 使用 Next 官方 `distDir` 避免与已运行开发服务共享锁。未设置该变量的生产构建仍使用默认 `.next` 与 `out/`；设置自定义 distDir 后，Next static export 使用该目录，隔离构建应检查该目录内的资源。

插件详情左栏按“概览 → 连接器 → 信息”分区，以标题、分隔线和间距区分。概览展示功能说明；连接器呈现 Host 的安全连接状态与既有连接设置、操作进度和错误；信息只列真实开发者、类别和版本。安装、启用、MCP 与工程连接的四格状态摘要已移除。顶部仅保留安装、启用、更新和卸载；激活及未完成安装／更新的重试留在连接器区，复用原 typed retry、安全检查和读回。只有声明凭据字段时才提供设置／更换入口，名称来自已签名字段标题；已保存且未连接时可显式验证。Rhino 无凭据时不挂载凭据表单，不调用 RFEM 的凭据验证；等待激活时提示手动启动或重启 Rhino，已连接时不显示空设置或无依据的恢复按钮。不新增账户或多连接管理能力。

插件安装与更新的进度条覆盖整次操作。桌面端将下载字节映射到总进度的前 75%，其余区间根据校验、安装与后续阶段推进。同一操作在重连或重新下载时保留已显示的总进度，阶段文字继续反映当前步骤。Agent Server 确认成功后，进度条短暂显示 100%。

## 插件工具权限

详情的「连接器」展示 MCP Server 的启用、审批、授权和工具列表。连接器可选择「自动」「每次询问」「写入询问」，单项工具可选择「自动」和「每次询问」。
在连接器上选择策略会统一设置下属工具。单项策略与连接器策略不同时，连接器下拉框显示「混合」，菜单顶部用分隔线区分该状态和可选策略。
连接器选择「写入询问」时，只读工具显示「自动」，写入工具显示「每次询问」。
调整审批与启停分别保存。当前 Thread 的连接状态通过聊天中的 `/mcp` 查看。

## 技术基线

- React 19、Next.js 16 App Router、TypeScript strict。
- `next.config.mjs` 使用 `output: "export"`，`images.unoptimized: true`；production 产物为 `out/`。
- Tailwind CSS v4、shadcn `base-nova`、Base UI、Lucide。
- Atlassian Sans／Mono 采用已验证的官方字体资产与 OFL 许可，由静态产物同源提供；来源与字形回退见 Foundations。
- assistant-ui `@assistant-ui/react`、`@assistant-ui/react-langchain` 与 LangGraph SDK。
- `next-themes` 管理 Light/Dark/System；Jest + Testing Library + jsdom 和 Playwright 负责验证。

## 当前目录骨架

以下只展示职责分组；具体路径以 source 为准，不作为完整文件清单。

```text
src/
├── app/
│   ├── layout.tsx
│   ├── globals.css
│   ├── __tests__/layout.test.tsx
│   ├── (knowledge)/knowledge/page.tsx     # `/knowledge`
│   ├── plugins/{layout,page}.tsx         # `/plugins`
│   ├── plugins/skills/page.tsx            # `/plugins/skills`
│   └── (chat)/
│       ├── layout.tsx
│       ├── __tests__/layout.test.tsx
│       ├── page.tsx
│       └── @sidepanel/
│           ├── layout.tsx
│           ├── page.tsx
│           └── __tests__/
├── components/
│   ├── MyAssistant.tsx
│   ├── api-server-provider.tsx
│   ├── app-title-bar.tsx                  # 全局标题栏 UI
│   ├── app-sidebar.tsx
│   ├── theme-provider.tsx
│   ├── mode-toggle.tsx
│   ├── assistant-ui/elements/             # assistant-ui 官方 registry
│   ├── ui/                                # shadcn 官方 registry
│   ├── chat/                             # chat/sidepanel/Workspace/approval
│   ├── knowledge/                        # catalog/detail/intake
│   └── plugins/                          # plugins/skills，与共享 Host 投影
├── hooks/
│   ├── use-attachment-src.ts
│   ├── use-copy-to-clipboard.ts
│   ├── use-mobile.ts
│   ├── use-agent-server-lifecycle.ts
│   └── use-*.ts                          # API/Workspace/Knowledge/plugin/attachment
└── lib/
    ├── utils.ts
    ├── api-server/                       # public clients 与生成契约
    ├── workspaces/                       # selection/projection/send gate
    ├── plugins/                          # typed Host/Agent clients
    ├── skills/                           # typed Host/Agent clients
    ├── desktop/
    │   └── window.ts                      # Tauri 窗口能力适配层
    └── agent-server/
        └── thread-list-adapter.ts
```

`src/app` 只用于路由和 special files。应用代码保留在同级 `components`、`hooks`、`lib`；依赖方向是 route → 外部 owner，外部 owner 不 import `@/app`。主子对话在 `components/chat` 共用展示组件，sidepanel 叶子只组合 UI owner 和 scoped adapter。测试文件就近放在 owner 的 `__tests__/`；浏览器流程只放 `tests/e2e/`。

`components/chat/permission-profile-selector.tsx` 是获准的直接 chat 产品组件：它只消费 `MyAssistantProvider` 下的 application-global authority mirror，并经 typed Desktop adapter 请求固定 control contract。它不得导入 `thread.aui.tsx`、创建 assistant-ui runtime，或把 profile/revision/grant/action/sandbox 字段加入 `runConfig`。warning acknowledgement 是 versioned presentation preference，风险视觉由 authority profile 驱动；selector 不保存 profile authority 或 generation state。Jest/typecheck/lint 覆盖 Ask/Auto mirror、conflict refresh、browser fail-closed、Full Access warning 与 persistent risk visual；2026-09-12 real Tauri WebView 进一步验证 Full warning/Cancel、online E2B、generation rotation、restart persistence 和 Full→Ask。`NEXT_PUBLIC_E2E=1` 只为 deterministic Playwright 提供不出进程的 in-memory profile fixture；普通 browser development 仍 fail closed，不会得到 profile HTTP client 或 control credential。

`components/knowledge` 拥有静态 `/knowledge` 的 catalog/detail/intake presentation；`lib/api-server/knowledge-contract.ts` 对 public DTO 做 closed-key runtime validation，`KnowledgeClient` 只开放固定 public routes，hooks 以 abort/generation 处理 stale response，并按 server stage 在页面可见时轮询。文件入口只调用 Tauri `pick_knowledge_files`，URL 入口只接受单个公开 HTTPS 意图；两者都在操作前持续披露 MinerU、OpenAI、OpenRouter 与本机 Qdrant/artifact 边界。Frontend 不接收路径、provider body、artifact key、token、Qdrant client 或权威 job state，也不实现拖放。

## App Router 与 Client Component

- `src/app/layout.tsx` 是唯一 Root Layout，提供 metadata、`html`/`body`、global CSS、`ThemeProvider`、TitleBar、`MyAssistantProvider` 和 `SidebarProvider`；`AppSidebar` 固定在 TitleBar 下方。
- `(chat)/layout.tsx` 使用 `children` 与 `@sidepanel`；空 Thread 隐藏右栏，内容容器达到 56rem 时使用 60/40 双栏、24/22rem 最小宽度，否则使用同一详情 Sheet。
- `(chat)/layout.tsx` 直接提供主区域的 header/viewport，并将 `(chat)/page.tsx` 作为隐式 children slot；`@sidepanel/layout.tsx` 提供右侧区域的 header/viewport。`ChatHeader` 复用官方 active thread state 并提供唯一任务选择入口；`SidePanelHeader` 只提供标题、只读标记和关闭。正文都组合 `ChatTranscript`，Thread 列最大宽 50rem，主 Composer 最大宽 48rem。
- 默认使用 Server Component。需要 React hooks、browser/Tauri API、`next-themes` 或 assistant-ui runtime 的最小文件才添加 `"use client"`。
- static export 不使用依赖 Next Node server 的服务器文件约定，也不运行 `next start`。

## 插件长任务与页面导航

`PluginRuntimeProvider` 使用 Agent 管理客户端提交安装、更新、卸载和配置。操作使用服务端 operation ID。详情在现有布局呈现阶段进度、候选项以及错误或重试。切页时保留服务端操作。启用回执立即更新 UI，由后台读回核对。

## 字体与排版边界

Tailwind 的扫描范围在 `src/app/globals.css` 通过官方 `source("../")` 显式限定为 `src`，唯一额外登记为 `tests/native` 的原生验收入口。不得依赖启动命令的当前目录自动扫描整个项目：临时构建目录、录屏／截图记录、生成文件和缓存可能包含被误识别的 class，进而生成非法 CSS。新增源码入口若位于这些范围外，应明确登记实际源码路径，不能把扫描根扩大到仓库或输出目录。该范围不限制 CSS 的正常 `@import` 或官方插件加载。

`src/styles/fonts.css` 声明已验证的同源字体资产，`foundations.generated.css` 提供官方字体角色；Root Layout 通过唯一 `globals.css` 入口加载。Tailwind `font-sans`、`font-heading`、`font-mono` 映射同一 Foundation，不在 page、component 或测试中另建字体加载器。 语义排版 utility 与类名合并的契约见 [Foundations Typography](design-system-foundations.md#typography)：升级 Tailwind／tailwind-merge 或增加角色时，必须保留字号角色、颜色及显式字重的组合，运行 `src/lib/__tests__/utils.test.ts` 和真实计算样式回归。

产品自有 UI 按 [Design System Typography](design-system.md#typography) 选择语义角色。共享 shadcn source 按 [Components](design-system-components.md) 消费 [Foundations](design-system-foundations.md)；保留 Base UI 的公开 API 和交互语义。assistant-ui 在公开样式入口映射共同角色，Markdown map 继续拥有 rich-text heading、paragraph、list、inline code 与 code block；必要比例在采用清单逐项说明，不改 Runtime、滚动和消息机制。

不得新增 `tailwind.config`、Google Fonts `<link>`、远程字体 `@import`、`@next/font`、`@fontsource` 或手写 fallback metrics。冻结字体资产由 `public/fonts/atlassian` 发布到同源 `/fonts/atlassian/`；正常构建不下载远程字体，更新时核验官方来源、二进制摘要与许可。

## Runtime、生命周期与错误

```tsx
function RootLayoutShell() {
  return (
    <MyAssistantProvider>
      <SidebarProvider>
        <AppSidebar />
        <SidebarInset>{children}</SidebarInset>
      </SidebarProvider>
    </MyAssistantProvider>
  );
}
```

`components/MyAssistant.tsx` 统一拥有 runtime composition：`MyAssistantProvider` 使用 Tauri 校验后的 lifecycle connection，只在 ready 状态创建一个带 `RemoteThreadListAdapter` 的官方 `useStreamRuntime`，并把同一个 `AssistantRuntimeProvider` 提供给 `AppSidebar` 和对话页。它还在该唯一 runtime 内持有 Composer 的静态 model/reasoning 选择：新 thread 默认 `deepseek:deepseek-flash` / `high`，可选 DeepSeek V4 Pro、GPT-6 Luna 与 GPT-6.1 Terra；获得 `remoteId` 后仅以 remote ID 将选择保存到版本化 localStorage；选择通过 Composer `runConfig.custom` 提交为 `model` 和 `reasoning_effort`。主 Composer 在 Thread 本地 registry source 内直接采用 assistant-ui 官方 `ComposerPrimitive` Runtime composition，并在 Send/Stop 左侧组合官方 ModelSelector 与本地 `@lobehub/icons` ModelIcon；draft、send、cancel 与 running state 仍由同一 provider 持有。`lib/agent-server/thread-list-adapter.ts` 实现 assistant-ui 官方 remote thread list extension point 与 LangGraph SDK 的 typed 映射，不创建 runtime。

模型菜单底部保留分割线，以图标、“思考强度”、当前英文强度和展开箭头组成单行入口。悬停或点击入口打开独立的单选菜单，选中项显示勾选。进入强度入口或子菜单时清除模型列表的旧导航高亮；模型行、强度入口与强度选项统一使用 neutral hovered 背景，实际选中项由勾选标识。菜单优先在入口右侧展开，右侧空间不足时翻转到左侧；两侧均不足时允许垂直避让，并沿对齐轴调整以保持可见，遵循 [ADS Popup placement](https://atlassian.design/components/popup/usage)。定位使用共享 DropdownMenu 转交给 Base UI Positioner 的 typed `collisionAvoidance`，支持键盘选择和 Escape 返回。展示与选项来自 `model-selector.tsx` 的既有 context，不增加模型选择或持久化 owner。

`ConversationMapAui` 是同一 Thread viewport 的可选 presentation rail：它作为 `ThreadPrimitive.Viewport` 的直接子节点，在实际 Thread 容器达到 Tailwind `@4xl`（56rem）时显示于左侧 gutter。它只读取现有 assistant-ui runtime 的 messages 和 viewport，不创建 Thread、scroll 或状态 owner。

`TypingIndicator` 使用同一 assistant-ui runtime 的 `thread.isRunning` 与最新 message parts：仅在 run 已开始且最新 assistant message 还没有 content 时，显示在 Composer 正上方的 viewport footer control slot；首个 content 到达后立即消失，并把该位置还给 `ThreadPrimitive.ScrollToBottom`。它不创建第二份 loading state。

`MyAssistant.tsx` 在原 Thread 插槽中装配唯一根过程、通用原生任务和可选来源 renderer。
官方组件保持在 `components/assistant-ui/elements/`，来源与版本记录见
[设计记录](../../../docs/superpowers/specs/2026-10-09-official-assistant-ui-run-activity-design.md)。
`chat/run-activity-presentation.tsx` 负责后端根标记到原消息作用域的只读投影和局部折叠选择；
`chat/task-presentation.tsx` 只消费官方 parts/messages/tasks，不读取知识业务或补查 Business API；
`chat/source-presentation.tsx` 是可卸下的业务内容增强，移除后 Task Card / TaskTray 仍展示任务。

依赖从应用装配指向通用组合／可选业务内容，再指向官方组件和公开 runtime API；Thread 不反向
导入 chat 或 MyAssistant。一个职责只有一个 owner，单消费者 helper 就近放置，不加转发 wrapper、
任务状态副本、私有 converter 或来源总线。原始 part 只渲染一次；子会话与正式返回是不同来源，
允许在官方布局分别保留，不按相似文字隐藏结果。审批动作由独立 owner 提交，正常根详情不强套
只读 provider；旧运行的准入由后端 metadata/version guard 最终判定，前端只做失败关闭的 UI 镜像。

当前 Thread 的 `RunActivityFactsProvider` 只从官方 Runtime 派生一次运行记录、来源归属和消息索引，供根消息与页脚共用；它不持有第二份消息或任务状态。派生结果按当前 Thread、消息与 UI 事实引用更新，保留分支和来源校验。Thread components 与 segment scope 保持稳定引用；普通消息使用稳定、无编辑参数的官方 children factory，只有编辑 Composer 订阅编辑门禁与引用候选，减少权限、项目读取和 Composer 更新引起的无关呈现。加载期限、核对和失败规则不因此改变。性能验收必须分别记录真实 Tauri 的历史、END、项目就绪、审批读取和绘制，简化传输 fixture 的成绩不能代替完整产品切回结果。

运行区由 `RootUserMessage` 复用官方 UserMessage，通过 `thread.aui.tsx` 的窄 UserMessage component override 固定在原用户消息下方；官方 Runtime 仍是消息、运行和取消状态的 owner。发送后、服务端 summary 到达前显示闪动的“正在思考”；计时从服务端 `startedAt` 开始，避免切换时钟造成归零。summary 的 `userMessageId` 决定归属，当前轮未分类内容只从原消息作用域派生，不新建消息或复制 transcript；新一轮开始不能使上一轮的未确认记录重新运行。运行和等待审批时过程保持展开；当前最新、尚未分类且含文本但没有工具调用的来源可以作为暂时展示的流式回答，正文开始输出时折叠过程，继续接收后续文本。若同一来源随后出现工具调用或被分类为过程，则重新归入展开的过程。结束记录尚未到达时，界面保留最后一次计时或使用官方 Runtime 观察到的流结束时间；没有可用时间的历史记录显示破折号，不伪造用时或改变服务端终态。用户重开选择只属于展示。审批使用输入框位置的现有 ApprovalCard，自动 reviewer 没有 Desktop 呈现组件。

验证入口是 `run-activity-presentation.test.tsx`、`task-presentation.test.tsx`、
`source-presentation.test.tsx` 与装配／审批／Thread 测试。Browser、Tauri 和真实 Provider 证据分别报告。

## Plugin management

`/plugins` 与 `/plugins/skills` 共享插件导航。官方包可提供 Skills、MCP 或组合能力。本机软件设置和授权留在插件详情；复用现有配置弹窗和确认界面。

## Workspace domain composition

`components/chat/workspace-picker.tsx`、`create-workspace-dialog.tsx`、`workspace-preflight-bar.tsx`、`workspace-recovery-action.tsx` 与 `workspace-thread-tree.tsx` 是 Frontend 产品域组合，可以直接依赖 `hooks/`、`lib/workspaces/`、`lib/desktop/workspace.ts` 和同一 assistant-ui runtime。它们负责 Workspace catalog、managed/linked create、native picker intent、relink、new-Thread selection、Send preflight 和 sidebar projection；不能持久化 raw path、复制 Thread/message state 或创建第二个 runtime。完整路径仅按架构允许的 `get_workspace_display` IPC 在项目悬浮卡片内存中展示，不扩展至普通目录 DTO、URL 或 storage。`WorkspacePicker` 使用受控 Base UI Combobox：弹层内提供搜索，项目列表保持 catalog 原顺序，选中项只在原位高亮并显示勾选；不可用但仍列出的项目可被选中以进入恢复操作，Send 继续由 gate 阻止；列表具有固定最大高度和滚动能力，“新建项目”固定在滚动区外。选择、outside press 与 Escape 会关闭弹层，不使用定时关闭。`CreateWorkspaceDialog` 在提交前选择零或一个 folder intent：零个走默认位置的 managed create（需要项目名称），一个走 linked create（使用所选文件夹的安全 display name，不再要求另填项目名称），不存在多文件夹模型；relink 始终携带既有 Workspace identity 与新 intent。项目删除只设置 `isListed=false`；会话删除、归档及运行状态是独立的 Agent-owned 语义。

`components/assistant-ui/elements/` 仍只保留 generic assistant-ui presentation。Workspace-specific semantics 不写入官方元素；`thread.aui.tsx` 只接收安全的 disabled reason 和可选 Composer footer，footer 是初始空 Thread 中白色 Composer 下方的独立承托层，`WorkspacePreflightBar` 只显示项目选择、类型和紧凑的 Thread 冲突/恢复操作；不可操作 gate 的文字原因保留给 Send 的无障碍说明，对话开始后整个 footer 不再渲染。`useWorkspaceExecutionReadiness` 将当前 assistant-ui Thread ID 纳入请求和缓存键；普通对话不受远端 E2B 是否已启动或回收影响，只有服务端返回的 Workspace/binding/当前 Thread workspace 冲突状态参与 Send gate。Frontend 不管理沙箱或展示生命周期提示。

Todo 展示直接消费同一 runtime 的 `useLangChainState("todos")`。`todo-list.tsx` 内的 `TodoListCard` 校验并派生展示数据，与官方 `TodoList` 同文件。卡片在 Composer 上方居中，复用 shadcn/Base UI Collapsible。展开时最多可见六项，短窗口内进一步限制高度，超出范围的任务可在列表中滚动。收起的摘要和展开的任务标题均单行省略，鼠标悬停超长标题 450 ms 后以 40 px/s 滑至末尾，移开后复位。减少动态效果时直接显示末尾。重新展开时将当前任务滚入视野，Escape 收起时将焦点还给触发器。`ThreadViewportControl` 保持箭头和等待指示器居中。

## 分类 Tool UI 的目录与注册

应用工具 renderer 统一位于 `src/components/assistant-ui/elements/tool-ui/`，文件按类别使用 `-tool-ui.tsx` 后缀；共享 frame/context/presentation 与 toolkit 位于同目录。官方 TerminalBlock、CodeDiff、SyntaxHighlighter 及 ToolFallback/ToolGroup parts 保持 `elements/` 原名。基础官方文件不能反向导入产品分类 renderer。

在唯一 `MyAssistantProvider` 用普通官方 toolkit 注册 render-only backend 条目，同类工具共享组件；动态 MCP 使用 `MCPToolUI`，通用 Fallback 保留。标题、图标、摘要从公开消息和经过校验的展示注释派生，不复制 Agent 状态、不注册前端 execute 或重复参数 schema。新增应用代码接受 lint/format 检查。循环依赖检查覆盖应用内路径，不预计算第三方语法包的 SCC，保留无深度上限的应用循环检测。

## 官方 source 规则

`components/ui/`、`components/assistant-ui/elements/` 与其 hooks 是官方生成 source，保留官方路径、文件名、大小写和 package-compatible 内容。新增组件先阅读官方文档，执行 `pnpm exec shadcn info --json`、对应 registry `view`/`--dry-run`，再生成；产品布局和 Workspace 语义写在相邻 `components/chat/workspace-*` owner，不复制官方 Thread。已确认的局部组合包括主 Composer 的官方 `ComposerPrimitive` Runtime 示例、Tool Timeline 的稳定 id/step renderer seam，以及底部 Todo 控件：官方 Thread 没有对应的 Composer/底部控件 slot，因此只修改本地 `thread.aui.tsx` 的对应区域；按产品文件合并要求，Todo 内嵌卡与官方列表同放 `todo-list.tsx`。这些组合不新增私有 slot、权威 state 或 runtime adapter；更新 registry 时须保留这些局部组合。

## 官方技能的适用边界

本节从当前会话的 Vercel React Best Practices、Build Web Apps 的 React、shadcn、设计与测试技能提炼项目规则，不维护上游完整 API 手册。实施版本敏感变更时重新读取对应 skill、锁文件及已安装 Next 的 `node_modules/next/dist/docs/`，再核对官方文档。插件指导不改变仓库的 runtime owner。

| 指导                    | OpenDesign 的应用方式                                             | 边界                                                                        |
| ----------------------- | ----------------------------------------------------------------- | --------------------------------------------------------------------------- |
| Vercel React 性能优先级 | 先查串行等待与包体，再查重复请求、订阅范围和渲染                  | 不引入 Next server runtime、Vercel 云服务或新的聊天 transport               |
| Build Web Apps 设计流程 | 完整屏幕和重要状态 → tokens/组件清单 → 实现 → 截图比对            | 使用现有 Next、shadcn/Base UI 与 assistant-ui；演示数据只作有标记的 fixture |
| Build Web Apps shadcn   | 先检查已安装组件与官方 composition，复用 variants/semantic tokens | 不重置 preset，不批量覆盖已接受的 registry seams                            |
| Build Web Apps 测试流程 | 页面身份、非空内容、console、截图与实际交互形成证据               | Browser 适合探索；仓库 Playwright 门禁与真实 Tauri 验收仍须执行             |

静态导出中的 Server Component 在构建期执行，只适合静态 composition，不可从构建环境读取用户项目、凭据或本机运行状态。实时数据仍走现有 typed IPC、public API client 与 LangGraph SDK。上游 SWR、缓存和服务端优化示例是选项，不能据此增加第二份消息、审批或 Host store；目前没有为本规划新增依赖。

## 组件与状态设计

### 组件职责与复用

页面只组合产品组件；产品组件将用户动作交给 owning hook/client。拆分依据是独立职责和测试边界，不按文件行数建立新的壳层，也不复制已有 runtime/provider。

- 产品通用控件先复用 `components/ui/` 的 Button、Field、InputGroup、Empty、Alert、Progress、Skeleton 等已安装组件；使用现有 variants，`className` 主要控制布局。
- Base UI 自定义触发器使用当前组件支持的 `render` composition，不直接套用另一种 primitive 的 prop。Dialog 必须有 Title；Field 的标签、描述、错误与 input 关联。
- 原生 `button`、Link、label、table 保留语义；图标按钮有可访问名称，decorative 图标不重复朗读。
- 业务语义留在 `components/chat/`、`components/knowledge/`、`components/plugins/`。官方生成源的窄例外仍以“官方 source 规则”一节为准。
- 不为视觉统一重写官方 Markdown、Lexical 或 Thread；新增样式优先修改产品组合或现有 semantic token owner。

### 状态归属

| 状态                                   | 权威 owner                                          | Frontend 处理                                          |
| -------------------------------------- | --------------------------------------------------- | ------------------------------------------------------ |
| Thread/message/draft/run               | Agent Server 与官方 assistant-ui runtime 的既有职责 | 窄订阅、官方操作和安全展示                             |
| Workspace/Knowledge                    | API                                                 | 投影已验证 response；mutation 后按 owner contract 刷新 |
| 插件安装、字节进度、operation revision | Tauri Host                                          | 唯一 PluginRuntimeProvider，丢弃旧 operation/乱序结果  |
| 权限、interrupt、审批执行结果          | Agent                                               | 显示 authority snapshot，经官方 resume 提交            |
| 主题                                   | next-themes                                         | 消费现有 provider                                      |
| Dialog、disclosure、草稿字段等呈现     | 最近组件或已有 UI owner                             | 局部 state；不写回业务事实                             |
| 允许恢复的 UI 偏好                     | 已有 versioned preference owner                     | 只保存安全 ID/选择，解析失败回默认值                   |

派生值尽量在 render 或窄 selector 中计算；不要用 Effect 将 props、消息或服务端快照同步到第二个 state。Effect 用于外部订阅、连接与资源生命周期，必须 cleanup。用户点击引起的 mutation 放在事件处理路径，禁止由 mount/refresh 隐式发起工程操作。

普通低风险展示可以采用有回滚的乐观更新；权限变更、审批、安装完成、文件写回及工程操作成功必须等待权威确认。按钮请求已受理与操作完成分别展示；重试提交由 owner 的 contract 约束，不能自动重放可能产生副作用的动作。

### 输入与异步一致性

- 普通表单采用关联 label、字段内错误、首个错误焦点与可重试提交；发送、审批和不可用能力必须服从业务 gate，不能用“所有提交始终可用”的通用规则覆盖。
- Composer 的 Enter/Shift+Enter、mention 键盘与中文 IME 使用当前官方实现；普通 textarea 的键位不能机械施加到 Composer。主输入和编辑输入分别验证，粘贴保留文本，composition 中不得误发送。
- 查询 key 与响应校验涵盖适用的 connection/Thread/Workspace/binding identity；使用现有 abort/generation/revision 丢弃迟到响应。A 切到 B 后，A 的结果不得覆盖 B。
- cleanup 覆盖 event listener、timer、AbortController 与 Blob URL；不能因为页面卸载取消由 Host/Agent 持有的长任务。
- URL 只保存已允许的导航状态，例如 `/knowledge?base=<uuid>`；消息、token、路径、审批决定和运行快照不进入 URL。页面切换、刷新与返回的预期分别验收。
- 旧连接的 callback 和 memoized client 不能继续使用旧授权；现有 client identity 的稳定性应涵盖 credential 变化，同时避免无意义对象变化重建 runtime。

## 性能改进顺序

配置表单区分首次读取的 revision 与本 scope 已稳定读回的 revision。自身保存／验证完成后的父级刷新或迟到确认不得重挂表单并丢失成功提示；只有同一 client/package/generation 的权威读回能推进确认值。外部更高 revision 仍清除旧草稿并重新读取，CAS 始终使用实际配置读回的 revision。

插件浏览器 fixture 已验证安装缺 Key／软件、一次配置引导、三档权限、冲突与取消，以及四视口三主题的 Dialog。离线目录保留、busy 解除和同名内置 Skill 均为合成状态，不证明 Host 签名缓存、真实任务结束或本机独立导入；真实任务结束另有生产 Agent／官方 Runtime 证据，原生与工程验收仍须独立完成。

以下是审查与后续验收标准，不表示当前已完成测量或优化。

1. **记录基线。** 使用 production static build，在固定 Windows/浏览器版本、视口和数据集测量。分别记录前端首屏、Agent/API ready、页面切换、Composer 输入、长对话滚动；服务启动和模型首 token 耗时不混为 UI 渲染耗时。
2. **减少串行等待。** 有共同前提的独立只读请求在前提完成后并行；有顺序、副作用或事务依赖的操作保持顺序。单个失败不应遮蔽其余可用区域，复用现有错误 owner。
3. **检查加载体积。** 查看各 route 实际加载的 JavaScript、字体和图片；只对测得昂贵、首次不需要的 detail/preview 考虑 `next/dynamic`。使用静态可分析 import 路径，不整体延迟唯一 runtime/provider，也不为了优化绕过 package 的公开 exports。
4. **缩小订阅范围。** sidebar、Composer、工具活动只订阅需要的官方 runtime slice，避免每个 token 触发整个 shell 更新。稳定 client/adapter/context identity，清理重复 listener/polling；不新增平行查询 store。
5. **保持输入与滚动顺畅。** 不在每次击键进行昂贵 parse/sort/storage write；只有 profiling 发现成本后才加 memo/deferred rendering。非紧急展示可以延迟，审批与安全 gate 必须立即反映。
6. **处理大内容。** 先用已有分页、固定高度和内部滚动；对 50/200 项列表、长 Markdown、工具步骤测量 DOM 与滚动成本，再评估虚拟化。官方引用菜单超过 50 项尚未虚拟化；修改前必须验证 active-descendant、键盘高亮、滚动与 variable height，不能只以数量阈值强改 registry。
7. **约束布局与资源。** CSS flex/grid、`min-w-0`、明确媒体尺寸优先；DOM read/write 分批执行。字体继续使用唯一 Next font owner，附件继续按现有按需读取和 Blob 生命周期处理，不额外手写 preload/CDN 字体。

性能报告记录 commit、数据规模、设备/视口、构建方式、测量工具、优化前后和限制。本轮未设定“所有接口 500 ms 完成”等承诺；长任务展示真实阶段，不伪造进度。量化预算应基于可重复基线和具体用户问题确定，微优化排在请求、体积和重渲染之后。

## 外部参考与维护

- [Vercel React Best Practices](https://vercel.com/blog/introducing-react-best-practices)：优化优先级。
- [React：You Might Not Need an Effect](https://react.dev/learn/you-might-not-need-an-effect)：派生数据与用户事件。
- [Next static exports](https://nextjs.org/docs/app/guides/static-exports) 与 [lazy loading](https://nextjs.org/docs/app/guides/lazy-loading)：静态构建和客户端加载边界；实施以安装版本为准。
- [shadcn theming](https://ui.shadcn.com/docs/theming) 与 [assistant-ui 官方文档索引](https://www.assistant-ui.com/llms.txt)：当前组件与 runtime API。
- [Vercel Web Interface Guidelines](https://github.com/vercel-labs/web-interface-guidelines)：交互参考；本产品具体视觉和可访问性规则由 [Design System](design-system.md) 拥有。

只保留经过项目边界筛选的稳定规则。上游示例、招聘文案、特定平台品牌格式和完整 skill 清单不复制进 AGENTS；上游更新不自动证明本仓库已经同步。

## 验证

```powershell
cd apps\desktop
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

Prettier 的唯一配置入口是 Desktop 根 `.prettierrc.json`；保留当前平台换行及 Markdown 人工断行，格式检查不因 Git 的 Windows CRLF 检出而要求重写全仓。生成／官方 registry source 的排除范围继续由 `.prettierignore` 声明。

会话树以服务端创建时间倒序展示；官方 Runtime 新建项在 `initialize()` 返回 ID 后、`fetch/list` 带回创建时间前，保留 Runtime 的新项优先顺序。不得用时间 0 将新会话挤出分页预览，也不为修复排序复制会话状态或清空历史。

`next build` 必须生成 `out/index.html`、`out/_next/` 与本地 `.woff2`，且 `out/` 不得包含 Google Fonts 运行时 URL。Jest/fixture E2E 可验证 typed plugin client 与 RFEM/Rhino detail presentation；deterministic E2E 不证明真实 Tauri WebView、Credential Manager、Yak、Rhino/Grasshopper calls 或生产 release。Rhino live 状态以 [真实系统 checklist](../tests/e2e/rhino-plugin-tauri-checklist.md) 为准。

### 权限设置与审批契约

运行活动按可见过程文字划分工具组。连续工具和思考可以跨来源消息进入同一个组，仍从各自的原消息作用域渲染。组内计数只包括工具调用。独立呈现的工具界面和子任务继续使用各自的 renderer。工具组、单项工具和思考的展开层级由竖线标明；运行中的工具组和工具用转圈标识，运行区原有标题、计时和横向分隔线沿用现有实现。失败工具的详情只显示失败原因。

待审批的命令在原工具组中展开安全命令预览，工具结果随运行时返回后显示。原位预览只使用已验证 interrupt 的展示字段。输入框位置的审批卡分别显示工具种类、动作说明、原因和可用的执行详情；按钮始终位于卡片底部。授权选项保持服务端声明的范围。

工具失败详情使用现有 `ToolFallbackError`。React LangChain runtime 传递同一次调用的错误状态与 artifact。前端校验 Agent Server 导出的错误契约，再以纯文本显示保留的错误原文和换行。执行结果未知使用独立提示，缺少错误 artifact 时沿已有工具结果和运行状态展示路径。


权限选择器修改新运行的默认策略，已运行/待审批任务保留冻结权限。Hook 对首次读取、refresh 和 mutation 统一使用 request generation，保存中刷新等待同一 mutation；失败后读取权威 `{record}`，不保留全局资源恢复状态。读回成功可发送并显示保存未确认提示，读回失败提供重新读取。

审批使用官方 HITL envelope 与 `approve/reject`；Python wire 经官方 SDK 映射为 `actionRequests/reviewConfigs` 后交给 UI parser，本对话允许通过独立 `grant_requests` 请求服务端签发。安全展示和权限记录类型由 `pnpm generate:approval-contracts` 从 Agent Python/官方依赖生成；`pnpm check:approval-contracts` 检查漂移。旧应用审批协议不再解析。

审批传输失败与旧 interrupt 重放共用现有官方 checkpoint 核对路径。权威 interrupt 身份仍匹配时保留当前控件与提交失败提示；只有身份不同，或失败后官方投影已被乐观清空需要重新水合时，才通过既有 Runtime owner 重载。活动 stream、未发送草稿及未结 EndTask 阻止自动重载；读取失败保留审批，不轮询、不重发 Respond，也不增加消息或审批 Store。

插件和技能包详情的概览将现有说明按行展示为分点；插件声明的能力标签位于分点下方，网站、支持等已声明链接位于信息区。未提供的说明或链接不凭空补充。

子智能体与主会话统一使用 `ChatTranscript`。共享 `Thread` 的 `readOnly` capability 贯穿消息动作、工具审批与 Composer；`ReadonlyThreadProvider` 禁止写入仍须配合 UI capability，不能只隐藏输入框。scoped adapter 在进入只读 provider 前捕获根 stream／原生 task part，使用真实调用身份，不复制任务 registry；临时 discovery namespace 提升不改变选择键。标题组件为 `chat/chat-header.tsx`；主页面直接位于 App Router `(chat)/page.tsx`，不再嵌套额外路由组。

### 插件与技能目录呈现

插件与独立技能包共用卡片、两维筛选、分类导航和固定返回栏；技能仅有已启用/已停用两种业务状态。卡片主体与操作按钮为平级命中区，短描述也保留两行空间。安装/更新使用 Host operation 的进度与取消能力，不以定时器模拟百分比或成功。

根 PluginRuntimeProvider 继续持有唯一生命周期投影和最多 64 项的内存查询缓存。缓存绑定 client scope、来源、package、revision、digest 和资源身份，保留热快照并后台重读；安装/更新/卸载或版本变化会失效旧快照。凭据不缓存。首次内容读取使用对应布局的 shimmer skeleton，reduced-motion 关闭动画。工具分组吸顶限制在自身组内，折叠才显示数量；权限仍由 Agent contract 拥有。

菜单、Select 和 Dialog 使用已安装 shadcn/Base UI 的 Portal/Positioner。共享 overlay roles 处理 sticky、菜单、Dialog 内菜单和 Toast 的层级；Dialog 中的安全 Markdown 不执行 HTML、不加载远程图片。API Key 已配置时留空保存只重读 presence，不写入或删除旧凭据。
