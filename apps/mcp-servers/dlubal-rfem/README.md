# Dlubal RFEM MCP Server

第一方本地 HTTP MCP server，提供 Dlubal RFEM FastMCP tools。该 package 只提供 MCP server 本身，不负责被 Agent Server 安装或启动。

## Configuration

- 本地真实配置放在该 package 自己的 Git 忽略文件：`apps/mcp-servers/dlubal-rfem/.env`。
- 模板见 `.env.example`。真实 `DLUBAL_RFEM_API_KEY` 不应写入 `apps/agent-server/.env`。
- Desktop runtime 默认读取 `apps/mcp-servers/dlubal-rfem/.env`，也可以用 `OPENDESIGN_ENV_FILE` 显式覆盖。
- 真实进程环境中的 `DLUBAL_RFEM_*` 变量仍优先于 `.env` 文件，便于临时诊断和测试。

## Desktop 集成边界

- 该 package 提供 Dlubal RFEM FastMCP server，本地进程生命周期由 `apps/desktop-host` 管理。
- Agent Server 只消费 desktop-host 输出的 official MCP config：`{"transport":"http","url":"http://127.0.0.1:<port>/mcp"}`。
- `command`、`cwd`、`env`、`port` 和 process metadata 不写入 Agent Server config。
- RFEM provider 不是默认主线能力；必须由用户显式启用，并通过 E2E 证据覆盖 `dlubal_rfem_mcp_server.app.TOOL_NAMES` 的全部 tools。
