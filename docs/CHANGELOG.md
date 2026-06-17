# 变更记录

本文件记录项目的所有重要变更，格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/)。


---

<!--
模板：每次 git commit 后追加

## [版本号] - YYYY-MM-DD

### 新增
-

### 修改
-

### 修复
-

### 删除
-
-->

## [未发布]

### 新增
- 新增 ADR-025，记录聊天前端切换为 assistant-ui runtime/primitives，并保留 Deep Agents + LangGraph + LangChain 后端框架边界。
- 新增简化模块化单体目录：`app.agent`、`app.modules`、`app.integrations`、`app.platform` 与薄 `app.api`，并添加架构依赖测试和 ADR-024。
- 新增统一 `RequestContext`，为 Agent Server metadata 提供用户、组织、工作区和项目租户字段。
- 新增前端 thread 创建租户 metadata，普通消息和附件消息提交前统一显式创建 LangGraph thread。
- 新增 Deep Agents clean core 当前主线：后端 graph 由 `deepagents.create_deep_agent` 构建，使用 Deep Agents 内建 todos、filesystem、skills、subagents、memory backend 和官方 HITL。
- 新增 ADR-022，记录 Deep Agents clean core 取代旧显式 StateGraph agent loop、旧 task/team/compact/load_skill 工具链和旧自研 streaming 协议。
- 新增运行隔离修复：动态 MCP 工具按 run context、graph-build policy 和 subagent allowlist fail-closed 暴露；未知或未启用 MCP tool call 返回 error `ToolMessage`。
- 新增 `mcp_snapshot` values state，前端 Run Events Panel 可显示本次 run 的 enabled MCP servers/tools。

### 修改
- 全面更新当前态文档为 assistant-ui 聊天主线：`useStreamRuntime` 包装 LangChain `useStream`，Agent State 改为 message-local data parts，MCP 改为 assistant-ui storage bridge，附件改为 assistant-ui `AttachmentAdapter` + `/api/attachments`。
- 附件、知识、MCP 连接器、会话设置和审计迁入对应产品模块；配置与 LangGraph 本地持久化迁入 platform，现有 HTTP 路径和 graph id 保持不变。
- 全面更新 `docs/architecture`、`docs/reference`、`docs/runbooks` 与 `docs/tutorials` 当前态文档，改为 Deep Agents + assistant-ui `useStreamRuntime` over LangChain `useStream` + MCP storage/run-scoped filtering + official HITL 口径。
- 更新 MCP 使用说明：当前启用路径是 connector/thread settings -> run context，不再通过聊天内 `mcp_connect` 作为主流程。
- 更新 memory/filesystem 说明：`/memories/` 按 trusted user scoped，`/project/` 按 trusted user + project scoped，`/attachments/` 为只读虚拟路径。
- 更新 decisions 索引：旧 TodoWrite、subtask delegation、skill loading、context compaction、persistent task system、background tasks、agent teams 和 teammate runner ADR 被 ADR-022 取代为历史记录。

### 删除
- 从当前态文档中移除旧右侧 Agent State panels、`McpThreadDialog`、`AttachmentStrip`、`deepAgentStream` 和 `additional_kwargs.attachments` 作为当前主线的描述。
- 从当前态文档中移除旧自研 StateGraph agent loop、ToolNode 主链路、旧 persistent task board/team runtime 和旧 custom streaming 协议作为当前主线的描述。

### 历史记录

以下条目记录 Deep Agents clean core 之前的实现历史，保留用于追溯，不代表当前主线。

