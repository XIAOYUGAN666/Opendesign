# Architecture

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-22
Scope: Windows desktop agent mainline

当前架构事实来源：

- `../current-architecture.md`
- `windows-desktop-agent-core-loop.md`
- `agent-server-architecture.md`
- `desktop-host-frontend-architecture.md`
- `desktop-host-tauri-architecture.md`

该文档描述新的主线边界：

- Tauri Desktop Host 位于 `apps/desktop-host`。
- LangGraph Agent Server 位于 `apps/agent-server`。
- 第一方 MCP server 位于 `packages/mcp-servers/<provider>`。
- 跨层 schema 位于 `packages/tool-contracts`。

新增架构文档时必须基于上述新边界。

涉及 Dlubal RFEM MCP、共享 `.env`、Tauri MCP 子进程、Tool Registry 单工具过滤、Deep Agents 审批和 Composer MCP UI 的当前实现细节，以 `../current-architecture.md` 为准。
