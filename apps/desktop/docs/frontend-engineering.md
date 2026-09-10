# Desktop Frontend 工程规范

最后核实：2026-09-10

本文适用于 `apps/desktop/src/**`。Frontend 使用 Next.js App Router static export，由 Tauri 加载 `out/`；它负责用户意图、页面组合、assistant-ui presentation 与安全的 approval/resume submission，不拥有 model/tool、Agent state 或 process lifecycle。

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

## App Router 与 Client Component

- `src/app/layout.tsx` 是唯一 Root Layout，提供 metadata、`html`/`body`、global CSS、`ThemeProvider`、TitleBar、`MyAssistantProvider` 和 `SidebarProvider`；`AppSidebar` 固定在 TitleBar 下方。
- `(chat)/layout.tsx` 使用隐式 `children` 与 `@artifact` named slot，直接组合 shadcn Resizable；对话区域为 70% 默认、40%–80% 边界，产物区域为 30% 默认、20%–60% 边界。Route Group 不改变 `/` URL，Parallel Route 不形成 URL segment。
- `(conversation)/layout.tsx` 与 `@artifact/layout.tsx` 只拥有各自的 header/viewport；对话 Thread 内容列以 `50rem` 为最大宽度，主 Composer 以 `20rem` 为理想最小宽度、`48rem` 为最大宽度，均在可用 viewport 内居中并允许安全收缩。产物 viewport 内容使用 `18rem` 理想最小宽度与 `64rem` 最大宽度的居中容器。`ConversationHeader` 从 assistant-ui active thread state 读取历史标题并通过 route layout context 切换产物 slot；page 文件拥有对应页面内容。
- 默认使用 Server Component。需要 React hooks、browser/Tauri API、`next-themes` 或 assistant-ui runtime 的最小文件才添加 `"use client"`。
- static export 不使用依赖 Next Node server 的服务器文件约定，也不运行 `next start`。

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

`StreamingTextPart` 直接使用 text part 的 `text` 与 `status`：只在 `status.type === "running"` 时呈现官方 `StreamingText` 的新词着色与 caret；part settle 后恢复现有 `MarkdownText`，保留最终 rich-text 渲染。它不复制 stream state，也不改变 Agent Server contract。

Agent/API Server 的正常启动属于 Tauri application setup 和 Tauri process lifetime。Frontend mount/refresh 只订阅 lifecycle event 并查询当前 snapshot；用户点击失败界面的“重试”时，hook 才经 typed client 调用相应 retry command。`components/app-title-bar.tsx` 只负责标题栏 UI，`lib/desktop/window.ts` 与 `lib/desktop/workspace.ts` 是跨组件复用的 Tauri 能力适配层；组件不得直接导入 Tauri Window API。Frontend 不调用 raw Tauri command、不复制 thread/run/checkpoint、也不监督 process。

所有外部 response/event 必须 runtime validation。错误保留 owner/category，只向用户暴露安全 message，不泄露 secret、credential、raw command、environment、control token 或不必要 local path。

## Project domain composition

`components/chat/project-picker.tsx`、`create-project-dialog.tsx`、`project-preflight-bar.tsx`、`project-recovery-action.tsx` 与 `project-thread-tree.tsx` 是 Frontend 产品域组合，可以直接依赖 `hooks/`、`lib/projects/`、`lib/desktop/workspace.ts` 和同一 assistant-ui runtime。它们负责 Project catalog、managed/linked create、native picker intent、relink、new-Thread selection、Send preflight 和 sidebar projection；不能保存 raw path、复制 Thread/message state 或创建第二个 runtime。`ProjectPicker` 只暴露“新建项目”；`CreateProjectDialog` 在提交前选择零或一个 folder intent：零个走默认位置的 managed create，一个走 linked create，不存在多文件夹模型；relink 始终携带既有 Project identity 与新 intent。

`components/assistant-ui/elements/` 仍只保留 generic assistant-ui presentation。Project-specific semantics 不写入官方元素；`thread.aui.tsx` 只接收安全的 disabled reason/empty-state composition。有效 Project 的 production send gate 在 Phase 2 仍显示并返回 `E2B_UNAVAILABLE`，不能由 Frontend fixture 或 WebView 输入绕过。

Todo 展示直接消费同一 runtime 的 `useLangChainState("todos")`。`todo-list.tsx` 内的 `TodoListPopover` 校验并派生展示数据，与官方 `TodoList` 同文件；不新增 Store、Runtime、独立 hook 或 `todo-list-popover.tsx`。`ThreadViewportControl` 保持箭头/等待指示器居中，Todo 入口独立位于左侧；浮窗使用现有 shadcn/Base UI Popover 的原生 `openOnHover` 行为。

## 官方 source 规则

`components/ui/`、`components/assistant-ui/elements/` 与其 hooks 是官方生成 source，保留官方路径、文件名、大小写和 package-compatible 内容。新增组件先阅读官方文档，执行 `pnpm exec shadcn info --json`、对应 registry `view`/`--dry-run`，再生成；产品布局和 Project 语义写在相邻 `components/chat/project-*` owner，不复制官方 Thread。已确认的局部组合包括主 Composer 的官方 `ComposerPrimitive` Runtime 示例，以及底部 Todo 控件：官方 Thread 没有对应的 Composer/底部控件 slot，因此只修改本地 `thread.aui.tsx` 的对应区域；按产品文件合并要求，Todo 浮窗与官方列表同放 `todo-list.tsx`。这些组合不新增私有 slot、权威 state 或 runtime adapter；更新 registry 时须保留这些局部组合。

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

`next build` 必须生成 `out/index.html`、`out/_next/` 与本地 `.woff2`，且 `out/` 不得包含 Google Fonts 运行时 URL。deterministic E2E 证明 browser wiring、stream、cancel、再次发送、run cardinality 和浏览器字体 contract，不证明真实 model、Tauri WebView、credential、Provider 或 RFEM 结果。
