# OpenDesign 文档中心

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-16
Scope: Windows desktop agent mainline

当前主线是 LangChain OSS 四层架构：

- `apps/desktop-host`：Tauri + assistant-ui 桌面宿主，负责 UI、本地 MCP server 生命周期和本地进程状态。
- `apps/agent-server`：本地 LangGraph Agent Server，导出 Deep Agents mainline `agent`。
- `apps/mcp-providers`：第一方 FastMCP provider package，例如 `dlubal-rfem`。
- `scripts/smoke-mainline-local.ps1`：本地主线全量 smoke。
- `scripts/smoke-core-loop.ps1`：核心闭环 smoke。

## 当前入口

- 产品定位事实源：`PRODUCT_POSITIONING.md`
- 架构事实源：`architecture/windows-desktop-agent-core-loop.md`
- 当前架构摘要：`current-architecture.md`
- 开发测试说明：`DEVELOPMENT_TESTING.md`
- 文档治理：`DOCS_GOVERNANCE.md`
- 文档更新清单：`DOCS_UPDATE_PLAYBOOK.md`

新增能力时，先通过 `PRODUCT_POSITIONING.md` 判断它是否服务于跨软件工程 Cowork 主线，再判断它属于 Desktop Host、Tauri 控制面、Agent Server、MCP server 还是文档/测试。涉及 Tauri、assistant-ui、LangGraph、LangChain、Deep Agents、MCP 和 FastMCP 等领域时，优先使用对应官方生态的架构、协议和扩展点。
