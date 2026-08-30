# 开发环境

最后核实：2026-08-30

命令假定在 Windows PowerShell 中执行，起点为仓库根目录，除非命令显式切换目录。当前 Desktop 开发路径由 Tauri 自动启动和监管本地 Agent Server；不再要求先手工启动 Agent Server。

## 前置条件

- Windows、Git、PowerShell、Rust toolchain 与 WebView2。
- Python 3.12.10、`uv`。各 Python deployable unit 使用自己的 `.venv`，禁止仓库根目录共享环境。
- Node.js `>=22` 与 npm（`apps/desktop/package.json` 的 engine floor）。
- 需要真实 Agent run 时，准备 Agent Server 支持的 model credential；Task 14 的真实 model smoke 尚未验证。
- 仅运行 RFEM adapter 时需要 RFEM 6 及其 Dlubal Python API/schema 文件。

## 初始化

```powershell
cd (git rev-parse --show-toplevel)
.\scripts\sync-python-environments.ps1 -SkipDlubalSchema
cd apps\desktop
npm ci
```

要运行真实 RFEM adapter，去掉 `-SkipDlubalSchema`；脚本会为 Agent Server 与 Provider 分别准备 locked `.venv`。不要共享 lock、`.venv` 或 environment file。

## 两个本地配置 owner

1. Agent Server 的 `apps/backend/agent-server/.env` 只保存 model、可选 LangSmith/Neo4j 等 Agent credential/config。按需从 `.env.example` 创建，绝不提交或打印 secret：

```powershell
cd (git rev-parse --show-toplevel)
cd apps\backend\agent-server
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

2. Tauri host 的 `apps/desktop/src-tauri/.env` 只保存启动协议需要的 host、port、assistant ID 与 readiness timeout：

```powershell
cd (git rev-parse --show-toplevel)
cd apps\desktop\src-tauri
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Tauri 从这个文件读取 `OPENDESIGN_AGENT_SERVER_HOST`、`OPENDESIGN_AGENT_SERVER_PORT`、`OPENDESIGN_AGENT_SERVER_ASSISTANT_ID` 和 `OPENDESIGN_AGENT_SERVER_READINESS_TIMEOUT_MS`，并以固定的 `uv run langgraph dev --config langgraph.json --no-browser --no-reload` 命令在 Agent Server project cwd 启动。React 不读取 `VITE_LANGGRAPH_*`，也不读取或持有 model credential。

## 启动 Desktop

```powershell
cd (git rev-parse --show-toplevel)\apps\desktop
npm run tauri dev
```

Tauri 的 `beforeDevCommand` 会在严格端口 1420 启动 Vite；不要在该端口启动第二个 `npm run dev`。启动顺序为 Tauri subscribe/query/start、等待 Agent Server 身份和 readiness 校验通过后，React 建立 assistant-ui LangChain runtime。Tauri 应用退出时会清理它拥有的 Agent Server process tree。

## 独立诊断启动 Agent Server（非默认路径）

只有诊断 Agent Server 或调试其自身时才手工启动：

```powershell
cd (git rev-parse --show-toplevel)\apps\backend\agent-server
uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024
Invoke-WebRequest http://127.0.0.1:2024/ok
```

该命令不会登记 Tauri lifecycle state。Desktop 正常路径仍使用 `npm run tauri dev` 的 Tauri-owned process；若端口被占用，先确认不是另一个受 Tauri 管理的实例。

## RFEM Provider（独立诊断）

```powershell
cd (git rev-parse --show-toplevel)\apps\backend\mcp-providers\dlubal-rfem
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
$env:OPENDESIGN_ENV_FILE = (Resolve-Path .env).Path
$env:PORT = "8765"
uv run python -m dlubal_rfem_mcp
```

手工 Provider 不会自动写入 `.mcp.json`，也不会自动成为 Tauri registry 的 healthy process；正式连接应走已校验的 Tauri MCP config path。真实 RFEM end-to-end 仍未验证。

## 当前不会完成的事项

- Settings、Plugins、Projects、project folder workspace 与 production installer 尚未实现。
- ArtifactPane 只有空框架，没有真实 artifact preview/data。
- 工具调用、审批、任务状态与结果摘要 UI 尚未接通到当前 MVP。
- `apps/backend/api-server` 仍是目标容器，不是可启动的当前服务。
