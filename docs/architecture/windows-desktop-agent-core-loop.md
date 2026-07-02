# Windows 桌面智能体核心闭环

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-02

本文档描述当前 Windows 桌面智能体主线闭环。后端主线已经迁到 LangGraph Agent Server + Deep Agents：Desktop Host / assistant-ui 表达用户意图和展示状态，Tauri 管理本地 MCP server 生命周期，Agent Server 导出的 `agent` 是通过 `create_deep_agent(...)` 组装的 LangChain OSS mainline。

## 分层

```txt
Desktop / assistant-ui
  -> 发送用户消息、展示能力状态、提交 HITL resume

Tauri Desktop Host
  -> MCP server lifecycle: install / start / stop / health / port / process
  -> process supervisor
  -> FastMCP server-level tool visibility control

LangGraph Agent Server
  -> Deep Agents mainline
      -> assemble create_deep_agent official parameters
      -> validate allowlisted runtime model context
      -> load native LangChain tools
      -> discover first-party RFEM MCP tools at model/tool-call runtime
      -> configure static interrupt_on and annotation-driven runtime MCP HITL policy
      -> expose structured artifact schema
      -> trace/eval

Deep Agents
  -> task planning / todos
  -> context acquisition through skills, files, memory, tools and MCP read tools
  -> subagent context isolation
  -> HITL approval for side-effect tools
```

## Agent Server 主线

- `apps/agent-server/langgraph.json` 是本地 LangGraph Agent Server graph 配置，`agent` 指向 `./app/agent/agent.py:make_agent`。
- `apps/agent-server/app/agent/` 是 LangChain OSS 主线的薄组装层，负责把 model allowlist、runtime context、native LangChain tools、runtime MCP discovery/execution middleware、Deep Agents skills、subagents、backend、`interrupt_on` 和 structured artifact schema 传给 `create_deep_agent(...)`。
- `apps/agent-server/app/agent/params/` 是 `create_deep_agent` 参数适配包：`assembly.py` 唯一汇总 kwargs，`coverage.py` 覆盖官方完整参数签名，根目录只保留官方 18 个参数目录，参数目录内部文件只服务对应参数；它不是自研配置框架、连接器层或 workflow 系统。
- 对第一方 `dlubal-rfem` provider，Agent Server 使用固定本地端点 `http://127.0.0.1:8765/mcp`，并通过 `langchain-mcp-adapters` 在模型调用和工具调用运行时发现/执行工具。Desktop/Tauri 仍是唯一的本地进程管理者，并通过本地 FastMCP custom route 控制 FastMCP server-level visibility。Agent Server 不读取 `%APPDATA%/OpenDesign/mcp-server-config/current.json`，不接受该端点的环境变量覆盖，也不在 `create_deep_agent(..., tools=[...])` 中预注册 RFEM MCP tools。
- 已删除的旧控制面和 RFEM 默认入口不是当前主线事实来源。

当前实现状态：

- 已落地：`make_agent`、model allowlist/runtime context、native read-only context tools、runtime RFEM MCP discovery/execution middleware、FastMCP annotations-driven RFEM MCP HITL policy、Desktop/Tauri 可见工具展示和 FastMCP server-level visibility 控制、structured artifact schema、`CompositeBackend(default=StateBackend(), routes={"/skills/": FilesystemBackend(...), "/memories/": StoreBackend(...)})`、磁盘 `/skills/` 入口、Store-backed `/memories/AGENTS.md` memory 参数入口、一个 `context-researcher` subagent、mainline eval canary。
- 预留或未完成：更多产品/领域 Deep Agents skills 尚未创建；Knowledge/RAG 只有占位 tool；自动长期记忆总结和写入策略、初始 memory 内容 seed、项目级 skill namespace、生产 auth/authorization、多用户 memory isolation、用户自管理任意 MCP server、remote MCP endpoints、per-session FastMCP visibility 和真实 RFEM E2E 仍需后续补齐。

## Source Of Truth

后端主线的事实来源是 `apps/agent-server/langgraph.json` 和 `apps/agent-server/app/agent/`。模型选择、runtime context、native tools、runtime MCP discovery middleware、HITL policy 和 artifact schema 都通过 `create_deep_agent(...)` 官方参数组装。

Desktop Host 侧的本地 MCP server 生命周期管理不得替代 Agent Server 的 Deep Agents mainline，也不得作为当前后端主线入口。

### assistant-ui LangChain Runtime

- Desktop renderer 使用 `@assistant-ui/react-langchain` 的 `useStreamRuntime` 连接 `http://127.0.0.1:2024`，`assistantId` 固定为 `agent`。
- 前端不再依赖 `@assistant-ui/react-langgraph`、`@assistant-ui/react-markdown`、`assistant-stream` 或自定义 LangGraph stream/thread adapter。
- Model Selector 只展示后端当前启用的 allowlist model id，并把选择写入 LangGraph `context.model` / `context.reasoning_effort`。
- assistant 文本使用 `@assistant-ui/react-streamdown` 和 Streamdown 插件渲染；reasoning 与 tool-call UI 使用 assistant-ui 官方 `MessagePrimitive.GroupedParts`、Reasoning、ToolGroup 和 ToolFallback。
- Deep Agents todo list 来自 LangChain stream state 的 `todos`，frontend 不维护自研 todo store。
- interrupt resume 使用 `@assistant-ui/react-langchain` 的 interrupt hooks 和 LangGraph SDK `Command` payload 的 `resume` 语义。

