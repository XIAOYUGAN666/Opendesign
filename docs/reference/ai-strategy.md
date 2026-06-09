# AI 策略说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-05
Review Due: 2026-06-15
Scope: backend

## 1. 目标

定义模型选择、Prompt、工具治理、Knowledge Orchestrator、通用 MCP/HITL 审批、降级与回滚规则，确保当前 LangGraph Agent Server 主线可追踪、可验证。

## 2. 当前运行形态

- Agent 入口：[backend/app/agent/graph.py](../../backend/app/agent/graph.py)
- Agent 编排：显式 LangGraph `StateGraph`
- 模型基础：LangChain chat models，`provider:model` 标识
- 工具执行：LangGraph `ToolNode`
- 工具治理：Tool Registry + Tool Hooks + Knowledge Orchestrator + TodoWrite planning + Persistent Task System + Skill loading + Subtask delegation + Background Task execution + capability flags + intent selection
- 上下文治理：context compaction + compact tool + transcript + reactive compact
- 前端协议：`@langchain/react` v1 `useStream`
- 后端协议：LangGraph Agent Server v2 event streaming
- 状态持久化：SQLite checkpoint
- 长期记忆：SQLite Store 结构化语义记忆，按 `context.user_id` 命名空间读写
- Graph ID：`agent`

## 3. 模型策略

1. 默认模型

- `DEFAULT_MODEL` 控制默认路径，格式为 `provider:model`。
- 当前支持 `openai:`、`deepseek:` 与 `mock:`。
- 主链路通过 LangChain `init_chat_model()` 构建模型。

2. 动态选择

- `select_model_for_messages(...)` 根据输入字符数选择 `default_model` 或 `complex_model`。
- 阈值来自 `MODEL_POLICY_JSON.complexity.input_chars_threshold`。

3. 重试与回退

- `ainvoke_with_retry(...)` 按 `MODEL_RETRY_*` 对 429、529、timeout、connection error 与 5xx 做有限重试。
- 模型重试优先尊重 provider `Retry-After` header；否则使用指数退避和 jitter。
- Context length / prompt too long 不走普通模型重试，由 agent 节点执行 reactive compact 后重试。
- 自动 fallback 默认关闭。
- `MODEL_AUTO_FALLBACK=true` 时，按 `MODEL_POLICY_JSON.fallback_models` 尝试候选模型。
- `AIMessage.response_metadata` 显示 `finish_reason=length`、`finish_reason=max_tokens` 或 `stop_reason=max_tokens` 时，模型节点先临时提升输出 token 再重试；仍截断时追加 continuation prompt，最多续写 3 次。

## 4. Prompt 策略

系统提示词由 [backend/app/agent/prompting.py](../../backend/app/agent/prompting.py)
按运行时上下文组装。`nodes.py` 只把当前 graph state、长期记忆、skill catalog 和本轮
实际绑定的工具名传入 `PromptAssemblyContext`，然后注入返回的多个 `SystemMessage`。

稳定基础 section：

- `identity`：以 OpenDesign 工程助手身份回答，优先清晰、可执行、面向工程实践。
- `workflow`：多步骤实现、调试、重构或资料排查优先使用 `todo_write` 维护当前 thread 计划；
  跨会话目标或依赖关系使用 Persistent Task System；复杂资料排查、跨工具调查或可独立完成的
  子任务可用 `task`；明显耗时且可独立运行的 `task` 可设置 `run_in_background=true`，简单问答不委派。
- `tool_policy`：只有在需要外部实时信息、检索资料或调用系统能力时才使用工具，不编造工具
  没有返回的来源。
- `domain_policy`：Dlubal 回答必须给出引用；高风险工具必须等待审批；当前模型按服务端
  `DEFAULT_MODEL` 配置回答。

动态 section：

- `tools`：只列本轮实际绑定的 relevant tools，避免模型假设未暴露工具。
- `skill_catalog`：只提供技能名和描述；需要完整说明时应调用 `load_skill`。
- `web_search`：仅在 `web_search_enabled=true` 时提醒当前/实时/来源类问题必须先搜索。
- `todo_reminder`：连续非 todo 工具轮次达到阈值时提醒更新计划。
- `context_summary`：注入 `compact` 工具生成的压缩摘要。
- `background_notifications`：注入后台任务完成通知，并声明这些通知是系统事件而不是用户新请求。
- `memory`：注入按最新用户消息筛选出的结构化长期记忆。

