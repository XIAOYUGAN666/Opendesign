# Desktop 作用域说明

适用于 `apps/desktop/**`。修改 runtime boundary 前阅读 [Desktop 架构](docs/architecture.md)；调整 App Router、AppShell、Feature、navigation 或 Workbench boundary 前阅读 [Frontend 目标架构](docs/frontend-target-architecture.md)；theme 或 shared component 工作阅读 [Design System](docs/design-system.md)。

修改 `apps/desktop/src/**` 时继续遵循 [Frontend 说明](src/AGENTS.md) 和 [Frontend 工程规范](docs/frontend-engineering.md)；修改 `apps/desktop/src-tauri/**` 时继续遵循 [Tauri 说明](src-tauri/AGENTS.md) 和 [Tauri 工程规范](docs/tauri-engineering.md)。

## 职责与边界

- Next.js App Router static export 拥有用户意图、UI composition、assistant-ui presentation 与 approval/resume submission；不得运行 model/tool、复制 LangGraph state、管理 Provider process 或直接访问工程软件。
- Tauri 拥有 window permission，以及已批准 local Agent/Provider lifecycle、readiness、log、control token 与已校验 MCP config write；不得拥有 Agent orchestration、MCP tool schema 或工程行为。
- 当前 Tauri 只加载 `out/`，不运行 Next Node server。不得增加 Route Handler、Server Action、Middleware 或其他依赖服务器 runtime 的功能。

## Frontend、状态与 IPC

- 保持 `app -> features -> shared` 依赖方向。shared 不 import feature/app；feature 不 import app 或其他 feature；跨 feature 行为在 app 组合。
- assistant-ui 拥有 thread/message/run presentation，Agent Server 拥有 thread/run/checkpoint/interrupt，Tauri 拥有 process state。Zustand 只承载真正的 application-wide client state。
- 生产 Agent Server connection 只能来自 Tauri 校验后的 props；`NEXT_PUBLIC_OPENDESIGN_E2E*` 只允许 Playwright 的显式 loopback seam 使用。
- `src-tauri/src/lib.rs` 是 Tauri composition root 与唯一 command registration 点。command 必须是薄 adapter；所有 IPC input/response 都要 runtime validation。
- user-facing error 与 diagnostic log 分离，不泄露 secret、command、path、environment value 或 control token。

## UI 与生成源码

- Agent UI 优先使用 assistant-ui Elements，并在使用前核对当日官方页面；有 registry item 时使用官方 CLI。
- `src/components/assistant-ui/elements/`、`src/components/ui/` 和 Thread 带入的两个 hooks 属于 CLI 输出。不得在未获明确授权时手工搬移、重写或复制这些文件。
- OpenDesign 只在 `app/` 与 `features/` 组合产品行为；Figma 不是当前实现或验收事实源。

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

cd src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

只报告实际执行结果。deterministic E2E 不等同于真实 model/Tauri smoke；外部凭据或 Windows 环境阻塞必须明确记录。

<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->