- 新增模块化 MCP Runtime：`backend/app/mcp_runtime` 统一管理 connector manifest、local/remote HTTP adapter、thread profile 设置、secrets、logs、capabilities discovery、状态工具和审计，并以 `/api/mcp/connectors` 与 `/api/threads/{thread_id}/mcp` 作为前端 API。
- 新增 Dlubal RFEM MCP skill：`backend/skills/dlubal-rfem/SKILL.md` 可被 `load_skill` 发现；启用 RFEM profile 后 thread MCP 响应会注入 `dlubal-rfem` skill 摘要，系统提示会提示模型按需加载完整规则。
- RFEM MCP server 模块化为 FastMCP tools/resources/prompts，新增 schema/object/modeling/analysis/script 分组、结构化 `ToolResult`、本机 bearer auth、RFEM 单连接锁和安全脚本入口。
- 新增 ADR-021 与 worktree-isolated teammate runner：任务可绑定 `worktree`，父 Agent 可用 `worktree_create` / `worktree_bind_task` 创建和绑定受管 git worktree，team idle loop 在 runner 模式下只执行已绑定 worktree 的任务。
- 新增 `TeammateTaskRunner` 与 `WorktreeCwdHook`：runner claim 后以 `execution_cwd` 调用可替换 executor，cwd-aware 工具参数会被强制改写到绑定 worktree；任务执行完成写入 `task_completed`，失败写入 `task_failed` 并标记 task/team member 失败。
- 前端 Persistent Task Board 支持展示 `failed` 任务状态和 `worktree` 绑定名，并可按 worktree 搜索。
- 新增 ADR-020 与 autonomous task claiming：队友 idle loop 在无 shutdown 时可扫描 Persistent Task System，自动认领第一项无 owner 且依赖已完成的 pending 任务，并通过 `task_claimed` team notification 通知 Lead。
- LangGraph 入口和普通工具执行后新增 Persistent Task System snapshot 刷新路径，使后台队友自动认领后的 `agent_tasks` 状态能进入前端任务看板。
- 新增 ADR-017 与后台任务执行：`task` 工具支持 `run_in_background=true`，通过 ToolNode hook 启动后台执行、SQLite `background_tasks` 表记录状态、`background_notifications` prompt section 注入完成通知，并在前端 Run Events Panel 展示后台任务状态。
- 前端聊天工作台新增右侧可折叠 Persistent Task Board，从 `stream.values.agent_tasks` 只读展示持久任务图快照、状态统计、阻塞依赖、筛选与搜索。
- 新增 ADR-016 与 Persistent Task System：新增 SQLite `AgentTaskStore`、`task_create/task_list/task_get/task_claim/task_complete` 五个内置任务图工具、`agent_tasks` graph state 快照和 `OPENDESIGN_TASK_SYSTEM_DB` 配置，支持跨会话任务持久化、owner 认领与 `blocked_by` 依赖解锁。
- 新增 ADR-015 与运行时错误恢复：模型调用现在按 429/529/timeout/connection/5xx 分类重试，尊重 `Retry-After`，并在输出 token 截断时执行升级与 continuation 恢复。
- 新增 ADR-014 与运行时系统提示词组装：`prompting.py` 现在按 stable sections、当前 state、实际绑定工具、skill catalog、context summary 与长期记忆生成多个 `SystemMessage`，并提供稳定 prompt cache key。
- 新增 ADR-013 与结构化长期记忆：SQLite Store 现在保存 `user`、`feedback`、`project`、`reference` 语义记忆，按当前消息筛选注入，并避免普通问答日志污染长期记忆。
- 新增 context compaction 长会话治理：模型调用前执行 tool result 预算、长历史裁剪、旧工具结果占位、自动摘要 transcript 与 reactive compact。
- 新增内置 `compact` context tool，将旧 messages 摘要到 `context_summary` 并删除触发 compact 前的历史，保持显式 `StateGraph` 主线不变。
- 新增 `CONTEXT_POLICY_JSON` 配置和 ADR-012，记录上下文压缩阈值、落盘目录、transcript 与回滚策略。
- 新增 Knowledge Orchestrator 三层知识架构：`KnowledgeSourceRegistry` 管理多知识源，`knowledge_*` graph state 承载通用检索编排结果，Dlubal/RFEM Chroma 检索作为首个 `dlubal_rfem` source 接入。
- 新增 ADR-011，记录多知识源编排、Dlubal source 适配、普通工具池隔离和后续 Neo4j/公司知识库扩展路径。
- 新增内置 `load_skill` skill-loading tool，启动时仅向 system messages 注入 `backend/skills` catalog，按需加载完整 `SKILL.md` 正文。
- 新增 `backend/skills/` 后端运行时技能目录契约，并限制 `OPENDESIGN_SKILLS_DIR` 必须位于 `backend/` 内部。
- 新增 ADR-010，记录后端 skill loading 的两级加载、路径边界、Tool Registry 接入和回滚策略。
- 新增内置 `task` subtask delegation tool，使用隔离 messages 上下文同步执行子任务，只允许 enabled read-only tools，并仅向父 Agent 返回摘要结论。
- 新增 ADR-009，记录 `task` 与 `todo_write` 的边界、子任务工具裁剪、hook 继承和回滚策略。
- 新增内置 `todo_write` planning tool，使用 LangGraph `Command(update=...)` 维护 thread-scoped `agent_todos`，并在 Run Inspector 展示 Current Plan。
- Agent 模型节点新增 todo reminder 计数，连续非 todo 工具轮次后提醒模型更新计划。
- 新增 ADR-008，记录 TodoWrite planning tool 的 state、UI 与回滚策略。
- 新增 `backend/app/agent/tools/hooks.py`，在 LangGraph `ToolNode.awrap_tool_call` 边界提供 `PreToolUse` / `PostToolUse` hook registry，并将 RFEM approval 接入统一 pre-tool permission policy。
- 新增 registry-driven `PermissionPolicy`，将 RFEM 高风险工具审批从工具内联拦截逻辑提升到 Tool Registry metadata 驱动的统一 hook，并把 `approve` / `reject` / `edit` 决策写入 `tool_audit_logs`。
- `tool_audit_logs` 新增 `thread_id` / `run_id` 维度，RFEM approval 审计可追溯到具体 LangGraph thread 与 run。
- 前端 RFEM interrupt card 新增参数 JSON 编辑能力，可用编辑后的 args resume 高风险工具调用。
- 新增 `docs/DOCS_UPDATE_PLAYBOOK.md`，把当前代码事实源、最小文档更新范围和文档自检项固化为维护清单。
- 新增 ADR-007，记录 Tool Registry、Dlubal agentic RAG 与 RFEM HITL 工具治理作为当前工具架构主线。
- 项目宪法升级至 v1.8.0，新增原则 XII：每完成一次任务必须记录 `docs/CHANGELOG.md`，并先读取 `docs/DOCS_GOVERNANCE.md` 后更新受影响 docs。

