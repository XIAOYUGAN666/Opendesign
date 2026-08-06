---
title: "Python 环境管理"
owner: "development-team"
status: "active"
ssot_level: "secondary"
diataxis_type: "reference"
last_updated: "2026-08-06"
---

# Python 环境管理

负责人：OpenDesign Team
状态：Active
最后更新：2026-06-28

本仓库统一使用 Python 3.12.10，并统一使用 `uv` 创建、同步和维护 Python 虚拟环境。

## 一句话规则

```txt
*/.venv
  子项目开发、本地运行和测试环境。只给 uv run、pytest、本地 LangGraph dev 和 MCP server 用。

D:\AI\Opendesign\.venvs
  已废弃。不要再创建或依赖根目录聚合虚拟环境。

D:\AI\Opendesign\.venv
  已废弃。不要再使用根目录单一虚拟环境。
```

普通测试和本地运行都应进入对应子项目目录后使用 `uv run`，不要使用根目录 `.venv` 或 `.venvs`。

## 统一同步入口

首次初始化或日常同步：

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1
```

如果 Python 被删除过、虚拟环境损坏，或者需要强制重建：

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1 -Recreate
```

这个脚本会同步两个子项目环境：

```txt
D:\AI\Opendesign\apps\backend\agent-server\.venv
D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem\.venv
```

当前文件事实：

- `apps\backend\agent-server\.python-version` 存在，值为 `3.12.10`。
- `apps\backend\mcp-providers\dlubal-rfem\.python-version` 当前不存在；该环境仍由同步脚本用 `--python 3.12.10` 创建。

## 本地运行环境

### Agent Server

```txt
D:\AI\Opendesign\apps\backend\agent-server\.venv
```

本地 LangGraph Agent Server 从 `apps\backend\agent-server` 目录启动：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024
```

`npm run tauri dev` 当前只启动 Desktop Host 及其 Vite dev server，不会自动启动 Agent Server。手动联调时必须单独保留上面的 `uv run langgraph dev ...` 进程。Tauri 侧显式 Agent Server 控制命令使用同一条 `uv run langgraph ...` 路线；如需临时覆盖为显式 `langgraph.exe` 路径，可以设置：

```txt
OPENDESIGN_AGENT_SERVER_LANGGRAPH
```

### Dlubal RFEM MCP Server

```txt
D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem\.venv
```

这个环境用于开发、测试和本地启动 Dlubal RFEM MCP provider。默认执行文件是：

```txt
D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem\.venv\Scripts\python.exe
```

如需覆盖默认路径，可以设置：

```txt
OPENDESIGN_RFEM_PYTHON
```

## 开发测试命令

Agent Server：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q
```

Dlubal RFEM MCP server：

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
```

这些子项目 `.venv` 是可丢弃环境。如果它们指向已经删除的 Python 解释器，或者依赖状态变得不一致，可以通过统一脚本重建：

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1 -Recreate
```

## 本地临时目录

```txt
D:\AI\Opendesign\.run
```

本地 smoke、pytest 临时目录和开发日志产物。可以删除；脚本会按需重建。

```txt
D:\AI\Opendesign\.uv-cache
```

本仓库 smoke 脚本使用的局部 `uv` 缓存目录。可以删除；下次运行 `uv` 或 smoke 脚本会按需重建。

## 维护规则

- 全仓库统一使用 Python 3.12.10。
- 所有 Python 虚拟环境统一由 `uv` 创建和维护。
- `apps\backend\agent-server` 和 `apps\backend\mcp-providers\dlubal-rfem` 分别使用自己的 `.venv`。
- 不要创建或使用 `D:\AI\Opendesign\.venvs`。
- 不要创建或使用 `D:\AI\Opendesign\.venv`。
- 应提交 `pyproject.toml`、`uv.lock` 这类环境定义文件；package-level `.python-version` 应补齐时，必须与 `scripts\sync-python-environments.ps1` 的 `3.12.10` 保持一致。
- 不要提交虚拟环境目录、`.run` 或 `.uv-cache`。
