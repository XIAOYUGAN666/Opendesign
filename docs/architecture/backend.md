# 后端架构（Deep Agents + LangGraph Agent Server）

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: backend

当前后端主链路是 LangGraph Agent Server 加载 Deep Agents graph。旧的自研 StateGraph agent loop 已移除出主路径。

## 入口

- Graph 配置：[langgraph.json](../../langgraph.json)
- Graph factory：[backend/app/agent/graph.py](../../backend/app/agent/graph.py)
- Deep Agents coordinator factory：[backend/app/agent/coordinator/factory.py](../../backend/app/agent/coordinator/factory.py)
- Auxiliary FastAPI：[backend/main.py](../../backend/main.py)

`langgraph.json` 注册：

```json
{
  "graphs": {
    "agent": "./backend/app/agent/graph.py:make_graph"
  },
  "http": {
    "app": "./backend/main.py:app"
  }
}
```

## Graph 构建流程

```mermaid
sequenceDiagram
    participant AS as Agent Server
    participant GF as make_graph
    participant REG as CapabilityCatalog
    participant DA as create_deep_agent
    participant BE as CompositeBackend

    AS->>GF: load graph agent
    GF->>GF: open SQLite checkpointer/store
    GF->>REG: build_capability_catalog(settings)
    REG-->>GF: builtin status, web, RAG, attachments, static MCP descriptors
    GF->>DA: build_opendesign_coordinator(...)
    DA->>BE: build_coordinator_backend(...)
    DA-->>AS: compiled Deep Agent graph
```

`make_graph` 从 `ServerRuntime.execution_info.thread_id` 取得 thread id，打开 SQLite checkpointer/store，然后构建 Deep Agent。

`make_graph` does not own tool classification or Deep Agents wiring. It opens
LangGraph persistence, builds the shared `CapabilityCatalog`, and delegates
the assistant construction to `app.agent.coordinator.factory`.

## Deep Agents 配置

`build_opendesign_coordinator(...)` 配置：

- `name="opendesign-coordinator"`
- `model=settings.default_model`
- `tools=grouped.coordinator_tools`
- `subagents=build_subagents(...)`
- `skills=[settings.skills_dir]`
- `memory=["/memories/preferences.md"]`
- `backend=CompositeBackend(...)`
- `middleware=[configurable_model, CapabilityScopedToolsMiddleware(), RunScopedMcpToolsMiddleware(allowed_tool_names=())]`
- `interrupt_on=static_high_risk + runtime_mcp_high_risk`
- `state_schema=OpenDesignCoordinatorState`
- `context_schema=OpenDesignRunContext`

## State 与 runtime context

`OpenDesignCoordinatorState` 扩展 Deep Agents `DeepAgentState`：

- `mcp_snapshot`

`OpenDesignRunContext` 是 Deep Agents `context_schema`，支持这些字段：

- `user_id`
- `organization_id`
- `workspace_id`
- `project_id`
- `thread_id`
- `permissions`
- `model`
- `web_search_enabled`
- `knowledge_enabled`
- `enabled_mcp_servers`
- `enabled_tool_groups`

`mcp_snapshot` 由 `RunScopedMcpToolsMiddleware.before_agent/before_model` 写入 values state，供前端 assistant-ui data part 显示。

`model` 是 run-scoped runtime context，不写入 LangGraph state。`configurable_model`
middleware 按 LangChain 官方 `wrap_model_call` 模式读取 `runtime.context.model`，
使用 `init_chat_model(model_name)` 构造模型并通过 `request.override(model=model)` 注入本次调用。
当前后端不维护自研模型 registry、模型路由、retry/fallback 或模型选择持久化 API。

## Tools 与能力裁剪

`backend/app/agent/capabilities/factory.py` 构建共享 `CapabilityCatalog`，`backend/app/agent/capabilities/catalog.py`
负责通用 LangChain tool descriptor、MCP/web/RAG/attachment 分类和 metadata 推断。
`app.agent.coordinator` 只负责 Deep Agents 运行时过滤、subagent 分配和 run-scoped MCP 绑定：

- legacy replaced tools：`todo_write`、`write_todos`、`load_skill`、`compact`、旧 `task`、persistent task system、team tools。
- static MCP tools：不进入 coordinator/knowledge/rfem/attachment callable lists，只保留 high-risk 信息用于审批策略。
- web search：由 `CapabilityScopedToolsMiddleware` 按 `web_search_enabled` 裁剪。
- Dlubal knowledge：按 `knowledge_enabled` 裁剪。
- attachments：进入 attachment subagent，并通过 backend 虚拟路径读取内容。

## MCP Runtime

