# 后端架构（LangGraph Agent Server）

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-05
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
    participant BG as Background Tasks
    participant TEAM as Agent Teams
    participant RUNNER as Teammate Runner
    participant SG as StateGraph
    participant PROMPT as Prompt Assembly
    participant REC as Recovery
    participant LLM as Chat Model
    participant TOOLS as ToolNode / MCP / RAG

    FE->>AS: POST /threads/{thread_id}/stream/events
    FE->>AS: POST /threads/{thread_id}/commands run.start
    AS->>GRAPH: load graph agent
    GRAPH->>REG: build_runtime_tool_registry()
    REG-->>GRAPH: MCP + web + knowledge source + builtin tools
    GRAPH->>HOOKS: build_runtime_tool_hook_registry()
    GRAPH->>BG: BackgroundTaskManager(SQLite)
    GRAPH->>TEAM: AgentTeamManager(SQLite)
    TEAM->>RUNNER: configure task executor
    GRAPH->>SG: compile(checkpointer=SQLite, store=SQLite)
    SG->>BG: collect completed background notifications
    SG->>TEAM: consume lead team inbox and refresh team snapshot
    SG->>PROMPT: assemble SystemMessages from state/tools/memory
    SG->>REC: classify retry/compact/truncation recovery
    REC->>LLM: bind selected tools and invoke
    LLM-->>SG: AIMessage(tool_calls?)
    SG->>TOOLS: ToolNode executes selected tools / knowledge retrieval through hooks
    TOOLS->>HOOKS: PreToolUse / PostToolUse
    HOOKS->>BG: run task in background when run_in_background=true
    HOOKS->>WT: force cwd-aware tools into execution_cwd
    TOOLS-->>SG: ToolMessage
    SG-->>AS: messages / values / tools / interrupts
    AS-->>FE: v2 ProtocolEvent stream
```

## 3. Graph 结构

[backend/app/agent/graph.py](../../backend/app/agent/graph.py) 构建显式 `StateGraph(AgentState)`：

- 普通路径：`START -> knowledge_select_sources -> agent -> tools? -> agent -> END`
- 当启用后台任务 runtime 时，入口先经过 `background_notifications_entry` 收集已完成通知；普通工具执行后经过 `background_notifications_after_tools` 再回到 `agent`。
- 当启用 Agent Teams runtime 时，入口和普通工具执行后会经过 `team_notifications_*` 节点，消费 Lead inbox、路由协议响应、刷新 `team_members` / `team_messages` / `team_protocols` 快照，并把 `team_notifications` 与 `team_protocols` 注入后续系统提示词。
- 当启用 Persistent Task System runtime 时，入口和普通工具执行后会经过 `task_snapshot_*` 节点，把 SQLite 任务图快照刷新到 `agent_tasks`，因此后台 teammate auto-claim 也能反映到前端任务看板。
- `agent` 节点由 [backend/app/agent/nodes.py](../../backend/app/agent/nodes.py) 构建。
- 普通工具由带 `awrap_tool_call` 的动态 ToolNode 执行；执行前会按当前 `mcp.enabled_connectors` / `mcp.enabled_tools` snapshot 加载 MCP Runtime tools，保证模型绑定和工具执行看到同一批工具。
- 知识源工具从普通工具中分离出来，进入统一 Knowledge Orchestrator 子流程。
- `todo_write` 是内置 planning tool，通过 `Command(update=...)` 更新当前 thread 的 `agent_todos` 与 `todo_rounds_since_update`。
- `load_skill` 是内置 knowledge tool，只按后端技能注册表中的精确名称加载 `SKILL.md` 正文。
- `task` 是内置 subtask delegation tool，通过隔离 messages 运行同步子任务，父流程只接收摘要结论。
- `task` 支持 `run_in_background=true`，由 ToolNode hook 启动后台执行并立刻返回占位 `ToolMessage`；完成后通知进入 `background_notifications` prompt section。
- `compact` 是内置 context tool，用于把旧 messages 摘要到 `context_summary` 并释放活跃上下文。
- `task_create` / `task_list` / `task_get` / `task_claim` / `task_complete` 是内置 Persistent Task System 工具，通过 SQLite 保存跨会话任务图、owner 认领与 `blocked_by` 依赖。
- `team_spawn_teammate` / `team_send_message` / `team_check_inbox` / `team_request_shutdown` / `team_request_plan` / `team_review_plan` / `team_review_permission` 是内置 Agent Teams 工具，通过 SQLite inbox 注册队友、发送消息、消费 Lead 收件箱并维护请求-响应协议状态。

Knowledge Orchestrator 子流程：

```text
START
  └─ knowledge_select_sources
      ├─ agent
      └─ knowledge_request_tool
          -> knowledge_tools
          -> knowledge_grade_results
              ├─ knowledge_answer
              ├─ knowledge_rewrite_query -> knowledge_request_tool
              └─ knowledge_no_answer
