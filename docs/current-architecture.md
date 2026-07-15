# OpenDesign 当前架构

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-15
Scope: Desktop Host, Agent Server, MCP servers, assistant-ui

本文档记录当前主线事实。系统收敛为四层：assistant-ui 交互层、Tauri 本地 MCP 控制面、LangGraph Agent Server、LangChain / Deep Agents / MCP 执行层。

## Knowledge-graph researcher

- Agent Server 已实现同步 `knowledge-graph-researcher`：实时发现 Neo4j schema/index，使用已有 index 的 `Neo4jVector` 和受保护的 `GraphCypherQAChain` Text2Cypher。Neo4j 是内部只读资源，不是 MCP provider。
- Desktop Host 通过现有 `@assistant-ui/react-langchain` runtime 识别标准 `task` tool call 与匹配的 `SubagentDiscoverySnapshot.id`，以内联卡片展示任务、消息、工具、Cypher、参数、结果、证据、分数、错误和总结；它不维护第二连接或私有子代理协议。

## 当前完成度

已在代码中落地：

- `apps/agent-server/langgraph.json` 导出 `agent`，入口为 `./app/agent/agent.py:make_agent`。
- `make_agent` 读取 settings，再调用 `app.agent.params.assemble_agent_params(...)` 后传给 `create_deep_agent(...)`；Agent Server 的 runtime MCP 工具来源是 `apps/agent-server/.mcp.json` 和 runtime middleware registry。
- `apps/agent-server/app/agent/params/` 是 `create_deep_agent` 参数适配包：`assembly.py` 是唯一 kwargs 汇总点，`coverage.py` 记录官方完整参数签名、当前传入项、明确不传项和原因；根目录只保留官方 18 个参数目录，不是新的配置框架、运行时、连接器系统或领域包系统。
- Agent Server 已实现 model allowlist、runtime context schema、OpenAI reasoning effort 白名单、官方 `ModelRetryMiddleware` transient model retry、仅覆盖 `web_search` 的官方 `ToolRetryMiddleware`、native read-only context tools、runtime MCP config loader 和 discovery/execution registry、FastMCP annotations-driven runtime MCP HITL policy、静态 `interrupt_on` policy、一个 `context-researcher` subagent，以及通过官方 `CompositeBackend` / `FilesystemBackend` 挂载的磁盘 Deep Agents skills 入口和只读磁盘 memory 入口。runtime MCP config loader 在 discovery 路径使用 async snapshot，并把本地 `.mcp.json` 文件系统读取放到线程中执行。当前主 Agent 不传 `response_format`，不产出 `structured_response`。
- Agent Server 已落地首个领域 Deep Agents skill `apps/agent-server/skills/rfem-timber-engineering/SKILL.md`，并通过四个 `references/*.md` 渐进披露任务契约、Neo4j 规范证据门槛、RFEM 分阶段执行和 Timber Design 结果验证。该 skill 不注册工具、不复制 RFEM schema，也不改变现有 MCP/HITL runtime。
- Desktop renderer 已使用 `@assistant-ui/react-langchain` / `useStreamRuntime` 连接 `http://127.0.0.1:2024` 的 `agent`，并实现 LangGraph thread list adapter、Model Selector、Streamdown 文本、reasoning、ToolGroup / ToolFallback、基于 `respond` / `respondAll` 的 HITL approval resume 和 Deep Agents `todos` 展示。thread list adapter 通过 LangGraph official threads API 持久化 title、archive/delete 和 `thread.custom` metadata；消息历史仍来自 LangGraph checkpoint。
- Desktop renderer 在新会话首轮提交时采纳 `@langchain/react` 自建的 LangGraph `thread_id`，并将 assistant-ui `remoteId` / `externalId` 绑定到同一个 id；不得在 `LangGraphThreadListAdapter.initialize()` 中为同一 UI 会话额外创建第二个 LangGraph thread。
- Tauri Desktop Host 已作为本地 MCP server lifecycle 控制面，负责 RFEM MCP adapter 的 install/start/stop/health、端口、进程监督、stdout/stderr/lifecycle 日志采集、全量工具开关展示和 FastMCP server-level visibility 切换。
- 第一方 RFEM MCP server 已迁到 `apps/mcp-providers/dlubal-rfem` 的 `dlubal_rfem_mcp` 包，使用包内入口 `python -m dlubal_rfem_mcp` 启动 FastMCP HTTP `/mcp`，并暴露官方最小闭环 3 个 tools：`health_check`、`inspect_rfem_api`、`run_rfem_script`；tools 带有 FastMCP annotations/tags，并提供本地 `/opendesign/visibility/tools` custom route。该 route 是 Desktop/Tauri 控制面快照，返回 provider 全量工具及 `enabled` 状态；实际 Agent 可见工具仍以 MCP `tools/list` 当前返回值为准。旧对象 CRUD / Pydantic schema tools 已移除，不是已完成能力。

仍是预留或未完成：

