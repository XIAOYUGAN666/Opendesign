# OpenDesign Deep Agents Clean Core 架构设计

> Status note (2026-06-14): This plan/spec has been implemented as the current Deep Agents clean core. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

> Package layout note (2026-06-14): The implemented Deep Agents mainline now
> lives under `backend/app/agent/coordinator`, and shared tool capability code
> lives under `backend/app/capabilities`. Historical references to
> `backend/app/agent/deep` describe the original implementation path.

日期：2026-06-11
状态：已确认设计，已有实施计划

## 背景

OpenDesign 之前尝试自研一套 agent harness kernel，用 layered state、运行时协议、任务系统、团队协议、审批、审计和前端事件投影来承载主线 agent。这个方向可以提供很强控制力，但长期维护成本过高，不适合由个人持续维护全部基础设施。

新的方向是把通用 agent harness 能力尽量交给官方框架：

- Deep Agents 作为主 harness。
- LangGraph 作为运行时、持久化、interrupt/resume 和 Agent Server。
- LangChain 作为模型、tools、middleware、retriever 和 MCP adapter 的标准接口层。
- OpenDesign 只保留工程业务适配：RFEM/Dlubal、附件、MCP registry、领域 skills、知识 subagents 和前端业务 UI。

本设计只定义架构边界和关键约束，不包含实施计划和文件级任务。

## 目标

- 用 `create_deep_agent` 替代当前自研主 agent loop。
- 使用 LangGraph Agent Server / runtime 作为后端运行入口。
- 前端使用官方 event streaming，而不是旧自定义 streaming 协议。
- 通用能力优先使用 Deep Agents 内建能力：todo、filesystem、subagents、skills、memory、HITL。
- LangChain tools、retrievers、middleware 和 MCP tools 都作为 Deep Agents 可用能力接入。
- RFEM 审批、高风险工具调用和运行恢复统一走官方 HITL interrupt。
- MCP 开关按 run 级快照生效，不热插拔当前 run。
- 附件通过 Deep Agents filesystem 视角暴露，底层由 Blob/Object Storage adapter 承载。
- 审计和可观测性第一版只依赖 LangSmith traces。

## 非目标

- 不保留旧 conversation/message/state 镜像作为主记录。
- 不保留旧 team/task 协议作为兼容目标。
- 不保留旧自定义 SSE/WebSocket streaming 协议。
- 不继续维护 OpenDesign 自研审批状态机。
- 不建立 OpenDesign 自研审计表第一版。
- 不在第一版把 Knowledge Orchestrator 写成确定性 LangGraph subgraph。
- 不在当前 run 中动态热插拔 MCP 工具集。
- 不把大附件原始 bytes 直接写入 checkpoint 或 LangGraph store。

## 总体架构

```mermaid
flowchart TD
  UI["Frontend: @langchain/react useStream"]
  AS["LangGraph Agent Server / Runtime"]
  DA["create_deep_agent: OpenDesign Coordinator"]
  LC["LangChain tools / middleware / retrievers"]
  MCP["MCP servers via langchain-mcp-adapters"]
  SUB["Deep Agents subagents"]
  FS["CompositeBackend / Attachment Blob Adapter"]
  LS["LangSmith traces"]

  UI -->|"official event streaming"| AS
  AS --> DA
  DA --> LC
  DA --> MCP
  DA --> SUB
  DA --> FS
  AS --> LS
  DA --> LS
```

核心分层：

- Deep Agents 是主 harness。主 agent 由 `create_deep_agent` 创建，不再维护自研 agent loop。
- LangGraph 是运行时。负责 Agent Server、checkpoint、store、interrupt/resume 和 event streaming。
- LangChain 是接口层。OpenDesign 的业务能力封装为 LangChain tools、retrievers、middleware 或 MCP tools。
- MCP 是外部工具标准接入层。通过 `MultiServerMCPClient` 加载，按 run config 冻结工具集。
- OpenDesign 是业务适配层。只维护 RFEM 工具定义、MCP registry、附件 backend adapter、领域 skills、知识 subagents 和前端业务 UI 映射。

## 运行时与 Event Streaming

运行入口固定为 LangGraph Agent Server / LangGraph runtime。主 graph 暴露一个 Deep Agent assistant，例如 `assistantId: "agent"`。

前端使用 `@langchain/react` 的 `useStream` 连接 Agent Server。事件模型使用官方 event streaming：

- `stream.messages`：主 coordinator 的用户消息、AI 消息、tool call 消息。
- `stream.values`：Deep Agents 状态值，例如 `todos`、文件状态摘要和必要 custom values。
- `stream.subagents`：团队/子任务视图的唯一来源。
- `subagent.messages`：子 agent 内部消息。
- `subagent.tool_calls`：子 agent 工具调用。
- `subagent.output`：子任务最终输出。
- custom updates：只用于 OpenDesign 业务状态提示，例如 MCP progress、RFEM 执行进度、附件处理进度。

