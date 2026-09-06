# 开发环境

最后核实：2026-09-05

命令假定在 Windows PowerShell 中执行。默认完整 Desktop 模式由 Tauri 启动 Next dev 和开发态 `apps/backend/agent-server`；独立完整浏览器模式需要在另一个终端手工启动 Agent Server。`apps/backend/mcp-providers` 本轮不由 Tauri 启动或管理。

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

Tauri 当前不读取 launcher `.env`，也不从环境变量接受任意 command、host、port 或 assistant ID。固定开发命令、cwd、loopback host、assistant ID 与 readiness policy 由 Rust source 管理；Frontend 不读取 model credential。Agent Server URL 与 assistant ID 由 Tauri runtime validation 后交给 `MyAssistantProvider` 中唯一的官方 runtime；`NEXT_PUBLIC_E2E` 与 `NEXT_PUBLIC_E2E_AGENT_SERVER_URL` 只由 Playwright test seam 使用。

`NEXT_PUBLIC_BROWSER_DEV=1` 与 `NEXT_PUBLIC_BROWSER_AGENT_SERVER_URL=http://127.0.0.1:2024` 只由 `dev:browser` 注入开发浏览器 bundle。它们是公开、build-time inline 的 loopback 配置，不能保存 model credential；production static export 不设置这两个值。

## 启动 Desktop

```powershell
cd (git rev-parse --show-toplevel)\apps\desktop
pnpm run tauri dev
```

Tauri `beforeDevCommand` 在 `http://localhost:3000` 启动 Next dev。Desktop application `Builder::setup` 同时异步启动 Agent Server 并执行 readiness validation；Frontend hydration 后只做 lifecycle client selection、subscribe/status，ready 后由 `MyAssistantProvider` 创建唯一的 assistant-ui runtime。页面刷新不会重新启动 Agent Server；用户点击“重试”时，typed `retry_agent_server` command 才会复用 in-flight operation 或从 stopped/failed 重新启动。Tauri 优先为 Agent Server 保留 `127.0.0.1:2024`，端口冲突时回退到 OS 分配的 loopback ephemeral port，并在退出时清理其拥有的 process tree。

生产构建：

```powershell
cd apps\desktop
pnpm run build
```

该命令生成 `out/`；`apps/desktop/src-tauri/tauri.conf.json` 的 `frontendDist` 为 `../out`。当前不运行 Next Node server。

## 独立 Frontend 与 Agent Server

完整的独立浏览器模式需要两个终端，并固定使用 `2024`：

```powershell
# 终端 1
cd (git rev-parse --show-toplevel)\apps\backend\agent-server
uv run langgraph dev --config langgraph.json --no-browser --host 127.0.0.1 --port 2024
```

```powershell
# 终端 2
cd (git rev-parse --show-toplevel)\apps\desktop
pnpm run dev:browser
```

访问 `http://localhost:3000/`。浏览器 client 先在三秒内验证 `/ok`，再用 LangGraph SDK 查询 graph/name 为 `agent` 的 assistant，成功后才创建真实 assistant-ui runtime、Thread List 和聊天流。`retry` 只重新探测已运行的 server；它不会启动、停止、监管或轮询进程。主 `langgraph.json` 只允许这个 browser origin 的 CORS 访问，Agent Server 仍仅监听 `127.0.0.1`。该模式与 `pnpm run tauri dev` 请依次使用，不能复用 Tauri 可能分配的动态回退端口。

仅预览界面、不连接 Tauri 或 Agent Server 时：

```powershell
cd apps\desktop
pnpm run dev
```

普通浏览器会明确显示“浏览器完整模式未启用”，不会尝试 Tauri IPC；使用 `pnpm run dev:browser` 才能连接本地 Agent Server。完整 browser E2E 使用单独的 `pnpm run test:e2e:browser`。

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
pnpm run test:e2e
```

跨 owner 的命令和限制见 [测试](testing.md)、[故障排查](troubleshooting.md) 及 [Desktop 文档](../../apps/desktop/docs/README.md)。
