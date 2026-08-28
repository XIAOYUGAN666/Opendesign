Last verified: 2026-08-28

# Dlubal RFEM MCP Provider

这是当前唯一实现的工程软件 Provider。它把本机 Dlubal RFEM 6 Python API 适配成 FastMCP HTTP server；不负责编排 Agent，也不安装、启动或监督自身进程。跨层职责见 [Provider architecture](../docs/architecture.md)。

## Prerequisites

- Windows 与可用的 Dlubal RFEM 6 安装；
- 仓库约定的 Python 3.12.10 和 `uv`；package 元数据允许 Python `>=3.12`；
- package 自己的依赖环境，其中锁定 `dlubal.api==2.14.13`；
- 用于连接 RFEM API 的 key。若要让 `health_check` 报告 API `connected` 或执行 `run_rfem_script`，RFEM 6 还必须正在运行；`inspect_rfem_api` 只反射已安装 API，不要求 RFEM 进程运行。

## Configuration and start

从模板建立本地、Git 忽略的 `.env`：

```powershell
cd apps/backend/mcp-providers/dlubal-rfem
Copy-Item .env.example .env
$env:OPENDESIGN_ENV_FILE = (Resolve-Path .env).Path
uv sync --extra test
uv run python -m dlubal_rfem_mcp
```

Server 监听 `127.0.0.1`，使用 `PORT`（默认 `8765`），MCP path 为 `/mcp`。Desktop 启动时会设置端口、`OPENDESIGN_ENV_FILE` 和私有 control token；不要把这些 lifecycle 字段写进 Agent MCP config。

RFEM 配置项：

| Variable | Default | Purpose |
| --- | --- | --- |
| `DLUBAL_RFEM_API_KEY` | empty | RFEM API key；若为空则尝试 Dlubal 官方 `config.ini`。 |
| `DLUBAL_RFEM_API_KEY_NAME` | `default` | 官方 `config.ini` 中 `[api_keys]` 的 key name。 |
| `DLUBAL_RFEM_API_URL` | `localhost` | RFEM API host。 |
| `DLUBAL_RFEM_API_PORT` | `9000` | RFEM API port。 |
| `DLUBAL_RFEM_EXE_PATH` | standard install path or discovered install | 可选 RFEM executable path。 |

官方 key fallback 先查 `%LOCALAPPDATA%\Dlubal\api\config.ini`，再查实际 RFEM 安装目录下 `Lib\site-packages\dlubal\api\config.ini`。加载 RFEM connection 设置时，`OPENDESIGN_ENV_FILE` 必须指向存在的环境文件；进程环境中的 `DLUBAL_RFEM_*` 值可覆盖该文件。Server composition 和 `inspect_rfem_api` 本身不要求先建立 RFEM connection。不要把真实 key 放进源码、Agent Server 环境或文档。

## Exactly three tools

| Tool | Contract and use |
| --- | --- |
| `health_check` | 只读检查 Provider 配置、RFEM 安装/进程/API 和执行 gate，并返回 declared/visible tools。它不是 Tauri readiness 的替代品。 |
| `inspect_rfem_api` | 只读查询本机已安装 API 的 class、field、enum、relation 或 `app.*` method signature；不连接 RFEM。 |
| `run_rfem_script` | 对 RFEM 执行实际读取或写入。Provider 把它标为非只读、destructive、非 idempotent，并在一次性 worker 中运行。 |

当 class/field/enum/method 名称或 signature 不确定时，先调用 `inspect_rfem_api`，再把确认过的标识符用于 `run_rfem_script`。写入前还应查询目标模型、对象和前置条件；timeout、断连或错误后外部状态可能未知，必须重新查询后再决定是否重试。成功返回也不等于工程后置条件已验证。

## Visibility and approval

FastMCP 启动时三个工具均可见。Desktop/Tauri 可通过 bearer-protected `/opendesign/visibility/tools` route 在当前 Provider 进程内切换工具；禁用项会从 MCP `tools/list` 消失。该设置当前不持久化，Provider 重启会重建 app。

可见性只控制 Agent 能否发现工具。`run_rfem_script` 是否执行仍由 Agent Server 的 approval/HITL 策略决定；control token 不传给私有 worker。

## Guardrails and limits

- `run_rfem_script` 先做 AST/input validation，再进入 single-flight、一次性私有 worker；busy 请求不排队。
- 父进程 deadline 为 120 秒；用户 stdout 最多保留 262,144 bytes，worker stderr 最多保留 65,536 bytes；超时会尝试 terminate/kill/reap。
- 每次 worker 使用 fresh RFEM connection。方向识别失败时 fail closed；关闭连接失败只添加 `connectionCleanupFailed` warning。
- AST/input 检查和 private worker 是 guardrails，不是 OS sandbox。当前没有 CPU/memory quota、RFEM rollback 或 calculation cancellation。

## Validation

```powershell
cd apps/backend/mcp-providers/dlubal-rfem
uv run --extra test python -m pytest -q
```

自动化测试覆盖 FastMCP 工具列表、schemas/annotations/tags、visibility route、设置、session、introspection、AST guardrails、runner 和 worker 失败路径。它们不连接真实 RFEM 实例，因此当前没有自动化的真实 RFEM end-to-end 证据。

跨层验证命令和已知 Tauri 测试限制见 [`docs/development/testing.md`](../../../../docs/development/testing.md)。