前端状态模型：

| UI 区域 | 状态来源 |
| --- | --- |
| Chat View | `stream.messages` |
| Todo Panel | `stream.values.todos` |
| Team/Subtasks Panel | `stream.subagents` 和 subagent selectors |
| Tool Activity | root tool calls 和 subagent tool calls |
| Approval UI | official interrupt / resume state |
| MCP Status | run config snapshot、MCP tool call events、MCP progress/logging custom updates |

约束：

- 使用 LangChain Event Streaming 作为通用事件基础。
- 使用 Deep Agents Event Streaming 处理 subagents。
- 前端不直接消费底层 `stream.subgraphs` 作为产品 UI。
- 不做旧协议兼容层。
- MCP 开关只影响下一次 run，当前 run 的工具集冻结。
- 工具调用、HITL、subagent 进度都通过官方 event stream 表达。

## Agent 配置与能力分配

主 agent 是 `OpenDesign Coordinator`，由 `create_deep_agent(...)` 创建。它负责理解用户目标、维护 todo、委派 subagents、协调工具调用和最终回答，但不直接承载所有领域能力。

概念配置：

```python
create_deep_agent(
    name="opendesign-coordinator",
    model=...,
    tools=[safe_general_tools, selected_readonly_mcp_tools],
    subagents=[knowledge_researcher, rfem_engineer, attachment_analyst],
    skills=[opendesign_skills_dir],
    backend=composite_backend,
    checkpointer=langgraph_checkpointer,
    store=langgraph_store,
    interrupt_on=high_risk_tool_policy,
)
```

第一版 subagents：

- `knowledge-researcher`：项目知识、历史决策、附件索引、通用文档检索。
- `rfem-docs-researcher`：Dlubal/RFEM 文档、API、示例、规范资料检索。
- `rfem-engineer`：RFEM 模型读取、分析、建议和必要写操作。写操作必须走 official HITL interrupt。
- `attachment-analyst`：附件读取、摘要、结构化提取，以及转换为 agent 可读文件或索引。

第一版 skills：

- `rfem-modeling`
- `rfem-approval-safety`
- `knowledge-citation`
- `attachment-analysis`
- `engineering-reporting`

Skills 只承载方法论、流程、模板和注意事项，不保存运行状态。

工具分配：

- 主 agent：少量安全通用工具、只读状态查询、必要 MCP 状态摘要。
- knowledge subagents：retriever tools、知识 MCP、引用工具。
- RFEM subagents：RFEM MCP / LangChain tools，写操作全部 `interrupt_on`。
- attachment subagent：附件 filesystem/backend tools、解析工具。

旧 `load_skill` 工具、旧 task 工具和旧 team 工具不作为兼容目标。

## MCP 管理

MCP 在新架构里不是自研 connector harness，而是配置层加官方 adapter。

后端保留 `MCP Registry`，职责仅限描述 MCP server 和工具分组：

```text
MCPServerConfig
- server_id
- display_name
- transport
- url / command / args
- auth_mode
- default_enabled
- risk_level
- tool_groups
- allowed_subagents
- discovered_tools
- health_status
```

运行时流程：

1. 前端选择下一次 run 启用的 `mcp_servers` / `tool_groups`。
2. run 启动时，后端读取 run config。
3. 后端用 `MultiServerMCPClient` 加载启用的 server。
4. `client.get_tools()` 得到标准 LangChain tools。
5. 后端按 `allowed_subagents` / `tool_groups` 把 tools 分配给主 agent 或 subagents。
6. 当前 run 的 MCP 工具集冻结，形成 trace metadata。
7. 前端运行中只展示 tool calls、progress、logging 和 artifact，不热插拔工具。

官方 adapter 使用原则：

- 使用 `langchain-mcp-adapters`。
- HTTP MCP 优先使用 `streamable_http` / `http` transport。
- 需要用户级认证时，用 headers/auth 注入。
- 默认使用 stateless MCP session。
- 只有 RFEM 这类明确需要连续会话上下文的 server，才考虑 `client.session(...)`。
- 使用 `tool_interceptors` 处理权限、动态 headers、trace metadata、重试和短路失败。
- 使用 MCP callbacks 把 progress/logging 转成 event streaming custom updates。
- 依赖 `langchain-mcp-adapters>=0.3.0`，让 MCP tool execution error 能作为失败 tool message 返回给模型。

前端开关语义：

