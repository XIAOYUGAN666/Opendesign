# OpenDesign 当前架构

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-06
Scope: Desktop Host, Agent Server, MCP servers, assistant-ui

本文档记录当前主线事实。系统收敛为四层：assistant-ui 交互层、Tauri 本地 MCP 控制面、LangGraph Agent Server、LangChain / Deep Agents / MCP 执行层。

## 当前完成度

已在代码中落地：

- `apps/agent-server/langgraph.json` 导出 `agent`，入口为 `./app/agent/agent.py:make_agent`。
- `make_agent` 读取 settings，再调用 `app.agent.params.assemble_agent_params(...)` 后传给 `create_deep_agent(...)`；Agent Server 不读取 `%APPDATA%/OpenDesign/mcp-server-config/current.json`。
- `apps/agent-server/app/agent/params/` 是 `create_deep_agent` 参数适配包：`assembly.py` 是唯一 kwargs 汇总点，`coverage.py` 记录官方完整参数签名、当前传入项、明确不传项和原因；根目录只保留官方 18 个参数目录，不是新的配置框架、运行时、连接器系统或领域包系统。
- Agent Server 已实现 model allowlist、runtime context schema、OpenAI reasoning effort 白名单、native read-only context tools、runtime RFEM MCP discovery/execution middleware、FastMCP annotations-driven RFEM MCP HITL policy、静态 `interrupt_on` policy、一个 `context-researcher` subagent，以及通过官方 `CompositeBackend` / `FilesystemBackend` 挂载的磁盘 Deep Agents skills 入口。当前主 Agent 不传 `response_format`，不产出 `structured_response`。
- Desktop renderer 已使用 `@assistant-ui/react-langchain` / `useStreamRuntime` 连接 `http://127.0.0.1:2024` 的 `agent`，并实现 LangGraph thread list adapter、Model Selector、Streamdown 文本、reasoning、ToolGroup / ToolFallback、interrupt resume panel 和 Deep Agents `todos` 展示。thread list adapter 通过 LangGraph official threads API 持久化 title、archive/delete 和 `thread.custom` metadata；消息历史仍来自 LangGraph checkpoint。
- Desktop renderer 在新会话首轮提交时采纳 `@langchain/react` 自建的 LangGraph `thread_id`，并将 assistant-ui `remoteId` / `externalId` 绑定到同一个 id；不得在 `LangGraphThreadListAdapter.initialize()` 中为同一 UI 会话额外创建第二个 LangGraph thread。
- Tauri Desktop Host 已作为本地 MCP server lifecycle 控制面，负责 RFEM MCP adapter 的 install/start/stop/health、端口、进程监督、stdout/stderr/lifecycle 日志采集、可见工具展示和 FastMCP server-level visibility 切换。
- 第一方 RFEM MCP server 已迁到 `apps/mcp-servers/dlubal-rfem` 的 `dlubal_rfem_mcp` 包，使用 FastMCP HTTP `/mcp`，并暴露官方最小闭环 3 个 tools：`dlubal_rfem_health_check`、`dlubal_rfem_inspect_rfem_api`、`dlubal_rfem_run_rfem_script`；tools 带有 FastMCP annotations/tags，并提供本地 `/opendesign/visibility/tools` custom route。旧对象 CRUD / Pydantic schema tools 已移除，不是已完成能力。

仍是预留或未完成：

- 更多产品/领域 Deep Agents skills 尚未落地；当前只有 `apps/agent-server/skills/agent/SKILL.md` 作为主线架构边界 skill。
- Knowledge/RAG 目前只有 `search_project_knowledge` 占位 tool，没有 vector store、retriever index 或 grounding eval。
- 用户自管理任意 MCP server、remote MCP endpoints 和 per-session FastMCP visibility 尚未落地；当前只有第一方 RFEM 固定本地端点运行时发现。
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
    UI -->|"visible tools"| Tauri
    Tauri -->|"lifecycle / visibility route"| MCP
    Agent -->|"create_deep_agent parameters"| Deep
    Deep -->|"native LangChain tools / runtime MCP discovery"| MCP
```

- assistant-ui 负责 Thread、Composer、消息渲染、model context、todos 和 HITL resume。
- Tauri 负责本地 MCP server 的 install/start/stop/health、端口、进程、运行日志和 FastMCP server-level visible tool 控制。
- Agent Server 负责 Deep Agents mainline 装配、model allowlist、runtime context、native tools、RFEM runtime MCP discovery/execution、HITL policy、artifact schema、trace 和 eval。
- MCP server 暴露实际工具；`dlubal-rfem` 是显式启用的外部 MCP provider。

## 持久状态

聊天 thread 的消息历史、interrupt/resume 和 graph state 由 LangGraph Agent Server checkpoint persistence 负责；Desktop renderer 只通过 LangGraph threads API 持久化 thread catalog metadata。当前映射是 assistant-ui `remoteId` / `externalId` 对应 LangGraph `thread_id`，assistant-ui `thread.custom` 对应 LangGraph thread `metadata.custom`。新 thread 的首轮 stream 自建 `thread_id` 必须被 thread list adapter 采纳为同一个 catalog thread。

Desktop Host 可以继续把本地 MCP lifecycle 状态和 official MCP client config 作为控制面产物写入：

```txt
%APPDATA%/OpenDesign/mcp-server-config/current.json
```

这些文件不再是第一方 RFEM Agent Server 工具来源。Agent Server 不读取该 `current.json`，不接受 RFEM MCP endpoint 的环境变量覆盖，也不从 Desktop Host 私有 runtime state 读取 command、cwd、env、port、process id 或运行日志。第一方 RFEM runtime MCP middleware 固定使用 `http://127.0.0.1:8765/mcp`。

## 当前工具来源

- Native LangChain tools：`tools=` 参数 owner 是 `apps/agent-server/app/agent/params/tools/`，当前包含 context status、知识库占位 retriever 和需要 `TAVILY_API_KEY` 的 `web_search`。
- RFEM MCP tools：`apps/mcp-servers/dlubal-rfem` 暴露的 FastMCP tools 由 `apps/agent-server/app/agent/params/middleware/runtime_mcp.py` 通过 `langchain-mcp-adapters` 在 runtime model call 中注入，并在 runtime tool call 中执行；这些 tools 不作为启动期 `tools=` 参数预注册。当前 RFEM 工具面只包含 health、installed API introspection 和 script execution。
- Deep Agents skills：只用于 `SKILL.md` 指令和渐进披露，不是 callable tools；内置磁盘入口是 `apps/agent-server/skills/<skill-name>/SKILL.md`，在 Deep Agents 中挂载为 `/skills/`，并禁止 agent 写入 `/skills/**`。

Frontend 不注册浏览器侧模型工具 runner，也不把本地 UI 状态直接写进模型上下文；可见工具 UI 和 MCP 运行日志 UI 只调用 Tauri lifecycle/visibility/log commands。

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
