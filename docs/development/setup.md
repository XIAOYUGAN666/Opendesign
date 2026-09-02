# 开发环境

最后核实：2026-09-01

命令假定在 Windows PowerShell 中执行。Desktop 默认由 Tauri 启动 Next dev 和本地 Agent Server；只有独立诊断时才手工启动后端。

## 前置条件

- Windows、Git、PowerShell、Rust toolchain、WebView2。
- Node.js `>=22`、Corepack 与 pnpm `11.25.0`；当前 Next.js 16.3.3 要求 Node `>=20.9`。
- Python 3.12.10 与 `uv`。每个 Python deployable unit 使用自己的 `.venv` 和 lock。
- 真实 Agent run 需要 Agent Server 支持的 model credential。
- 真实 RFEM adapter 需要 RFEM 6 与 Dlubal Python schema。

## 初始化

```powershell
cd (git rev-parse --show-toplevel)
.\scripts\sync-python-environments.ps1 -SkipDlubalSchema
cd apps\desktop
corepack enable
pnpm install --frozen-lockfile
```

`apps/desktop/pnpm-workspace.yaml` 使用 `nodeLinker: isolated`，将包内容保存在 `.pnpm` virtual store，根 `node_modules` 只保留直接依赖的链接。它还明确批准当前平台需要的 native dependency build scripts，并拒绝 `core-js-pure` 的非功能性 postinstall 横幅；新增或更新这些依赖时必须重新审查该 allowlist。

运行真实 RFEM 时去掉 `-SkipDlubalSchema`。不要在仓库根目录创建共享 Python environment。

## 配置 owner

Agent Server 的 `apps/backend/agent-server/.env` 只保存 model 与可选 LangSmith/Neo4j 等配置：

```powershell
cd apps\backend\agent-server
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Tauri 的 `apps/desktop/src-tauri/.env` 只保存 launcher protocol 所需 host、port、assistant ID 与 readiness timeout：

```powershell
cd apps\desktop\src-tauri
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Frontend 不读取 model credential，也不使用 `VITE_*`。生产 Agent Server URL 与 assistant ID 由 Tauri runtime validation 后作为 props 传入 Chat。

## 启动 Desktop

```powershell
cd (git rev-parse --show-toplevel)\apps\desktop
pnpm run tauri dev
```

Tauri `beforeDevCommand` 在 `http://localhost:3000` 启动 Next dev。启动顺序为 Desktop client hydration、Tauri control-plane selection、subscribe/status/start、readiness validation，然后创建 assistant-ui LangChain runtime。应用退出时 Tauri 清理其拥有的 Agent Server process tree。

不要在 port 3000 启动第二个 Frontend。production `next build` 生成 `out/`，Tauri `frontendDist` 指向 `../out`；不要运行 `next start`。

## 独立 Frontend

只调试 browser layout 时可运行：

```powershell
cd apps\desktop
pnpm run dev
```

普通浏览器没有 Tauri API，production control plane 会安全失败。完整 browser E2E 必须使用 `pnpm run test:e2e` 提供的显式 loopback seam；不要创建 production `.env.local` 绕过 Tauri。

## 独立 Agent Server 诊断

```powershell
cd apps\backend\agent-server
uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024
Invoke-WebRequest http://127.0.0.1:2024/ok
```

该命令不会登记 Tauri lifecycle state。Desktop 正常路径仍使用 Tauri-owned process。

## RFEM Provider 诊断

```powershell
cd apps\backend\mcp-providers\dlubal-rfem
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
$env:OPENDESIGN_ENV_FILE = (Resolve-Path .env).Path
$env:PORT = "8765"
uv run python -m dlubal_rfem_mcp
```

手工 Provider 不会自动成为 Tauri registry 的 healthy process，也不证明真实 RFEM end-to-end。

## 当前不会完成的事项

- static export 不提供 Route Handler、Server Action、Middleware 或 Next Node server。
- Settings、Plugins、Projects、多会话、恢复桥接和完整 tool/approval UI 未实现。
- ArtifactPane 没有真实 preview/data。
- `apps/backend/api-server` 仍是目标容器。
