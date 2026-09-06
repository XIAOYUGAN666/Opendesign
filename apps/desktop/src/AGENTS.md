# Desktop Frontend 作用域说明

适用于 `apps/desktop/src/**`。修改目录、路由或组件前阅读 [Frontend 工程规范](../docs/frontend-engineering.md)、[Desktop 架构](../docs/architecture.md) 和 [Design System](../docs/design-system.md)。

## 所有权与目录

- `app/` 是 routing-only：`layout.tsx`、`globals.css`、`(chat)` Route Group、`(conversation)` segment、`@artifact` Parallel Route、`page.tsx` 与就近 `__tests__/`。
- `components/app-title-bar.tsx` 放全局标题栏 UI；`components/MyAssistant.tsx` 放唯一的 assistant-ui LangGraph runtime/provider 与 Thread composition；`lib/desktop/window.ts` 放 Tauri 窗口能力适配层；`components/app-sidebar.tsx` 放 shadcn 主侧边栏；`components/chat/conversation/` 与 `components/chat/artifact/` 只放聊天 route 使用的产品组件。
- `components/MyAssistant.tsx` 导出 Root Layout 使用的 `MyAssistantProvider`、对话页使用的 `MyAssistant` 以及同一 provider 下的窄状态 hooks；`components/assistant-ui/elements/` 与 `components/ui/` 保留官方 registry 文件及文件名。
- `hooks/` 放官方 hooks 和 `use-agent-server-lifecycle.ts`；`lib/agent-server/` 放 typed lifecycle client；`lib/desktop/` 放跨组件复用的 Desktop/Tauri 能力适配器。
- `public/` 不属于 `src/`，位于 `apps/desktop/public/`，只接收用户真实静态资源。

依赖方向是 `app → components/hooks/lib`：路由可以组合外部 owner；外部 owner 不得 import `@/app`，聊天 conversation 与 artifact 组件互不依赖。不要创建额外的 route abstraction、第二个 runtime/provider 文件或集中式 unit-test tree；共享 provider 只由 `MyAssistant.tsx` 拥有。

## App Router 规则

- `src/app/layout.tsx` 是唯一 Root Layout，并声明 `html`、`body`、metadata、global CSS、`ThemeProvider` 与全局 Desktop shell。
- `src/app/(chat)/layout.tsx` 直接接收隐式 `children` 和 `@artifact` named slot，用 shadcn Resizable 组成两个并列区域。
- `(conversation)/layout.tsx` 与 `@artifact/layout.tsx` 只负责各自区域的 header/viewport；两个 page 分别拥有 `/` 的对话页面和产物占位页面。
- 默认使用 Server Component；hooks、browser/Tauri API、`next-themes` 或 assistant-ui runtime 的最小文件才使用 `"use client"`。
- 保持 Next static export；不使用依赖 Node server 的服务器文件约定。

## Runtime 与安全

- `next-themes` 是唯一主题状态 owner，支持 Light/Dark/System；不要恢复自研 theme store。
- assistant-ui 使用官方 registry Elements、单一 `useStreamRuntime`、`AssistantRuntimeProvider` 与 LangGraph thread-list adapter，不复制 message/stream protocol。
- Agent Server 在 Tauri application setup 时启动并由 Tauri process lifetime 持有；`use-agent-server-lifecycle.ts` 只通过 `lib/agent-server` typed client 订阅/查询状态并提交显式 retry。Frontend 不在 mount/refresh 时启动或监督 process、不复制 thread/checkpoint，也不调用 raw Tauri command。
- 所有外部 response/event 做 runtime validation；错误只向用户暴露安全的 owner/category/message，不泄露 secret、credential、raw command、environment 或控制 token。

## 文件与验证

- 测试就近放在对应目录的 `__tests__/`；assistant-ui/shadcn 官方生成文件不能为旧测试手工改写。
- 组件和运行行为变更后，在 `apps/desktop` 执行：

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

只以实际命令输出报告通过或限制。
