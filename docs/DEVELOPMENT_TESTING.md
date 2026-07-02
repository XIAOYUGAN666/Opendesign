# 开发测试说明书

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-01
Scope: Windows desktop agent mainline

本文档用于本地开发、冒烟测试和手动联调。当前主线覆盖这些路径：

- `apps/desktop-host`：Tauri + assistant-ui 桌面宿主。
- `apps/agent-server`：LangGraph Agent Server + Deep Agents mainline。
- `apps/mcp-servers/dlubal-rfem`：RFEM FastMCP server。
- `scripts/smoke-mainline-local.ps1`：本地主线完整冒烟测试脚本。
- `scripts/smoke-core-loop.ps1`：核心闭环冒烟测试脚本。

## 1. Python 环境规则

本仓库统一使用 Python 3.12.10，并统一用 `uv` 创建和维护 Python 虚拟环境。

```txt
*/.venv
  子项目开发、本地运行和测试环境。只给 uv run、pytest、本地 LangGraph dev 和 MCP server 用。

D:\AI\Opendesign\.venvs
  已废弃，不再使用。

D:\AI\Opendesign\.venv
  已废弃，不再使用。
```

普通测试和本地运行都应进入对应子项目目录后使用 `uv run`，不要使用根目录 `.venv` 或 `.venvs`。

## 2. 初始化 Python 环境

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1
```

强制重建：

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1 -Recreate
```

该脚本会同步 Agent Server 和 RFEM MCP server 的开发测试环境，并把 RFEM 6.14 的 Dlubal schema 依赖安装到 RFEM MCP 环境中。

## 3. 初始化桌面端依赖

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm install
```

如果 npm 因网络中断失败：

```powershell
npm install --fetch-retries=5 --fetch-retry-mintimeout=20000 --fetch-retry-maxtimeout=120000
```

## 4. 日常最小检查

改了 Agent Server：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```

改了 RFEM MCP server：

```powershell
cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest -q
```

改了前端或桌面宿主：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
```

改了 Tauri/Rust 侧逻辑：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check
```

## 5. 冒烟测试

本地主线完整 smoke：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
```

核心闭环 smoke：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-core-loop.ps1
```

这两个脚本都是验证脚本，不是完整开发环境启动脚本。

当前脚本边界：

- `smoke-mainline-local.ps1` 覆盖 Agent Server、desktop React、Tauri Rust 和旧主线扫描。
- `smoke-core-loop.ps1` 覆盖 Agent Server mainline gate、desktop frontend gate 和 Tauri MCP gate。
- `smoke-mainline-local.ps1` 的旧主线扫描会跳过 `.tmp`、`.run`、`.uv-cache`、`.venv`、`dist`、`target`、`node_modules`、`__pycache__` 和 package metadata 等临时/构建目录；这些目录不属于源码扫描事实源。
- RFEM MCP server package pytest 需要单独运行；真实 RFEM E2E 需要安装/配置 RFEM 6，并按 evidence template 记录。

## 6. 启动桌面端开发模式

只启动 Tauri 桌面宿主：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run tauri dev
```

`npm run tauri dev` 会通过 Tauri `beforeDevCommand` 自动启动 `npm run dev`。不要在同一工作区先启动 `npm run dev`，再启动 `npm run tauri dev`；desktop-host 的 Vite dev server 固定使用 strict port `1420`，重复占用会导致 Tauri 等待或 Vite 报错。

只检查前端 dev server：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run dev
```

当前 dev server 固定使用：

```txt
http://localhost:1420
```

## 7. 完整手动联调

完整联调需要三个长期运行的进程：RFEM MCP server、LangGraph Agent Server、Tauri Desktop Host。

### 7.1 终端 A：启动 RFEM MCP server

```powershell
cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
$env:PORT = "8765"
$env:DLUBAL_RFEM_API_KEY = "your-local-key"
uv run python .\server.py
```

`apps\mcp-servers\dlubal-rfem` 当前没有 `.python-version` 文件；统一 Python 3.12.10 由 `scripts\sync-python-environments.ps1` 创建 `.venv` 时保证。

默认地址：

```txt
http://127.0.0.1:8765/mcp
```

### 7.2 RFEM runtime MCP endpoint

第一方 RFEM MCP path 固定为：

```txt
http://127.0.0.1:8765/mcp
```

Agent Server 在运行时通过 `langchain-mcp-adapters` 连接该 endpoint 发现和执行 RFEM MCP tools。手动联调不需要为 Agent Server 创建 `%APPDATA%\OpenDesign\mcp-server-config\current.json`，也不要设置 `OPENDESIGN_MCP_SERVER_CONFIG_PATH` 或 `RFEM_MCP_ENDPOINT` 来覆盖该 endpoint。Tauri/Desktop 仍可把 official MCP client config 作为本地控制面产物写入，但它不是第一方 RFEM Agent Server 工具来源。

