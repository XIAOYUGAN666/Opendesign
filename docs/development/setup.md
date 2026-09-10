# 开发环境

最后核实：2026-09-10

命令假定在 Windows PowerShell 中执行。默认完整 Desktop 模式由 Tauri 启动 Next dev 和开发态 `apps/backend/agent-server`；独立完整浏览器模式需要在另一个终端手工启动 Agent Server。`apps/backend/mcp-providers` 本轮不由 Tauri 启动或管理。

## 前置条件

- Windows、Git、PowerShell、Rust toolchain、WebView2。
- Node.js `>=22`、Corepack、pnpm `11.25.0`。
- Python 3.12 与 `uv`；每个 Python deployable unit 使用自己的 environment 和 lock。
- Docker Desktop 中 operator-managed PostgreSQL 18，loopback `127.0.0.1:5432`；正式 `opendesign` database 只由 Alembic migration 使用，integration test 仅在同一实例创建/删除唯一命名的临时 database。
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

API Server 的 `apps/backend/api-server/.env` 是本机忽略文件，保存 operator-managed PostgreSQL URL、两个非空且不同的 API principal 值、allowed origins 和可选 data directory；不要提交、复制进 Desktop 或打印它。示例只保留空值：

```powershell
cd apps\backend\api-server
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
uv run --frozen alembic upgrade head
uv run --frozen alembic current
```

Tauri 启动 API child 时会为该 app lifetime 覆盖 principal 并传入 app-local data directory；child 仍从本 API project 的 `.env` 读取 PostgreSQL URL。不要把 `DATABASE_URL`、API token 或 raw workspace path 加入 Frontend 环境、Agent Server 环境或 Tauri config。

## 启动 Desktop

```powershell
cd (git rev-parse --show-toplevel)\apps\desktop
pnpm run tauri dev
```

Tauri `beforeDevCommand` 在 `http://localhost:3000` 启动 Next dev。Desktop application `Builder::setup` 先异步启动 API child 并验证精确 `/ok`，成功时只把 API URL 注入随后启动的 Agent Server；两个 child ready 后触发一次受保护且幂等的 legacy Thread Project migration。API failure 不阻断 Agent Server，但不会触发依赖 API 的 migration。Frontend hydration 后只做 Agent/API lifecycle client selection、subscribe/status，ready 后由 `MyAssistantProvider` 创建唯一的 assistant-ui runtime。页面刷新不会重新启动 child；用户明确 retry 只重试相应 lifecycle。Tauri 优先为 Agent Server 保留 `127.0.0.1:2024`，端口冲突时回退到 OS 分配的 loopback ephemeral port，并在退出时先清理 Agent 再清理 API process tree。当前 Chat path 已包含 Project catalog、native folder picker、preflight、relink 和按 Project 分组的 Thread sidebar；真实 WebView 交互仍需单独 smoke。

Project UX 的正常路径是：仅在初始空 Thread 的 Composer 下方以轻量 `ProjectPreflightBar` 选择或创建 managed/linked Project；它是白色输入框下方的承托层，只显示项目选择、类型和必要的恢复操作，不重复显示不可发送的文字原因。managed create 在默认位置按项目名称创建文件夹，linked Project 通过 Tauri native picker 产生一次性 intent 并使用所选文件夹的安全 display name，不要求重复输入项目名称。原始路径只在 Rust/API internal boundary 使用，Frontend 只接收安全的 display data。选择会随新 Thread 写入不可变 Project/binding metadata；New 会清空 draft selection，对话开始后不再显示该栏，Project 不可用或 migration/busy 时 Send 保持禁用并以无障碍说明提供原因。Phase 2 即使 Project 有效，server-side run admission 仍返回 `E2B_UNAVAILABLE`。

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

可选的真实静态资源放在 `apps/desktop/public/`，URL 从 `/` 开始。目录不放 generated placeholder；public 资源当前不属于 Phase 2 E2E 门禁。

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

API verification：

```powershell
cd apps\backend\api-server
uv run --frozen pytest tests/unit -q
# API_SERVER_TEST_ADMIN_URL 只在当前 shell 指向 maintenance database；不要写入 .env。
uv run --frozen pytest tests/integration -q
uv run --frozen alembic current
```