- 除 RFEM 木结构工程外，更多产品/领域 Deep Agents skills 尚未落地。
- 结构化 artifact 输出当前未启用；主 Agent 不产出 `structured_response`。
- Knowledge/RAG 目前只有 `search_project_knowledge` 占位 tool，没有 vector store、retriever index 或 grounding eval。
- Desktop/UI 用户自管理任意 MCP server、remote MCP endpoints 和 per-session FastMCP visibility 尚未落地；当前 Agent Server 只支持人工维护的本地 loopback `http` / `sse` MCP 连接配置。
- 真实 RFEM E2E 仍受本机 RFEM 安装/授权阻塞；自动化测试可覆盖 mock 和 FastMCP app，但不能替代真实 RFEM 工具链验收。
- `apps/mcp-providers/dlubal-rfem` 当前没有 package-level `.python-version`；Python 3.12.10 由 `scripts/sync-python-environments.ps1` 创建 `.venv` 时强制。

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
- Agent Server 负责 Deep Agents mainline 装配、model allowlist、runtime context、native tools、runtime MCP config/registry、HITL policy、artifact schema、trace 和 eval。
- MCP server 暴露实际工具；`dlubal-rfem` 是显式启用的外部 MCP provider。

## 持久状态

聊天 thread 的消息历史、interrupt/resume 和 graph state 由 LangGraph Agent Server checkpoint persistence 负责；Desktop renderer 只通过 LangGraph threads API 持久化 thread catalog metadata。当前映射是 assistant-ui `remoteId` / `externalId` 对应 LangGraph `thread_id`，assistant-ui `thread.custom` 对应 LangGraph thread `metadata.custom`。新 thread 的首轮 stream 自建 `thread_id` 必须被 thread list adapter 采纳为同一个 catalog thread。

Desktop Host 的本地 MCP lifecycle 状态、运行日志和进程 metadata 只属于 Tauri 私有 runtime state。它们不作为 Agent Server 工具来源；Agent Server 不接受 MCP endpoint 的环境变量覆盖，也不从 Desktop Host 私有 runtime state 读取 command、cwd、env、port、process id 或运行日志。Agent Server 只读取 `apps/agent-server/.mcp.json` 中声明的本地 loopback MCP 连接配置。

## 当前工具来源

- Native LangChain tools：`tools=` 参数 owner 是 `apps/agent-server/app/agent/params/tools/`，当前包含 context status、知识库占位 retriever 和需要 `TAVILY_API_KEY` 的 `web_search`。
- Runtime MCP tools：`apps/agent-server/.mcp.json` 声明 Agent Server 可连接的本地 MCP server；`apps/agent-server/app/agent/params/middleware/runtime_mcp.py` 通过 `langchain-mcp-adapters` 在 runtime model call 中注入当前 MCP `tools/list` 可见工具，并在 runtime tool call 中只处理 run-scoped registry 内的 MCP tools。Desktop/Tauri visibility 是唯一工具级启用控制；禁用工具必须通过 FastMCP visibility 从 MCP `tools/list` 中消失。
- Deep Agents skills：只用于 `SKILL.md` 指令和渐进披露，不是 callable tools；内置磁盘入口是 `apps/agent-server/skills/<skill-name>/SKILL.md`，在 Deep Agents 中挂载为 `/skills/`，并禁止 agent 写入 `/skills/**`。
- Deep Agents memory：当前主 Agent 通过 `memory=["/memories/AGENTS.md"]` 读取 `apps/agent-server/memories/AGENTS.md`；该文件由本地用户人工维护，挂载为 `/memories/AGENTS.md`，并通过 filesystem permissions 禁止 agent 写入 `/memories/**`。

Frontend 不注册浏览器侧模型工具 runner，也不把本地 UI 状态直接写进模型上下文；工具开关 UI 和 MCP 运行日志 UI 只调用 Tauri lifecycle/visibility/log commands。工具开关 UI 展示的是 FastMCP provider 全量控制面快照和 `enabled` 状态，不是 Agent Server 的独立工具注册表。

## 验证入口

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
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

2026-07-07 已验证 legacy Desktop MCP config write path removal：`cargo check --tests` 通过；新增 Rust 回归测试已编译，但本机 test binary 启动阶段仍以 `STATUS_ENTRYPOINT_NOT_FOUND` 阻塞，未报告 Rust assertion failure。相关 Agent Server focused pytest、RFEM MCP pytest、desktop Vitest、desktop build 和 `graphify update .` 已通过。

2026-07-07 已验证 Agent Server retry middleware 变更：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_params.py tests/agent/test_models.py tests/agent/test_runtime_mcp_middleware.py -q
# 34 passed

uv run python -m pytest -q
# 73 passed
```

2026-07-08 已验证 MCP provider 目录迁移到 `apps/mcp-providers`：

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
# 70 passed, 100 existing introspection deprecation warnings

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo check
# passed

cargo test --test rfem_runtime_tests
# 14 passed
```

## RFEM MCP hardening status (2026-07-14)

- 已完成：provider one-shot worker、bounded output/deadline/reap、structured ToolResult/ToolError、precise health、token-protected visibility route、version-keyed introspection cache。
- 已完成：Tauri 私有 control token 与 Windows Job Object code path；Agent Server config/HITL boundary regression。
- 未完成：真实 RFEM 6 E2E、worker CPU/memory quota、RFEM rollback/calculation cancellation。AST validator/worker/Job Object 均不是完整恶意代码 sandbox。
- 验证限制：当前机器的 `mcp_server_runtime_tests` binary 在测试执行前出现 `STATUS_ENTRYPOINT_NOT_FOUND`；不得把 descendant cleanup E2E 标为已验证。