`build_prompt_cache_key(...)` 会基于 state、记忆、skill catalog 和工具名生成稳定哈希，用于
后续观测、去重或缓存扩展；当前不复用可变 `SystemMessage` 列表。

重要 Prompt 变更必须记录目的、预期收益、风险，并附带评测对比结果。

## 5. 工具治理策略

### 5.1 Tool Registry

[backend/app/agent/tools/registry.py](../../backend/app/agent/tools/registry.py) 是当前工具治理核心。每个工具会被描述为 `ToolDescriptor`：

- `name`
- `source`：`builtin` / `mcp` / `rag` / `web` / `unknown`
- `group`
- `risk_level`
- `read_only`
- `requires_flag`
- `requires_confirmation`
- `enabled_by_default`

运行时 `build_runtime_tool_registry(settings)` 统一装配：

- MCP 控制工具：`mcp_list_servers` / `mcp_connect`
- MCP server tools：由 `McpToolProvider` 按 `mcp_enabled_servers` 动态发现，并规范化为 `mcp__server__tool`
- web tools：来自 `build_web_search_tools()`
- knowledge source tool：当前来自 `build_dlubal_knowledge_tool(settings)`，注册为 `KnowledgeSource(id="dlubal_rfem")`
- builtin planning tool：来自 `build_todo_write_tool()`
- builtin skill loading tool：来自 `build_load_skill_tool(SkillRegistry(settings.skills_dir))`
- builtin context tool：来自 `build_compact_tool()`
- builtin persistent task tools：来自 `build_task_system_tools(AgentTaskStore(...))`
- builtin delegation tool：来自 `build_task_tool(TaskExecutor(...))`
- Tool hooks：`build_runtime_tool_hook_registry(...)` 根据 descriptor map 注册工具生命周期 hook，当前 `PermissionPolicy.pre_tool_use` 负责高风险工具审批。

### 5.2 Capability flags

thread 级能力开关由前端和 auxiliary API 持久化：

- `web_search_enabled`
- `dlubal_knowledge_enabled`

MCP server 连接状态写在 graph state 的 `mcp_enabled_servers` 中，由 `mcp_connect(server)` 更新；它不是 admin 页面能力开关。

模型节点每次调用前只绑定当前 state 允许的工具。

### 5.3 Web search

Web search 工具必须同时满足：

1. `web_search_enabled=true`
2. 当前消息有 latest/current/source/search/browse/documentation 等 intent
3. `TAVILY_API_KEY` 有效

普通解释、翻译、总结、自我介绍、模型询问等场景不暴露 web search。

### 5.4 MCP Servers

MCP 工具来源：

- `backend/mcp.json`
- `MultiServerMCPClient.get_tools(server_name=...)`
- `mcp_connect(server)` 将配置过的 server 加入当前 thread 的 `mcp_enabled_servers`
- 动态发现的工具名统一为 `mcp__server__tool`，metadata 保留 `mcp_server`、原始 `mcp_tool_name` 和 MCP annotations

风险策略：

- `readOnlyHint=true` 归为 `read`。
- `destructiveHint=true` 或无法识别为只读时归为 `high`。
- 高风险工具保留原始 tool object，在 `ToolNode` 执行前由 `ToolHookRegistry.awrap_tool_call` 触发 `PermissionPolicy.pre_tool_use` 和 LangGraph `interrupt()`。
- 审批支持 `approve`、`reject`、`edit`。`edit` 会用用户修订后的参数执行工具。
- 每次审批决策都会写入 `tool_audit_logs`，包含 `thread_id` / `run_id`、最终执行参数与决策类型。当前不再提供 admin MCP 审计页面。

### 5.5 Knowledge Orchestrator

知识检索不是普通模型自选工具路径，而是由统一 Knowledge Orchestrator 控制：

- 知识源由 `KnowledgeSourceRegistry` 管理，每个 source 声明 `domain_terms`、`retrieval_type`、`requires_flag` 与 `answer_policy`。
- 当前默认知识源为 `dlubal_rfem`，底层工具是 `search_dlubal_knowledge`。
- 入口条件：对应 source 的 capability flag 为 true，且最新用户消息命中该 source 的 domain terms。
- 编排行为：选择知识源、发起检索、解析与打分结果、必要时重写查询，最多 2 次。
- 输出状态：新功能优先读取 `knowledge_selected_source_ids`、`knowledge_query`、`knowledge_results`、`knowledge_status`、`knowledge_error`。
- 状态边界：Dlubal 不再拥有专属 RAG state；所有知识源统一通过 `knowledge_*` 与 hit-level `source_id` 表达。
- 回答策略：只根据检索证据回答并标注引用；证据不足时明确拒绝编造。
- 未来公司知识库、操作库、Neo4j 图谱应作为新的 `KnowledgeSource` 注册，不应新增主图专属分支。

