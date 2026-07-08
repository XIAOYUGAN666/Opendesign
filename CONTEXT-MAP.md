# Context Map

OpenDesign 使用 multi-context 布局，因为桌面产品边界拆分为用户可见的 Desktop Host、LangGraph Agent Server 边界，以及第一方 MCP provider。开始任务前，先按涉及的文件或行为读取对应 context。

## Contexts

- [Desktop Host](./apps/desktop-host/CONTEXT.md) — Windows 桌面宿主、assistant-ui 会话界面和本地 MCP 生命周期控制面。
- [Agent Server](./apps/agent-server/CONTEXT.md) — LangGraph 应用边界，以及 Deep Agents / LangChain 主线。
- [MCP Providers](./apps/mcp-providers/CONTEXT.md) — 第一方 FastMCP provider 包和 MCP 协议工具。

## Relationships

- **Desktop Host -> Agent Server**：Desktop Host 向 LangGraph `agent` 发送用户消息、runtime context 和 HITL resume payload；它不执行模型工具，也不拥有 Agent 编排。
- **Desktop Host -> MCP Providers**：Desktop Host 通过 Tauri 安装、启动、停止、健康检查、监督本地 MCP server 进程，并切换 server-level visible tools。
- **Agent Server -> MCP Providers**：Agent Server 通过官方 MCP / LangChain adapter 路径在运行时发现和调用 MCP tools；它不管理本地 MCP 进程。
- **MCP Providers -> Agent Server**：MCP providers 通过 FastMCP / MCP 暴露工具名、schema、annotations、tags 和调用结果，而不是维护私有 manifest 或重复 schema 系统。
- **All contexts -> Docs**：当前架构事实先看根目录 `AGENTS.md`、`docs/architecture/windows-desktop-agent-core-loop.md`、`docs/current-architecture.md`、相关 `docs/architecture/*.md` 和 `docs/adr/`，再看历史计划或 changelog。

## Cross-Context Rules

- 如果改动跨多个 context，编辑前读取所有相关 `CONTEXT.md`。
- 如果 context 文件与当前代码或当前架构文档冲突，以当前代码和当前架构文档为更高优先级，并同步更新 context。
- 不要把预留能力描述成已完成能力。Knowledge/RAG、自动长期记忆、用户自管理任意 MCP servers、remote MCP endpoints、per-session FastMCP visibility 和真实 RFEM E2E，除非当前代码和当前架构文档证明已完成，否则都属于后续独立工作。
