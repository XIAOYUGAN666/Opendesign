# Desktop Frontend 工程规范

## 聊天附件接线

唯一 runtime `MyAssistant.tsx` 显式注册官方 `adapters.attachments`。`use-chat-attachment-adapter.ts` 负责本地上传/封存/撤销和异步 owner 校验，草稿和消息由 assistant-ui 管理。选择器打开时捕获 Thread，切换后的结果不能误绑；粘贴使用 DOM File 和公开 Composer API，保留文本/IME。

`use-attachment-resource.ts` 使用当前 connection 鉴权读取、校验 hash、管理 Blob URL 生命周期；图片加载预览，文档先取 metadata、点击官方 File.Download 后才取原件。不把 bearer、临时 URL 或原件写入消息。现有 UserFilePart 组合官方 File/Image；主／编辑 Composer 都使用官方入口，编辑粘贴明确调用消息自己的 `aui.message().composer()`。不新增附件组件目录或消息 converter。`pnpm run check:attachment-contracts` 检查生成契约 drift。Chrome 测试不能代表 Windows WebView picker/clipboard/拖放验收，已执行项见[原生清单](../tests/e2e/chat-attachments-tauri-checklist.md)。

最后核实：2026-09-14

本文适用于 `apps/desktop/src/**`。Frontend 使用 Next.js App Router static export，由 Tauri 加载 `out/`；它负责用户意图、页面组合、assistant-ui presentation 与安全的 approval/resume submission，不拥有 model/tool、Agent state 或 process lifecycle。

## Composer 引用组合与兼容边界

官方安装的 `composer-trigger-popover.aui.tsx`、`directive-text.aui.tsx`、`directive-text.tsx` 位于 `components/assistant-ui/elements/`；Lexical 直接从 `@assistant-ui/react-lexical` 导入。`thread.aui.tsx` 内调用 `unstable_useMentionAdapter({ items, includeModelContextTools: false })`，`/` 与 `@` 都使用 Directive 行为和默认 formatter。`MyAssistant.tsx` 提供 items、loading/error 与 refresh 窄 props，组件不请求 Host/Agent。主／编辑 Composer 使用公开 `submitMode`、表单 preventDefault 和 Send disabled 一致处理发送门禁，保留 runtime 的 model runConfig。

锁文件基线为 React package 0.15.22、react-langchain 0.0.33、Core 0.3.21、Store 0.3.15、react-lexical 0.2.15、Lexical peers 0.51.0；Core/Store 必须单实例。Jest 中实际 formatter 用 Node ESM 导出兼容 fixture；消息展示的组件测试 mock Lexical，真实输入交互由 Playwright 验证，不能把 mock 结果当作上游键盘证据。

用户已确认保留官方 0.2.15 的复制粘贴限制：粘贴保留完整 directive 文本与 ID，但不自动恢复胶囊；未增加本地 clipboard 插件。

用户另外批准在已安装的 Popover 内补充展示滚动：官方 scope 的 `highlightedIndex/items` 变化后，对当前 `[data-highlighted]` 行调用 `scrollIntoView({ block: "nearest", inline: "nearest" })`。Items 官方包装层参与 flex 高度约束，标题固定、列表内部滚动。没有新增键盘处理或高亮状态。

官方默认 directive 格式不提供完整 Markdown code/quote/escape 保护；附件若转换为来源不明 text block，也不能宣称与用户正文完全隔离。当前 runtime 未启用附件／语音 adapters；保留相关 UI capability gate，不宣称原生附件、语音或 IME 已验收。Lexical 的输入标签与官方 listbox 保留，但 0.2.15 的 ContentEditable 未透传触发菜单 active-descendant/controls，完整读屏关联仍属上游兼容缺口，不另造 Lexical 插件。

Playwright 可用 `E2E_FRONTEND_PORT` 指定独立前端端口，夹具同步扩展仅测试环境的 CORS。测试 Next 输出在 `.next/e2e`；`NEXT_DIST_DIR` 使用 Next 官方 `distDir` 避免与已运行开发服务共享锁。未设置该变量的生产构建仍使用默认 `.next` 与 `out/`；设置自定义 distDir 后，Next static export 使用该目录，隔离构建应检查该目录内的资源。

## 技术基线

- React 19、Next.js 16 App Router、TypeScript strict。
- `next.config.mjs` 使用 `output: "export"`，`images.unoptimized: true`；production 产物为 `out/`。
- Tailwind CSS v4、shadcn `base-nova`、Base UI、Lucide。
- `next/font/google` 在构建期获取 Noto Sans SC Variable 与 Geist Mono Variable，并由静态产物 self-host。
- assistant-ui `@assistant-ui/react`、`@assistant-ui/react-langchain` 与 LangGraph SDK。
- `next-themes` 管理 Light/Dark/System；Jest + Testing Library + jsdom 和 Playwright 负责验证。

## 最终目录

```text
src/
├── app/
│   ├── layout.tsx
│   ├── globals.css
│   ├── __tests__/layout.test.tsx
│   └── (chat)/
│       ├── layout.tsx
│       ├── __tests__/layout.test.tsx
│       ├── (conversation)/
│       │   ├── layout.tsx
│       │   ├── page.tsx
│       │   └── __tests__/
│       └── @artifact/
│           ├── layout.tsx
│           ├── page.tsx
│           └── __tests__/
├── components/
│   ├── MyAssistant.tsx
│   ├── app-title-bar.tsx                  # 全局标题栏 UI
│   ├── app-sidebar.tsx
│   ├── theme-provider.tsx
│   ├── mode-toggle.tsx
│   ├── assistant-ui/elements/             # assistant-ui 官方 registry
│   ├── ui/                                # shadcn 官方 registry
│   └── chat/{conversation,artifact}/     # `(chat)` 专属组件
├── hooks/
│   ├── use-attachment-src.ts
│   ├── use-copy-to-clipboard.ts
│   ├── use-mobile.ts
│   └── use-agent-server-lifecycle.ts
└── lib/
    ├── utils.ts
    ├── desktop/
    │   └── window.ts                      # Tauri 窗口能力适配层
    └── agent-server/
        └── thread-list-adapter.ts
```