### 5.6 TodoWrite planning

`todo_write` 是内置规划工具，不提供外部执行能力。它用于多步骤实现、调试、重构和资料排查任务：

- 工具默认启用，不受 thread capability flag 限制。
- 输入是 `content` + `status` 的 todo 列表，`status` 只能是 `pending`、`in_progress`、`completed`。
- 工具返回 LangGraph `Command(update=...)`，将列表写入 `agent_todos`，并重置 `todo_rounds_since_update`。
- 前端 Run Inspector 从 graph state values 展示 Current Plan。
- 模型节点在连续非 todo 工具轮次后注入轻量 reminder，提醒模型更新计划。

### 5.7 Persistent Task System

Persistent Task System 是内置持久任务图工具，用于跨会话目标、多人/多 owner 协调和依赖解锁，不替代 `todo_write` 当前计划，也不替代 `task` 隔离子任务委派：

- 工具默认启用，不受 thread capability flag 限制。
- 工具集为 `task_create`、`task_list`、`task_get`、`task_claim` 与 `task_complete`。
- 任务保存到 SQLite `agent_tasks` 表，配置项为 `OPENDESIGN_TASK_SYSTEM_DB`。
- 任务状态为 `pending`、`in_progress`、`completed`。
- `blocked_by` 表达依赖任务 id；依赖未完成时，`task_claim` 返回阻塞信息而不认领。
- `task_claim` 使用原子事务设置 owner，避免多个执行者同时认领同一个 pending task。
- `task_complete` 只允许完成 `in_progress` 任务，并返回新解锁的下游任务 id。
- 每次工具执行通过 LangGraph `Command(update=...)` 刷新 `agent_tasks` state 快照。
- `task` 子任务执行器不暴露 Persistent Task System 工具，避免隔离子任务污染父级持久任务图。

### 5.8 Skill loading

`load_skill` 是内置知识加载工具，用于按需加载后端运行时技能说明：

- 技能目录默认固定为 `backend/skills`。
- `OPENDESIGN_SKILLS_DIR` 可覆盖目录，但必须位于 `backend/` 内部。
- 每个技能使用一个子目录和一个 `SKILL.md`。
- 启动时只扫描 `SKILL.md` frontmatter 中的 `name` 与 `description`，生成轻量 catalog。
- 模型节点将 catalog 作为 system message 注入，但不会提前注入完整正文。
- 模型只有在任务需要某项技能的完整说明时才调用 `load_skill(name)`。
- `load_skill` 只按注册表精确名称查找，不接受文件路径。
- `load_skill` 是 `builtin/knowledge`、read-only、默认启用、无需用户审批。
- `task` 子任务不继承 `load_skill`，避免子任务自行扩展知识上下文；父 Agent 应先加载必要技能，再委派子任务。

### 5.9 Context compaction

Context compaction 是长会话上下文治理能力，落在显式 LangGraph `StateGraph` 的模型节点内，而不是替换主编排：

- `backend/app/agent/context.py` 在每次模型调用前处理活跃 `messages`。
- 执行顺序为 `tool_result_budget -> snip_compact -> micro_compact -> auto_compact`。
- 大工具结果超过预算时写入 `.langgraph_api/context/tool-results`，活跃上下文保留 `<persisted-output>` 路径和预览。
- 旧工具结果只保留最近 N 条完整内容，更早的大结果替换为占位符。
- 长历史保留头部与尾部，中间插入 snipped boundary message。
- 超过 `auto_compact_chars` 时写 JSONL transcript 到 `.langgraph_api/context/transcripts`，并用摘要消息替换活跃输入。
- 模型返回 `prompt_too_long`、`too many tokens` 或 context length 错误时，做有限次数 reactive compact 后重试。
- `compact` 是 `builtin/context`、read-only、默认启用工具。它将旧 messages 摘要到 `context_summary`，删除触发 compact 前的旧消息，并保留当前 compact tool-call/tool-result pair。
- `context_summary` 会作为 system message 注入后续模型调用。
- 当前摘要为确定性摘要，不额外发起嵌套 LLM 摘要调用；后续如需模型摘要器，应单独增加限流、失败熔断和测试。

