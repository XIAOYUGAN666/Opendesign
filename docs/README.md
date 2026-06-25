# OpenDesign 文档中心

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-25
Scope: Windows desktop agent mainline

当前主线是 Windows 桌面智能体核心闭环：

- `apps/desktop-host`：Tauri + assistant-ui 桌面宿主，负责 UI、本地进程、Capability Registry / Tool Runtime State 写入和用户审批入口。
- `apps/agent-server`：本地 LangGraph Agent Server，负责 Governance Graph、Deep Agents harness、LangChain tools / middleware。
- `packages/mcp-servers`：第一方 MCP server，例如 `dlubal-rfem`。
- `packages/tool-contracts`：Capability Registry、Tool Runtime State、MCP manifest、policy、trace 和 eval 的跨层契约。

## 当前入口

- 架构说明：`architecture/windows-desktop-agent-core-loop.md`
- implementation plan：`superpowers/plans/2026-06-17-windows-desktop-agent-core-loop-implementation.md`
- 开发测试说明：`DEVELOPMENT_TESTING.md`
- 完整 smoke 验证：`../scripts/smoke-governance-platform.ps1`
- 核心闭环 smoke 验证：`../scripts/smoke-core-loop.ps1`

如果后续新增能力，先判断能力属于 Desktop Host、Agent Server、MCP server 还是 Tool Contracts，再落到对应目录。
