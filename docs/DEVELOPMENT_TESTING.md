# 开发测试说明书

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-25
Scope: Windows desktop agent mainline

本文档用于本地开发、冒烟测试和手动联调。当前主线覆盖这些路径：

- `apps/desktop-host`：Tauri + assistant-ui 桌面宿主。
- `apps/agent-server`：LangGraph Agent Server。
- `packages/mcp-servers/dlubal-rfem`：RFEM MCP server。
- `packages/tool-contracts`：Capability Registry、Tool Runtime State、MCP manifest 和 trace/eval 契约。
- `scripts/smoke-governance-platform.ps1`：治理平台完整冒烟测试脚本。
- `scripts/smoke-core-loop.ps1`：核心闭环冒烟测试脚本。

## 1. Python 环境规则

本仓库统一使用 Python 3.12.10，并统一用 `uv` 创建和维护 Python 虚拟环境。

```txt
.venvs/
  桌面正式运行环境。只给 Tauri 启动本地服务用。

*/.venv
  子项目开发测试环境。只给 uv run、pytest 和本地开发用。

D:\AI\Opendesign\.venv
  已废弃，不再使用。
```

不要在 `.venvs` 里跑普通 pytest；普通测试应进入对应子项目目录后使用 `uv run`。

## 2. 首次初始化或重建 Python 环境

在 PowerShell 中从仓库根目录开始：

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1
```

这个脚本会同步这些环境：

```txt
D:\AI\Opendesign\.venvs\agent-server
D:\AI\Opendesign\.venvs\dlubal-rfem-mcp
D:\AI\Opendesign\apps\agent-server\.venv
D:\AI\Opendesign\packages\tool-contracts\.venv
D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem\.venv
```

如果你删除过 Python、虚拟环境已经损坏，或者想强制重建：

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1 -Recreate
```

`sync-python-environments.ps1` 会调用 `install-dlubal-pydantic-schema.ps1`，把本机 RFEM 6.14 随附的 `dlubal.pydantic_schema` 安装到 RFEM MCP 相关环境中。运行时不通过 `PYTHONPATH` 引用 RFEM 安装目录。

## 3. 首次初始化桌面端依赖

如果是第一次配置桌面端依赖：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm install
```

如果 npm 因网络中断失败，例如 `ECONNRESET`，先重试：

```powershell
npm install --fetch-retries=5 --fetch-retry-mintimeout=20000 --fetch-retry-maxtimeout=120000
```

国内网络不稳定时，可以临时切换 registry：

```powershell
npm config set registry https://registry.npmmirror.com
npm install
```

## 4. 日常最小检查

改了 Agent Server 后：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```

改了 contracts、schema 示例或 trace/eval 契约后：

```powershell
cd D:\AI\Opendesign\packages\tool-contracts
uv run python -m pytest -q
```

改了 RFEM MCP server 后：

```powershell
cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest -q
```

改了前端或桌面宿主后：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
```

改了 Tauri/Rust 侧逻辑后：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check
```

## 5. 冒烟测试

完整治理平台冒烟测试：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-governance-platform.ps1
```

成功结束时会输出：

```text
Governance platform smoke checks completed.
```

核心闭环冒烟测试：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-core-loop.ps1
```

成功结束时会输出：

```text
Core loop smoke checks completed.
```

这两个脚本都是验证脚本，不是完整开发环境启动脚本。脚本会写入本地 `%APPDATA%\OpenDesign` 下的测试状态文件。

## 6. 启动桌面端开发模式

只启动 Tauri 桌面宿主：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run tauri dev
```

`npm run tauri dev` 会先执行 `npm run dev`，并等待 Vite dev server：

```text
http://localhost:1420
```

当前 `package.json` 中 `dev` 脚本固定使用 `--port 1420 --strictPort`。如果端口被占用，Vite 会直接失败，不会悄悄换到 `5173`。

如果只想检查前端 dev server，不启动 Tauri：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run dev
```

浏览器访问：

```text
http://localhost:1420
```

## 7. 完整手动联调

完整联调需要三个长期运行的进程：RFEM MCP server、LangGraph Agent Server、Tauri Desktop Host。

### 7.1 准备本地治理状态文件

在仓库根目录执行一次：

```powershell
cd D:\AI\Opendesign
New-Item -ItemType Directory -Force "$env:APPDATA\OpenDesign\capability-registry" | Out-Null
New-Item -ItemType Directory -Force "$env:APPDATA\OpenDesign\tool-runtime-state" | Out-Null
Copy-Item ".\packages\tool-contracts\examples\capability-registry.example.json" "$env:APPDATA\OpenDesign\capability-registry\current.json" -Force
Copy-Item ".\packages\tool-contracts\examples\tool-runtime-state.example.json" "$env:APPDATA\OpenDesign\tool-runtime-state\current.json" -Force
```

### 7.2 终端 A：启动 RFEM MCP server

