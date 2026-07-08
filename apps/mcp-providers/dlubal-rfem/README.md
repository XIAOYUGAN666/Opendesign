# Dlubal RFEM MCP Server

第一方本地 HTTP MCP server，提供 Dlubal RFEM FastMCP tools。该 package 只提供 MCP server 本身，不负责被 Agent Server 安装或启动，也不作为 Agent 编排层。

当前工具面收敛为官方最小闭环：

- `health_check`：读取 MCP server / RFEM API 连接状态。
- `inspect_rfem_api`：反射本机已安装 `dlubal.api.rfem` 的对象字段、enum、关系和 `app.*` 方法签名；不连接 RFEM。
- `run_rfem_script`：在已运行 RFEM API 会话上执行受限 Python 脚本，使用官方 RFEM 脚本提示和 orientation preamble。

已移除旧的对象 CRUD / Pydantic schema tools；真实对象建模优先通过 `inspect_rfem_api` 查准本机 API，再通过 `run_rfem_script` 调用 Dlubal 官方 Python API。

## Configuration

- 本地真实配置放在该 package 自己的 Git 忽略文件：`apps/mcp-providers/dlubal-rfem/.env`。
- 模板见 `.env.example`。真实 `DLUBAL_RFEM_API_KEY` 不应写入 `apps/agent-server/.env`。
- Desktop runtime 默认读取 `apps/mcp-providers/dlubal-rfem/.env`，也可以用 OpenDesign 私有的 `OPENDESIGN_ENV_FILE` 显式指定该 MCP 子进程的 `.env` 路径。
- 真实进程环境中的 `DLUBAL_RFEM_*` 变量仍优先于 `.env` 文件，便于临时诊断和测试。
- API key 只有两类来源：OpenDesign `.env` / `OPENDESIGN_ENV_FILE` 中的 `DLUBAL_RFEM_API_KEY`；或 Dlubal 官方 `config.ini`。
- Dlubal 官方 `config.ini` 优先读取 `%LOCALAPPDATA%\Dlubal\api\config.ini`，兼容旧版 `<实际 RFEM bin>\Lib\site-packages\dlubal\api\config.ini`。
- `config.ini` 中读取的 key name 来自 `DLUBAL_RFEM_API_KEY_NAME`，默认 `default`。
- 默认 RFEM API endpoint 为 `DLUBAL_RFEM_API_URL=localhost`、`DLUBAL_RFEM_API_PORT=9000`。

## Package Layout

```txt
apps/mcp-providers/dlubal-rfem/
  pyproject.toml
  dlubal_rfem_mcp/
    __main__.py             # python -m dlubal_rfem_mcp entrypoint
    logging_config.py       # per-tool audit logging
    server.py               # FastMCP app factory and visibility route
    tools.py                # public tool registration, TOOL_NAMES, script execution
    sandbox.py              # AST validator and SAFE_BUILTINS
    settings.py             # env/config.ini settings
    session.py              # per-call RFEM API connection wrapper
    lifecycle.py            # health/install helpers
    introspection/          # installed dlubal.api.rfem reflection
```

`run_rfem_script` 和 `inspect_rfem_api` 会输出结构化 per-tool 审计日志到 stdout；Desktop/Tauri 通过现有 MCP 子进程日志采集展示这些日志。审计日志不记录脚本内容、API key、prompt、RFEM 对象详情、client IP 或 `error_kind`。`health_check` 不输出 per-tool 审计日志。

## Desktop 集成边界

- 该 package 提供 Dlubal RFEM FastMCP server，本地进程生命周期由 `apps/desktop-host` 管理。
- `/opendesign/visibility/tools` 是 Desktop/Tauri 本地控制面 route，返回 provider 全量工具及 `enabled` 状态；`enabled=false` 的工具不应出现在 MCP `/mcp` 的 `tools/list` 中，也不应被 Agent Server 调用。
- 当前第一方 RFEM Agent Server runtime 固定连接 `http://127.0.0.1:8765/mcp`；`command`、`cwd`、`env`、`port`、process metadata 和运行日志不进入 Agent Server。
- RFEM provider 不是默认主线能力；必须由用户显式启用，并通过 E2E 证据覆盖 `dlubal_rfem_mcp.tools.TOOL_NAMES` 的全部 tools。
