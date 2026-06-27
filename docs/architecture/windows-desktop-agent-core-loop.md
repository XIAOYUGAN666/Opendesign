# Windows 桌面智能体核心闭环

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28

本文档描述当前 Windows 桌面智能体主线闭环。后端主线已经迁到 LangGraph Agent Server + Deep Agents：Desktop Host / assistant-ui 表达用户意图和展示状态，Tauri 管理本地 provider 与运行态，Agent Server 导出的 `agent` 是通过 `create_deep_agent(...)` 组装的 LangChain OSS mainline。

## 分层

```txt
Desktop / assistant-ui
  -> 发送用户消息、展示能力状态、提交 HITL resume

Tauri Desktop Host
  -> Capability Registry
  -> Tool Runtime State
  -> provider runtime adapter
  -> Agent Server process env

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

- `apps/agent-server/langgraph.json` 是本地 LangGraph Agent Server graph 配置，`agent` 指向 `./app/agent/mainline/agent.py:make_agent`。
- `apps/agent-server/app/agent/mainline/` 是 LangChain OSS 主线的薄组装层，负责把 model allowlist、runtime context、LangChain tools、MCP adapter tools、Deep Agents skills、subagents、backend、`interrupt_on` 和 structured artifact schema 传给 `create_deep_agent(...)`。
- Agent Server 只消费官方 MCP server config，不安装、启动、停止或管理本地 MCP server 进程。
- 旧 `create_governance_graph`、`software_*`、`workspace_file` 和 RFEM 默认入口不是当前主线事实来源。

## Source Of Truth

后端主线的事实来源是 `apps/agent-server/langgraph.json` 和 `apps/agent-server/app/agent/mainline/`。模型选择、runtime context、MCP tools、HITL policy 和 artifact schema 都通过 `create_deep_agent(...)` 官方参数组装。

Desktop Host 侧的 Capability Registry、Tool Runtime State 和 provider runtime adapter 仍属于桌面壳本地控制面迁移范围；它们不得替代 Agent Server 的 Deep Agents mainline，也不得作为当前后端主线入口。

### assistant-ui LangChain Runtime

- Desktop renderer 使用 `@assistant-ui/react-langchain` 的 `useStreamRuntime` 连接 `http://127.0.0.1:2024`，`assistantId` 固定为 `agent`。
- 前端不再依赖 `@assistant-ui/react-langgraph`、`@assistant-ui/react-markdown`、`assistant-stream` 或自定义 LangGraph stream/thread adapter。
- Model Selector 只展示后端当前启用的 allowlist model id，并把选择写入 LangGraph `context.model` / `context.reasoning_effort`。
- assistant 文本使用 `@assistant-ui/react-streamdown` 和 Streamdown 插件渲染；reasoning 与 tool-call UI 使用 assistant-ui 官方 `MessagePrimitive.GroupedParts`、Reasoning、ToolGroup 和 ToolFallback。
- Deep Agents todo list 来自 LangChain stream state 的 `todos`，frontend 不维护自研 todo store。
- interrupt resume 使用 `@assistant-ui/react-langchain` 的 interrupt hooks 和 LangGraph SDK `Command` payload 的 `resume` 语义。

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

provider 管理流程：

```mermaid
sequenceDiagram
    participant UI as "Capability Manager"
    participant Tauri as "Tauri command"
    participant Cap as "Capability Registry"
    participant Runtime as "Tool Runtime State"
    participant Proc as "Provider Runtime"

    UI->>Tauri: install/start/stop/toggle
    Tauri->>Cap: register manifest capabilities
    Tauri->>Runtime: update provider/tool runtime
    Tauri->>Proc: launch or stop provider process
```

## HITL

软件写入、执行、导出等高风险操作必须作为 LangChain/Deep Agents side-effect tool 进入 `interrupt_on`。前端只提交 approve/edit/reject/respond，后端通过官方 HITL / interrupt-resume 语义决定是否执行。

## Persistence

在 LangGraph Agent Server 环境中，server 提供 checkpoint persistence，用于 thread、interrupt 和 resume。直接 Python invoke 的单元测试使用 `InMemorySaver`。如果未来脱离 Agent Server 自托管 runtime，必须显式配置生产 checkpointer。

## Knowledge / RAG

Knowledge/RAG 是后续独立计划。当前主线保留 LangChain retriever tool 入口，但不实现 vector store、knowledge workflow 或 grounding eval。未来接入内部知识库时，必须作为 LangChain retriever tool、Deep Agents skill 或 MCP read tool 进入同一条 mainline。

## 验证入口

```powershell
cd D:\AI\Opendesign\packages\tool-contracts
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check
```