### 7.3 终端 B：启动 LangGraph Agent Server

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024
```

`apps\agent-server\.env` 至少应有：

```text
OPENAI_API_KEY=
DEEPSEEK_API_KEY=
```

如果没有可用的模型 API key，桌面界面可能能打开，但真实 agent 对话会失败。当前默认模型是 DeepSeek，Agent Server 的模型环境校验也会读取 OpenAI 和 DeepSeek 配置。

### 7.4 终端 C：启动 Tauri Desktop Host

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run tauri dev
```

桌面端的 LangGraph client 当前指向：

```txt
http://127.0.0.1:2024
```

`npm run tauri dev` 不会启动 LangGraph Agent Server；它只连接已经在 `127.0.0.1:2024` 运行的服务。完整联调时应先保持终端 B 运行，再启动终端 C。

## 8. 常见错误

### `Failed to resolve import "@langchain/langgraph-sdk"`

原因：桌面端依赖没有安装。

处理：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm install
```

### `Waiting for your frontend dev server to start on http://localhost:1420/`

原因通常是 Vite 没有在 `1420` 端口启动，或者端口被占用。

```powershell
Get-NetTCPConnection -LocalPort 1420 -ErrorAction SilentlyContinue
```

如果看到已有 `LISTEN` 进程，先关闭旧的 `npm run dev`、`npm run tauri dev` 或残留的 `node.exe` Vite 进程，再重新运行 `npm run tauri dev`。

### 桌面界面打开，但聊天或工具调用失败

优先检查：

1. LangGraph Agent Server 是否在 `127.0.0.1:2024` 运行。
2. 如果任务需要 RFEM tools，RFEM MCP server 是否在 `127.0.0.1:8765/mcp` 运行。
3. `apps\agent-server\.env` 是否有可用的 `OPENAI_API_KEY`。

### `127.0.0.1:8765` 连接失败

原因通常是 RFEM MCP server 没有运行，或者 smoke 脚本结束后 server 已停止。

```powershell
cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
$env:PORT = "8765"
uv run python .\server.py
```

### Python 环境指向已经删除的解释器

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1 -Recreate
```

## 9. 常见产物

- `apps\desktop-host\node_modules\`：npm 依赖目录。
- `apps\desktop-host\dist\`：前端构建产物。
- `apps\desktop-host\src-tauri\target\`：Cargo 编译缓存。
- `.run\`：本地 smoke、pytest 临时目录和开发日志产物。
- `.tmp\` 或子项目 `.tmp\`：pytest、LangGraph 或临时 runtime 产物，不是源码事实源。
- `.uv-cache\`：本仓库 smoke 脚本使用的局部 `uv` 缓存目录。
- `__pycache__\`：Python 字节码缓存。
- `*.egg-info\`：editable install 或 Python 包元数据。
- `%APPDATA%\OpenDesign\mcp-server-config\current.json`：Desktop Host 本地控制面或未来外部 MCP client config 产物；Agent Server 不再把它作为第一方 RFEM 工具来源。

这些目录大多已在 `.gitignore` 中忽略。它们不是业务代码改动。

## 10. 清理缓存

只在需要释放磁盘、排查缓存问题或重建环境时执行。

```powershell
Remove-Item -Recurse -Force D:\AI\Opendesign\apps\desktop-host\node_modules
Remove-Item -Recurse -Force D:\AI\Opendesign\apps\desktop-host\dist -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force D:\AI\Opendesign\apps\desktop-host\src-tauri\target
Remove-Item -Recurse -Force D:\AI\Opendesign\.run -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force D:\AI\Opendesign\.tmp -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force D:\AI\Opendesign\apps\agent-server\.tmp -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force D:\AI\Opendesign\.uv-cache -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force D:\AI\Opendesign\.venvs -ErrorAction SilentlyContinue
Remove-Item -Force "$env:APPDATA\OpenDesign\mcp-server-config\current.json" -ErrorAction SilentlyContinue
```

## 11. 提交前建议

提交或交给他人前，至少确认：

```powershell
cd D:\AI\Opendesign
git status --short
```

如果改动涉及主线闭环，跑：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
```

## 12. 最近验证记录

2026-07-01 runtime MCP tool registration 变更后实际执行：

```powershell
cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest -q
# 63 passed

cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
# 76 passed

cd D:\AI\Opendesign\apps\desktop-host
npm test
# 22 test files, 51 tests passed
npm run build
# passed; Vite emitted existing large chunk warnings

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
# passed
cargo check
# passed

cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
# passed after legacy scan excluded inaccessible .tmp artifacts
```

真实 RFEM E2E 未包含在自动 smoke 中；该项仍需要本机 RFEM 6 安装/授权和人工 evidence。
