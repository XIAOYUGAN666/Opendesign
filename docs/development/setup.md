# 开发环境

最后核实：2026-08-28

本指南是当前已实现 OpenDesign runtime 的本地开发入口。命令假定在 Windows PowerShell 中执行，且起点为仓库根目录，除非命令显式切换目录。

## 前置条件

- Windows、Git 和 PowerShell。
- Python 3.12.10 与 uv。Python 3.12.10 是仓库政策；agent-server 的 pyproject.toml 当前接受 >=3.11，这是已记录的 manifest-policy mismatch，不表示可以创建共享或其他版本环境。
- Node.js 20 或更高版本与 npm，见 apps/desktop/package.json。
- Rust toolchain，以及 Tauri v2 所需的 Windows 与 WebView2 前置条件。
- 仅在开发或真实运行 RFEM Provider 时需要 RFEM 6 及其 Dlubal Python API/schema 文件。
- Agent Server 的有效 model credential；当前环境加载器要求 OPENAI_API_KEY 与 DEEPSEEK_API_KEY 均存在。

每个可部署 Python 单元拥有自己的环境。允许的环境是 apps/backend/agent-server/.venv 和 apps/backend/mcp-providers/dlubal-rfem/.venv；不要创建或使用仓库根目录 virtual environment。

## 初始化仓库

在根目录同步两个 Python project：

~~~powershell
cd (git rev-parse --show-toplevel)
.\\scripts\\sync-python-environments.ps1
~~~

该脚本创建或复用各 project 由 uv 管理的 .venv，执行对应 locked sync，以 editable mode 安装带 test extra 的 RFEM Provider，并安装本地 Dlubal schema。schema 是默认步骤，需要兼容的已安装 RFEM 文件。仅在有意准备不 import 或运行真实 RFEM adapter 的环境时使用 SkipDlubalSchema：

~~~powershell
cd (git rev-parse --show-toplevel)
.\\scripts\\sync-python-environments.ps1 -SkipDlubalSchema
~~~

安装 Desktop dependency：

~~~powershell
cd (git rev-parse --show-toplevel)
cd apps\\desktop
npm ci
~~~

不要在 Agent Server 与 Provider project 之间共享 lock file、.venv 或 environment file。

## Agent Server

建立本地 environment file（不覆盖已有文件），再填入所需 secret；不要提交 .env。

~~~powershell
cd (git rev-parse --show-toplevel)
cd apps\\backend\\agent-server
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024
~~~

langgraph.json 从 app/agent/agent.py:agent 导出 graph agent。开始 Desktop conversation 前确认 readiness：

~~~powershell
Invoke-WebRequest http://127.0.0.1:2024/ok
~~~

runtime MCP discovery 读取 apps/backend/agent-server/.mcp.json。正常的已校验写入路径归 Tauri；.mcp.example.json 仅说明独立诊断可接受的 loopback HTTP 形状。

## RFEM Provider

在 Provider 自己的 .env 中提供 RFEM API key，或在 Dlubal 支持的 config.ini 中配置具名 key；不要提交 .env。

~~~powershell
cd (git rev-parse --show-toplevel)
cd apps\\backend\\mcp-providers\\dlubal-rfem
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
$env:OPENDESIGN_ENV_FILE = (Resolve-Path .env).Path
$env:PORT = "8765"
uv run python -m dlubal_rfem_mcp
~~~

PORT 是 Provider 的 MCP HTTP port，默认 8765；DLUBAL_RFEM_API_PORT 是独立的 RFEM application API port，默认 9000。Agent connection entry 必须与运行中的 MCP port 一致。

## Desktop

按需创建 apps/desktop/.env，并核实：

- VITE_LANGGRAPH_API_URL 指向实际运行的 Agent Server；上例通常为 http://127.0.0.1:2024。
- VITE_LANGGRAPH_ASSISTANT_ID 指向该 server 暴露的 graph/assistant；本地 langgraph.json key 是 agent。

~~~powershell
cd (git rev-parse --show-toplevel)
cd apps\\desktop
npm run tauri dev
~~~

Tauri 的 beforeDevCommand 会在严格端口 1420 启动 Vite；不要在该端口启动第二个 npm run dev。

## 不会自动完成的事项

- 当前 React 不调用 start_agent_server；npm run tauri dev 会启动 Vite 与 Tauri host，但 Agent Server 在当前前端开发中必须已健康或单独启动。
- 当前 React 也不调用 Provider lifecycle command。终端启动的 Provider 不会自动成为 Tauri 已登记的健康 process state。
- 手工启动 Provider 不会自动创建或校验 Agent Server .mcp.json entry。
- 安装 Python dependency 不会安装或启动 RFEM 6、创建 API credential，亦不证明真实 RFEM end-to-end 结果。
- apps/backend/api-server 是目标容器，当前仓库中不存在，因此没有本地 business API 可设置。
