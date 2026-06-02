# 后端架构（LangGraph Agent Server）

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-02
Review Due: 2026-06-15
Scope: backend

当前后端由两部分组成：LangGraph graph 负责聊天与工具执行主链路，FastAPI auxiliary app 负责本机管理接口。两者都由 `langgraph.json` 注册到本地 Agent Server。

## 1. 运行入口

- 本地 Agent Server：`http://127.0.0.1:2024`
- API 文档：`http://127.0.0.1:2024/docs`
- Graph ID / Assistant ID：`agent`
- Graph 配置：[langgraph.json](../../langgraph.json)
- Graph 工厂：[backend/app/agent/graph.py](../../backend/app/agent/graph.py)
- Auxiliary API 入口：[backend/main.py](../../backend/main.py)；实际 app 与 routers 位于 [backend/app/api/app.py](../../backend/app/api/app.py)

`langgraph.json` 当前关键配置：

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

## 2. 主链路时序

```mermaid
sequenceDiagram
    participant FE as React useStream
    participant AS as LangGraph Agent Server
    participant GRAPH as make_graph(agent)
    participant REG as Tool Registry
    participant HOOKS as Tool Hooks
    participant SG as StateGraph
    participant LLM as Chat Model
    participant TOOLS as ToolNode / MCP / RAG

    FE->>AS: POST /threads/{thread_id}/stream/events
    FE->>AS: POST /threads/{thread_id}/commands run.start
    AS->>GRAPH: load graph agent
    GRAPH->>REG: build_runtime_tool_registry()
    REG-->>GRAPH: MCP + web + Dlubal tools
    GRAPH->>HOOKS: build_runtime_tool_hook_registry()
    GRAPH->>SG: compile(checkpointer=SQLite, store=SQLite)
    SG->>LLM: bind selected tools and invoke
    LLM-->>SG: AIMessage(tool_calls?)
    SG->>TOOLS: ToolNode executes selected tools through hooks
    TOOLS->>HOOKS: PreToolUse / PostToolUse
    TOOLS-->>SG: ToolMessage
    SG-->>AS: messages / values / tools / interrupts
    AS-->>FE: v2 ProtocolEvent stream
```

## 3. Graph 结构

[backend/app/agent/graph.py](../../backend/app/agent/graph.py) 构建显式 `StateGraph(AgentState)`：

- 普通路径：`START -> agent -> tools? -> agent -> END`
- `agent` 节点由 [backend/app/agent/nodes.py](../../backend/app/agent/nodes.py) 构建。
- 普通工具由带 `awrap_tool_call` 的 `ToolNode(normal_tools)` 执行。
- Dlubal 工具从普通工具中分离出来，进入专用 RAG 分支。
- `todo_write` 是内置 planning tool，通过 `Command(update=...)` 更新当前 thread 的 `agent_todos` 与 `todo_rounds_since_update`。
- `load_skill` 是内置 knowledge tool，只按后端技能注册表中的精确名称加载 `SKILL.md` 正文。
- `task` 是内置 subtask delegation tool，通过隔离 messages 运行同步子任务，父流程只接收摘要结论。

Dlubal 专用分支：

```text
START
  └─ route_dlubal_entry
      ├─ agent
      └─ dlubal_generate_query
          -> dlubal_request_tool
          -> dlubal_tools
          -> dlubal_grade_results
              ├─ dlubal_answer
              ├─ dlubal_rewrite_query -> dlubal_request_tool
              └─ dlubal_no_answer
```

路由条件：

- `dlubal_knowledge_enabled` 为 true。
- 最新用户消息包含 `dlubal`、`rfem` 或 `rstab`。

## 4. Agent 节点

[backend/app/agent/nodes.py](../../backend/app/agent/nodes.py) 每次模型调用前执行：

1. 读取 graph state 中的消息与 capability flags。
2. 如果当前 thread 启用 RFEM 且初始工具集中没有 RFEM 工具，尝试强制加载 `rfem` MCP server。
3. 用 `select_relevant_tools_for_messages(...)` 判断本轮是否有 web search intent。
4. 用 `select_tools_for_state(...)` 基于 Tool Registry 选择可暴露工具。
5. 拼接系统提示词、后端 skill catalog 与长期记忆。
6. 根据 `MODEL_POLICY_JSON` 选择 default/complex 模型。
7. 绑定本轮 relevant tools。
8. 按 `MODEL_RETRY_*` 重试模型调用。
9. 将问答摘要写入长期记忆。

## 5. 工具体系

核心文件：

