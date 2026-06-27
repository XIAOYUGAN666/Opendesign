# OpenDesign 文档中心

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28
Scope: Windows desktop agent mainline

当前主线是 LangChain OSS 四层架构：

- `apps/desktop-host`：Tauri + assistant-ui 桌面宿主，负责 UI、本地 MCP server 生命周期和本地进程状态。
- `apps/agent-server`：本地 LangGraph Agent Server，导出 Deep Agents mainline `agent`。
- `packages/mcp-servers`：第一方 MCP server，例如 `dlubal-rfem`。
- `packages/tool-contracts`：MCP manifest、plugin manifest、permission policy、interrupt payload 和 eval schema。
- `scripts/smoke-mainline-local.ps1`：本地主线全量 smoke。
- `scripts/smoke-core-loop.ps1`：核心闭环 smoke。

## 当前入口

- 架构事实源：`architecture/windows-desktop-agent-core-loop.md`
- 当前架构摘要：`current-architecture.md`
- 开发测试说明：`DEVELOPMENT_TESTING.md`
- 文档治理：`DOCS_GOVERNANCE.md`
- 文档更新清单：`DOCS_UPDATE_PLAYBOOK.md`

新增能力时，先判断它属于 Desktop Host、Agent Server、MCP server 还是 contracts，再落到对应目录。
