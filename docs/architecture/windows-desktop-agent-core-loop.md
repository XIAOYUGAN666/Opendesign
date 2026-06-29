# Windows 桌面智能体核心闭环

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28

本文档描述当前 Windows 桌面智能体主线闭环。后端主线已经迁到 LangGraph Agent Server + Deep Agents：Desktop Host / assistant-ui 表达用户意图和展示状态，Tauri 管理本地 MCP server 生命周期，Agent Server 导出的 `agent` 是通过 `create_deep_agent(...)` 组装的 LangChain OSS mainline。

## 分层

```txt
Desktop / assistant-ui
  -> 发送用户消息、展示能力状态、提交 HITL resume

Tauri Desktop Host
  -> MCP server lifecycle: install / start / stop / health / port / process
  -> process supervisor
  -> official MCP config

LangGraph Agent Server
  -> Deep Agents mainline
      -> assemble create_deep_agent official parameters
      -> validate allowlisted runtime model context
      -> load LangChain tools and MCP adapter tools
      -> configure HITL interrupt_on policy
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
- `apps/agent-server/app/agent/` 是 LangChain OSS 主线的薄组装层，负责把 model allowlist、runtime context、LangChain tools、MCP adapter tools、Deep Agents skills、subagents、backend、`interrupt_on` 和 structured artifact schema 传给 `create_deep_agent(...)`。
- `apps/agent-server/app/agent/params/` 是 `create_deep_agent` 参数适配包：`assembly.py` 唯一汇总 kwargs，`coverage.py` 覆盖官方完整参数签名，根目录只保留官方 18 个参数目录，参数目录内部文件只服务对应参数；它不是自研配置框架、连接器层或 workflow 系统。
- Agent Server 只消费官方 MCP server config，不安装、启动、停止或管理本地 MCP server 进程。
- 已删除的旧控制面和 RFEM 默认入口不是当前主线事实来源。

当前实现状态：

- 已落地：`make_agent`、official MCP config reader、missing MCP config interrupt、model allowlist/runtime context、native context tools、MCP adapter tools、structured artifact schema、`CompositeBackend(default=StateBackend(), routes={"/skills/": FilesystemBackend(...)})`、磁盘 `/skills/` 入口、一个 `context-researcher` subagent、mainline eval canary。
- 预留或未完成：更多产品/领域 Deep Agents skills 尚未创建；Knowledge/RAG 只有占位 tool；长期 memory/store、项目级 skill namespace、生产 auth/authorization 和真实 RFEM E2E 仍需后续补齐。

## Source Of Truth

后端主线的事实来源是 `apps/agent-server/langgraph.json` 和 `apps/agent-server/app/agent/`。模型选择、runtime context、MCP tools、HITL policy 和 artifact schema 都通过 `create_deep_agent(...)` 官方参数组装。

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
- Agent Server 不安装、启动、停止或管理本地 MCP 进程，只读取 official MCP server config：`{"servers":{"<server-id>":{"transport":"http","url":"http://127.0.0.1:<port>/mcp"}}}`。
- 本地 MCP server 的 command、cwd、env、port 和 process id 只存在 desktop-host 私有 runtime state 中，不写入 Agent Server 消费的 config。
- 本地 MCP server 包由 FastMCP 构建；工具 schema、工具列表和调用协议来自 FastMCP / MCP，不维护自研 manifest 副本。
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
    Mainline->>Mainline: context acquisition / todos / subagents / HITL
    Mainline->>Provider: LangChain or MCP adapter tool call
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
    participant Agent as "Agent Server MCP client"

    UI->>Tauri: install/start/stop/health
    Tauri->>Runtime: allocate port and supervise process
    Runtime->>Proc: start server.py with PORT
    Runtime-->>Agent: official MCP config {"servers":{"id":{"transport":"http","url":".../mcp"}}}
```

## HITL

软件写入、执行、导出等高风险操作必须作为 LangChain/Deep Agents side-effect tool 进入 `interrupt_on`。前端只提交 approve/edit/reject/respond，后端通过官方 HITL / interrupt-resume 语义决定是否执行。

## Persistence

在 LangGraph Agent Server 环境中，server 提供 checkpoint persistence，用于 thread、interrupt 和 resume。直接 Python invoke 的单元测试使用 `InMemorySaver`。如果未来脱离 Agent Server 自托管 runtime，必须显式配置生产 checkpointer。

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
