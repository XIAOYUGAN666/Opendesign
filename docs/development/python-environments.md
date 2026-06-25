# Python 环境管理

负责人：OpenDesign Team
状态：Active
最后更新：2026-06-25

本仓库统一使用 Python 3.12.10，并统一使用 `uv` 创建、同步和维护 Python 虚拟环境。

## 一句话规则

```txt
.venvs/
  桌面正式运行环境。只给 Tauri 启动本地服务用。

*/.venv
  子项目开发测试环境。只给 uv run、pytest 和本地开发用。

D:\AI\Opendesign\.venv
  已废弃，不再使用。
```

不要在 `.venvs` 里跑普通 pytest。普通测试应进入对应子项目目录后使用 `uv run`。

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

这个脚本会同步五个环境：

```txt
D:\AI\Opendesign\.venvs\agent-server
D:\AI\Opendesign\.venvs\dlubal-rfem-mcp
D:\AI\Opendesign\apps\agent-server\.venv
D:\AI\Opendesign\packages\tool-contracts\.venv
D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem\.venv
```

## 桌面正式运行环境

```txt
D:\AI\Opendesign\.venvs\agent-server
```

这个环境用于让 Tauri 启动本地 LangGraph Agent Server。默认执行文件是：

```txt
D:\AI\Opendesign\.venvs\agent-server\Scripts\langgraph.exe
```

如需覆盖默认路径，可以设置：

```txt
OPENDESIGN_AGENT_SERVER_LANGGRAPH
```

```txt
D:\AI\Opendesign\.venvs\dlubal-rfem-mcp
```

这个环境用于让 Tauri 启动 Dlubal RFEM MCP provider。默认执行文件是：

```txt
D:\AI\Opendesign\.venvs\dlubal-rfem-mcp\Scripts\python.exe
```

如需覆盖默认路径，可以设置：

```txt
OPENDESIGN_RFEM_PYTHON
```

不要随便删除 `.venvs`。这里面的环境属于本地桌面端正式运行环境，删除后会影响 Tauri 启动对应服务。

## 开发测试环境

```txt
D:\AI\Opendesign\apps\agent-server\.venv
```

这个环境用于开发和测试 Agent Server：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```

```txt
D:\AI\Opendesign\packages\tool-contracts\.venv
```

这个环境用于开发、测试 schema contracts，并验证 contract 示例：

```powershell
cd D:\AI\Opendesign\packages\tool-contracts
uv run python -m pytest -q
```

```txt
D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem\.venv
```

这个环境用于开发和测试 Dlubal RFEM MCP server：

```powershell
cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest -q
```

这些子项目 `.venv` 是可丢弃环境。如果它们指向已经删除的 Python 解释器，或者依赖状态变得不一致，可以通过统一脚本重建：

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1 -Recreate
```

## 维护规则

- 全仓库统一使用 Python 3.12.10。
- 所有 Python 虚拟环境统一由 `uv` 创建和维护。
- `.venvs` 只放桌面端正式运行服务需要的环境。
- 子项目 `.venv` 只用于开发和测试。
- 不要创建 `D:\AI\Opendesign\.venvs\tool-contracts`；`tool-contracts` 不是正式运行服务。
- 不要创建或使用 `D:\AI\Opendesign\.venv`；根目录 `.venv` 已废弃。
- 应提交 `pyproject.toml`、`uv.lock`、`.python-version` 这类环境定义文件。
- 不要提交虚拟环境目录本身。
