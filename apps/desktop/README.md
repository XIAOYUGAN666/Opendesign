# OpenDesign Desktop

OpenDesign Desktop 是 Tauri v2 承载的本地优先智能体工作台。Frontend 使用 Next.js App Router 静态导出；Tauri 加载 `out/`，负责窗口权限与已批准的本地 Agent Server lifecycle。

## 当前拓扑

```text
Tauri v2
  └─ Next.js static export (out/)
      └─ RootLayout → DesktopClientRoot → AppShell → / Workbench
          ├─ Chat → MyAssistant → useStreamRuntime → CLI Thread
          └─ ArtifactPane

useStreamRuntime ──LangGraph SDK/HTTP──> Agent Server
```

关键入口：

- `src/app/layout.tsx`：Root Layout 与 Desktop client boundary。
- `src/app/page.tsx`：唯一当前 route `/`。
- `src/features/chat/MyAssistant.tsx`：官方 LangChain runtime 最小组合。
- `src/components/assistant-ui/elements/thread.aui.tsx`：assistant-ui CLI Thread。
- `src-tauri/src/lib.rs`：Tauri command composition root。

## 运行

```powershell
cd apps\desktop
corepack enable
pnpm install --frozen-lockfile
pnpm run tauri dev
```

Tauri 的 `beforeDevCommand` 在 `http://localhost:3000` 启动 Next dev；production build 由 `next build` 生成 `out/`。当前 static export 不支持 Next server features。

## 验证

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run build-storybook
pnpm run test:e2e
```

Playwright 使用真实 deterministic LangGraph server，但不等同于真实 model/Tauri smoke。当前未实现多会话、恢复桥接、自定义 Message/Composer、工具 UI 与真实 Artifact preview。

详见 [Desktop 文档](docs/README.md)、[当前架构](docs/architecture.md)、[Frontend 工程规范](docs/frontend-engineering.md) 和仓库级 [开发环境](../../docs/development/setup.md)。
