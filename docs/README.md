# OpenDesign 文档中心

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Scope: Windows desktop agent mainline

当前主线是 Windows 桌面智能体核心闭环：

- `apps/desktop-host`：Tauri + assistant-ui 桌面宿主，负责 UI、本地进程、Tool Registry 写入和用户审批入口。
- `apps/agent-server`：本地 LangGraph Agent Server，负责 graph factory、Deep Agents harness、LangChain tools / middleware。
- `packages/mcp-servers`：第一方 MCP server，例如 `dlubal-rfem`。
- `packages/tool-contracts`：Tool Registry、MCP manifest 和 permission policy 的跨层契约。

## 当前入口

- 架构说明：`architecture/windows-desktop-agent-core-loop.md`
- implementation plan：`superpowers/plans/2026-06-17-windows-desktop-agent-core-loop-implementation.md`
- smoke 验证：`../scripts/smoke-core-loop.ps1`

## 已废弃的旧主线

以下旧路径已从当前主线删除，不再作为实现或文档入口：

- 根目录 `src/`
- 根目录 `src-tauri/`
- 根目录 `package.json` / `package-lock.json`
- 根目录 `langgraph.json`
- `backend/`

如果后续新增能力，先判断能力属于 Desktop Host、Agent Server、MCP server 还是 Tool Contracts，再落到对应目录；不要恢复旧的前端、后端或根 Tauri 结构。