MCP 产品配置位于 [backend/app/modules/connectors](../../backend/app/modules/connectors)，外部协议或 SDK 适配属于 `app.integrations`。当前默认 manifest 是 RFEM：

- `read_only` profile：只读 schema、对象和结果表。
- `model_editing` profile：建模、修改、检查、网格和计算。
- `advanced_script` profile：显式启用 `run_rfem_script`。

动态 MCP 工具加载使用 `langchain-mcp-adapters` 的 `MultiServerMCPClient`。`RunScopedMcpToolsMiddleware` 实现官方 runtime tool registration 模式：

- `wrap_model_call` / `awrap_model_call`：按当前 run context 注入动态工具。
- `wrap_tool_call` / `awrap_tool_call`：把动态 tool call 替换为本次 bundle 中的工具实例。
- 直接调用未启用或未知 MCP 工具时返回 error `ToolMessage`，不调用 handler。

Fail-closed 规则：

- `enabled_mcp_servers` 为空：不加载工具。
- assistant-ui MCP storage 中 server 未 `connected: true`：不生成 LangChain MCP client config。
- `enabled_tool_groups` 为空：不额外按 tool/group 裁剪；非空时必须匹配 canonical tool name、metadata canonical name 或 tool group。
- 工具必须属于启用 server。
- 工具必须在 graph build 时的 `RuntimeMcpToolPolicy.known_tool_names` allowlist 中。

## HITL

审批使用官方 Deep Agents / LangChain `interrupt_on`：

- 静态 high-risk tools 来自 `group_tools_for_coordinator(...)`。
- 动态 MCP high-risk tools 来自 manifest profiles/tools 和 discovery cache 构建出的 `RuntimeMcpToolPolicy`。
- root 和 declarative subagents 都显式获得完整 high-risk `interrupt_on`。
- `rfem-engineer` 能看到 known MCP tools；所有 high-risk RFEM 写工具必须触发 official HITL interrupt/resume。

项目没有在当前主链路中维护自研 interrupt/resume 协议。

## Subagents

[backend/app/agent/coordinator/subagents.py](../../backend/app/agent/coordinator/subagents.py) 定义四个 declarative subagents：

| Subagent | 工具边界 |
| --- | --- |
| `knowledge-researcher` | knowledge tools；动态 MCP allowlist 为空 |
| `rfem-docs-researcher` | knowledge tools；动态 MCP allowlist 为 read-only known tools |
| `rfem-engineer` | RFEM tools；动态 MCP allowlist 为 known tools |
| `attachment-analyst` | attachment tools；动态 MCP allowlist 为空 |

## Backend filesystem

[backend/app/agent/coordinator/backends.py](../../backend/app/agent/coordinator/backends.py) 使用 `CompositeBackend`：

- `/memories/` -> `StoreBackend(namespace=(trusted_user, "memories"))`
- `/project/` -> `StoreBackend(namespace=(trusted_user, project_id, "project"))`
- `/attachments/` -> read-only `AttachmentBlobBackend`

`trusted_user` 优先使用 Agent Server `server_info.user.identity`，只有缺失时才回退到 run context `user_id`，再回退 `local-user`。

## Auxiliary API

`backend/main.py:app` 挂载这些本机 API：

- `/health`
- `/api/threads/{thread_id}/capabilities`
- `/api/threads/{thread_id}/mcp`
- `/api/threads/{thread_id}/mcp/storage`
- `/api/attachments...`
- `/api/mcp/connectors...`
- `/api/admin/knowledge...`

HTTP 层只挂载各产品模块的 router，不保存业务实现。附件、知识、连接器和会话接口分别由 `app.modules.attachments`、`app.modules.knowledge`、`app.modules.connectors` 和 `app.modules.conversations` 提供。

## 平台资源边界

Agent Server 拥有 assistants、threads、runs、checkpoints、crons、streaming、interrupts，以及 Deep Agents todos、subagents、skills 和文件系统运行态。OpenDesign 数据库只保存产品配置、租户归属和外部资源映射，例如 `assistant_id`、`thread_id`、`run_id` 与 `cron_id`。

`RequestContext` 统一提供用户、组织、工作区和权限信息，并生成 Agent Server metadata。生产环境通过官方 resource authorization 在创建时写入 metadata，并在读取、搜索和修改时按 metadata 过滤。

不要新增自研 `threads`、`runs`、`crons`、`agent_teams` 或 `task_runtime` 包。

## 验证

常用验证：

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm run agent:check
```

Agent Server smoke：

```powershell
npm run agent:dev
$env:OPENDESIGN_AGENT_E2E="1"
npx playwright test e2e/chat-runtime-e2e.spec.ts
```