### MCP Server 控制面边界

- Desktop-host 是本地 MCP server 的唯一 process manager，负责 install/start/stop/health/port/process。
- 对第一方 `dlubal-rfem` provider，Agent Server 固定连接 `http://127.0.0.1:8765/mcp`；它不安装、启动、停止或管理本地 MCP 进程，也不读取 `%APPDATA%/OpenDesign/mcp-server-config/current.json` 作为 RFEM endpoint 来源。
- 本地 MCP server 的 command、cwd、env、port 和 process id 只存在 desktop-host 私有 runtime state 中，不写入 Agent Server 消费的 config。
- 本地 MCP server 包由 FastMCP 构建；工具 schema、工具列表、annotations、tags 和调用协议来自 FastMCP / MCP，不维护自研 manifest 副本。
- Desktop/Tauri 只通过 FastMCP custom route 查询/切换 server-level visible tools；当前不是 per-session visibility。
- `dlubal-rfem` 只作为显式启用的外部 MCP provider 和 E2E 验收对象，不是主线内置工具、默认 provider、内置 skill 或业务 workflow。

## 主流程

```mermaid
sequenceDiagram
    participant User as "User"
    participant UI as "assistant-ui"
    participant Tauri as "Tauri"
    participant Agent as "LangGraph Agent Server"
    participant Mainline as "Deep Agents Mainline"
    participant Provider as "Provider / MCP"

    User->>UI: 发送任务
    UI->>Agent: LangGraph stream run
    Agent->>Mainline: create_deep_agent official params
    Mainline->>Provider: runtime discover RFEM MCP tools when needed
    Mainline->>Mainline: context acquisition / todos / subagents / HITL
    Mainline->>Provider: native LangChain or runtime MCP tool call
    Provider-->>Mainline: tool result
    Mainline-->>UI: streamed messages / todos / artifact state
```

MCP server 管理流程：

```mermaid
sequenceDiagram
    participant UI as "Desktop plugin UI"
    participant Tauri as "Tauri MCP commands"
    participant Runtime as "MCP server runtime supervisor"
    participant Proc as "Local MCP server process"
    participant Agent as "Agent Server runtime MCP client"

    UI->>Tauri: install/start/stop/health/list tools/set visibility
    Tauri->>Runtime: allocate port and supervise process
    Runtime->>Proc: start server.py with PORT
    Tauri->>Proc: GET/POST /opendesign/visibility/tools
    Agent->>Proc: discover/call tools over fixed http://127.0.0.1:8765/mcp
    Proc-->>Agent: FastMCP tool metadata/result
```

## HITL

软件写入、执行、导出等高风险操作必须通过 LangChain/Deep Agents 官方 HITL / interrupt-resume 语义。内置文件写入工具仍由静态 `interrupt_on` 覆盖；RFEM MCP tools 由 FastMCP `ToolAnnotations` 推导 runtime review policy：read-only tools 不中断，非破坏性写入允许 approve/edit/reject，破坏性或未知风险工具允许 approve/reject。前端只提交 approve/edit/reject/respond，后端按当前 tool call 和 annotations 决定是否执行。

## Persistence

在 LangGraph Agent Server 环境中，server 提供 checkpoint persistence，用于 thread、interrupt 和 resume。直接 Python invoke 的单元测试使用 `InMemorySaver`。如果未来脱离 Agent Server 自托管 runtime，必须显式配置生产 checkpointer。

长期 memory 在原型期通过 Deep Agents `memory=["/memories/AGENTS.md"]` 启用，并由 `CompositeBackend` 将 `/memories/` 路由到 LangGraph runtime-owned `StoreBackend`。当前只确定 memory 虚拟路径和 Store namespace，不初始化 `/memories/AGENTS.md` 内容，也不实现自动总结或静默写入。缺失 memory 文件在当前原型阶段是可接受状态；后续如果 Agent 通过文件工具写入 `/memories/AGENTS.md`，仍会遵守现有 `interrupt_on` 审批。

## Knowledge / RAG

Knowledge/RAG 是后续独立计划。当前主线保留 LangChain retriever tool 入口，但不实现 vector store、knowledge workflow 或 grounding eval。未来接入内部知识库时，必须作为 LangChain retriever tool、Deep Agents skill 或 MCP read tool 进入同一条 mainline。

## Smoke 边界

`scripts/smoke-mainline-local.ps1` 当前覆盖 Agent Server pytest、desktop React tests/build、Tauri cargo test/check 和旧主线扫描。RFEM MCP server package 测试需单独运行 `apps\mcp-servers\dlubal-rfem` 下的 pytest；真实 RFEM E2E 需要有 RFEM 6 本机环境和人工证据。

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
