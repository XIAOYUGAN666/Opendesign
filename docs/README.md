# OpenDesign 文档中心

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: cross-cutting

本目录是 OpenDesign 项目文档入口。当前运行主线是 **Deep Agents clean core**：

- 前端：React/Vite + assistant-ui primitives，`@assistant-ui/react-langchain` `useStreamRuntime` 包装 `@langchain/react` `useStream` 消费官方 LangGraph event stream。
- 后端：LangGraph Agent Server 加载 `backend/app/agent/graph.py:make_graph`，实际 graph 由 `deepagents.create_deep_agent(...)` 构建。
- Agent 能力：Deep Agents 内建 todos、filesystem、skills、subagents、memory backend 和官方 HITL interrupt/resume。
- MCP：`langchain-mcp-adapters` + `MultiServerMCPClient` 动态加载工具，按 run context 和 subagent allowlist fail-closed 暴露。
- 附件：上传由 auxiliary FastAPI API 管理，agent 通过 Deep Agents backend 的 `/attachments/...` 虚拟路径只读访问。

## 1. 先读什么

- 新同学上手：`tutorials/local-web-agent-quickstart.md`
- 当前系统架构：`architecture/overview.md`
- 后端 Deep Agents graph：`architecture/backend.md`
- Web 工作台：`architecture/frontend-web.md`
- 桌面壳层：`architecture/frontend-tauri.md`
- 技术栈：`architecture/tech-stack.md`
- 项目目录结构：`architecture/project-structure.md`
- API 参考：`reference/api-chat-runtime.md`
- 配置参考：`reference/configuration.md`
- AI / 模型 / 工具策略：`reference/ai-strategy.md`
- 本地排障：`runbooks/local-runtime-troubleshooting.md`
- 发布前检查：`runbooks/deploy-local-production-checklist.md`

## 2. 当前运行态速览

```text
React/Vite Web UI
  ├─ ChatLayout -> OpenDesignRuntimeProvider -> AssistantRuntimeProvider
  ├─ Thread / Message / Composer primitives
  ├─ Agent State -> assistant-ui message-local data parts
  ├─ MCP config -> assistant-ui storage bridge
  └─ attachments -> assistant-ui AttachmentAdapter -> auxiliary FastAPI
        │
        ▼
LangGraph Agent Server 127.0.0.1:2024
  ├─ graph id: agent -> backend/app/agent/graph.py:make_graph
  ├─ official v2 event streaming
  └─ http.app -> backend/main.py:app
        │
        ▼
Deep Agents create_deep_agent
  ├─ opendesign-coordinator
  ├─ knowledge-researcher
  ├─ rfem-docs-researcher
  ├─ rfem-engineer
  └─ attachment-analyst
        │
        ▼
CompositeBackend
  ├─ /memories/    -> StoreBackend(namespace=(trusted_user, "memories"))
  ├─ /project/     -> StoreBackend(namespace=(trusted_user, project_id, "project"))
  └─ /attachments/ -> read-only attachment blob backend
```

## 3. 当前态与历史记录

`architecture/`、`reference/`、`runbooks/` 和 `tutorials/` 描述当前可运行系统。

`decisions/` 保存 ADR 历史。早期关于自研 agent loop、persistent task system、agent teams、manual context compaction、`load_skill` 工具等 ADR 已被 Deep Agents clean core 取代，具体以 `decisions/README.md` 和最新 ADR 为准。

`superpowers/plans` 与 `superpowers/specs` 是实施计划和设计过程记录，不是当前运行态唯一事实来源。读取这些历史文档时，应优先对照当前代码和本目录当前态文档。

## 4. 维护原则

- 代码与文档同提交更新。
- 行为变化至少同步更新一份当前态文档。
- 当前态以这些入口校验：`langgraph.json`、`backend/app/agent/coordinator/*`、`backend/app/agent/capabilities/*`、`backend/app/agent/graph.py`、`backend/main.py`、`src/features/chat/*`。
- 不要把旧自研 streaming 协议、旧 StateGraph agent loop、旧 team/task/skill/compact 工具描述为当前主线。
- 不要把旧右侧 Agent State panels、`McpThreadDialog`、`AttachmentStrip` 或 `src/features/chat/lib/deepAgentStream.ts` 描述为当前前端主线。
- 高风险工具审批必须描述为官方 `interrupt_on` / LangGraph interrupt-resume，而不是自研审批协议。
