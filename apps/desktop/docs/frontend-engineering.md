# Desktop Frontend 工程规范

最后核实：2026-09-01

本文适用于 `apps/desktop/src/**`。当前 Frontend 是 Next.js App Router static export，由 Tauri 加载；它负责用户意图、页面组合、assistant-ui presentation 与 approval/resume submission，不拥有 model/tool、Agent state 或 process lifecycle。

## 技术基线

- React 19、Next.js 16 App Router、TypeScript strict。
- `output: "export"`、Turbopack、`out/`。
- Tailwind CSS v4、shadcn `base-nova`、Base UI、Lucide。
- assistant-ui `@assistant-ui/react`、`@assistant-ui/react-langchain`、`@langchain/react`、LangGraph SDK。
- Zustand 只用于真正的 application-wide client state。
- Jest + Testing Library + jsdom；Playwright；Storybook `@storybook/nextjs` Webpack。

未经 ADR 不增加第二套 router、UI system、Markdown renderer、global state 或 unit-test runner。

## 目录与依赖方向

```text
src/
├── app/
│   ├── layout.tsx
│   ├── page.tsx
│   ├── globals.css
│   ├── _bootstrap/
│   ├── _providers/
│   ├── _shell/
│   └── _workbench/
├── features/
│   ├── chat/
│   └── artifacts/
├── components/
│   ├── assistant-ui/elements/
│   └── ui/
├── hooks/
├── lib/
├── stores/
└── types/
```

依赖方向为 `app -> features -> shared`：

- shared 不 import app 或 feature。
- feature 不 import app 或其他 feature。
- Chat 与 Artifacts 的组合只发生在 Workbench app layer。
- 测试放最近的 `__tests__/`；不要建立大型 barrel 或空目录。
- 使用 `@/* -> ./src/*`，禁止父级相对 import。

## App Router 与 static export

- `layout.tsx` 负责 html/body、metadata、global CSS 和长期 client root。
- 当前只有 `/`，由 `src/app/page.tsx` 定义。未来 route 使用 `src/app/<segment>/page.tsx`，不恢复手写 Router。
- `_folder` 是 private implementation folder，不形成 route。
- 默认使用 Server Component；只有 hooks、browser/Tauri API 或 assistant runtime 所需的最小边界标记 `"use client"`。
- static export 下禁止 Route Handler、Server Action、Middleware、动态 server rendering、server-only auth/session 与运行时 image optimization。
- 不使用 `next start`。production 由 Tauri 直接加载 `out/`。

## Desktop client boundary

`DesktopClientRoot` 只在 hydration 后选择 control plane：

- production 默认创建 Tauri adapter；预渲染阶段不得读取 `window`、Tauri API 或本地 process state。
- Playwright seam 必须同时满足 `NEXT_PUBLIC_OPENDESIGN_E2E=1` 和经 runtime validation 的 loopback URL。
- `NEXT_PUBLIC_*` 会进入浏览器 bundle，绝不能放 secret、credential、raw command 或本地敏感路径。
- `AppProviders` 只组合 Theme 与 Desktop Bootstrap。assistant runtime 只存在于 ready Chat subtree。

## assistant-ui runtime

生产连接固定为 Tauri validated props：

```tsx
const runtime = useStreamRuntime({ apiUrl, assistantId });

return (
  <AssistantRuntimeProvider runtime={runtime}>
    <Thread />
  </AssistantRuntimeProvider>
);
```

不增加 `messagesKey`、adapter、cloud、thread-list adapter 或 `unstable_*`。Agent graph ID 为 `agent`，Graph state 使用默认 `messages` key。不得复制 message/stream protocol 或建立第二套 thread/run/checkpoint state machine。

当前没有多会话、恢复/reload bridge、自定义 Message/Composer 或 tool UI；这些只能作为后续独立 capability 设计，不能隐藏进 Thread wrapper。

## Bootstrap、IPC 与错误

- Tauri IPC 集中在 typed adapter；component 不调用 raw `invoke`。
- 所有外部 response/event 做 exact-key runtime validation。TypeScript type 不是 trust boundary。
- booting、starting、waiting、ready、failed 是 Desktop lifecycle presentation，不是 LangGraph run state。
- error 保留实际 owner/category，并转换为安全 user-facing message；不得泄露 credential、command、path、environment 或 control token。
- retry 不自动重发 user message，不把旧 connection 当作 degraded runtime 继续使用。

## 状态规则

- component-private state 保持局部。
- assistant-ui 管理 composer/message/run presentation。
- Agent Server 管理 thread/run/checkpoint/interrupt。
- Tauri 管理 process/readiness/log。
- Zustand 不吞并 server cache、form、URL、assistant-ui session 或 remote authoritative state。

## 样式与组件

- `src/app/globals.css` 是 Tailwind/shadcn global entry。
- OpenDesign-owned code 只消费 shadcn semantic tokens，不恢复 `--od-*` Figma token 或 Thread 私有覆盖。
- assistant-ui Elements 和 shadcn primitives 使用当日官方 CLI；先 `view`、再 `dry-run`，审查冲突后 `add`。
- CLI-owned Elements/UI/hooks 不纳入 OpenDesign lint/format rewrite；产品语义只在 app/features composition。
- Figma 不作为当前实现、同步或验收事实源。

## 测试

| 层          | 责任                                                                                             |
| ----------- | ------------------------------------------------------------------------------------------------ |
| Jest        | Bootstrap、adapter、Theme、AppShell、Workbench、Artifact、Root Layout/Page、MyAssistant contract |
| Storybook   | OpenDesign-owned Workbench/AppShell/Artifact visual composition；不复制 CLI Thread               |
| Playwright  | Next dev + deterministic LangGraph 的真实 browser flow                                           |
| Tauri smoke | 真实 WebView、lifecycle、真实 model；不能由 Playwright 替代                                      |

Playwright selector 使用 CLI Thread 的真实 role/accessible name，不为旧测试修改生成源码。deterministic fixture 可以证明 wiring、stream、cancel 与 run cardinality，不能证明 model/provider/RFEM 结果。

## 性能与安全

- 将 client boundary 保持最小；不把整个 route 无理由转为 client component。
- dynamic import 只用于 browser/Tauri/E2E 隔离或明确的大依赖分割。
- render phase 不执行 side effect；effect 必须有 cleanup，async result 必须防止 unmount 后提交。
- 不渲染不可信 raw HTML；Markdown、URL、attachment 和 tool output 使用官方安全 renderer 与 allowlist。
- browser permission、Frontend auth 状态不替代 Tauri/backend authorization。

## 门禁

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

只报告实际执行项，并把真实 model/Tauri、credential、Windows native 环境等外部限制单独列出。
