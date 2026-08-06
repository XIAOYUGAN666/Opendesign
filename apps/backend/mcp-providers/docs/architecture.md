---
title: "MCP Providers 架构说明"
owner: "mcp-team"
status: "active"
ssot_level: "secondary"
last_updated: "2026-07-08"
---

# MCP Providers 架构说明

Scope: `apps/backend/mcp-providers`

`apps/backend/mcp-providers` 存放 OpenDesign 第一方 MCP provider package。每个子目录都是一个独立 FastMCP package，用自己的 Python runtime、`pyproject.toml`、`uv.lock` 和测试维护工具实现。

当前实现说明：

- `apps/backend/mcp-providers/dlubal-rfem` 已存在，包含 `pyproject.toml`、`uv.lock`、`dlubal_rfem_mcp/` 和 tests；进程入口是 `python -m dlubal_rfem_mcp`。
- `dlubal_rfem_mcp.__main__` 使用 FastMCP HTTP transport，默认 host 为 `127.0.0.1`，endpoint path 为 `/mcp`，端口从 `PORT` 环境变量读取，默认 `8765`。
- `dlubal_rfem_mcp.tools.TOOL_NAMES` 当前列出 3 个 RFEM tools：`health_check`、`inspect_rfem_api`、`run_rfem_script`。
- RFEM provider 依赖 `dlubal.api==2.14.13`、`fastmcp>=3.0.0,<4` 和 `pydantic==2.11.7`。本机 RFEM 6.14.0013 bundled 环境可显示完整 build 版本 `2.14.13.249`；项目 lockfile 使用公开可解析的 `2.14.13`。
- RFEM API key 只支持两类来源：OpenDesign MCP `.env` / `OPENDESIGN_ENV_FILE` 中的 `DLUBAL_RFEM_API_KEY`；以及 Dlubal 官方 `config.ini`。官方 `config.ini` 先查 `%LOCALAPPDATA%\Dlubal\api\config.ini`，再兼容旧版 `<实际 RFEM bin>\Lib\site-packages\dlubal\api\config.ini`。
- 该 package 当前没有 `.python-version`；本仓库统一 Python 3.12.10 由 `scripts/sync-python-environments.ps1` 在创建 `.venv` 时强制。

## 当前边界

MCP server 负责：

- 使用 FastMCP 3.x 定义 tools、参数类型、docstring 和返回值。
- 通过 MCP HTTP endpoint 暴露 `initialize`、`tools/list` 和 `tools/call`。
- 管理自己连接外部产品或本地 SDK 所需的 provider 代码。
- 在包内维护单元测试、配置测试和工具 contract 测试。
- 对 RFEM，当前只实现官方最小闭环：API health、installed API introspection、受限脚本执行；对象 CRUD / Pydantic schema tools 已移除，不作为已完成能力。

MCP server 不负责：

- 启动、停止或监督自己的长期运行进程。
- 选择哪些 tools 对用户可用。
- 写入 Agent Server 的 graph、agent runtime 或 Deep Agents 配置。
- 维护自研 MCP manifest、tool-contracts schema 或自定义工具协议。

这些职责分别属于 Desktop Host、用户授权 UI、LangChain MCP adapter 和 FastMCP/MCP 官方协议。

## 目录结构

```txt
apps/backend/mcp-providers/
  <provider>/
    pyproject.toml
    uv.lock
    <provider_python_package>/
      __main__.py
    tests/
```

RFEM provider 当前包内结构：

```txt
apps/backend/mcp-providers/dlubal-rfem/
  dlubal_rfem_mcp/
    __main__.py
    logging_config.py
    server.py
    tools.py
    sandbox.py
    settings.py
    session.py
    lifecycle.py
    introspection/
```

当前第一方 provider：

```txt
apps/backend/mcp-providers/dlubal-rfem
```

## Runtime Contract

Desktop Host 是本地 MCP server 生命周期控制面。它为每个显式启用的 provider 选择端口、工作目录、Python 解释器和环境变量，并负责启动、停止、健康检查和进程监督。Desktop Host 不写入 Agent Server 消费的 MCP config；Agent Server 只读取自己的 `apps/backend/agent-server/.mcp.json`。

Desktop Host 同时维护本地 stdout/stderr/lifecycle 日志环形缓冲，并通过前端插件详情页提供只读运行日志视图。这些日志属于 desktop-host 私有 runtime state，只用于诊断启动、健康检查和工具 server 输出，不写入 Agent Server config，也不成为 MCP tool schema 来源。

Agent 侧 MCP client 由 runtime MCP middleware 构造；当前只接受 `apps/backend/agent-server/.mcp.json` 中声明的本地 loopback `http` / `sse` endpoint，并通过 LangChain MCP adapter 加载 tools。在任一路径下，Agent Server 都不读取 MCP server 的本地进程参数、运行日志，也不从本地文件复制工具 schema。

## FastMCP Rules

- 新 server 必须使用 FastMCP 3.x。
- HTTP endpoint 默认使用 `/mcp`。
- 工具 schema 来自 FastMCP 对 type hints、Pydantic model 和 docstring 的官方解析。
- 工具发现以运行中 server 的 MCP `tools/list` 为准。
- 工具调用以 MCP `tools/call` 为准。
- 不新增 `manifest.json`、`tool-contracts` 或自研 adapter schema。

## Development Flow

新增 provider 时：

1. 在 `apps/backend/mcp-providers/<provider>` 下创建独立 uv project。
2. 在 `pyproject.toml` 中声明 `fastmcp>=3.0.0,<4` 和 provider SDK 依赖。
3. 提供 `uv.lock`，并按仓库 Python 版本策略固定或同步 Python runtime。
4. 在 provider package 内提供 `__main__.py`，通过 `python -m <provider_python_package>` 启动 FastMCP HTTP server，并使用 `/mcp` path。
5. 在包内测试 FastMCP app 的 tool list 和关键 tool call。
6. 在 Desktop Host 中添加 lifecycle adapter，负责 install preflight、launch spec、health spec 和 server id。
7. 更新本文件、`agent-harness-contract.md`、Desktop Host 架构文档和开发测试文档。

RFEM provider 的本地验证：

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
```

Desktop Host lifecycle 验证：

```powershell
cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo test --test rfem_runtime_tests --test mcp_command_tests --test plugin_catalog_tests
```

## Packaging Policy

`apps/backend/mcp-providers` 虽然位于 `apps`，但每个 provider 仍然是独立 Python package。它不是 `apps/backend/agent-server` 的 dependency，也不共享 Agent Server 的 `.venv`、lockfile 或 LangGraph/Deep Agents 依赖。

这个布局表达的是产品边界：MCP provider package 是 OpenDesign 本地应用能力的一部分，由 Desktop Host 管理生命周期，由 Agent Server 通过官方 MCP client config 消费。

## RFEM hardening implementation (2026-07)

RFEM provider 的 `run_rfem_script` 已是一次调用一个 private worker 的深模块：120 秒 parent deadline、262,144-byte user stdout、65,536-byte worker stderr、fresh RFEM session、orientation fail-closed 和 best-effort cleanup warning 均由 provider 内部实现。MCP contract 仍只有 FastMCP 三个工具；success 使用 text + structured result，domain failure 使用 MCP error。health 是只读诊断，不能代替 Tauri readiness。未实现 worker CPU/memory quota、RFEM rollback 或 calculation cancellation。