### 5.10 Long-term memory

长期记忆保存跨 thread 仍然有用的稳定知识，不保存每轮问答日志：

- Store namespace 为 `("opendesign", "memories", context.user_id)`。
- 记忆类型为 `user`、`feedback`、`project`、`reference`。
- 每条记录包含 `name`、`type`、`description`、`body`、时间戳和来源 thread。
- 模型调用前基于最新用户消息选择最多 5 条相关记忆注入系统上下文。
- 只有最终回答且无 tool calls 的回合才尝试提取记忆。
- 普通解释、一次性问答和工具中间轮次不写入长期记忆。
- 相同 `name` 的偏好以 upsert 更新，避免重复堆积。
- 超过保留上限时，确定性整理优先保留 `user` 与 `feedback`，再按更新时间保留。

### 5.11 Subtask delegation

`task` 是内置委派工具，用于复杂资料排查、跨工具调查或可独立完成的子任务。它不替代 `todo_write`：

- `todo_write` 负责父 thread 的计划状态。
- `task` 负责把一个子任务放进隔离 messages 上下文中完成。
- `task(run_in_background=true)` 会通过 ToolNode hook 进入后台执行，父 Agent 先收到占位 `ToolMessage`，后续通过 `<task_notification>` 获取完成结果。
- 父 Agent 只接收子任务最终摘要，不接收子任务中间 messages。
- 子任务最多运行 8 轮，超过后返回可读兜底。
- 子任务工具集由 Tool Registry metadata 裁剪，只允许当前 state 启用、read-only、无需确认的工具。
- 子任务显式排除 `task`、`todo_write`、`load_skill`、`compact` 与 Persistent Task System 工具，防止递归委派、计划状态污染、子任务自行扩展知识上下文、压缩父 thread 或污染持久任务图。
- Web search 仍需 `web_search_enabled` 与子任务描述中的 web/search/latest/source intent。
- 高风险修改类工具不进入子任务；需要修改外部系统时由父 Agent 显式调用，并继续走 HITL approval。
- 运行时会把 `ToolHookRegistry.awrap_tool_call` 注入 `TaskExecutor`，子任务工具调用仍经过同一 ToolNode hook 边界。

### 5.12 Agent Teams

Agent Teams 是父 Agent 可见的团队通信层，用于需要队友身份、队友 inbox 和异步消息回传的任务：

- `team_spawn_teammate` 注册队友并写入初始 `task_assignment`。
- `team_send_message` 从 Lead 写入指定队友 inbox。
- `team_check_inbox` 消费 Lead inbox，并把消息放入 `team_notifications`。
- `team_request_shutdown` 创建 `shutdown` 协议请求并发送 `shutdown_request`。
- `team_request_plan` 要求队友提交计划；队友提交计划时由 runtime 创建 `plan_approval` 请求。
- `team_review_plan` 通过 `request_id` 批准或拒绝队友计划，并发送 `plan_approval_response`。
- 队友高风险动作先通过 `TeamPermissionGate` 冒泡为 `permission_approval` 请求；`team_review_permission` 通过 `request_id` 批准或拒绝，并发送 `permission_approval_response`。
- 服务端 team manager 启用 teammate idle mailbox loop：队友注册后长期轮询协议消息，收到 `shutdown_request` 会体面回复并停止。
- Graph 入口和普通工具执行后都会消费 Lead inbox，刷新 `team_members` / `team_messages` 快照。
- `team_notifications` 作为系统提示词 section 注入，不作为用户消息显示。
- `team_protocols` 作为系统提示词 section 注入，用于追踪 `pending` / `approved` / `rejected`。
- team tools 只暴露给父 Agent；`task` 子任务显式排除 team tools，避免递归创建队友或污染 Lead inbox。
- 当前实现 request-response 协议状态机、协议 idle mailbox loop 和高风险动作冒泡请求；它不是完整的多轮 LLM teammate runner。用户高风险审批仍由通用 `interrupt()` 工具审批负责。

## 6. 失败与降级