`src/app` 只用于路由和 special files。应用代码保留在同级 `components`、`hooks`、`lib`；依赖方向是 route → 外部 owner，外部 owner 不 import `@/app`。对话与产物组件各自只在自己的目录内组合，不互相 import。测试文件就近放在 owner 的 `__tests__/`；浏览器流程只放 `tests/e2e/`。

`components/chat/permission-profile-selector.tsx` 是获准的直接 chat 产品组件：它只消费 `MyAssistantProvider` 下的 application-global authority mirror，并经 typed Desktop adapter 请求固定 control contract。它不得导入 `thread.aui.tsx`、创建 assistant-ui runtime，或把 profile/revision/grant/action/sandbox 字段加入 `runConfig`。warning acknowledgement 是 versioned presentation preference，风险视觉由 authority profile 驱动；selector 不保存 profile authority 或 generation state。Jest/typecheck/lint 覆盖 Ask/Auto mirror、conflict refresh、browser fail-closed、Full Access warning 与 persistent risk visual；2026-09-12 real Tauri WebView 进一步验证 Full warning/Cancel、online E2B、generation rotation、restart persistence 和 Full→Ask。`NEXT_PUBLIC_E2E=1` 只为 deterministic Playwright 提供不出进程的 in-memory profile fixture；普通 browser development 仍 fail closed，不会得到 profile HTTP client 或 control credential。

`components/knowledge` 拥有静态 `/knowledge` 的 catalog/detail/intake presentation；`lib/api-server/knowledge-contract.ts` 对 public DTO 做 closed-key runtime validation，`KnowledgeClient` 只开放固定 public routes，hooks 以 abort/generation 处理 stale response，并按 server stage 在页面可见时轮询。文件入口只调用 Tauri `pick_knowledge_files`，URL 入口只接受单个公开 HTTPS 意图；两者都在操作前持续披露 MinerU、OpenAI、OpenRouter 与本机 Qdrant/artifact 边界。Frontend 不接收路径、provider body、artifact key、token、Qdrant client 或权威 job state，也不实现拖放。

## App Router 与 Client Component

- `src/app/layout.tsx` 是唯一 Root Layout，提供 metadata、`html`/`body`、global CSS、`ThemeProvider`、TitleBar、`MyAssistantProvider` 和 `SidebarProvider`；`AppSidebar` 固定在 TitleBar 下方。
- `(chat)/layout.tsx` 使用隐式 `children` 与 `@artifact` named slot，直接组合 shadcn Resizable；初始空 Thread 不渲染产物 slot 或分隔条，对话区域占满可用宽度。当前 Thread 非空后，对话区域为 70% 默认、40%–80% 边界，产物区域为 30% 默认、20%–60% 边界。Route Group 不改变 `/` URL，Parallel Route 不形成 URL segment。
- `(conversation)/layout.tsx` 与 `@artifact/layout.tsx` 只拥有各自的 header/viewport；对话 Thread 内容列以 `50rem` 为最大宽度，主 Composer 以 `20rem` 为理想最小宽度、`48rem` 为最大宽度，均在可用 viewport 内居中并允许安全收缩。产物 viewport 内容使用 `18rem` 理想最小宽度与 `64rem` 最大宽度的居中容器。`ConversationHeader` 复用 assistant-ui active thread state：runtime 未就绪或当前 Thread 为空时不渲染，产生消息后再读取历史标题并通过 route layout context 切换产物 slot；page 文件拥有对应页面内容。
- 默认使用 Server Component。需要 React hooks、browser/Tauri API、`next-themes` 或 assistant-ui runtime 的最小文件才添加 `"use client"`。
- static export 不使用依赖 Next Node server 的服务器文件约定，也不运行 `next start`。

## 插件长任务与页面导航

插件安装/更新的权威状态属于 Tauri Host 的 `PluginOperationV2`。`PluginRuntimeProvider` 是唯一的前端运行时投影，负责建立一个 `PluginHostClient`、订阅 `plugin-lifecycle`/`plugin-operation`、在同一 operation ID 内按 revision 丢弃乱序事件，并在 `PluginViewV1.operationId` 存在时重新查询 operation。不同 operation ID 的 revision 独立计数；同 package 的新活动任务替换旧终态，旧任务的迟到事件不能覆盖新任务。收到有效的操作终态后，Provider 还会重新获取对应 package 的 Host 快照，避免页面同时显示“安装完成”和旧的“未安装”状态。它保存 package 级 quick-action pending，避免页面切换后 refresh、retry、start/stop、secret 或 uninstall 错误恢复为可点击。`PluginsPage`、Rhino 与 RFEM detail 只消费该 Provider，不创建页面级 client/store，也不把组件级 `busy` 当作安装事实源；表单输入、密码可见性和确认框仍可使用局部 UI state。

安装/更新通过 Host Command 立即得到 queued operation，真实下载字节和阶段由 Host event 驱动。共享 `PluginOperationProgress` 使用现有 shadcn/Base UI `Progress`、`Spinner`、`Alert`、`Badge`：下载阶段展示签名长度对应的 determinate bytes，解压/校验/发布/激活/刷新阶段传 `value={null}` 展示不确定进度，不伪造百分比；终态不自动消失。取消只有在 Host 确认后台任务退出后才显示 cancelled。浏览器 E2E client 可以模拟延迟任务与恢复，但不能证明真实 Tauri 或工程软件状态。

## 字体与排版边界

