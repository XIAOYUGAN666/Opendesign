# Desktop Frontend 作用域说明

适用于 `apps/desktop/src/**`。修改前必须阅读 [Frontend 工程规范](../docs/frontend-engineering.md) 和 [Desktop 当前架构](../docs/architecture.md)；调整 AppShell、Route、Feature、navigation 或 Workbench boundary 时继续阅读 [Frontend 目标架构](../docs/frontend-target-architecture.md)。

## 职责

- Next.js/React 只拥有用户意图、UI composition、assistant-ui presentation 与 approval/resume submission。
- 不执行 model/tool，不管理 local process，不直接访问工程软件，不复制 LangGraph 或 Provider 权威 state。
- assistant-ui 拥有 Chat presentation；Agent Server 拥有 thread/run/checkpoint/interrupt；Tauri 拥有 process/readiness/log。

## 结构与边界

- dependency direction 是 `app -> features -> shared`；cross-feature composition 只在 `app`。
- App Router 的公开 route 由 `src/app/**/page.tsx` 定义；`_bootstrap`、`_providers`、`_shell`、`_workbench` 是 private folders，不形成 URL。
- Server Component 是默认值；只有需要 hooks、browser API、Tauri API 或 assistant-ui runtime 的最小边界添加 `"use client"`。
- 当前采用 `output: "export"`。不得使用 Route Handler、Server Action、Middleware、动态 server rendering 或依赖 Next Node server 的 API。
- request/client/schema/hook 与所属 feature 共置；component 不临时创建 raw client 或 Tauri invoke payload。

## 技术与状态

- 保持 React 19、Next.js App Router、TypeScript strict、Tailwind CSS v4、shadcn Base Nova + Base UI、assistant-ui、Zustand、Jest/Testing Library/jsdom。
- 未经 ADR 不增加第二套 router、UI system、Markdown renderer、global state 或 unit-test runner。
- runtime external data 必须 validation；TypeScript type 不构成 trust boundary。
- component state 保持局部；server cache、form、URL 与 assistant-ui state 使用各自 owner，不塞进 global store。

## Component 与安全

- assistant-ui 使用官方 Element/primitive/runtime/adapter，不复制 chat/stream protocol。
- CLI 生成源码保持原样；产品语义放在 `features/chat` 或 app composition，不写入 Thread Element。
- user/model Markdown 使用安全 renderer、URL allowlist 与 sanitization，不传不可信 raw HTML。
- Frontend authentication/RBAC/PBAC 只用于 UX，不替代 backend/IPC authorization。

## 验证

根据 `package.json` 的实际 scripts 至少运行：

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run build
```

涉及视觉组合时运行 `pnpm run build-storybook`；涉及真实页面交互时运行 `pnpm run test:e2e`。只有实际运行过的门禁才可声明通过。
