# 开发测试说明书

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-22
Scope: Windows desktop agent mainline

本文档用于本地开发、冒烟测试和手动联调。当前主线只覆盖这些路径：

- `apps/desktop-host`：Tauri + assistant-ui 桌面宿主。
- `apps/agent-server`：LangGraph Agent Server。
- `packages/mcp-servers/dlubal-rfem`：RFEM MCP server。
- `packages/tool-contracts`：Tool Registry 和 MCP manifest 契约。
- `scripts/smoke-core-loop.ps1`：核心闭环冒烟测试脚本。

## 1. 先决条件

在 PowerShell 中从仓库根目录开始：

```powershell
cd D:\AI\Opendesign
```

Python 依赖分两个虚拟环境，避免 Agent Server 的 LangGraph 依赖和 Dlubal API 依赖互相污染：

```powershell
py -3.12 -m venv .\.venvs\agent-server
py -3.12 -m venv .\.venvs\dlubal-rfem-mcp

.\.venvs\agent-server\Scripts\python.exe -m pip install -e .\apps\agent-server
.\.venvs\agent-server\Scripts\python.exe -m pip install -e .\packages\tool-contracts

.\.venvs\dlubal-rfem-mcp\Scripts\python.exe -m pip install -e ".\packages\mcp-servers\dlubal-rfem[test]"
.\scripts\install-dlubal-pydantic-schema.ps1
```

`install-dlubal-pydantic-schema.ps1` 从本机 RFEM 6.14 随附 Python 包复制 `dlubal.pydantic_schema` 到 `.venvs\dlubal-rfem-mcp`，用于 `list_dlubal_api_files` 和 `get_pydantic_schema`。运行时不通过 `PYTHONPATH` 引用 RFEM 安装目录。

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

## 2. 日常最小检查

改了前端或桌面宿主后，先跑：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run build
```

改了 Tool Registry 或审批 payload 相关代码后，跑：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/toolRegistry.test.ts src/test/approvalPayload.test.ts
```

改了 Tauri/Rust 侧 Tool Registry 存储逻辑后，跑：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test tool_registry_store_tests
cargo check
```

改了 Python 契约、MCP server 或 Agent Server 后，分别跑：

```powershell
cd D:\AI\Opendesign\packages\tool-contracts
D:\AI\Opendesign\.venvs\agent-server\Scripts\python.exe -m pytest

cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
D:\AI\Opendesign\.venvs\dlubal-rfem-mcp\Scripts\python.exe -m pytest

cd D:\AI\Opendesign\apps\agent-server
D:\AI\Opendesign\.venvs\agent-server\Scripts\python.exe -m pytest
```

## 3. 核心冒烟测试

核心冒烟测试用于确认当前主线几个关键层还能连起来：

```powershell
cd D:\AI\Opendesign
.\.venv\Scripts\Activate.ps1
.\scripts\smoke-core-loop.ps1
```

脚本会做这些事：

1. 把 `packages\tool-contracts\examples\tool-registry.current.json` 复制到 `%APPDATA%\OpenDesign\tool-registry\current.json`。
2. 临时启动 RFEM MCP server，监听 `127.0.0.1:8765/mcp`。
3. 验证 `apps/agent-server` 能读取 Tool Registry。
4. 跑桌面端两个 Vitest 测试。
5. 跑 `npm run build`。
6. 跑 Tauri/Rust 的 `cargo test --test tool_registry_store_tests` 和 `cargo check`。
7. 退出时停止临时 RFEM MCP server。

成功结束时会输出：

```text
Core loop smoke checks completed.
```

注意：这个脚本是验证脚本，不是完整开发环境启动脚本。它会覆盖：

```text
%APPDATA%\OpenDesign\tool-registry\current.json
```

脚本结束后 RFEM MCP server 已经停止，但 `current.json` 里仍然可能写着 `http://127.0.0.1:8765/mcp`。如果桌面端继续读取这个文件，而 MCP server 没有重新启动，后续工具调用会连不上。

## 4. 启动桌面端开发模式

只启动 Tauri 桌面宿主：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run tauri dev
```

`npm run tauri dev` 会先执行 `npm run dev`，并等待 Vite dev server：

```text
http://localhost:1420
```

当前 `package.json` 中 `dev` 脚本固定使用 `--port 1420 --strictPort`。如果端口被占用，Vite 会直接失败，不会悄悄换到 `5173`，这样可以避免 Tauri 一直等待错误端口。

如果只想检查前端 dev server，不启动 Tauri：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run dev
```

