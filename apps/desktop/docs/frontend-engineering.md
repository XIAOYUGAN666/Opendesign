# Desktop Frontend 工程规范

最后核实：2026-09-03

本文适用于 `apps/desktop/src/**`。Frontend 使用 Next.js App Router static export，由 Tauri 加载 `out/`；它负责用户意图、页面组合、assistant-ui presentation 与安全的 approval/resume submission，不拥有 model/tool、Agent state 或 process lifecycle。

## 技术基线

- React 19、Next.js 16 App Router、TypeScript strict。
- `next.config.mjs` 使用 `output: "export"`，`images.unoptimized: true`；production 产物为 `out/`。
- Tailwind CSS v4、shadcn `base-nova`、Base UI、Lucide。
- assistant-ui `@assistant-ui/react`、`@assistant-ui/react-langchain` 与 LangGraph SDK。
- `next-themes` 管理 Light/Dark/System；Jest + Testing Library + jsdom、Storybook `@storybook/nextjs` 和 Playwright 负责验证。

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
│   ├── theme-provider.tsx
│   ├── mode-toggle.tsx
│   ├── assistant-ui/elements/             # assistant-ui 官方 registry
│   ├── ui/                                # shadcn 官方 registry
│   ├── app/                               # 全局窗口与主导航
│   └── chat/{conversation,artifact}/     # `(chat)` 专属组件
├── hooks/
│   ├── use-attachment-src.ts
│   ├── use-copy-to-clipboard.ts
│   ├── use-mobile.ts
│   └── use-agent-server-lifecycle.ts
├── lib/
│   ├── utils.ts
│   └── agent-server/
└── stories/chat-layout.stories.tsx
```

`src/app` 只用于路由和 special files。应用代码保留在同级 `components`、`hooks`、`lib`、`stories`；依赖方向是 route → 外部 owner，外部 owner 不 import `@/app`。对话与产物组件各自只在自己的目录内组合，不互相 import。测试文件就近放在 owner 的 `__tests__/`；浏览器流程只放 `tests/e2e/`。

## App Router 与 Client Component

- `src/app/layout.tsx` 是唯一 Root Layout，提供 metadata、`html`/`body`、global CSS、`ThemeProvider`、TitleBar、SidebarProvider 和 PrimarySidebar。
- `(chat)/layout.tsx` 使用隐式 `children` 与 `@artifact` named slot，直接组合 shadcn Resizable；Route Group 不改变 `/` URL，Parallel Route 不形成 URL segment。
- `(conversation)/layout.tsx` 与 `@artifact/layout.tsx` 只拥有各自的 header/viewport；page 文件拥有对应页面内容。
- 默认使用 Server Component。需要 React hooks、browser/Tauri API、`next-themes` 或 assistant-ui runtime 的最小文件才添加 `"use client"`。
- static export 不使用依赖 Next Node server 的服务器文件约定，也不运行 `next start`。

## Runtime、生命周期与错误

```tsx
const runtime = useStreamRuntime({ apiUrl, assistantId });

return (
  <AssistantRuntimeProvider runtime={runtime}>
    <Thread />
  </AssistantRuntimeProvider>
);
```

`MyAssistant` 的 props 来自 Tauri 校验后的 lifecycle connection；`use-agent-server-lifecycle.ts` 只呈现选择、启动、readiness、失败和 retry 状态。`lib/agent-server/` 集中 typed command/event adapter 和 E2E loopback seam。Frontend 不调用 raw Tauri command、不复制 thread/run/checkpoint、也不监督 process。

所有外部 response/event 必须 runtime validation。错误保留 owner/category，只向用户暴露安全 message，不泄露 secret、credential、raw command、environment、control token 或不必要 local path。

## 官方 source 规则

`components/ui/`、`components/assistant-ui/elements/` 与其 hooks 是官方生成 source，保留官方路径、文件名、大小写和 package-compatible 内容。新增组件先阅读官方文档，执行 `pnpm exec shadcn info --json`、对应 registry `view`/`--dry-run`，再生成；不要为产品布局复制或手改官方 Thread。

## 验证

```powershell
cd apps\desktop
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run build-storybook
pnpm run test:e2e
```

`next build` 必须生成 `out/index.html` 与 `out/_next/`。deterministic E2E 证明 browser wiring、stream、cancel、再次发送和 run cardinality，不证明真实 model、Tauri WebView、credential、Provider 或 RFEM 结果。
