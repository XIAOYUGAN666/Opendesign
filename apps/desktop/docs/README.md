# Desktop Host 文档

最后核实：2026-09-01

`apps/desktop` 是 OpenDesign 的 Windows Desktop Host。Next.js App Router Frontend 静态导出到 `out/`，由 Tauri v2 加载；Tauri 负责 window permission 与已批准的本地 Agent Server control plane。

## 当前入口

- `src/app/layout.tsx`：Root Layout 与 Desktop client boundary。
- `src/app/page.tsx`：当前唯一 route `/`。
- `src/app/_bootstrap/`：Tauri connection validation、lifecycle presentation 与 E2E seam。
- `src/app/_shell/`、`src/app/_workbench/`：AppShell 与 Workbench composition。
- `src/features/chat/MyAssistant.tsx`：官方 `useStreamRuntime → AssistantRuntimeProvider → Thread`。
- `src/components/assistant-ui/elements/`：assistant-ui CLI source。
- `src-tauri/src/lib.rs`：Tauri composition root 与唯一 command registration point。

## 运行

```powershell
cd apps\desktop
corepack enable
pnpm install --frozen-lockfile
pnpm run tauri dev
```

Tauri 通过 `beforeDevCommand` 在 port 3000 启动 Next dev；production 使用 `out/`，不运行 `next start` 或 Next Node server。完整配置见仓库 [开发环境](../../../docs/development/setup.md)。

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

Rust 命令与真实 smoke 边界见仓库 [测试](../../../docs/development/testing.md)。deterministic E2E 不等同于真实 model/Tauri/RFEM。

## 当前限制

- 只有根 route `/`。
- 没有多会话、Thread List、恢复桥接、自定义 Message/Composer 或完整 tool/approval UI。
- ArtifactPane 仍是 empty surface。
- static export 不支持 Route Handler、Server Action、Middleware 或其他 Next server features。
- production installer/sidecar packaging 尚未实现。

## 延伸阅读

- [Desktop 当前架构](architecture.md)
- [Frontend 工程规范](frontend-engineering.md)
- [Frontend 目标架构](frontend-target-architecture.md)
- [Design System](design-system.md)
- [Tauri 工程规范](tauri-engineering.md)
- [系统当前架构](../../../docs/architecture/overview.md)
- [系统目标架构](../../../docs/architecture/target-architecture.md)
