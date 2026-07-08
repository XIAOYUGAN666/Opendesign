# OpenDesign 文档中心

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28
Scope: Windows desktop agent mainline

当前主线是 LangChain OSS 四层架构：

- `apps/desktop-host`：Tauri + assistant-ui 桌面宿主，负责 UI、本地 MCP server 生命周期和本地进程状态。
- `apps/agent-server`：本地 LangGraph Agent Server，导出 Deep Agents mainline `agent`。
- `apps/mcp-providers`：第一方 FastMCP provider package，例如 `dlubal-rfem`。
- `scripts/smoke-mainline-local.ps1`：本地主线全量 smoke。
- `scripts/smoke-core-loop.ps1`：核心闭环 smoke。

## 当前入口

- 架构事实源：`architecture/windows-desktop-agent-core-loop.md`
- 当前架构摘要：`current-architecture.md`
- 开发测试说明：`DEVELOPMENT_TESTING.md`
- 文档治理：`DOCS_GOVERNANCE.md`
- 文档更新清单：`DOCS_UPDATE_PLAYBOOK.md`

新增能力时，先判断它属于 Desktop Host、Agent Server 还是 MCP server，再落到对应目录。MCP 工具协议、schema 生成和工具发现优先使用 FastMCP、MCP 和 LangChain MCP adapter 的官方机制。
