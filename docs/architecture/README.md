# Architecture

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-25
Scope: Windows desktop agent mainline

当前架构事实来源：

- `../current-architecture.md`
- `windows-desktop-agent-core-loop.md`
- `agent-harness-contract.md`
- `agent-server-architecture.md`
- `desktop-host-frontend-architecture.md`
- `desktop-host-tauri-architecture.md`

该文档描述新的主线边界：

- Tauri Desktop Host 位于 `apps/desktop-host`，维护 Capability Registry 与 Tool Runtime State。
- LangGraph Agent Server 位于 `apps/agent-server`，以 Governance Graph 作为顶层 harness。
- 第一方 MCP server 位于 `packages/mcp-servers/<provider>`。
- 跨层 schema 位于 `packages/tool-contracts`。

新增架构文档时必须基于上述新边界。
