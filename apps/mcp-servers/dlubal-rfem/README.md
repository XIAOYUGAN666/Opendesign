# Dlubal RFEM MCP Server

第一方本地 HTTP MCP server，提供 Dlubal RFEM FastMCP tools。该 package 只提供 MCP server 本身，不负责被 Agent Server 安装或启动。

## Desktop 集成边界

- 该 package 提供 Dlubal RFEM FastMCP server，本地进程生命周期由 `apps/desktop-host` 管理。
- Agent Server 只消费 desktop-host 输出的 official MCP config：`{"transport":"http","url":"http://127.0.0.1:<port>/mcp"}`。
- `command`、`cwd`、`env`、`port` 和 process metadata 不写入 Agent Server config。
- RFEM provider 不是默认主线能力；必须由用户显式启用，并通过 E2E 证据覆盖 `dlubal_rfem_mcp_server.app.TOOL_NAMES` 的全部 tools。