- 模型瞬时失败：429、529、timeout、connection error 与 5xx 按 Retry-After 或指数退避 + jitter 自动重试。
- 模型 fallback：默认关闭，显式配置后才启用。
- Skill 缺失：`load_skill` 返回 `Skill not found: <name>`，父 Agent 基于工具结果继续。
- Subtask 轮数耗尽：返回 `Subtask stopped after ... turns`，父 Agent 基于该工具结果继续。
- Task 依赖未满足：`task_claim` 返回 `blocked` 与 `blocked_by`，父 Agent 应先推进依赖任务。
- Team inbox 为空：`team_check_inbox` 返回 `(team inbox empty)`，父 Agent 可继续当前工作。
- 队友重复注册：`team_spawn_teammate` 返回 already exists，不覆盖活跃队友。
- 协议响应类型不匹配：`request_id` 对应的协议保持 `pending`，不会误批准其他协议。
- 协议重复响应：已 `approved` / `rejected` 的请求保持原状态，后续重复响应被忽略。
- 队友 shutdown：idle mailbox loop 回复 `shutdown_response` 后把成员标记为 `completed` 并停止该队友轮询。
- 队友高风险动作：`TeamPermissionGate` 返回 `approval_required` 并创建 `permission_approval` 请求，原动作不会先执行。
- Context 过长：先执行模型输入前 context compaction；供应商仍报上下文长度错误时，执行有限次数 reactive compact。
- 输出 token 截断：首次截断不写入 graph state，临时提升 `max_tokens` 重试；仍截断时保留本地片段并续写，最后合并成用户可见响应。
- 未知模型异常：继续冒泡，避免吞掉开发期真实错误。
- MCP server 不可用：模型节点和动态 ToolNode 捕获加载失败，保持聊天可用。
- 知识源索引不可用：工具返回 `no_index`，Knowledge Orchestrator 走 no-answer 响应。
- Web search API key 缺失：web tool 列表为空，普通回答路径不受影响。
- stale thread：前端清理本地 thread id 并新建会话。

## 7. 可观测性要求

最低记录/观察项：

- thread id / run id
- 模型选择结果
- 模型恢复事件：retry reason、Retry-After、输出截断升级与 continuation 次数
- capability flags
- `agent_todos` 当前计划与 todo reminder 状态
- `agent_tasks` 当前持久任务快照、claim owner、blocked_by 与新解锁任务 id
- skill catalog 注入状态、`load_skill` 调用名称与结果状态
- `task` 调用描述、最终摘要、轮数上限兜底
- `team_members` 当前队友、角色、状态和错误
- `team_messages` from/to/type、消费状态与 Lead inbox 通知
- `team_protocols` request id、协议类型、双方、状态、payload 与 response content
- context compaction 策略、`context_summary`、transcript 路径和 persisted tool result 路径
- 长期记忆加载的相关记录、提取门控和 upsert key
- prompt section names 与 prompt cache key
- 工具名称、来源、risk level、结果状态
- 工具 interrupt 审批结果、edited args、thread id 与 run id
- Knowledge Orchestrator source ids、status、query、citations、error
- v2 `/commands` 与 `/stream/events` 状态
- provider timeout / unavailable 错误

## 8. 回滚策略

满足任一条件应回滚或冻结策略：

- 成功率显著下降
- 超时率异常上升
- 输出截断恢复频繁触发或 continuation 合并导致回答重复/断裂
- 工具误调用率明显升高
- `load_skill` 频繁加载无关技能或尝试路径形式名称
- `task` 被滥用于简单问答或频繁耗尽轮数
- team tools 被滥用于简单问答、重复创建同名队友或把普通状态更新伪装成队友消息
- team protocol 出现 request id 丢失、类型误匹配、重复响应覆盖已决状态或前端协议状态与 SQLite 快照不一致
- Persistent Task System 被滥用于单轮临时计划、出现重复认领、依赖解锁错误或 `agent_tasks` 快照与 SQLite 状态不一致
- `compact` 频繁误删关键上下文、transcript 无法写入或 reactive compact 仍无法恢复上下文长度错误
- prompt section 顺序或动态注入条件变化导致工具误调用、漏用长期记忆或违背领域引用策略
- 高风险工具绕过审批
- Knowledge Orchestrator 回答缺少引用、漏查关键知识源或编造来源
- v2 protocol RC 出现阻断级兼容问题

回滚时必须同时处理前端和后端协议版本，不能只回滚其中一侧。