### 修改
- 重构 MCP connector 前端：连接器页面改用 `/api/mcp/connectors`，支持启动、停止、重新发现和查看日志；聊天 MCP dialog 改用 `connectors.{connector_id}` 设置结构并支持 profile 选择。
- 将 LangGraph MCP 工具加载改为读取 thread `mcp.enabled_connectors` / `mcp.enabled_tools` snapshot，新增只读 MCP Runtime 状态工具，并把 MCP 高风险调用审计写入新的 runtime audit store。
- Persistent Task System 的任务快照新增 `worktree` 字段，状态集合扩展为 `pending`、`in_progress`、`completed`、`failed`。
- `task_claim` 现在显式拒绝已有 owner 的 pending 任务，避免异常或旧数据被新的认领者覆盖。
- 系统提示词与子任务裁剪更新为明确区分 `todo_write` 当前计划、`task` 隔离子任务委派和 Persistent Task System；子任务执行器不暴露持久任务图工具。
- `ainvoke_with_retry(...)` 不再把 context length 当普通瞬态错误重试，保留 agent 节点 reactive compact 专用恢复路径。
- 将原静态 `SYSTEM_PROMPT` 字符串收敛为 sectionized prompt assembly，`nodes.py` 只保留适配入口并向 prompt 组装器传递本轮 relevant tool names。
- `task` 子任务工具裁剪新增排除 `compact`，避免子任务压缩父 thread 上下文。
- 将原 Dlubal 专属 RAG graph 分支重接为统一 `knowledge_select_sources -> knowledge_request_tool -> knowledge_tools -> knowledge_grade_results -> knowledge_answer/no_answer` 子流程，并移除旧 `dlubal_rag_*` state；Dlubal 现在仅作为 `KnowledgeSource(id="dlubal_rfem")` 接入。
- 将 `backend/main.py` 瘦身为 LangGraph `http.app` 稳定入口，并把 auxiliary API 拆分到 `backend/app/api/routers/`；同时将 `backend/app/agent` 下的 tools、RAG、runtime 代码归入 `tools/`、`rag/`、`runtime/` 子包，保持现有 URL 与 graph 入口不变。
- 将 RFEM approval 从“注册时包装工具对象”重构为“Tool Registry metadata + ToolNode pre-tool hook”，移除旧包装兼容路径，registry 仅负责原始工具与 metadata。
- 按当前代码全面更新 docs：同步 LangGraph `StateGraph`、Tool Registry、Dlubal 知识库/Chroma 索引、RFEM MCP interrupt 审批、auxiliary FastAPI admin API、前端能力开关与 admin workbench。
- 更新 docs 索引、architecture、reference、runbooks、tutorials 与 feature README，移除“admin 空壳”等过期描述，并修复 `DOCS_UPDATE_PLAYBOOK.md` 与旧 specs 的过期入口。
- 将 MCP 配置来源收敛为仅读取 `backend/mcp.json`，移除 `MCP_SERVERS_JSON`、`MCP_CONFIG_PATH` 与仓库根目录 `mcp.json` 入口，并将模板迁移为 `backend/mcp.example.json`。
- 将 LangGraph agent 从单文件实现拆分为 `backend/app/agent/` 模块组，删除旧 `backend/app/langgraph_agent.py` 兼容入口，保留显式 `StateGraph` 作为后续复杂节点流程主线，并将 `langgraph.json` 指向新的 graph 工厂入口。
- 将 Agent 编排从 LangChain `create_agent()` 迁移为显式 LangGraph `StateGraph` agent/tool loop，接入 SQLite checkpoint 与 SQLite Store 长期记忆（`langgraph-checkpoint-sqlite`），并在 `useStream` 前端上补齐历史会话列表、工具参数/结果可视化与运行中取消入口。
- 将项目运行时文档更新为当前 LangGraph Agent Server v2 event streaming 主线：同步 architecture、reference、tutorials、runbooks，记录 `@langchain/react@1.0.4`、`langgraph-api==0.9.0rc1`、`FF_V2_EVENT_STREAMING=true`、`PYTHONUTF8=1` 与 v2 `/commands`、`/stream/events` 验证路径，新增 ADR `20260519-006-langgraph-agent-server-v2-streaming.md`，并将 ADR-004/005 标记为 Superseded。
- 管理端收敛为仅保留 `/admin` 页面空壳；导航只保留“管理员”入口，聊天运行时不再读取 active prompt version。
- 将 MCP 工具调用策略改为 LangChain `wrap_model_call` middleware 动态过滤：默认不向模型暴露工具，仅在用户请求联网、最新信息、网页/文档检索、来源或引用时暴露 web search 工具，避免普通问答误调用 Tavily。
- 按 LangChain 官方 agent/middleware 路径重构模型调用：删除自定义模型路由与 provider adapter，新增 `model_factory` 统一 `provider:model` 初始化、动态模型选择、模型重试/回退 middleware 与结构化输出。
- 模型供应商收敛为 OpenAI 与 DeepSeek：删除未使用供应商的后端 adapter、依赖、环境变量示例与路由分支，并同步配置/架构/AI 策略文档。
- 将 Chat Runtime 主链路从固定 `web_research` 工具节点改为 LangChain `create_agent()` agent loop：运行时从 `backend/mcp.json` 读取全部启用的 MCP servers，经 `MultiServerMCPClient.get_tools()` 加载后交给 agent 自主选择；保留 LangGraph 作为会话/状态/事件外壳，并同步更新后端架构与 AI 策略文档。
- 完成 `specs/005-desktop-agent-product/tasks.md` User Story 10（T082-T087）：新增 user/admin 越权拦截集成测试与前端入口隐藏测试，落地 `main.tsx` 角色路由守卫、`AppNav` 管理入口隔离、管理接口越权统一错误码 `NON_RETRYABLE_PERMISSION`，并在 role_guard 中追加越权审计 `admin.access.denied`。
- 完成 `specs/005-desktop-agent-product/tasks.md` Phase 13（T088-T096）：新增真实链路 E2E 用例与性能测试（首事件延迟/恢复耗时），同步 backend/frontend/tauri 架构文档、quickstart、本地排障 runbook、发布检查清单与阶段收口记录。
- 完成 `specs/005-desktop-agent-product/tasks.md` User Story 9（T076-T081）：新增 admin 审计查询合同/集成测试，扩展审计索引与过滤能力（actor/target/action/result/thread/run/trace/tool/time），并交付前端 `auditClient` 与 `AuditPage`（筛选、列表、链路详情）。
- 完成 `specs/005-desktop-agent-product/tasks.md` User Story 6（T069-T075）：新增 chat websocket 断线续传合同/集成测试，落地 `resume_ack` 恢复握手、`last_event_seq` 回放、终态去重、前端 ws 自动重连与恢复态管理，以及 `ConnectionBanner` 连接提示。
- 完成 `specs/005-desktop-agent-product/tasks.md` User Story 5（T062-T068）：新增 chat run retry 合同/集成测试，落地重试错误分类与上限策略、`/api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry` 接口、单 run 重试并发锁、前端 `RetryPanel` 与 `runtimeClient.retryRun` 对接。
- 完成 `specs/005-desktop-agent-product/tasks.md` User Story 7 与 User Story 8（T048-T061）：新增 admin 模型配置与提示词版本 API（创建/编辑/启停/发布/回滚）、运行态 ModelConfig/PromptVersion 持久化、chat 运行时 active prompt 版本加载逻辑，以及前端 `modelConfigClient`、`ModelConfigPage`、`promptVersionClient`、`PromptVersionPage`。
- 完成 `specs/005-desktop-agent-product/tasks.md` User Story 3 与 User Story 4（T034-T047）：新增消息编辑与重算接口、Message 版本链持久化、编辑后上下文重算、chat 线程级 WebSocket 订阅、结构化 `step.progress/tool_call.*` 事件，以及前端 `MessageEditor`、`RunTimeline`、`wsClient` 与对应合同/集成/渲染测试。
- 按 `docs/DOCS_UPDATE_PLAYBOOK.md` 对 `005-desktop-agent-product` 已完成任务执行文档治理回补：更新 `reference`（API/配置/AI 策略/评测标准）、`architecture`（overview/backend/frontend/project-structure）、`tutorial`（local-web-agent-quickstart）与 `runbooks`（local-runtime-troubleshooting、deploy-local-production-checklist），并新增 ADR `docs/decisions/20260330-004-chat-v1-runtime-layer.md`。
- 完成 `specs/005-desktop-agent-product/tasks.md` User Story 2（T027-T033）：新增多轮上下文后端集成测试与前端渲染测试，落地 thread 消息历史与上下文拼装、orchestrator 上下文注入策略，以及 chat 端 `conversationStore`、`ConversationView`、`runtimeClient` 多轮提交流程。
- 完成 `specs/005-desktop-agent-product/tasks.md` User Story 1（T019-T026）：新增 `/api/v1/chat/sessions` 与 `/api/v1/chat/sessions/{thread_id}/runs` 契约与集成测试，落地最小 graph runtime（planning -> tool_call -> synthesis）、web_research 远程适配与 final.answer + citations 聚合闭环。
- 启动 `specs/005-desktop-agent-product/tasks.md` 任务分解执行，完成 Setup 阶段文档基线固定：范围边界锁定、Docs by LangChain MCP 检索证据补录、runtime-contract v1 字段冻结、quickstart 文档治理摘要同步。
- 项目宪法升级至 v1.9.0：扩展 XII“文档治理闭环执行”，明确任务收口除 CHANGELOG 与 docs 治理外，必须完成对应代码提交（至少 `git commit`，按协作策略执行 `git push`），以确保 `docs/CHANGELOG.md` 与 git 记录一致。
- 更新 `.specify/templates/plan-template.md`，新增 XII 合规检查项（任务收口需完成 CHANGELOG + DOCS_GOVERNANCE + docs 更新闭环）。
- 更新 `.specify/templates/spec-template.md`，要求每个用户故事定义任务收口时的文档治理与变更日志规则。
- 更新 `.specify/templates/tasks-template.md`，新增治理闭环任务与执行说明（T003B）。
- 更新 `docs/DOCS_UPDATE_PLAYBOOK.md`，将“每任务读取 DOCS_GOVERNANCE + 追加 CHANGELOG”纳入固定执行步骤。
- 完成 `specs/004-build-assistant-ui/plan.md`、`research.md`、`data-model.md`、`quickstart.md` 与 `contracts/assistant-ui-agent-runtime.openapi.yaml`，形成 assistant-ui 生产化规划产物。
- 完成 `specs/004-build-assistant-ui/tasks.md`，生成按 US1/US2/US3 分阶段、可独立测试与并行执行的实施任务清单。
- 将 `specs/004-build-assistant-ui/tasks.md` 全量中文化（标题、说明、阶段、依赖与任务描述），保留任务 ID、标签与文件路径不变。
- 同步更新 `.specify/templates/plan-template.md`、`.specify/templates/spec-template.md`、`.specify/templates/tasks-template.md` 与 `docs/DOCS_UPDATE_PLAYBOOK.md`，使其对齐 XII 新增的“任务收口必须提交代码”要求。
- 完成 `specs/004-build-assistant-ui/tasks.md` 阶段 1（T001-T008）：补齐 Docs 治理执行范围记录、Docs by LangChain 检索证据、assistant-ui 与 Playwright 依赖/脚本、运行配置占位、前后端测试骨架与 quickstart 任务级检查点。
- 完成 `specs/004-build-assistant-ui/tasks.md` 阶段 2（T009-T020）：落地统一事件映射、会话串行调度与取消标记、禁用自动回退守卫、用户级会话访问控制（`X-User-Id` + `agent:admin` 临时授权）、保留期策略与附件裁剪契约、运行时配置扩展、前端 runtime 类型/API/WS 重连续传改造，并通过基础配置测试与后端 contract/integration 回归。
- 完成 `specs/004-build-assistant-ui/tasks.md` 阶段 3（US1）T021-T032：交付 assistant-ui 主界面、会话历史恢复接口、运行时消息持久化、工具状态序列化与访问拒绝审计链路；同步收敛前后端测试。
- 完成 `specs/004-build-assistant-ui/tasks.md` 阶段 4（US2）T033-T042：交付显式取消接口、错误分级与重试提示、断线重连控制、队列位次 UX 与稳定性指标采集，并通过后端契约/集成与前端集成回归。
- 完成 `specs/004-build-assistant-ui/tasks.md` 阶段 5（US3）T043-T052：交付配置版本发布/激活/回滚/审计 API、配置仓储与服务、前端配置面板与审计轨迹展示，并通过后端与前端回归。
- 完成 `specs/004-build-assistant-ui/tasks.md` 阶段 6 收口任务子集（T053/T054/T057-T063）：执行后端与前端测试收口，同步 architecture/reference/runbooks 文档，并输出 `release-readiness.md` 阻断项报告。

