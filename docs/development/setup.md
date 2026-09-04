# 开发环境

最后核实：2026-09-04

命令假定在 Windows PowerShell 中执行。Desktop 默认由 Tauri 启动 Next dev 和开发态 `apps/backend/agent-server`；只有独立诊断时才手工启动后端。`apps/backend/mcp-providers` 本轮不由 Tauri 启动或管理。

## 前置条件

- Windows、Git、PowerShell、Rust toolchain、WebView2。
- Node.js `>=22`、Corepack、pnpm `11.25.0`。
- Python 3.12 与 `uv`；每个 Python deployable unit 使用自己的 environment 和 lock。
- 真实 Agent run 需要 Agent Server 支持的 model credential；真实 RFEM adapter 需要 RFEM 6 与 Dlubal Python schema。

## 初始化

```powershell
cd (git rev-parse --show-toplevel)
.\scripts\sync-python-environments.ps1 -SkipDlubalSchema
cd apps\desktop
corepack enable
pnpm install --frozen-lockfile
```

Desktop 使用 pnpm 的 isolated linker；不要创建仓库根 Python environment，也不要混用 deployable unit 的 interpreter。

## 配置 owner

Agent Server 的 `apps/backend/agent-server/.env` 只保存 model 与可选 LangSmith/Neo4j 配置：

```powershell
cd apps\backend\agent-server
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Tauri 当前不读取 launcher `.env`，也不从环境变量接受任意 command、host、port 或 assistant ID。固定开发命令、cwd、loopback host、assistant ID 与 readiness policy 由 Rust source 管理；Frontend 不读取 model credential。生产 Agent Server URL 与 assistant ID 由 Tauri runtime validation 后作为 props 传给 `MyAssistant`；`NEXT_PUBLIC_OPENDESIGN_E2E*` 只由 Playwright test seam 使用。

## 启动 Desktop

```powershell
cd (git rev-parse --show-toplevel)\apps\desktop
pnpm run tauri dev
```

Tauri `beforeDevCommand` 在 `http://localhost:3000` 启动 Next dev。启动顺序是 client hydration、lifecycle client selection、subscribe/status/start、readiness validation，然后创建 assistant-ui runtime。Tauri 优先为 Agent Server 保留 `127.0.0.1:2024`，端口冲突时回退到 OS 分配的 loopback ephemeral port。退出时由 Tauri 清理其拥有的 Agent Server process tree。

生产构建：

```powershell
cd apps\desktop
pnpm run build
```

该命令生成 `out/`；`apps/desktop/src-tauri/tauri.conf.json` 的 `frontendDist` 为 `../out`。当前不运行 Next Node server。

## 独立 Frontend 与 Agent Server

只调试 browser layout 时：

```powershell
cd apps\desktop
pnpm run dev
```

普通浏览器没有 Tauri API，生产 lifecycle client 会安全失败；完整 browser E2E 必须使用 `pnpm run test:e2e` 的显式 loopback seam。

独立 Agent Server 诊断：

```powershell
cd apps\backend\agent-server
uv run langgraph dev --config langgraph.json --no-browser --host 127.0.0.1 --port 2024
```

探测 readiness：

```powershell
Invoke-WebRequest http://127.0.0.1:2024/ok
```

## 资源目录

真实静态资源放在 `apps/desktop/public/`，URL 从 `/` 开始。目录不放 generated placeholder；在用户加入至少一个真实文件前，public-resource E2E 会明确保持未满足。

## 常用验证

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

跨 owner 的命令和限制见 [测试](testing.md)、[故障排查](troubleshooting.md) 及 [Desktop 文档](../../apps/desktop/docs/README.md)。
