# MCP Servers 架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28
Scope: `apps/mcp-servers`

`apps/mcp-servers` 存放 OpenDesign 第一方 MCP server 应用。每个子目录都是一个独立 FastMCP package，用自己的 Python runtime、`pyproject.toml`、`uv.lock` 和测试维护工具实现。

当前实现说明：

- `apps/mcp-servers/dlubal-rfem` 已存在，包含 `server.py`、`pyproject.toml`、`uv.lock`、`dlubal_rfem_mcp_server/` 和 tests。
- `server.py` 使用 FastMCP HTTP transport，默认 host 为 `127.0.0.1`，endpoint path 为 `/mcp`，端口从 `PORT` 环境变量读取，默认 `8765`。
- `dlubal_rfem_mcp_server.app.TOOL_NAMES` 当前列出 18 个 RFEM tools。
- 该 package 当前没有 `.python-version`；本仓库统一 Python 3.12.10 由 `scripts/sync-python-environments.ps1` 在创建 `.venv` 时强制。

## 当前边界

MCP server 负责：

- 使用 FastMCP 3.x 定义 tools、参数类型、docstring 和返回值。
- 通过 MCP HTTP endpoint 暴露 `initialize`、`tools/list` 和 `tools/call`。
- 管理自己连接外部产品或本地 SDK 所需的 provider 代码。
- 在包内维护单元测试、配置测试和工具 contract 测试。

MCP server 不负责：

- 启动、停止或监督自己的长期运行进程。
- 选择哪些 tools 对用户可用。
- 写入 Agent Server 的 graph、agent runtime 或 Deep Agents 配置。
- 维护自研 MCP manifest、tool-contracts schema 或自定义工具协议。

这些职责分别属于 Desktop Host、用户授权 UI、LangChain MCP adapter 和 FastMCP/MCP 官方协议。

## 目录结构

```txt
apps/mcp-servers/
  <provider>/
    pyproject.toml
    uv.lock
    server.py
    <provider_python_package>/
    tests/
```

当前第一方 provider：

```txt
apps/mcp-servers/dlubal-rfem
```

## Runtime Contract

Desktop Host 是本地 MCP server 生命周期控制面。它为每个显式启用的 provider 选择端口、工作目录、Python 解释器和环境变量，并在健康检查通过后写入 official MCP client config：

```json
{
  "servers": {
    "dlubal-rfem-mcp_server": {
      "transport": "http",
      "url": "http://127.0.0.1:<port>/mcp"
    }
  }
}
```

Agent Server 只读取这个 official MCP config，并通过 LangChain MCP adapter 加载 tools。Agent Server 不读取 MCP server 的本地进程参数，也不从本地文件复制工具 schema。

## FastMCP Rules

- 新 server 必须使用 FastMCP 3.x。
- HTTP endpoint 默认使用 `/mcp`。
- 工具 schema 来自 FastMCP 对 type hints、Pydantic model 和 docstring 的官方解析。
- 工具发现以运行中 server 的 MCP `tools/list` 为准。
- 工具调用以 MCP `tools/call` 为准。
- 不新增 `manifest.json`、`tool-contracts` 或自研 adapter schema。

## Development Flow

新增 provider 时：

1. 在 `apps/mcp-servers/<provider>` 下创建独立 uv project。
2. 在 `pyproject.toml` 中声明 `fastmcp>=3.0.0,<4` 和 provider SDK 依赖。
3. 提供 `uv.lock`，并按仓库 Python 版本策略固定或同步 Python runtime。
4. 在 `server.py` 中启动 FastMCP HTTP server，并使用 `/mcp` path。
5. 在包内测试 FastMCP app 的 tool list 和关键 tool call。
6. 在 Desktop Host 中添加 lifecycle adapter，负责 install preflight、launch spec、health spec 和 server id。
7. 更新本文件、`agent-harness-contract.md`、Desktop Host 架构文档和开发测试文档。

RFEM provider 的本地验证：

```powershell
cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest -q
```

Desktop Host lifecycle 验证：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test rfem_runtime_tests --test mcp_command_tests --test plugin_catalog_tests
```

## Packaging Policy

`apps/mcp-servers` 虽然位于 `apps`，但每个 provider 仍然是独立 Python package。它不是 `apps/agent-server` 的 dependency，也不共享 Agent Server 的 `.venv`、lockfile 或 LangGraph/Deep Agents 依赖。

这个布局表达的是产品边界：MCP server 是 OpenDesign 本地应用能力的一部分，由 Desktop Host 管理生命周期，由 Agent Server 通过官方 MCP client config 消费。