浏览器访问：

```text
http://localhost:1420
```

## 5. 完整手动联调

完整联调需要三个长期运行的进程：RFEM MCP server、LangGraph Agent Server、Tauri Desktop Host。

### 5.1 准备 Tool Registry

在仓库根目录执行一次：

```powershell
cd D:\AI\Opendesign
New-Item -ItemType Directory -Force "$env:APPDATA\OpenDesign\tool-registry" | Out-Null
Copy-Item ".\packages\tool-contracts\examples\tool-registry.current.json" "$env:APPDATA\OpenDesign\tool-registry\current.json" -Force
```

### 5.2 终端 A：启动 RFEM MCP server

```powershell
cd D:\AI\Opendesign
.\.venv\Scripts\Activate.ps1
cd .\packages\mcp-servers\dlubal-rfem
$env:OPENDESIGN_RFEM_MCP_PORT = "8765"
python .\server.py
```

成功后该进程应保持运行。默认地址是：

```text
http://127.0.0.1:8765/mcp
```

### 5.3 终端 B：启动 LangGraph Agent Server

```powershell
cd D:\AI\Opendesign
cd .\apps\agent-server
D:\AI\Opendesign\.venvs\agent-server\Scripts\langgraph.exe dev --host 127.0.0.1 --port 2024
```

`apps\agent-server\.env` 至少应有：

```text
OPENAI_API_KEY=
OPENDESIGN_TOOL_REGISTRY_PATH=%APPDATA%/OpenDesign/tool-registry/current.json
OPENDESIGN_MODEL=openai:gpt-5.4-mini
```

如果没有可用的 `OPENAI_API_KEY`，桌面界面可能能打开，但真实 agent 对话会失败。

### 5.4 终端 C：启动 Tauri Desktop Host

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run tauri dev
```

桌面端的 LangGraph client 当前指向：

```text
http://127.0.0.1:2024
```

所以终端 B 必须保持运行。

## 6. 常见错误

### `Failed to resolve import "@langchain/langgraph-sdk"`

原因：桌面端代码直接导入 `@langchain/langgraph-sdk`，但依赖没有安装。

处理：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm install
```

如果只缺这个包：

```powershell
npm install @langchain/langgraph-sdk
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
2. `%APPDATA%\OpenDesign\tool-registry\current.json` 是否存在。
3. `current.json` 里的 MCP endpoint 是否指向正在运行的 MCP server。
4. `apps\agent-server\.env` 是否有可用的 `OPENAI_API_KEY`。

### `127.0.0.1:8765` 连接失败

原因通常是 RFEM MCP server 没有运行，或者 smoke 脚本结束后 server 已停止。

处理：

```powershell
cd D:\AI\Opendesign
.\.venv\Scripts\Activate.ps1
cd .\packages\mcp-servers\dlubal-rfem
$env:OPENDESIGN_RFEM_MCP_PORT = "8765"
python .\server.py
```

## 7. 运行后会产生什么

常见产物如下：

- `apps\desktop-host\node_modules\`：npm 依赖目录，体积较大，正常。
- `apps\desktop-host\dist\`：`npm run build` 生成的前端构建产物，正常。
- `apps\desktop-host\src-tauri\target\`：Cargo 编译缓存，体积较大，正常。
- `__pycache__\`：Python 字节码缓存，正常。
- `*.egg-info\`：editable install 或 Python 包元数据，正常。
- `%APPDATA%\OpenDesign\tool-registry\current.json`：本地 Tool Registry 状态文件，会被 smoke 脚本覆盖。

这些目录大多已在 `.gitignore` 中忽略。它们不是业务代码改动。

## 8. 清理缓存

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

清理测试写入的 Tool Registry：

```powershell
Remove-Item -Force "$env:APPDATA\OpenDesign\tool-registry\current.json" -ErrorAction SilentlyContinue
```

如果你有自己的真实 Tool Registry 配置，删除或覆盖前先备份。

## 9. 提交前建议

提交或交给他人前，至少确认：

```powershell
cd D:\AI\Opendesign
git status --short
```

如果改动涉及核心闭环，跑：

```powershell
cd D:\AI\Opendesign
.\.venv\Scripts\Activate.ps1
.\scripts\smoke-core-loop.ps1
```

如果只改桌面端 UI 或依赖，至少跑：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run build
```