- 完成 `specs/004-build-assistant-ui/tasks.md` 阶段 6 收口剩余任务（T055/T056）：执行真实依赖 30 轮 E2E 验证并输出证据文件，新增 retention lifecycle 集成测试与生命周期审计能力，更新发布就绪结论为可发布。

### 修复
- 修复 `POST /api/agent/{task_id}/retry` 在 `backend/app/api/agent.py` 因路由插入位置错误导致返回 `None` 的响应校验失败（`ResponseValidationError`）。
- 修复前端集成测试稳定性问题：`useAgentRuntime.resume()` 对缺失 `reconnect` 的 WS 客户端增加回退处理，并在 `src/test/setup.ts` 补齐 `window.matchMedia` polyfill。
- 修复 US2 测试竞态与重复节点断言问题：取消链路允许任务已进入失败终态；前端测试将重复文本断言改为 `getAllByText`，避免误报。
- 修复 US3 测试稳定性问题：为配置与重试相关用例补充 `agent:admin` 权限作用域，并为并行回归用例隔离 `X-Client-Id` 以避免限流冲突（429）。
- 修复阶段 6 回归中的集成测试限流冲突：`test_assistant_ui_flow.py` 按用户隔离 `X-Client-Id`，避免批量回归触发 429。

### 删除
- 删除旧 `backend/app/mcp_connectors`、`backend/app/mcp_extensions`、`/api/mcp/extensions` router 和对应旧测试，后续 connector 接入统一走 `backend/app/mcp_runtime`。
- 删除 `/api/v1/admin/*` 管理接口、前端模型配置/提示词版本/审计功能页与对应客户端、合同/集成测试；删除 RunStateStore 中模型配置与提示词版本管理存储。
- 删除固定 `web_research` 远程适配器与对应专用测试，避免 MCP 接入存在两套入口。