- 开关只影响下一次 run。
- 当前 run 显示本次启用的 MCP 快照。
- 正在运行的 MCP tool call 不能被开关直接撤销。
- 若要停止当前 run，走 Agent Server / frontend 官方取消或 interrupt/resume 机制。
- 高风险 MCP tools 即使开关启用，也必须走 official HITL。

## HITL 与 RFEM 安全边界

RFEM、MCP 写操作、附件持久化、外部系统提交等高风险动作统一使用 Deep Agents / LangChain 官方 HITL interrupt。OpenDesign 不维护自研审批状态机。

高风险工具类别：

- RFEM 模型写入。
- RFEM 分析/计算提交。
- RFEM 文件保存、覆盖、导出。
- MCP 写操作或外部系统 mutation。
- 附件持久化、删除、覆盖。
- 可能改变项目工程结论的自动化操作。

审批流程：

```text
tool call proposed
→ official interrupt
→ frontend renders approval UI
→ user approve / edit / reject
→ Command(resume=...)
→ agent continues
```

设计原则：

- `interrupt_on` 是唯一暂停/恢复机制。
- 审批 UI 直接基于官方 interrupt state。
- 允许 approve / reject / edit tool args。
- RFEM 工具必须把 proposed action、target object、risk level、expected effect 写清楚，便于前端展示。
- 被拒绝的工具调用返回明确反馈给 agent，由 agent 调整方案或停止。
- 被编辑的工具参数继续走同一个 official resume 流程。
- 所有 HITL 决策进入 LangSmith trace。
- 不另建 OpenDesign 审批表第一版。

安全边界：

- 前端 MCP 开关不能绕过 HITL。
- subagent 不能绕过主配置里的 high-risk tool policy。
- RFEM 写工具默认高风险，白名单只允许明确降级为只读/安全操作。
- 工具描述必须明确 read-only / mutation / destructive。
- 确定性校验如果 Deep Agents 不够精细，后续再降级为 LangGraph subgraph。

## 持久化、附件与 Memory

持久化第一版尽量交给 LangGraph / Deep Agents。OpenDesign 不再镜像 conversation/message/state。

持久化职责：

- LangGraph checkpointer：thread checkpoint、interrupt/resume、运行历史。
- LangGraph store：跨 thread 的长期记忆、配置化 memory、可查询状态。
- Deep Agents CompositeBackend：agent 文件系统。
- Blob/Object Storage adapter：附件原始 bytes。
- LangSmith：trace、tool calls、subagent runs、HITL 决策、metadata。

CompositeBackend 设计：

```text
/
├── /workspace/        -> StateBackend 或 thread-scoped backend
├── /memories/         -> StoreBackend
├── /attachments/      -> AttachmentBlobBackend
├── /project/          -> StoreBackend 或 project-scoped backend
└── /reports/          -> StoreBackend / export backend
```

附件设计：

1. 前端上传附件。
2. 后端写入 Blob/Object Storage adapter。
3. Deep Agents backend 暴露为 `/attachments/{attachment_id}/...`。
4. agent 通过 `read_file` / `ls` / `grep` 等官方 filesystem tools 访问。
5. 附件摘要、索引、MIME、权限、来源 URI 存在 agent 可访问 metadata 中。
6. 大文件原始 bytes 不直接写入 checkpoint/store。
7. 多模态内容通过标准 content blocks 或附件读取工具返回。

Memory 设计：

- 用户偏好、项目约定、长期上下文写入 `/memories/`。
- 项目级资料写入 `/project/`。
- 临时推理草稿写入 `/workspace/`。
- 不再维护旧 memory/state 字段。
- 需要跨会话复用的内容走 Deep Agents Memory / StoreBackend。

约束：

- web server 不直接暴露真实磁盘 `FilesystemBackend`。
- 附件删除、覆盖、持久化属于高风险操作，走 HITL。
- 权限校验在 backend adapter 层完成。
- agent 看到的是虚拟路径，不知道真实存储位置。
- 附件引用进入 LangSmith metadata/tool artifacts，便于 trace 复盘。

## Knowledge Orchestrator

旧 Knowledge Orchestrator 迁移为 Deep Agents subagents，不再作为独立主线编排器维护。

Subagents：

- `knowledge-researcher`：项目知识、历史上下文、附件摘要、设计决策、用户长期记忆检索。
- `rfem-docs-researcher`：Dlubal/RFEM 官方文档、API、示例、工程规范资料检索。
- `evidence-checker`：可选后续引入，负责核对引用、证据覆盖和回答是否超出资料支持。第一版不强制实现。

工具来源：

- LangChain retriever tools。
- MCP knowledge tools。
- vector store retrievers。
- attachment index tools。
- web/documentation search tools，按权限启用。

引用策略：