```

路由条件：

- 对应知识源的 capability flag 为 true。
- 最新用户消息命中知识源 `domain_terms`。
- 当前已注册知识源只有 `dlubal_rfem`，底层使用 `search_dlubal_knowledge` Chroma 检索工具。

## 4. Agent 节点

[backend/app/agent/nodes.py](../../backend/app/agent/nodes.py) 每次模型调用前执行：

1. 读取 graph state 中的消息、capability flags 与 `mcp` snapshot。
2. Knowledge Orchestrator 先按 capability flags 与知识源 `domain_terms` 判断是否需要知识检索。
3. 普通 agent 节点通过 `McpToolProvider` 按当前 thread 已连接 server 动态加载 MCP tools，并规范化为 `mcp__server__tool` 名称。
4. 用 `select_relevant_tools_for_messages(...)` 判断本轮是否有 web search intent。
5. 用 `select_tools_for_state(...)` 基于 Tool Registry 选择可暴露工具。
6. 通过 [backend/app/agent/prompting.py](../../backend/app/agent/prompting.py) 按 section 组装系统提示词，注入本轮实际工具名、后端 skill catalog、上下文摘要与按当前消息筛选的结构化长期记忆。
7. 对 `state.messages` 执行 context compaction：大工具结果落盘、旧工具结果占位、长历史裁剪、必要时自动摘要并写 transcript。
8. 根据压缩后的活跃输入和 `MODEL_POLICY_JSON` 选择 default/complex 模型。
9. 绑定本轮 relevant tools。
10. 按 `MODEL_RETRY_*` 对 429、529、timeout、connection error 与 5xx 做有限重试，优先使用 provider `Retry-After`，否则使用指数退避 + jitter。
11. 若供应商返回上下文长度错误，则执行 reactive compact 后重试。
12. 若 `AIMessage.response_metadata` 显示输出 token 截断，先临时提升输出 token 重试；仍截断时追加 continuation prompt，最多续写 3 次并合并响应。
13. 在最终回答且无 tool calls 时，提取稳定偏好/反馈/项目事实并 upsert 到长期记忆。

## 5. 工具体系

核心文件：

- [backend/app/agent/prompting.py](../../backend/app/agent/prompting.py)
- [backend/app/agent/runtime/recovery.py](../../backend/app/agent/runtime/recovery.py)
- [backend/app/agent/runtime/task_system.py](../../backend/app/agent/runtime/task_system.py)
- [backend/app/agent/tools/registry.py](../../backend/app/agent/tools/registry.py)
- [backend/app/agent/tools/hooks.py](../../backend/app/agent/tools/hooks.py)
- [backend/app/agent/tools/todos.py](../../backend/app/agent/tools/todos.py)
- [backend/app/agent/tools/task_system.py](../../backend/app/agent/tools/task_system.py)
- [backend/app/agent/tools/skills.py](../../backend/app/agent/tools/skills.py)
- [backend/app/agent/tools/tasks.py](../../backend/app/agent/tools/tasks.py)
- [backend/app/agent/tools/capabilities.py](../../backend/app/agent/tools/capabilities.py)
- [backend/app/agent/tools/policy.py](../../backend/app/agent/tools/policy.py)
- [backend/app/agent/tools/mcp.py](../../backend/app/agent/tools/mcp.py)
- [backend/app/agent/tools/web_search.py](../../backend/app/agent/tools/web_search.py)
- [backend/app/agent/rag/knowledge.py](../../backend/app/agent/rag/knowledge.py)
- [backend/app/knowledge/runtime.py](../../backend/app/knowledge/runtime.py)
- [backend/app/knowledge/tools.py](../../backend/app/knowledge/tools.py)

当前工具来源：

| 来源 | 工具 | 启用条件 | 说明 |
|---|---|---|---|
| Builtin | `todo_write` | 默认启用 | 只维护当前 thread 的计划状态，不执行外部动作 |
| Builtin | `load_skill` | 默认启用 | 按注册表精确名称加载 `backend/skills/*/SKILL.md` 正文 |
| Builtin | `compact` | 默认启用 | 摘要旧 messages 到 `context_summary`，删除更早上下文，保留合法 tool-call/tool-result pair |
| Builtin | `task_create` / `task_list` / `task_get` / `task_claim` / `task_complete` | 默认启用 | Persistent Task System，SQLite 持久化跨会话任务图，支持 owner 认领与 `blocked_by` 依赖解锁 |
| Builtin | `team_spawn_teammate` / `team_send_message` / `team_check_inbox` / `team_request_shutdown` / `team_request_plan` / `team_review_plan` / `team_review_permission` | 默认启用 | Agent Teams 通信与协议层，SQLite 保存队友、消息、Lead inbox 消费状态和 request-response 状态 |
| Builtin | `task` | 默认启用 | 同步启动隔离上下文子任务，只允许 enabled read-only tools，父流程只接收摘要 |
| Builtin runtime | `task(run_in_background=true)` | 默认启用 | 将慢的独立子任务放到后台，返回占位结果，完成后以 `<task_notification>` 注入模型上下文 |
| MCP Runtime | `mcp__connector__tool` | thread `mcp.enabled_connectors` + `mcp.enabled_tools` | `backend/app/mcp_runtime` 根据 connector manifest、profile 和发现目录加载 tools，Tool Registry 使用 metadata 驱动 ToolNode pre-tool hook 审批高风险工具 |
| Builtin MCP Status | `mcp_list_connectors` / `mcp_get_connector_status` / `mcp_get_thread_settings` | 默认启用 | 只读查询 MCP Runtime connector、运行状态和当前 thread MCP 设置 |
| Web | Tavily search | `web_search_enabled` + 本轮 web intent | 只有 latest/current/source/search 等意图时暴露 |
| Knowledge Source | `search_dlubal_knowledge` | `dlubal_knowledge_enabled` + `dlubal_rfem` domain terms | 作为 `KnowledgeSource(id="dlubal_rfem")` 进入统一 Knowledge Orchestrator |

Tool Registry metadata 包含：

- `source`：`mcp` / `web` / `rag` / `builtin` / `unknown`
- `group`：如 MCP server name、`web_search`、`dlubal_knowledge`、`planning`、`task_system`、`delegation`
- `risk_level`：`read` 或 `high`
- `requires_flag`：对应 thread capability；MCP Runtime tools 使用 `state.mcp.enabled_connectors` 和 `state.mcp.enabled_tools`
- `requires_confirmation`：MCP annotations 标记非只读/破坏性工具时为 true

运行时 `build_runtime_tool_registry(...)` 装配 builtin、web、知识工具、MCP Runtime 状态工具和保留的通用 MCP 控制工具。具体 MCP Runtime tools 由 [backend/app/agent/tools/mcp.py](../../backend/app/agent/tools/mcp.py) 按 thread `mcp` snapshot 加载，并复制为 `mcp__connector__tool` 名称，metadata 保留 `connector_id`、原始 `mcp_tool_name`、profile、risk level 和确认策略。`build_runtime_tool_hook_registry(...)` 将 descriptor map 交给 [backend/app/agent/tools/hooks.py](../../backend/app/agent/tools/hooks.py)，并注册 [backend/app/agent/tools/policy.py](../../backend/app/agent/tools/policy.py) 中的 `PermissionPolicy.pre_tool_use`。MCP 高风险工具在 `ToolNode` 执行前触发 LangGraph `interrupt()`，支持 `approve`、`reject`、`edit`；`edit` 会更新本次 tool call args。每次审批都会把决策、最终执行参数、`thread_id` 与 `run_id` 写入 MCP Runtime audit store。

`todo_write` 属于 `builtin/planning` 工具，始终暴露给模型。工具只接受 `content` + `status` 的 todo 列表，状态取值为 `pending`、`in_progress`、`completed`。它返回 LangGraph `Command`，把列表写入 `agent_todos`，并在执行后把 `todo_rounds_since_update` 重置为 0。模型节点在非 todo 工具轮次后递增该计数，达到阈值时追加一条系统提醒，要求模型更新计划。

Persistent Task System 属于 `builtin/task_system` 工具，始终暴露给父 Agent，但不暴露给 `task` 子任务执行器。它提供 `task_create`、`task_list`、`task_get`、`task_claim` 与 `task_complete` 五个工具，把跨会话任务写入 SQLite `agent_tasks` 表。任务状态为 `pending`、`in_progress`、`completed`、`failed`。`task_claim` 使用原子事务认领 owner，拒绝已有 owner 的 pending 任务，并在 `blocked_by` 依赖未完成时返回阻塞原因；`task_complete` 完成任务后返回新解锁的下游任务 id。运行时还提供 `list_claimable_tasks()` 给 team idle loop 使用，只返回无 owner 且依赖已完成的 pending 任务。工具执行后会用 LangGraph `Command(update=...)` 刷新 graph state 中的 `agent_tasks` 快照；graph 入口和普通工具后也会通过 task snapshot 节点刷新快照，便于前端任务看板或后续节点读取后台状态变化。

Agent Teams 属于 `builtin/team` 工具，始终暴露给父 Agent，但不暴露给 `task` 子任务执行器。`team_spawn_teammate` 注册队友并写入初始 `task_assignment`；服务端 team manager 会为队友启动 idle mailbox loop，该 loop 长期轮询并优先消费协议消息，不吞掉普通任务消息。若 team manager 配置了 Persistent Task System store，idle loop 在未收到 shutdown 时会扫描可认领任务。若同时配置了 `TeammateTaskRunner`，认领后写入 `task_claimed`，随后以 `TeammateExecutionContext` 调用 runner executor。完成时写入 `task_completed`、任务变为 `completed`、队友回到 `idle`；失败时写入 `task_failed`、任务变为 `failed`、队友变为 `failed`。`team_send_message` 从 Lead 写入指定队友 inbox；`team_check_inbox` 消费 Lead inbox 并把消息写入 `team_notifications`。`team_request_shutdown` 创建 `shutdown` 协议请求并发送 `shutdown_request`；idle loop 收到后回复 `shutdown_response`、标记队友 `completed` 并停止，不再认领任务。team runtime 使用 SQLite `team_members`、`team_messages` 和 `team_protocol_requests` 表，graph state 暴露 `team_members` / `team_messages` / `team_protocols` 快照。

Teammate runner 位于 [backend/app/agent/runtime/teammate_runner.py](../../backend/app/agent/runtime/teammate_runner.py)。默认 executor 复用现有 `TaskExecutor` 子循环和 ToolNode hook，state 中注入 `execution_cwd`、`team_current_task_id`、`team_agent_name` 与 `team_thread_id`。`ExecutionCwdHook` 在 ToolNode pre-hook 阶段读取 `execution_cwd`，把所有声明 `cwd` 或 `working_directory` 参数的工具调用强制改写到该执行目录。当前未新增通用 shell/file-edit 工具，因此 teammate runner 的默认工具能力仍受 `TaskExecutor` 的 read-only 工具裁剪约束。

`load_skill` 属于 `builtin/knowledge` 工具，始终暴露给模型。后端运行时只扫描 [backend/skills](../../backend/skills) 中每个子目录的 `SKILL.md`，启动时仅将 `name` 与 `description` 组成的 catalog 追加到 system messages；完整 `SKILL.md` 正文只有在模型调用 `load_skill(name)` 时作为 `ToolMessage` 进入当前 messages。`OPENDESIGN_SKILLS_DIR` 可覆盖目录，但必须解析到 `backend/` 内部，避免扫描用户目录、仓库根部开发智能体 skills 或外部路径。`load_skill` 只按注册表名称查找，不接收文件路径。

`compact` 属于 `builtin/context` 工具，始终暴露给模型。它读取当前 thread messages，生成确定性上下文摘要，删除触发 compact 之前的旧 messages，并把摘要写入 `context_summary`；后续模型调用会把 `context_summary` 作为系统消息注入。为了保持消息序列合法，`compact` 会保留当前 AI tool call，并追加对应 `ToolMessage`。自动上下文治理逻辑位于 [backend/app/agent/context.py](../../backend/app/agent/context.py)：每次模型调用前按 `tool_result_budget -> snip_compact -> micro_compact -> auto_compact` 顺序处理活跃输入；遇到上下文长度错误时走 reactive compact。

长期记忆逻辑位于 [backend/app/agent/runtime/memory.py](../../backend/app/agent/runtime/memory.py)。它使用 LangGraph Store 保存结构化语义记忆，而不是保存每轮问答日志。每条记录包含 `name`、`type`、`description`、`body`、时间戳和来源 thread，`type` 取值为 `user`、`feedback`、`project`、`reference`。模型调用前会基于最新用户消息选择最多 5 条相关记忆注入；普通问答不会写入长期记忆，明确偏好或稳定约束会按 `name` upsert。

系统提示词组装逻辑位于 [backend/app/agent/prompting.py](../../backend/app/agent/prompting.py)。基础 section 固定为 `identity`、`workflow`、`tool_policy`、`domain_policy`；动态 section 来自本轮实际绑定工具、skill catalog、web search flag、todo reminder、`context_summary` 与长期记忆。组装结果返回多个 `SystemMessage` 与稳定 prompt cache key，便于测试和观测。

模型恢复逻辑位于 [backend/app/agent/runtime/recovery.py](../../backend/app/agent/runtime/recovery.py) 与 [backend/app/agent/runtime/modeling.py](../../backend/app/agent/runtime/modeling.py)。`ainvoke_with_retry(...)` 只自动重试可恢复的瞬态模型错误，并尊重 `Retry-After`；context length 交给 agent 节点 reactive compact。输出 token 截断不是异常，因此由 [backend/app/agent/nodes.py](../../backend/app/agent/nodes.py) 在收到 `AIMessage` 后根据 `response_metadata` 处理。

`task` 属于 `builtin/delegation` 工具，始终暴露给模型，但只适合复杂资料排查、跨工具调查或可独立完成的子任务。`task` 内部用新的 subtask messages 调用模型，并在子任务内通过 `ToolNode` 执行允许的工具。允许条件来自 Tool Registry metadata：当前 state 启用、`read_only=true`、`requires_confirmation=false`，且排除 `task`、`todo_write`、`load_skill`、`compact` 与 Persistent Task System 工具。子任务最多运行 8 轮，完成后只把最终摘要作为 `ToolMessage` 返回父 Agent；子任务中间 messages 不写入父 graph state。运行时会把同一个 `ToolHookRegistry.awrap_tool_call` 注入子任务执行器，因此子任务工具调用不绕过现有 hook 边界。

后台任务逻辑位于 [backend/app/agent/runtime/background_tasks.py](../../backend/app/agent/runtime/background_tasks.py)。当前只允许 `task` 使用 `run_in_background=true` 后台执行，不新增 shell/bash 工具。后台任务写入 SQLite `background_tasks` 表，graph state 暴露 `background_tasks` 快照和 `background_notifications` 通知列表。通知以系统提示词 section 注入模型，而不是写入 `messages`，避免污染用户消息、知识路由和前端会话显示。

## 6. MCP Runtime

OpenDesign MCP connector 由 [backend/app/mcp_runtime](../../backend/app/mcp_runtime) 管理。该 runtime 负责加载 connector manifest、启动本地 HTTP connector 进程、发现 MCP tools/resources/prompts、按 thread profile 解析启用工具 allowlist、向 Agent 暴露只读 MCP 状态工具，并记录 MCP 工具审计行。

核心模块：

- `manifest.py`：加载 `manifests/*.yaml`，校验 connector id、runtime、auth、profile、tool/resource/prompt 和 skill injection 配置。
- `adapters/`：提供 `rfem` 与 `remote_http` adapter。RFEM adapter 负责本地 FastMCP 进程启动、内部 bearer token、日志和 secret 注入；remote HTTP adapter 用于后续接入外部 MCP server。
- `service.py`：统一暴露 connector list、capabilities、start/stop/restart/discover/logs、thread settings 和 skill injection 派生。
- `thread_settings.py`、`secrets.py`、`logs.py`、`audit.py`：分别管理 SQLite thread 设置、文件 secret、connector 日志和 MCP 工具审计。
- `tools.py`：向 LangGraph 注册 `mcp_list_connectors`、`mcp_get_connector_status`、`mcp_get_thread_settings` 三个只读状态工具。

RFEM 是第一批本地 HTTP connector。FastMCP server 位于 [backend/app/integrations/dlubal/rfem_mcp_server](../../backend/app/integrations/dlubal/rfem_mcp_server)，内部按 lifecycle、schema、objects、modeling、analysis、script、resources 和 prompts 拆分。OpenDesign runtime 持有 profile、严格高风险审批、secret、日志、审计和 thread 级启用设置；RFEM server 只负责暴露 RFEM 能力、结构化 `ToolResult` 和 RFEM 单连接锁。

当前前端 API：

- `GET /api/mcp/connectors`
- `GET /api/mcp/connectors/{connector_id}/capabilities`
- `POST /api/mcp/connectors/{connector_id}/start`
- `POST /api/mcp/connectors/{connector_id}/stop`
- `POST /api/mcp/connectors/{connector_id}/discover`
- `GET /api/mcp/connectors/{connector_id}/logs`
- `POST /api/mcp/connectors/{connector_id}/secrets`
- `GET /api/threads/{thread_id}/mcp`
- `PUT /api/threads/{thread_id}/mcp`

thread MCP 设置使用 `connectors.{connector_id}` 结构：

```json
{
  "catalog_revision": "revision",
  "connectors": {
    "rfem": {
      "enabled": true,
      "profile": "model_editing",
      "enabled_tools": ["mcp__rfem__create_nodes"],
      "disabled_tools": ["mcp__rfem__run_rfem_script"]
    }
  }
}
```

当启用 RFEM profile 时，`/api/threads/{thread_id}/mcp` 会基于 manifest 追加 `skill_injections`，前端在 `useStream.submit` 的 `mcp` snapshot 中透传；[backend/app/agent/prompting.py](../../backend/app/agent/prompting.py) 会把该摘要加入系统提示，模型需要完整 RFEM 规则时再调用 `load_skill("dlubal-rfem")`。

## 7. Knowledge Orchestrator 与 Dlubal 知识库

运行时知识架构分三层：

1. 知识源层：[backend/app/knowledge/runtime.py](../../backend/app/knowledge/runtime.py) 定义 `KnowledgeSourceDescriptor` 与 `KnowledgeSourceRegistry`。知识源声明 `id`、`description`、`domain_terms`、`retrieval_type`、`requires_flag`、`answer_policy` 与底层检索工具。
2. 编排层：[backend/app/agent/rag/knowledge.py](../../backend/app/agent/rag/knowledge.py) 负责选择知识源、发起检索、解析结果、聚合证据、必要时重写查询，以及基于证据回答或 no-answer。
3. 执行层：普通 agent、`todo_write`、`task` 与动态 MCP tools 基于知识编排结果继续执行任务。

当前实际注册的知识源是 `dlubal_rfem`，底层工具是 `search_dlubal_knowledge`。编排层只写入通用 `knowledge_*` state；Dlubal 通过每条 hit 的 `source_id` 与 `knowledge_selected_source_ids` 区分，不再拥有专属 graph state。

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
7. Knowledge Orchestrator 对结果打分，不足时最多重写查询 2 次，再回答或进入 no-answer。

## 8. 配置与持久化

配置入口：[backend/app/runtime/config.py](../../backend/app/runtime/config.py)

主要持久化文件：

- `LANGGRAPH_CHECKPOINT_DB`：默认 `.langgraph_api/opendesign-checkpoints.sqlite`
- `LANGGRAPH_MEMORY_STORE_DB`：默认 `.langgraph_api/opendesign-memory.sqlite`，用于结构化长期记忆 Store
- `OPENDESIGN_ADMIN_DB`：默认 `.langgraph_api/opendesign-admin.sqlite`
- `OPENDESIGN_TASK_SYSTEM_DB`：默认 `.langgraph_api/opendesign-tasks.sqlite`，用于 Persistent Task System
- `OPENDESIGN_BACKGROUND_TASK_DB`：默认 `.langgraph_api/opendesign-background-tasks.sqlite`，用于后台任务状态与完成通知
- `OPENDESIGN_TEAM_DB`：默认 `.langgraph_api/opendesign-teams.sqlite`，用于 Agent Teams 队友注册、消息和 inbox 消费状态
- `OPENDESIGN_SKILLS_DIR`：默认 `backend/skills`，且必须位于 `backend/` 内
- MCP Runtime DB：默认 `.run/mcp-runtime/runtime.sqlite`，用于 thread MCP connector/profile/tool 设置
- MCP Audit DB：默认 `.run/mcp-runtime/audit.sqlite`，用于 MCP 工具调用审计
- MCP secrets：默认 `.run/mcp-runtime/secrets`
- MCP logs：默认 `.run/mcp-runtime/logs/{connector_id}/server.log` 与 `runtime.log`
- `CONTEXT_POLICY_JSON`：context compaction 阈值、tool result 输出目录和 transcript 目录
- `DLUBAL_VECTORSTORE_PATH`：默认 `.langgraph_api/knowledge/dlubal`

主要环境变量：

- `DEFAULT_MODEL`
- `MODEL_POLICY_JSON`
- `MODEL_AUTO_FALLBACK`
- `MODEL_RETRY_*`
- `CONTEXT_POLICY_JSON`
- `OPENAI_API_KEY`
- `DEEPSEEK_API_KEY`
- `TAVILY_API_KEY`
- `OPENDESIGN_SKILLS_DIR`
- `OPENDESIGN_TASK_SYSTEM_DB`
- `OPENDESIGN_BACKGROUND_TASK_DB`
- `OPENDESIGN_TEAM_DB`
- `DLUBAL_KNOWLEDGE_ROOT`
- `DLUBAL_EMBEDDING_MODEL`

## 9. Auxiliary API

[backend/main.py](../../backend/main.py) 仍是 `langgraph.json` 的稳定入口，并 re-export [backend/app/api/app.py](../../backend/app/api/app.py) 中的唯一 auxiliary FastAPI app。具体路由拆分在 `backend/app/api/routers/`：

- `health.py`
- `knowledge_admin.py`
- `thread_capabilities.py`

当前提供本机管理接口：

- `GET /health`
- `POST /api/admin/knowledge/sources/scan`
- `POST /api/admin/knowledge/sources/import`
- `GET /api/admin/knowledge/sources`
- `GET /api/admin/knowledge/status`
- `POST /api/admin/knowledge/index/rebuild`
- `GET /api/admin/knowledge/index-jobs`
- `GET /api/threads/{thread_id}/capabilities`
- `PUT /api/threads/{thread_id}/capabilities`
- `GET /api/mcp/connectors`
- `GET /api/mcp/connectors/{connector_id}/capabilities`
- `POST /api/mcp/connectors/{connector_id}/start`
- `POST /api/mcp/connectors/{connector_id}/stop`
- `POST /api/mcp/connectors/{connector_id}/discover`
- `GET /api/mcp/connectors/{connector_id}/logs`
- `POST /api/mcp/connectors/{connector_id}/secrets`
- `GET /api/threads/{thread_id}/mcp`
- `PUT /api/threads/{thread_id}/mcp`

这些接口服务本机 admin workbench 与 chat composer capability toggles，不是聊天主协议。

## 10. 启动与验证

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