## [0.6.0] - 2026-03-29

### 修改
- 将原 `docs/PLAN.md` 中架构细节下沉到 `docs/architecture/`，补充 `tech-stack.md` 与 `project-structure.md`。
- 将 `docs/RUN_GUIDE.md` 内容下沉到 `docs/tutorials/` 与 `docs/runbooks/`。

### 删除
- 删除 `docs/PLAN.md`。
- 删除 `docs/RUN_GUIDE.md`，由 `docs/tutorials/local-web-agent-quickstart.md` 与 `docs/runbooks/local-runtime-troubleshooting.md` 替代。

## [0.5.0] - 2026-03-28

### 新增
- 落地多 Provider 适配与路由降级。
- 新增多租户越权安全测试 `backend/tests/integration/test_multitenant_isolation.py`。
- 新增 k6 压测脚本 `backend/tests/performance/k6-agent-runtime.js`，覆盖 execute/status/retry。

### 修改
- 调整生产起步参数与超时阈值（QPS/LLM/HTTP/WS 心跳）。
- 同步 `docs/architecture/*` 文档与 `specs/003-deep-agent-production/quickstart.md`。

### 删除
- 下线 legacy chat 能力，移除后端 `backend/app/api/chat.py`、会话模型及前端 legacy chat 相关实现。