- 默认要求知识 subagent 返回 evidence summary，而不是只返回自然语言结论。
- RFEM/API/规范类回答必须返回来源、片段摘要和置信度。
- 主 agent 最终回答应保留关键引用或说明依据不足。
- 如果没有足够证据，agent 应明确提示需要更多资料或人工确认。

边界：

- 第一版不手写固定的 query rewrite -> retrieve -> rerank -> verify LangGraph 流程。
- 如果后续发现引用质量不稳定，再把知识流程下沉为 LangGraph deterministic subgraph。
- 知识 subagent 通过 `stream.subagents` 展示检索过程和结果摘要。
- 检索工具优先只读，不触发 HITL。
- 写入知识库、固化记忆、删除索引属于高风险操作，走 HITL。

## 可观测性

第一版审计与可观测性只依赖 LangSmith traces，不建立 OpenDesign 自研审计表。

Trace 必须包含：

- `thread_id`
- `run_id`
- `user_id`
- `project_id`
- `assistant_id`
- `enabled_mcp_servers`
- `enabled_tool_groups`
- `subagents_enabled`
- `attachment_refs`
- `rfem_risk_level`
- HITL decision records
- tool call artifacts
- error / interrupt status

使用方式：

- Deep Agents 默认 trace 进入 LangSmith。
- run config / `tracing_context` 注入 metadata 和 tags。
- MCP tool calls 通过 adapter trace。
- RFEM/HITL 决策通过官方 interrupt/resume trace。
- subagent runs 通过 Deep Agents / LangGraph trace 关联。
- 前端只展示必要业务状态，不另建审计事件流。

## 验收边界

- 主线 agent graph 能由 `create_deep_agent` 启动。
- 前端能通过 `@langchain/react` 连接 Agent Server。
- 前端能看到 `stream.messages`、`stream.values.todos`、`stream.subagents`。
- MCP 开关影响下一次 run，并能在 trace metadata 中看到快照。
- RFEM 高风险 tool call 能触发 official HITL interrupt，并能 approve/edit/reject resume。
- 附件通过 `/attachments/...` 虚拟路径被 agent 读取。
- Knowledge subagent 能通过 `stream.subagents` 展示检索任务。
- LangSmith trace 能覆盖主 agent、subagents、tools、MCP calls 和 HITL。
- 不要求兼容旧 conversation/state/team/task/streaming 协议。

## 风险与应对

| 风险 | 应对 |
| --- | --- |
| Deep Agents subagents 对某些业务流程控制不够精细 | 仅在明确受限时，把该流程下沉为 LangGraph subgraph |
| MCP 工具过多导致主 agent 上下文和选择质量下降 | 按 run config、tool group、allowed subagents 分配工具，不全量塞进主 agent |
| 只依赖 LangSmith traces 导致业务审计查询不够结构化 | 第一版把关键业务字段写入 metadata/tags；若后续仍不足，再新增 OpenDesign 审计表 |
| 附件体积过大影响 checkpoint/store | 原始 bytes 走 Blob/Object adapter，agent state 只保存虚拟路径、摘要、索引和 metadata |
| HITL 覆盖不完整导致 RFEM 写操作绕过审批 | RFEM mutation tools 默认高风险；工具注册时必须标注风险等级并进入 `interrupt_on` |
| 前端旧状态模型迁移成本高 | 不做兼容层，直接围绕官方 event streaming 重建 UI 状态 |

## 官方参考

- [Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview)
- [Deep Agents tools / MCP tools](https://docs.langchain.com/oss/python/deepagents/tools#mcp-tools)
- [Deep Agents event streaming](https://docs.langchain.com/oss/python/deepagents/event-streaming)
- [Deep Agents frontend overview](https://docs.langchain.com/oss/python/deepagents/frontend/overview)
- [Deep Agents subagent frontend streaming](https://docs.langchain.com/oss/python/deepagents/frontend/subagent-streaming)
- [LangChain event streaming](https://docs.langchain.com/oss/python/langchain/event-streaming)
- [LangChain MCP guide](https://docs.langchain.com/oss/python/langchain/mcp)
- [LangSmith trace Deep Agents](https://docs.langchain.com/langsmith/trace-deep-agents)
- [LangSmith metadata and tags](https://docs.langchain.com/langsmith/add-metadata-tags)

## 设计结论

OpenDesign 后端应采用 Deep Agents Clean Core 路径：用 Deep Agents 替换自研主 harness，用 LangGraph Agent Server 承载运行时，用 LangChain 标准 tools/middleware/retrievers/MCP adapter 承载业务能力，用官方 event streaming 和 LangSmith traces 替换旧自定义流式协议与审计链路。

这个方向会破坏式重做旧前端状态协议和后端 agent 主线，但能最大限度减少 OpenDesign 自研基础设施，把维护重点转回 RFEM、工程知识、附件和产品体验。