`src/app/layout.tsx` 是字体定义 owner，只在这里调用 `Noto_Sans_SC` 与 `Geist_Mono`。Root Layout 在 `<html>` 组合两个 `.variable` class 与 `antialiased`；`src/app/globals.css` 通过 Tailwind CSS v4 `@theme inline` 将它们映射为 `font-sans`、`font-heading`、`font-mono`。不要在 page、component 或测试中再次调用相同 loader。

产品自有 UI 按 [Design System Typography](design-system.md#typography) 选择语义角色。shadcn 与 assistant-ui registry source 保留官方排版，不为统一观感直接改写；assistant-ui Markdown map 继续拥有 rich-text heading、paragraph、list、inline code 与 code block 比例。

不得新增 `tailwind.config`、Google Fonts `<link>`、远程字体 `@import`、`@next/font`、`@fontsource` 或手写 fallback metrics。生产构建环境必须能在 build time 访问字体源；运行时只允许从静态产物的 `_next/static/media` 读取字体。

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

`components/MyAssistant.tsx` 统一拥有 runtime composition：`MyAssistantProvider` 使用 Tauri 校验后的 lifecycle connection，只在 ready 状态创建一个带 `RemoteThreadListAdapter` 的官方 `useStreamRuntime`，并把同一个 `AssistantRuntimeProvider` 提供给 `AppSidebar` 和对话页。它还在该唯一 runtime 内持有 Composer 的静态 model/reasoning 选择：新 thread 默认 `deepseek:deepseek-v4-flash` / `high`，获得 `remoteId` 后仅以 remote ID 将选择保存到版本化 localStorage；选择通过 Composer `runConfig.custom` 提交为 `model` 和 `reasoning_effort`。主 Composer 在 Thread 本地 registry source 内直接采用 assistant-ui 官方 `ComposerPrimitive` Runtime composition，并在 Send/Stop 左侧组合官方 ModelSelector 与本地 `@lobehub/icons` ModelIcon；draft、send、cancel 与 running state 仍由同一 provider 持有。`lib/agent-server/thread-list-adapter.ts` 实现 assistant-ui 官方 remote thread list extension point 与 LangGraph SDK 的 typed 映射，不创建 runtime。

`ConversationMapAui` 是同一 Thread viewport 的可选 presentation rail：它作为 `ThreadPrimitive.Viewport` 的直接子节点，在实际 Thread 容器达到 Tailwind `@4xl`（56rem）时显示于左侧 gutter。它只读取现有 assistant-ui runtime 的 messages 和 viewport，不创建 Thread、scroll 或状态 owner。

`TypingIndicator` 使用同一 assistant-ui runtime 的 `thread.isRunning` 与最新 message parts：仅在 run 已开始且最新 assistant message 还没有 content 时，显示在 Composer 正上方的 viewport footer control slot；首个 content 到达后立即消失，并把该位置还给 `ThreadPrimitive.ScrollToBottom`。它不创建第二份 loading state。

`WorkspaceAssistantMessage` 是 tool activity 的产品组合 owner。它使用严格、closed-key v1 parser 读取同一 runtime 的当前 `turn_activity` 与消息自身的 `ui` boundary data part：当前运行轮只用当前 state，较早已完成轮在最新 state 指向另一轮时从匹配自身 message ID 的有效 boundary 恢复完成时间；unknown、stale、malformed 或无法唯一映射的 slice 一律 fail open，继续用默认消息顺序展示全部 part。有效 activity 以稳定 tool-call id 建立 `PartByIndex`，保持原始 part 顺序，并只创建一个外层 `ToolTimeline`；已注册的 specialized tool UI 优先，只读 `WorkspaceToolCallPresentation` fallback 不含 approval callback、按钮、`addResult` 或 resume。官方 registry 的 Tool Call、Tool Timeline 与 Thinking Indicator 保持原路径；唯一接受的 registry seam 是 Timeline 可传稳定 id 和逐步 renderer。

`AssistantThinkingStatus` 只属于最后一个仍运行的 assistant message，位于内容之后、message footer/action bar 之前，处于普通文档流且不受 Timeline disclosure 影响。它与 viewport dots 可以同时可见，但只有消息内状态拥有 live-region announcement，其余重复视觉为 decorative；没有第二个计时器。完成耗时只消费 server `elapsedMs`，运行态显示只插值 `startedAt`，不得写回 runtime 或 checkpoint。

助手消息的 `MessageActions` 独立位于 `elements/message-actions.tsx`，使用官方 `ActionBarPrimitive.Copy` 连接当前消息 runtime。动作栏只包含复制，默认透明且不接收指针；悬停整条助手消息或键盘聚焦按钮时显示，生成中沿用 `hideWhenRunning`。复制成功态由 assistant-ui runtime 管理；分支导航与用户消息编辑仍由各自 primitive 提供。每条用户消息的 `ActionBarPrimitive.Edit` 放在消息右下方固定预留的操作区，按钮与消息气泡的右边缘对齐；默认透明且不接收指针，悬停该条消息或键盘聚焦时显示，显隐不会改变消息间距。

默认 assistant message 的 `text` part 直接使用官方 `MarkdownText` renderer；本地保留官方 `components` 扩展供知识库引用链接使用，不注册额外的 Streaming Text component、Text adapter、蓝色逐词流式效果或 caret。Markdown renderer 不导入可在 running 文本末尾插入呼吸黑点的 `dot.css`；等待状态由 `SessionTimeline` 的九宫格与“正在思考中...”行呈现。运行状态读取 assistant-ui message/status，不复制 stream state，也不改变 Agent Server contract。

`reasoning-panel.aui.tsx` 是 grouped reasoning 的唯一 runtime adapter，使用 `MessagePrimitive.GroupedParts` 提供的 `group.indices` 与 group status，将 reasoning parts 映射为官方 `ReasoningPanel` 的 `{ title, body }` steps。它只读取当前 assistant-ui runtime 的 message state，不创建第二个 runtime、store 或后端 metadata；Static 面板的 disclosure state 只存在于该面板实例，且不与 Composer 的 `reasoning_effort` 选择混用。

Agent/API Server 的正常启动属于 Tauri application setup 和 Tauri process lifetime。Frontend mount/refresh 只订阅 lifecycle event 并查询当前 snapshot；用户点击失败界面的“重试”时，hook 才经 typed client 调用相应 retry command。`components/app-title-bar.tsx` 只负责标题栏 UI，`lib/desktop/window.ts` 与 `lib/desktop/workspace.ts` 是跨组件复用的 Tauri 能力适配层；组件不得直接导入 Tauri Window API。Frontend 不调用 raw Tauri command、不复制 thread/run/checkpoint、也不监督 process。

已有标题的远端 Thread 若完成 hydration 后仍为空，`MyAssistant` 显示消息不可读取状态并停止该 Thread 的输入；用户重试经 assistant-ui `threads.reloadMainThread()` 重新向 Agent Server 读取。初始新对话保留官方 EmptyState。这个判断只消费官方 Thread store，不把 Thread List 中的缓存 `values` 当作消息权威源。

所有外部 response/event 必须 runtime validation。错误保留 owner/category，只向用户暴露安全 message，不泄露 secret、credential、raw command、environment、control token 或不必要 local path。

## Plugin management

`/plugins` 与 `/plugins/skills` 共享 `src/app/plugins/layout.tsx` 的静态二级导航，组件分别位于 `src/components/plugins/plugins/` 与 `src/components/plugins/skills/`。卡片的尾部 `＋／✔` 只反映 Host 安装状态，整张卡片是一个打开专属详情 Dialog 的按钮。技能详情以独立折叠“关于／文件”导航和右侧只读文件预览组成；文件读取只提交 Host 给出的 opaque file ID，不提交本机路径。Markdown 不渲染原始 HTML、图片或可点击外链。

技能 Host IPC contract 由 Rust schemars 生成，Agent activation contract 由 Pydantic OpenAPI 生成；`src/hooks/use-skill-catalog.ts` 只投影 Host 安装与 Agent 同摘要、同 revision 的同步/启用状态。本机导入 token 只存在页面内存，需预览并分别确认安装和信任；安装本身不自动启用。浏览器 E2E 的 RFEM 卡片有明显 fixture 标记，不作为 native 安装证据。

`src/components/plugins/` owns `/plugins` presentation；`src/lib/plugins/client.ts` 通过 typed Tauri IPC 提交安装、更新、卸载、配置和 lifecycle 意图，并 runtime-validate Host response。Host 的 `PluginViewV1.detail` 是由 Rust contract 生成的 discriminated union：RFEM 与 Rhino 分别进入 `dlubalRfem`、`rhino` detail owner，不用一组扁平可选字段互相污染。Rhino UI 可呈现 `activationPending`、waiting、Bridge/Provider 和 Agent attachment 的分离状态，但不启动 Rhino、不选择 Rhino file/Workspace/instance，也不调用 RhinoCommon。

`src/lib/plugins/agent-client.ts` 仅查询 Tauri 已附着 connector 对应的 Agent-owned 实际 MCP tool list；UI 不把 signed preview 冒充运行时工具，不复制 Provider schema。三项 Rhino 高风险工具初始 disabled；Frontend 的工具开关只修改 Agent preference，execution approval 与 permit gate 仍由 Agent Server 执行。Frontend errors 只通过 `plugin-error-guidance.ts` 将安全 owner category 映射成用户提示，不显示 raw local path、command、token 或 environment。

## Workspace domain composition

`components/chat/workspace-picker.tsx`、`create-workspace-dialog.tsx`、`workspace-preflight-bar.tsx`、`workspace-recovery-action.tsx` 与 `workspace-thread-tree.tsx` 是 Frontend 产品域组合，可以直接依赖 `hooks/`、`lib/workspaces/`、`lib/desktop/workspace.ts` 和同一 assistant-ui runtime。它们负责 Workspace catalog、managed/linked create、native picker intent、relink、new-Thread selection、Send preflight 和 sidebar projection；不能保存 raw path、复制 Thread/message state 或创建第二个 runtime。`WorkspacePicker` 使用受控 Base UI Combobox：弹层内提供搜索，项目列表保持 catalog 原顺序，选中项只在原位高亮并显示勾选；不可用但未归档的项目仍可被选中以进入恢复操作，Send 继续由 gate 阻止；列表具有固定最大高度和滚动能力，“新建项目”固定在滚动区外。选择、outside press 与 Escape 会关闭弹层，不使用定时关闭。`CreateWorkspaceDialog` 在提交前选择零或一个 folder intent：零个走默认位置的 managed create（需要项目名称），一个走 linked create（使用所选文件夹的安全 display name，不再要求另填项目名称），不存在多文件夹模型；relink 始终携带既有 Workspace identity 与新 intent。

`components/assistant-ui/elements/` 仍只保留 generic assistant-ui presentation。Workspace-specific semantics 不写入官方元素；`thread.aui.tsx` 只接收安全的 disabled reason 和可选 Composer footer，footer 是初始空 Thread 中白色 Composer 下方的独立承托层，`WorkspacePreflightBar` 只显示项目选择、类型和紧凑的 Thread 冲突/恢复操作；不可操作 gate 的文字原因保留给 Send 的无障碍说明，对话开始后整个 footer 不再渲染。`useWorkspaceExecutionReadiness` 将当前 assistant-ui Thread ID 纳入请求和缓存键；普通对话不受远端 E2B 是否已启动或回收影响，只有服务端返回的 Workspace/binding/当前 Thread workspace 冲突状态参与 Send gate。Frontend 不管理沙箱或展示生命周期提示。

Todo 展示直接消费同一 runtime 的 `useLangChainState("todos")`。`todo-list.tsx` 内的 `TodoListPopover` 校验并派生展示数据，与官方 `TodoList` 同文件；不新增 Store、Runtime、独立 hook 或 `todo-list-popover.tsx`。`ThreadViewportControl` 保持箭头/等待指示器居中，Todo 入口独立位于左侧；浮窗使用现有 shadcn/Base UI Popover 的原生 `openOnHover` 行为。

## 官方 source 规则

`components/ui/`、`components/assistant-ui/elements/` 与其 hooks 是官方生成 source，保留官方路径、文件名、大小写和 package-compatible 内容。新增组件先阅读官方文档，执行 `pnpm exec shadcn info --json`、对应 registry `view`/`--dry-run`，再生成；产品布局和 Workspace 语义写在相邻 `components/chat/workspace-*` owner，不复制官方 Thread。已确认的局部组合包括主 Composer 的官方 `ComposerPrimitive` Runtime 示例、Tool Timeline 的稳定 id/step renderer seam，以及底部 Todo 控件：官方 Thread 没有对应的 Composer/底部控件 slot，因此只修改本地 `thread.aui.tsx` 的对应区域；按产品文件合并要求，Todo 浮窗与官方列表同放 `todo-list.tsx`。这些组合不新增私有 slot、权威 state 或 runtime adapter；更新 registry 时须保留这些局部组合。

## Web Interface Guidelines 参考基线

本节同步并中文化 [Vercel Web Interface Guidelines README](https://github.com/vercel-labs/web-interface-guidelines/blob/main/README.md) 中截至 2026-09-10 的实质性规范。上游采用 [MIT License](https://github.com/vercel-labs/web-interface-guidelines/blob/main/LICENSE)，是一份持续演进且非穷尽的 Web 界面决策清单；大多数规则与 framework 无关，部分规则针对 React/Next.js。这里保留规范、示例与外部参考，但不复制招聘和致谢等非工程内容。

### OpenDesign 适用方式

- 本节是 UI 设计与实现的通用审查基线，不替代本文件前文、最近的 `AGENTS.md`、Desktop 架构、Design System 或 owner test。发生冲突时，先遵守本仓库的产品、所有权、安全和 runtime contract。
- URL 只承载适合分享、刷新与前进/后退的导航状态。不得为了满足 deep-link 规则而复制 assistant-ui 的 Thread/message/run state、Workspace 权威状态或 Tauri/Agent Server 私有状态。
- 移动端、iOS、macOS Safari 和 Web 媒体规则用于响应式设计与 browser-mode 覆盖；OpenDesign 当前生产载体仍以 Windows Tauri WebView 为主，并继续执行相应的 Windows 验证。
- 上游 README 在移动输入建议中提到 `maximum-scale=1`，但这与同文“不得禁用缩放”及上游 `AGENTS.md` 的明确禁令冲突。OpenDesign 采用可访问性更安全的规则：移动端输入字号至少为 16 px，且不得通过 `user-scalable=no` 或 `maximum-scale=1` 禁止缩放。
- 普通 `POST`/`PATCH`/`DELETE` 的 500 ms 是交互预算，不适用于模型 run、工程软件操作等天然长任务；长任务必须立即确认已开始、持续展示进度，并允许适用的取消或恢复。
- “Vercel-specific”文案只作为来源完整性参考，不自动成为 OpenDesign 规范。OpenDesign 用户可见文案、中文语气、品牌术语和大小写以本仓库 Design System 与产品要求为准。

### 交互

- **完整键盘操作。** 所有流程都能仅用键盘完成，并遵循 [WAI-ARIA Authoring Practices](https://www.w3.org/WAI/ARIA/apg/patterns/)。
- **清晰且不受遮挡的焦点。** 每个可聚焦元素都有可见焦点环；优先使用 `:focus-visible`，组合控件使用 `:focus-within`。sticky header、footer、banner 和 overlay 不得遮住当前焦点。
- **正确管理焦点。** 弹窗等复合控件按 APG 管理 focus trap、进入时的焦点移动以及关闭后的焦点归还。
- **视觉目标与命中区域一致。** 命中区域至少为 24 px；移动端至少为 44 px。视觉目标小于 24 px 时扩展其可点击区域。
- **移动输入字号。** 移动端 `<input>` 字号至少为 16 px，避免 iOS Safari 聚焦时自动缩放或平移。
- **尊重用户缩放。** 不得禁用浏览器缩放。
- **hydration-safe 输入。** React hydration 后，输入控件不得丢失焦点或已输入值。
- **允许粘贴。** 不得禁止向 `<input>` 或 `<textarea>` 粘贴内容。
- **加载中的按钮。** 展示加载指示，同时保留原按钮标签，避免用户忘记正在执行的动作。
- **避免加载态闪烁。** spinner 或 skeleton 可延迟约 150–300 ms 再显示，并在显示后至少保留约 300–500 ms；根据实际 React/Suspense 边界验证效果。
- **可分享的状态进入 URL。** 过滤、tab、分页和展开面板等导航状态应支持分享、刷新以及 Back/Forward；可以在适用位置采用 [nuqs](https://nuqs.dev) 等方案，但必须遵守上面的权威状态边界。
- **乐观更新。** 成功概率高时先更新界面，再与服务器结果对账；失败时展示错误并回滚，或提供 Undo。
- **需要继续输入或仍在处理时使用省略号。** 会打开后续流程的菜单项和 loading/saving/generating 等进行中状态以 `…` 结尾。
- **破坏性操作可恢复。** 执行前确认，或提供具有安全时间窗口的 Undo。
- **避免控件双击缩放。** 对适用触控控件设置 `touch-action: manipulation`。
- **触控高亮符合设计。** 有意设置 `-webkit-tap-highlight-color`，而不是接受偶然的默认效果。
- **宽容的交互。** 提供充足命中区域、清楚 affordance 与可预期行为，减少精细指向要求；可参考 [prediction cones](https://x.com/JohnPhamous/status/1657083267299028992)。
- **一致的 tooltip 时序。** 一组 tooltip 的第一个延迟显示，[随后同组项目可立即显示](https://x.com/emilkowalski_/status/1962500739336462340)。
- **有意控制 overscroll。** modal、drawer 等独立滚动区域按需使用 `overscroll-behavior: contain`。
- **恢复滚动位置。** Back/Forward 导航恢复先前滚动位置。
- **谨慎自动聚焦。** 桌面端只有一个主要输入时可自动聚焦；移动端通常不自动聚焦，以免软键盘造成 layout shift。
- **不留交互死区。** 控件中任何看起来可点击的区域都应真正可点击。
- **需要时深链接。** filter、tab、pagination、expanded panel 等可导航 UI 状态应可直接定位；遇到 `useState` 时评估 URL 同步，而不是机械同步所有本地或 runtime state。
- **干净的拖拽过程。** 拖拽时禁用文本选择，并在适用元素上使用 [`inert`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/inert)，避免拖拽同时触发选择、hover 或其他交互。
- **手势必须有替代方式。** 除非手势本身不可替代，drag、swipe、pinch 和 path-based action 都要提供 [tap/click 与键盘替代](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html)。
- **导航使用真正的链接。** 使用 `<a>` 或 Next.js `<Link>`，保留 Ctrl/Cmd+Click、中键和右键新开页面等标准行为；不要用 `<button>` 或 `<div>` 模拟导航。
- **宣布异步更新。** toast 与行内校验使用 polite `aria-live`。
- **快捷键适配 locale 与平台。** 不假设 QWERTY 布局，并按 Windows/macOS 等平台显示正确快捷键符号。

### 动画

- **尊重 `prefers-reduced-motion`。** 提供 reduced-motion 变体或关闭非必要动画。
- **优先级为 CSS、Web Animations API、JavaScript 动画库。** 能用 CSS 完成时避免主线程 JavaScript 动画；复杂度确实需要时再逐级选择。
- **优先 compositor-friendly 属性。** 主要动画 `transform` 与 `opacity`，避免动画 `width`、`height`、`top`、`left` 等容易触发 reflow/repaint 的属性。
- **动画必须有目的。** 只在解释因果关系或提供经过设计的愉悦感时使用动画。
- **easing 匹配变化。** 根据尺寸、距离、触发方式和对象性质选择 easing。
- **动画可中断。** 用户输入可以取消或接管进行中的动画。
- **自动播放受控。** 只自动播放静音且非必要的循环；与其他内容同时出现并持续 [超过 5 秒](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html) 的运动必须提供暂停、停止或隐藏控制。
- **transform origin 正确。** 动画从视觉和物理上合理的锚点开始。
- **禁止 `transition: all`。** 明确列出要过渡的属性，通常仅为 `opacity`、`transform` 等，避免意外动画布局属性。
- **跨浏览器 SVG transform。** 将 transform/animation 应用于 `<g>` wrapper，并设置 `transform-box: fill-box; transform-origin: center;`，规避 Safari 对 SVG transform origin 的历史兼容问题。

### 布局

- **允许光学校准。** 几何居中看起来不居中时，可进行约 ±1 px 的视觉修正。
- **所有对齐都应有依据。** 元素应明确对齐到 grid、baseline、edge 或 optical center，不保留偶然位置。
- **平衡图标与文本。** 图标和文字组合时协调 stroke weight、字号、间距和颜色，避免一方视觉重量压过另一方。
- **覆盖响应式范围。** 验证 mobile、laptop 与 ultra-wide；可以缩放到 50% 模拟超宽视口。
- **尊重 safe area。** full-bleed 界面使用 `env(safe-area-inset-*)` 处理刘海和系统 inset。
- **避免无意义滚动条。** 只显示有用的 scrollbar，修复 overflow 根因；在 macOS 将“Show scroll bars”设为“Always”，检查 Windows 用户会看到的效果。
- **让浏览器负责尺寸计算。** 优先 flex、grid 和 intrinsic layout，避免用 JavaScript 测量本可由 CSS 处理的 flow、wrap 与 alignment，并避免 layout thrashing。

### 内容与可访问性

- **先提供行内帮助。** 优先在上下文中解释，仅把 tooltip 作为最后手段。
- **skeleton 与最终内容一致。** 占位结构精确模拟最终内容，避免 layout shift。
- **页面标题准确。** `<title>` 反映当前上下文。
- **页面没有死路。** 每个 screen 都提供下一步或恢复路径。
- **设计全部状态。** 同时覆盖 empty、sparse、dense 与 error state。
- **使用符合语言习惯的引号。** 英文内容优先使用弯引号 “ ”；中文内容遵守中文排版。
- **避免 widow/orphan。** 调整 rag 与换行；标题可以使用 `text-wrap: balance` 或适用的 `text-wrap: pretty`。
- **比较数字采用等宽数字。** 使用 `font-variant-numeric: tabular-nums`，或在适当位置使用 Geist Mono 等 monospace。
- **状态不能只靠颜色表达。** 同时提供文本、图标或其他冗余线索。
- **图标具有等价标签。** 非视觉用户能够获得与图标相同的语义。
- **视觉省略标签不等于删除语义。** 界面可以不显示可见 label，但 assistive technology 仍须获得 accessible name/label。
- **使用真正的省略号。** 使用 `…`，不要使用三个句点 `...`。
- **可锚定标题留出滚动空间。** section heading 设置 `scroll-margin-top`，避免跳转后被 sticky 区域遮挡。
- **适应用户生成内容。** 布局必须处理短、普通、很长和异常内容，不因长度变化破坏结构。
- **locale-aware 格式化。** 日期、时间、数字、分隔符和货币使用用户 locale；React/JavaScript 中优先使用 `Intl.DateTimeFormat` 与 `Intl.NumberFormat`。
- **语言依据用户设置。** Web 环境读取 `Accept-Language` 或 `navigator.languages`，不通过 IP/GPS 猜测界面语言。
- **保护不应翻译的原文。** 品牌名、产品名、代码 token 和技术 identifier 使用 `translate="no"`，避免浏览器自动翻译破坏内容。
- **准确的可访问语义。** 设置准确 `aria-label`，装饰性内容使用 `aria-hidden`，并在浏览器 [accessibility tree](https://developer.chrome.com/blog/full-accessibility-tree) 中验证。
- **仅图标按钮必须命名。** 每个 icon-only button 都有描述性 `aria-label`。
- **原生语义优先于 ARIA。** 优先使用 `button`、`a`、`label`、`table` 等正确元素，再按需补充 `aria-*`。
- **标题层级与 skip link 完整。** 使用有序的 `<h1>`–`<h6>`，并提供“跳到主要内容”链接。
- **媒体可访问。** 按内容需要提供 [字幕、声音说明](https://www.w3.org/WAI/media/av/)、音频 transcript 和关键视觉描述；装饰媒体对 assistive technology 隐藏，媒体控制可用键盘操作。
- **从 logo 提供品牌资源入口。** 若产品导航 logo 承担品牌入口，可通过其上下文操作提供可下载的品牌资源；参考上游的 [logo 资源交互示例](https://x.com/JohnPhamous/status/1636427186566762496)。
- **不可拆分的术语使用不换行字符。** 单位、快捷键和名称可使用 `&nbsp;`，例如 `10&nbsp;MB`、`Ctrl&nbsp;+&nbsp;K`、`OpenDesign&nbsp;SDK`；需要无空格连接时使用 `&#x2060;`。

### 表单

- **Enter 提交。** 单一主要输入聚焦时，Enter 提交；多控件表单可在最后一个适当控件上应用。
- **textarea 保留换行。** `<textarea>` 中 Enter 插入新行，Ctrl/Cmd+Enter 提交。
- **每个控件都有 label。** 使用 `<label>` 或可靠的关联方式提供可访问名称。
- **label 可激活控件。** 点击 label 会聚焦或切换对应表单控件。
- **提交期间才禁用。** 请求开始前保持 submit 可用；in-flight 后禁用、显示 spinner 并保留原标签。需要幂等的 mutation 使用 owner 定义的 idempotency key，不由 Frontend 发明重复业务 contract。
- **不拦截用户输入。** 即使字段最终只接受数字，也允许用户输入并给出校验反馈，不通过吞掉按键制造无解释失败。
- **不预先禁用不完整表单。** 允许提交以暴露具体 validation feedback。
- **checkbox/radio 无死区。** label 与 control 构成一个宽容的统一命中区域。
- **错误贴近字段。** 行内展示字段错误；提交失败后聚焦第一个错误。
- **支持自动填充。** 设置 `autocomplete` 与有意义的 `name`。
- **按字段选择 spellcheck。** email、code、username 等字段关闭拼写检查。
- **使用正确类型与输入模式。** 设置适当 `type` 和 `inputmode`，获得正确键盘与基础验证。
- **placeholder 表示尚未填写。** placeholder 以 `…` 结尾。
- **placeholder 提供示例。** 给出示例值或格式，例如 `+86 138 0000 0000` 或 `sk-012345679…`。
- **保护未保存修改。** 导航可能导致输入丢失时提前警告。
- **兼容密码管理器与 2FA。** 不破坏 password manager，允许粘贴一次性验证码。
- **非认证字段不误触密码管理器。** 搜索等字段避免使用 password 等保留名称，并采用合适的 `autocomplete` token；OTP 使用 `one-time-code`。
- **处理输入法扩展尾随空格。** 在校验或提交边界按字段语义 trim，避免文本替换产生的空格触发迷惑错误。
- **Windows 原生 select 显式配色。** 为 `<select>` 设置 `background-color` 与 `color`，避免 dark mode 下的对比度问题。

### 性能

- **覆盖低功耗与 Safari。** Web 覆盖中检查 iOS Low Power Mode 与 macOS Safari；Desktop 发布仍执行 Windows WebView 验证。
- **测量环境可重复。** profiling 时关闭会增加开销或改变运行时行为的扩展。
- **追踪并减少 re-render。** 使用 [React DevTools](https://react.dev/learn/react-developer-tools)、[React Scan](https://react-scan.com/) 或等价手段定位不必要更新，并保证必要更新足够快。
- **在受限条件下 profiling。** 使用 CPU 与 network throttling 验证交互。
- **减少 layout work。** 批量进行 DOM read/write，避免交错读取和写入导致 reflow/repaint。
- **普通 mutation 以 500 ms 为预算。** `POST`、`PATCH`、`DELETE` 尽量在 500 ms 内完成；长任务采用前述异步反馈规则。
- **控制每次击键成本。** 优先 uncontrolled input；使用 controlled input 时保持 update loop 足够轻。
- **大列表采用虚拟化或延迟渲染。** 根据实测规模使用 [virtua](https://github.com/inokawa/virtua)、`content-visibility: auto` 或等价方案。
- **谨慎 preload 图片。** 只 preload above-the-fold 关键图片，其余图片 lazy-load。
- **图片不造成 CLS。** 明确图片尺寸并预留布局空间。
- **跨 origin 资源按需 preconnect。** 对关键 asset/CDN origin 使用带正确 `crossorigin` 的 `<link rel="preconnect">`。
- **关键字体按需 preload。** 对首屏关键字体使用 `<link rel="preload" as="font">`；继续遵守本文件前述 Next font owner 和 self-host contract。
- **字体子集化。** 只发布所需文字/script code point，并限制不需要的 variable font axis。
- **昂贵任务离开主线程。** 特别耗时且适合并行的浏览器任务使用 [Web Workers](https://developer.mozilla.org/en-US/docs/Web/API/Web_Workers_API)，避免阻塞交互；不得借此转移 Tauri 或 Agent Server 的既有 owner。
- **循环动画优先视频而非 GIF。** 使用 `<video autoplay muted loop playsinline>`，提供静态替代并尊重 `prefers-reduced-motion`。
- **Safari 短循环兼容。** 对短且非必要的循环，可在 `<picture>` 中提供 H.264 MP4 source、按 `prefers-reduced-motion` gate，并保留静态 fallback；需要播放控制或承载关键信息时使用 `<video>`。

### 视觉设计

- **分层阴影。** 使用至少两层阴影模拟 ambient light 与 direct light。
- **边缘清晰。** 组合 border 与 shadow；半透明 border 可以增强边缘清晰度。
- **嵌套圆角同心。** child radius 不大于 parent radius，并保持曲线同心。
- **色相一致。** 非中性背景中的 border、shadow 和 text 向背景色相轻微偏移，避免割裂。
- **图表兼顾色觉差异。** 使用 color-blind-friendly palette，并提供不依赖颜色的区分方式。
- **满足对比度。** 上游建议优先参考 [APCA](https://apcacontrast.com/)，同时结合适用的 WCAG、平台与产品验收要求。
- **交互态提高对比。** `:hover`、`:active`、`:focus` 比静止态更明显。
- **浏览器 UI 匹配背景。** Web 环境按页面背景设置 `<meta name="theme-color">`。
- **声明正确 `color-scheme`。** dark theme 在 `<html>` 上设置相应 `color-scheme`，使 scrollbar、input 与系统 UI 保持正确对比。
- **避免缩放文本节点。** transform 缩放可能改变文字抗锯齿；优先动画 wrapper。确有 artifact 时评估 `translateZ(0)` 或 `will-change: transform`，并以实际 profiling 为准。
- **避免深色渐变 banding。** 向深色淡出的 CSS mask 可能产生色带；必要时采用经过压缩和多屏验证的 background image 或其他方案。

### Vercel-specific 文案参考

上游明确说明以下内容反映 Vercel 的品牌与产品选择，并非通用 Web 规范。OpenDesign 仅保留为参考，落地时以中文产品文案和 Design System 为准。

- **使用主动语态。** 直接说明动作，避免不必要的被动表达。
- **英文标题大小写一致。** 标题和按钮在英文 Vercel 界面中采用 Title Case，marketing page 可用 sentence case；这不改变 OpenDesign 中文标题规则。
- **保持简洁。** 使用尽可能少但足以消除歧义的文字。
- **紧凑英文可使用 `&`。** 上游偏好 `&` 而非 `and`；中文 OpenDesign 不机械套用。
- **采用行动导向表达。** 直接说明用户可以执行的动作。
- **名词保持一致。** 术语与名词前后一致，减少同一概念的多种叫法。
- **按语境使用人称。** 上游偏好第二人称并避免第一人称；中文文案根据上下文保持自然。
- **placeholder 格式一致。** 字符串示例可使用 `YOUR_API_TOKEN_HERE`，数字示例可使用 `0123456789`。
- **计数使用数字。** 优先使用阿拉伯数字。
- **货币精度一致。** 同一上下文统一保留 0 位或 2 位小数，不混用。
- **数字与单位分隔。** 数字与单位之间留空格，并可用不换行空格，例如 `10&nbsp;MB`。
- **默认采用积极表达。** 使用面向解决方案的语气，即使在错误状态中也帮助用户继续。
- **错误信息指向出口。** 同时说明问题、下一步或恢复路径。
- **避免模糊标签。** label 明确且具体，例如用“保存 API 密钥”表达动作，不使用含糊的“继续”。

### Agent 集成与维护

- 生成或修改界面后，应依据本节和 `src/AGENTS.md` 中的 concise rules 审查，而不能因为组件来自生成器就跳过审查。
- Agent 执行规则来源为 [上游 AGENTS.md](https://raw.githubusercontent.com/vercel-labs/web-interface-guidelines/main/AGENTS.md)；本节的人类可读完整来源为 [上游 README.md](https://raw.githubusercontent.com/vercel-labs/web-interface-guidelines/main/README.md)。上游变化不会自动证明本地规范已同步，更新时必须重新审计差异和 OpenDesign 适用性。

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

`next build` 必须生成 `out/index.html`、`out/_next/` 与本地 `.woff2`，且 `out/` 不得包含 Google Fonts 运行时 URL。Jest/fixture E2E 可验证 typed plugin client 与 RFEM/Rhino detail presentation；deterministic E2E 不证明真实 Tauri WebView、Credential Manager、Yak、Rhino/Grasshopper calls 或生产 release。Rhino live 状态以 [真实系统 checklist](../tests/e2e/rhino-plugin-tauri-checklist.md) 为准。

### 权限设置与审批契约

权限选择器修改新运行的默认策略，已运行/待审批任务保留冻结权限。Hook 对首次读取、refresh 和 mutation 统一使用 request generation，保存中刷新等待同一 mutation；失败后读取权威 `{record}`，不保留全局资源恢复状态。读回成功可发送并显示保存未确认提示，读回失败提供重新读取。

审批使用官方 HITL envelope 与 `approve/reject`；Python wire 经官方 SDK 映射为 `actionRequests/reviewConfigs` 后交给 UI parser，本对话允许通过独立 `grant_requests` 请求服务端签发。安全展示和权限记录类型由 `pnpm generate:approval-contracts` 从 Agent Python/官方依赖生成；`pnpm check:approval-contracts` 检查漂移。旧应用审批协议不再解析。
