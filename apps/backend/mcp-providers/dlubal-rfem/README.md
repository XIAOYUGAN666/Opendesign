# Dlubal RFEM MCP Server

第一方本地 HTTP MCP server，提供 Dlubal RFEM FastMCP tools。该 package 只提供 MCP server 本身，不负责被 Agent Server 安装或启动，也不作为 Agent 编排层。

当前工具面收敛为官方最小闭环：

- `health_check`：只在需要确认 MCP server / RFEM API 可达性时读取状态。
- `inspect_rfem_api`：在 API identifier 或 signature 不确定时，反射本机已安装 `dlubal.api.rfem` 的对象字段、enum、关系和 `app.*` 方法签名；不连接 RFEM。
- `run_rfem_script`：对 RFEM 执行实际读取或写入；脚本送入 provider 私有的一次性 worker，并使用 fresh RFEM API connection、官方 API modules 与 orientation helpers。

已移除旧的对象 CRUD / Pydantic schema tools；真实对象建模优先通过 `inspect_rfem_api` 查准本机 API，再通过 `run_rfem_script` 调用 Dlubal 官方 Python API。

## Configuration

- 本地真实配置放在该 package 自己的 Git 忽略文件：`apps/backend/mcp-providers/dlubal-rfem/.env`。
- 模板见 `.env.example`。真实 `DLUBAL_RFEM_API_KEY` 不应写入 `apps/backend/agent-server/.env`。
- Desktop runtime 默认读取 `apps/backend/mcp-providers/dlubal-rfem/.env`，也可以用 OpenDesign 私有的 `OPENDESIGN_ENV_FILE` 显式指定该 MCP 子进程的 `.env` 路径。
- 真实进程环境中的 `DLUBAL_RFEM_*` 变量仍优先于 `.env` 文件，便于临时诊断和测试。
- API key 只有两类来源：OpenDesign `.env` / `OPENDESIGN_ENV_FILE` 中的 `DLUBAL_RFEM_API_KEY`；或 Dlubal 官方 `config.ini`。
- Dlubal 官方 `config.ini` 优先读取 `%LOCALAPPDATA%\Dlubal\api\config.ini`，兼容旧版 `<实际 RFEM bin>\Lib\site-packages\dlubal\api\config.ini`。
- `config.ini` 中读取的 key name 来自 `DLUBAL_RFEM_API_KEY_NAME`，默认 `default`。
- 默认 RFEM API endpoint 为 `DLUBAL_RFEM_API_URL=localhost`、`DLUBAL_RFEM_API_PORT=9000`。

## Package Layout

```txt
apps/backend/mcp-providers/dlubal-rfem/
  pyproject.toml
  dlubal_rfem_mcp/
    __main__.py             # python -m dlubal_rfem_mcp entrypoint
    logging_config.py       # FastMCP middleware audit logging
    server.py               # FastMCP app factory and visibility route
    tools.py                # public tool registration and MCP adapters
    script_runner.py        # validator gate, single-flight runner and worker launcher
    worker.py               # one-shot private RFEM execution process
    sandbox.py              # AST validator/guardrail and SAFE_BUILTINS
    settings.py             # env/config.ini settings
    session.py              # per-call RFEM API connection wrapper
    lifecycle.py            # health/install helpers
    introspection/          # installed dlubal.api.rfem reflection
```

`run_rfem_script` 和 `inspect_rfem_api` 经过 FastMCP middleware 生成结构化审计记录；记录仅含 tool name、request ID、参数键 hash、状态、error kind 与时长，不含脚本/query、输出、API key 或 control token。`health_check` 不产生 per-tool audit。成功结果同时有 text 与符合 Pydantic schema 的 structured content；domain failure 使用 MCP error channel。

## Script execution safety and limits

- 用户脚本仅在 provider 私有、短生命周期 worker 中执行；worker IPC 不是 MCP tool contract。
- 每次执行最多一个 worker；busy 请求立即失败而不排队。父进程 deadline 为 120 秒，并在返回 timeout 前 terminate/kill/reap worker。
- user stdout 上限为 262,144 UTF-8 bytes；worker stderr 上限为 65,536 bytes。
- orientation 读取失败会 fail-closed，不执行用户代码；连接创建保持 fresh connection，close 失败只作为 `connectionCleanupFailed` warning，不覆盖成功结果。
- AST 组件只是 validator/guardrail，不是完整安全 sandbox；worker 也不是完整 OS sandbox。当前未实现 worker CPU/memory quota，也不宣称 RFEM transaction rollback 或 calculation cancellation。
- `run_rfem_script` 是通用的 `code: str` 工具，不包含模型/对象 ID 或任务前置条件 schema。调用方必须在变更前查询当前状态，在脚本中验证明确目标和前置条件，并在不匹配时中止；执行成功不等于工程后置条件已经验证。
- timeout、连接中断或错误后的外部 RFEM 状态可能未知：必须先查询状态，再决定是否继续、修复或报告；不得盲目重跑脚本。当前 Provider **不会**在 HITL Resume 后独立验证目标模型/对象前置条件。完整审计见 [RFEM 恢复前置条件审计](../../../../docs/architecture/dlubal-rfem-resume-precondition-audit.md)。

## Desktop 集成边界

- 该 package 提供 Dlubal RFEM FastMCP server，本地进程生命周期由 `apps/desktop-host` 管理。
- `/opendesign/visibility/tools` 是 Desktop/Tauri 本地控制面 route，要求 Tauri 在实际 provider spawn 时注入的 `Authorization: Bearer` control token；未配置 token 为 503，错误 token 为 401。它不改变 `/mcp` 的官方 MCP config 或认证语义。`enabled=false` 的工具不应出现在 MCP `/mcp` 的 `tools/list` 中，也不应被 Agent Server 调用。
- 当前第一方 RFEM Agent Server runtime 固定连接 `http://127.0.0.1:8765/mcp`；`command`、`cwd`、`env`、`port`、process metadata 和运行日志不进入 Agent Server。
- RFEM provider 不是默认主线能力；必须由用户显式启用，并通过 E2E 证据覆盖 `dlubal_rfem_mcp.tools.TOOL_NAMES` 的全部 tools。