## [0.4.0] - 2026-03-27

### 新增
- 落地任务包 A/B/C：多 MCP 生产接入、多模型路由、SQLite 持久化与恢复能力。
- 增加 `MCPRegistry` 本地工具注册/反注册能力。
- 补齐 Tauri 工程文件（`src-tauri/Cargo.toml`、`src-tauri/build.rs`、`src-tauri/capabilities`）。
- 增加后端架构文档 `docs/architecture/backend.md`，统一后续开发基线。

### 修改
- `chat` WebSocket 入口接入 `thread_id + resume` 恢复流程。
- `RFEMClient` 从本地桩切换到 MCP Streamable HTTP 调用（`real/auto/stub`）。
- 更新 `docs/architecture/overview.md` 以对齐运行态。

### 修复
- 修复 Tauri capability 权限、sidecar 缺失容错、Rust `spawn/kill` 类型与所有权、开发端口冲突问题。

### 删除
- 删除旧版后端架构文档 `docs/architecture/backend-architecture-design.md`。

## [0.3.0] - 2026-03-24

### 新增
- 实现全局 WebSocket `ConnectionManager` 与 `/api/sessions`、`/ws/chat/{session_id}` 通道。
- 基于 SQLAlchemy 2.0 完成 `ChatSession` 与 `Message` 模型。
- 实现异步 SQLite 引擎与会话工厂。
- 增加 `langgraph-checkpoint-sqlite`、`sqlalchemy`、`aiosqlite` 等依赖。
- 完成前后端基础工程化与目录初始化。

## [0.2.0] - 2026-03-23

### 修改
- `constitution.md` 升级至 v1.3.0，新增任务闭环与版本同步原则。
- 更新 `tasks-template.md`，增加任务完成后的 Git push 与变更日志检查项。

## [0.1.0] - 2026-03-21

### 新增
- 初始化项目文档与核心目录结构。
- 新增架构概览文档 `docs/architecture/overview.md`。
- 新增首个 ADR：`docs/decisions/20260321-001-tech-stack.md`。