```powershell
cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
$env:OPENDESIGN_RFEM_MCP_PORT = "8765"
D:\AI\Opendesign\.venvs\dlubal-rfem-mcp\Scripts\python.exe .\server.py
```

成功后该进程应保持运行。默认地址是：

```text
http://127.0.0.1:8765/mcp
```

### 7.3 终端 B：启动 LangGraph Agent Server

```powershell
cd D:\AI\Opendesign\apps\agent-server
D:\AI\Opendesign\.venvs\agent-server\Scripts\langgraph.exe dev --host 127.0.0.1 --port 2024
```

`apps\agent-server\.env` 至少应有：

```text
OPENAI_API_KEY=
OPENDESIGN_CAPABILITY_REGISTRY_PATH=%APPDATA%/OpenDesign/capability-registry/current.json
OPENDESIGN_TOOL_RUNTIME_STATE_PATH=%APPDATA%/OpenDesign/tool-runtime-state/current.json
```

如果没有可用的 `OPENAI_API_KEY`，桌面界面可能能打开，但真实 agent 对话会失败。

### 7.4 终端 C：启动 Tauri Desktop Host

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run tauri dev
```

桌面端的 LangGraph client 当前指向：

```text
http://127.0.0.1:2024
```

所以终端 B 必须保持运行。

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

检查端口：

```powershell
Get-NetTCPConnection -LocalPort 1420 -ErrorAction SilentlyContinue
```

单独启动前端确认：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run dev
```

### `ECONNRESET` 或 `network aborted`

原因通常是 npm 下载包时网络连接被中断。

处理：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm install --fetch-retries=5 --fetch-retry-mintimeout=20000 --fetch-retry-maxtimeout=120000
```

必要时切换 registry：

```powershell
npm config set registry https://registry.npmmirror.com
npm install
```

### 桌面界面打开，但聊天或工具调用失败

优先检查：

1. LangGraph Agent Server 是否在 `127.0.0.1:2024` 运行。
2. `%APPDATA%\OpenDesign\capability-registry\current.json` 是否存在。
3. `%APPDATA%\OpenDesign\tool-runtime-state\current.json` 是否存在。
4. capability registry 里的 MCP endpoint 是否指向正在运行的 MCP server。
5. `apps\agent-server\.env` 是否有可用的 `OPENAI_API_KEY`。

### `127.0.0.1:8765` 连接失败

原因通常是 RFEM MCP server 没有运行，或者 smoke 脚本结束后 server 已停止。

处理：

```powershell
cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
$env:OPENDESIGN_RFEM_MCP_PORT = "8765"
D:\AI\Opendesign\.venvs\dlubal-rfem-mcp\Scripts\python.exe .\server.py
```

### Python 环境指向已经删除的解释器

处理：

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1 -Recreate
```

## 9. 运行后会产生什么

常见产物如下：

- `apps\desktop-host\node_modules\`：npm 依赖目录，体积较大，正常。
- `apps\desktop-host\dist\`：`npm run build` 生成的前端构建产物，正常。
- `apps\desktop-host\src-tauri\target\`：Cargo 编译缓存，体积较大，正常。
- `__pycache__\`：Python 字节码缓存，正常。
- `*.egg-info\`：editable install 或 Python 包元数据，正常。
- `%APPDATA%\OpenDesign\capability-registry\current.json`：本地 Capability Registry 状态文件。
- `%APPDATA%\OpenDesign\tool-runtime-state\current.json`：本地工具运行状态文件。

这些目录大多已在 `.gitignore` 中忽略。它们不是业务代码改动。

## 10. 清理缓存

只在需要释放磁盘、排查缓存问题或重建环境时执行。

清理桌面端 npm 依赖后，需要重新 `npm install`：

```powershell
Remove-Item -Recurse -Force D:\AI\Opendesign\apps\desktop-host\node_modules
```

清理前端构建产物：

```powershell
Remove-Item -Recurse -Force D:\AI\Opendesign\apps\desktop-host\dist -ErrorAction SilentlyContinue
```

清理 Rust/Cargo 缓存：

```powershell
Remove-Item -Recurse -Force D:\AI\Opendesign\apps\desktop-host\src-tauri\target
```

清理测试写入的本地治理状态：

```powershell
Remove-Item -Force "$env:APPDATA\OpenDesign\capability-registry\current.json" -ErrorAction SilentlyContinue
Remove-Item -Force "$env:APPDATA\OpenDesign\tool-runtime-state\current.json" -ErrorAction SilentlyContinue
```

如果你有自己的真实本地配置，删除或覆盖前先备份。

## 11. 提交前建议

提交或交给他人前，至少确认：

```powershell
cd D:\AI\Opendesign
git status --short
```

如果改动涉及核心闭环或治理平台，跑：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-governance-platform.ps1
```

如果只改桌面端 UI 或依赖，至少跑：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run build
```