- [backend/app/agent/tools/registry.py](../../backend/app/agent/tools/registry.py)
- [backend/app/agent/tools/hooks.py](../../backend/app/agent/tools/hooks.py)
- [backend/app/agent/tools/todos.py](../../backend/app/agent/tools/todos.py)
- [backend/app/agent/tools/skills.py](../../backend/app/agent/tools/skills.py)
- [backend/app/agent/tools/tasks.py](../../backend/app/agent/tools/tasks.py)
- [backend/app/agent/tools/capabilities.py](../../backend/app/agent/tools/capabilities.py)
- [backend/app/agent/tools/policy.py](../../backend/app/agent/tools/policy.py)
- [backend/app/agent/tools/mcp.py](../../backend/app/agent/tools/mcp.py)
- [backend/app/agent/tools/web_search.py](../../backend/app/agent/tools/web_search.py)
- [backend/app/knowledge/tools.py](../../backend/app/knowledge/tools.py)

当前工具来源：

| 来源 | 工具 | 启用条件 | 说明 |
|---|---|---|---|
| Builtin | `todo_write` | 默认启用 | 只维护当前 thread 的计划状态，不执行外部动作 |
| Builtin | `load_skill` | 默认启用 | 按注册表精确名称加载 `backend/skills/*/SKILL.md` 正文 |
| Builtin | `task` | 默认启用 | 同步启动隔离上下文子任务，只允许 enabled read-only tools，父流程只接收摘要 |
| MCP | RFEM/RSTAB tools | `rfem_mcp_enabled` | `MultiServerMCPClient` 加载，Tool Registry metadata 驱动 ToolNode pre-tool hook 审批高风险工具 |
| Web | Tavily search | `web_search_enabled` + 本轮 web intent | 只有 latest/current/source/search 等意图时暴露 |
| RAG | `search_dlubal_knowledge` | `dlubal_knowledge_enabled` + Dlubal/RFEM/RSTAB intent | 进入专用 Dlubal RAG 分支 |

Tool Registry metadata 包含：

- `source`：`mcp` / `web` / `rag` / `builtin` / `unknown`
- `group`：如 `rfem`、`web_search`、`dlubal_knowledge`、`planning`、`delegation`
- `risk_level`：`read` 或 `high`
- `requires_flag`：对应 thread capability
- `requires_confirmation`：RFEM 高风险工具为 true

运行时 `build_runtime_tool_registry(...)` 只装配原始工具和 metadata，不替换工具对象。`build_runtime_tool_hook_registry(...)` 将 descriptor map 交给 [backend/app/agent/tools/hooks.py](../../backend/app/agent/tools/hooks.py)，并注册 [backend/app/agent/tools/policy.py](../../backend/app/agent/tools/policy.py) 中的 `PermissionPolicy.pre_tool_use`。当前 RFEM 高风险工具在 `ToolNode` 执行前触发 LangGraph `interrupt()`，支持 `approve`、`reject`、`edit`；`edit` 会更新本次 tool call args。每次审批都会把决策、最终执行参数、`thread_id` 与 `run_id` 写入 `tool_audit_logs`。

`todo_write` 属于 `builtin/planning` 工具，始终暴露给模型。工具只接受 `content` + `status` 的 todo 列表，状态取值为 `pending`、`in_progress`、`completed`。它返回 LangGraph `Command`，把列表写入 `agent_todos`，并在执行后把 `todo_rounds_since_update` 重置为 0。模型节点在非 todo 工具轮次后递增该计数，达到阈值时追加一条系统提醒，要求模型更新计划。

`load_skill` 属于 `builtin/knowledge` 工具，始终暴露给模型。后端运行时只扫描 [backend/skills](../../backend/skills) 中每个子目录的 `SKILL.md`，启动时仅将 `name` 与 `description` 组成的 catalog 追加到 system messages；完整 `SKILL.md` 正文只有在模型调用 `load_skill(name)` 时作为 `ToolMessage` 进入当前 messages。`OPENDESIGN_SKILLS_DIR` 可覆盖目录，但必须解析到 `backend/` 内部，避免扫描用户目录、仓库根部开发智能体 skills 或外部路径。`load_skill` 只按注册表名称查找，不接收文件路径。

`task` 属于 `builtin/delegation` 工具，始终暴露给模型，但只适合复杂资料排查、跨工具调查或可独立完成的子任务。`task` 内部用新的 subtask messages 调用模型，并在子任务内通过 `ToolNode` 执行允许的工具。允许条件来自 Tool Registry metadata：当前 state 启用、`read_only=true`、`requires_confirmation=false`，且排除 `task`、`todo_write` 与 `load_skill`。子任务最多运行 8 轮，完成后只把最终摘要作为 `ToolMessage` 返回父 Agent；子任务中间 messages 不写入父 graph state。运行时会把同一个 `ToolHookRegistry.awrap_tool_call` 注入子任务执行器，因此子任务工具调用不绕过现有 hook 边界。

