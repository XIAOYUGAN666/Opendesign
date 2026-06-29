# OpenDesign 当前架构

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28
Scope: Desktop Host, Agent Server, MCP servers, assistant-ui

本文档记录当前主线事实。系统收敛为四层：assistant-ui 交互层、Tauri 本地 MCP 控制面、LangGraph Agent Server、LangChain / Deep Agents / MCP 执行层。

## 当前完成度

已在代码中落地：

- `apps/agent-server/langgraph.json` 导出 `agent`，入口为 `./app/agent/agent.py:make_agent`。
- `make_agent` 读取 settings 和 official MCP config，再调用 `app.agent.params.assemble_agent_params(...)` 后传给 `create_deep_agent(...)`。
- `apps/agent-server/app/agent/params/` 是 `create_deep_agent` 参数适配包：`assembly.py` 是唯一 kwargs 汇总点，`coverage.py` 记录官方完整参数签名、当前传入项、明确不传项和原因；根目录只保留官方 18 个参数目录，不是新的配置框架、运行时、连接器系统或领域包系统。
- Agent Server 已实现 model allowlist、runtime context schema、OpenAI reasoning effort 白名单、missing MCP config interrupt、native read-only context tools、MCP adapter tools、`interrupt_on` policy、structured artifact schema、一个 `context-researcher` subagent，以及通过官方 `CompositeBackend` / `FilesystemBackend` 挂载的磁盘 Deep Agents skills 入口。
- Desktop renderer 已使用 `@assistant-ui/react-langchain` / `useStreamRuntime` 连接 `http://127.0.0.1:2024` 的 `agent`，并实现 Model Selector、Streamdown 文本、reasoning、ToolGroup / ToolFallback、interrupt resume panel 和 Deep Agents `todos` 展示。
- Tauri Desktop Host 已作为本地 MCP server lifecycle 控制面，负责 RFEM MCP adapter 的 install/start/stop/health、端口、进程监督和 official MCP config 写入。
- 第一方 RFEM MCP server 已迁到 `apps/mcp-servers/dlubal-rfem`，使用 FastMCP HTTP `/mcp`，并暴露 `dlubal_rfem_mcp_server.app.TOOL_NAMES` 当前 18 个 tools。

仍是预留或未完成：

- 更多产品/领域 Deep Agents skills 尚未落地；当前只有 `apps/agent-server/skills/agent/SKILL.md` 作为主线架构边界 skill。
- Knowledge/RAG 目前只有 `search_project_knowledge` 占位 tool，没有 vector store、retriever index 或 grounding eval。
- 真实 RFEM E2E 仍受本机 RFEM 安装/授权阻塞；自动化测试可覆盖 mock 和 FastMCP app，但不能替代真实 RFEM 工具链验收。
- `apps/mcp-servers/dlubal-rfem` 当前没有 package-level `.python-version`；Python 3.12.10 由 `scripts/sync-python-environments.ps1` 创建 `.venv` 时强制。

## 四层边界

```mermaid
flowchart LR
    UI["assistant-ui Conversation Surface"]
    Tauri["Tauri MCP Control Plane"]
    Agent["LangGraph Agent Server"]
    Deep["Deep Agents Mainline"]
    MCP["Local MCP Servers"]

    UI -->|"messages / resume"| Agent
    UI -->|"local lifecycle commands"| Tauri
    Tauri -->|"official MCP config"| Agent
    Agent -->|"create_deep_agent parameters"| Deep
    Deep -->|"LangChain tools / MCP tools"| MCP
```

- assistant-ui 负责 Thread、Composer、消息渲染、model context、todos 和 HITL resume。
- Tauri 负责本地 MCP server 的 install/start/stop/health、端口、进程和 official MCP config。
- Agent Server 负责 Deep Agents mainline 装配、model allowlist、runtime context、tools、HITL policy、artifact schema、trace 和 eval。
- MCP server 暴露实际工具；`dlubal-rfem` 是显式启用的外部 MCP provider。

## 持久状态

当前跨进程共享配置只有 official MCP config：

```txt
%APPDATA%/OpenDesign/mcp-server-config/current.json
```

Desktop Host 私有 runtime state 可以记录本地进程、端口和健康状态，但这些字段不写入 Agent Server 消费的 config。Agent Server 只读取 `{"servers":{"<server-id>":{"transport":"http","url":"http://127.0.0.1:<port>/mcp"}}}` 这类 MCP client 配置。

## 当前工具来源

- Native LangChain tools：`tools=` 参数 owner 是 `apps/agent-server/app/agent/params/tools/`，当前包含 context status、知识库占位 retriever 和需要 `TAVILY_API_KEY` 的 `web_search`。
- MCP tools：外部 MCP server 暴露的工具，例如 `apps/mcp-servers/dlubal-rfem`，由 `apps/agent-server/app/agent/params/tools/mcp.py` 通过 official MCP config 和 LangChain MCP adapter 加载，再作为 `tools=` 的一部分传给 `create_deep_agent(...)`。
- Deep Agents skills：只用于 `SKILL.md` 指令和渐进披露，不是 callable tools；内置磁盘入口是 `apps/agent-server/skills/<skill-name>/SKILL.md`，在 Deep Agents 中挂载为 `/skills/`，并禁止 agent 写入 `/skills/**`。

Frontend 不注册浏览器侧工具 runner，也不把本地 UI 状态直接写进模型上下文。

## 验证入口

```powershell
cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest -q

cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check
```
