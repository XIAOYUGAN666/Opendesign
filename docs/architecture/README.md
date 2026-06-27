# Architecture

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28
Scope: Windows desktop agent mainline

当前架构事实来源：

- `windows-desktop-agent-core-loop.md`
- `../current-architecture.md`
- `agent-server-architecture.md`
- `desktop-host-frontend-architecture.md`
- `desktop-host-tauri-architecture.md`
- `agent-harness-contract.md`

当前主线边界：

- Tauri Desktop Host 位于 `apps/desktop-host`，只管理本地 MCP server install/start/stop/health、端口、进程和 official MCP config 输出。
- LangGraph Agent Server 位于 `apps/agent-server`，`langgraph.json` 的 `agent` 指向 Deep Agents mainline。
- assistant-ui renderer 使用 `@assistant-ui/react-langchain` 连接本地 Agent Server。
- 第一方 MCP server 位于 `packages/mcp-servers/<provider>`。
- 跨层 contract 位于 `packages/tool-contracts`，只保留新主线需要的 MCP、plugin、permission、interrupt 和 eval schema。

新增架构文档时必须基于上述边界。