## 6. Dlubal 知识库

管理与索引：

- 来源扫描/导入：[backend/app/knowledge/sources.py](../../backend/app/knowledge/sources.py)
- SQLite admin store：[backend/app/knowledge/store.py](../../backend/app/knowledge/store.py)
- 索引任务：[backend/app/knowledge/indexer.py](../../backend/app/knowledge/indexer.py)
- 检索工具：[backend/app/knowledge/tools.py](../../backend/app/knowledge/tools.py)

当前流程：

1. 管理端扫描或导入 PDF、URL、目录、`.txt` 链接清单。
2. `KnowledgeAdminStore` 保存来源、索引任务、thread capability 和工具审计表。
3. 重建索引用 `PyPDFLoader` / `WebBaseLoader` 加载文档。
4. `RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=200)` 切分。
5. `OpenAIEmbeddings(model=settings.embedding_model)` 写入 Chroma collection `dlubal_knowledge`。
6. `search_dlubal_knowledge` 只在 admin 状态 `ready` 时返回带 citation 的 hits。
7. Dlubal graph 分支对结果打分，不足时最多重写查询 2 次。

## 7. 配置与持久化

配置入口：[backend/app/runtime/config.py](../../backend/app/runtime/config.py)

主要持久化文件：

- `LANGGRAPH_CHECKPOINT_DB`：默认 `.langgraph_api/opendesign-checkpoints.sqlite`
- `LANGGRAPH_MEMORY_STORE_DB`：默认 `.langgraph_api/opendesign-memory.sqlite`
- `OPENDESIGN_ADMIN_DB`：默认 `.langgraph_api/opendesign-admin.sqlite`
- `OPENDESIGN_SKILLS_DIR`：默认 `backend/skills`，且必须位于 `backend/` 内
- `DLUBAL_VECTORSTORE_PATH`：默认 `.langgraph_api/knowledge/dlubal`

主要环境变量：

- `DEFAULT_MODEL`
- `MODEL_POLICY_JSON`
- `MODEL_AUTO_FALLBACK`
- `MODEL_RETRY_*`
- `OPENAI_API_KEY`
- `DEEPSEEK_API_KEY`
- `TAVILY_API_KEY`
- `RFEM_MCP_URL`
- `OPENDESIGN_SKILLS_DIR`
- `DLUBAL_KNOWLEDGE_ROOT`
- `DLUBAL_EMBEDDING_MODEL`

## 8. Auxiliary API

[backend/main.py](../../backend/main.py) 仍是 `langgraph.json` 的稳定入口，并 re-export [backend/app/api/app.py](../../backend/app/api/app.py) 中的唯一 auxiliary FastAPI app。具体路由拆分在 `backend/app/api/routers/`：

- `health.py`
- `knowledge_admin.py`
- `mcp_admin.py`
- `thread_capabilities.py`

当前提供本机管理接口：

- `GET /health`
- `POST /api/admin/knowledge/sources/scan`
- `POST /api/admin/knowledge/sources/import`
- `GET /api/admin/knowledge/sources`
- `GET /api/admin/knowledge/status`
- `POST /api/admin/knowledge/index/rebuild`
- `GET /api/admin/knowledge/index-jobs`
- `GET /api/admin/mcp/rfem`
- `POST /api/admin/mcp/rfem/test`
- `GET /api/admin/mcp/tools`
- `GET /api/admin/mcp/audit`：读取 `tool_audit_logs` 中最近的工具审批审计记录，包含 `thread_id` / `run_id` 追溯维度。
- `GET /api/threads/{thread_id}/capabilities`
- `PUT /api/threads/{thread_id}/capabilities`

这些接口服务本机 admin workbench 与 chat composer capability toggles，不是聊天主协议。

## 9. 启动与验证

```powershell
npm run agent:deps
npm run agent:dev
```

启动脚本设置：

- `FF_V2_EVENT_STREAMING=true`
- `PYTHONUTF8=1`
- `PYTHONIOENCODING=utf-8`
- `--no-reload`

验证：

```powershell
backend\.venv\Scripts\python.exe -m pytest backend -q
```

相关文档：

- [docs/tutorials/local-web-agent-quickstart.md](../tutorials/local-web-agent-quickstart.md)
- [docs/runbooks/local-runtime-troubleshooting.md](../runbooks/local-runtime-troubleshooting.md)
- [docs/reference/configuration.md](../reference/configuration.md)
