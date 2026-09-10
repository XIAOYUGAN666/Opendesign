# Agent Server 架构

最后核实：2026-09-10

作用域：`apps/backend/agent-server`。本文只记录当前 Agent Server 的 LangGraph 实现；目标系统形态见仓库级 [目标架构](../../../../docs/architecture/target-architecture.md)。

## 责任与组装

Agent Server 拥有 LangGraph graph、model run、Runtime Context、thread、checkpoint、middleware、tool selection 以及 interrupt/resume。`langgraph.json` 从 `app/agent/agent.py:agent` 导出 graph；`app/agent/params/assembly.py` 是 `create_deep_agent(...)` 参数的唯一聚合入口。参数 package 按官方 extension point 组装 model、tools、system prompt、middleware、skills、memory、permissions、backend、context schema 和 subagents。

Agent Server 不安装、启动或监管 MCP Provider，不拥有 Desktop UI 或 Provider process lifecycle。它通过标准 MCP config discovery 消费已校验的 loopback HTTP/SSE entry；Provider 的 tool schema 和外部软件 error 仍由 Provider 拥有。

## Runtime Context 与 model

`AgentRuntimeContext` 是 strict schema，当前字段为 `model`、`reasoning_effort`、`web_search_enabled`、`user_time_zone` 和 `approval_mode`。Desktop 将 Composer 的 `runConfig.custom.model` 与 `reasoning_effort` 通过 assistant-ui LangChain transport 发送为 LangGraph configurable runtime context；model catalog 与 provider credentials 仍只由 `app/agent/params/model/` 和本项目 `.env` 管理，不提供模型目录 endpoint 或前端 snapshot。unknown model/unsupported reasoning effort 会 validation failure，不 silent fallback。当前本地启动依赖有效 model credential；Task 14 的真实模型 smoke 标识为 `N/A`，因此没有真实模型行为通过的声明。

## Thread、checkpoint 与持久化

thread、message、run、checkpoint 的权威 state 由 LangGraph Agent Server runtime 管理，Frontend 只经 `@langchain/langgraph-sdk`/HTTP 和 assistant-ui runtime 访问。集成测试实际启动标准 LangGraph CLI，在进程停止后用相同工作目录重新启动，并验证原 thread、user message 和 deterministic answer 仍存在；持久化目录是 server-owned `.langgraph_api`。Frontend 不复制该 state，也不将 message store 写进浏览器 storage。

Runtime conversation boundary 采用官方 `@assistant-ui/react-langchain` 的 `useStreamRuntime`，由 assistant-ui 负责 thread/message/run presentation；Retry 后由 authoritative Agent Server state hydration 恢复，不自动重新提交用户消息。deterministic multi-chunk/fault/release 流程仅属于 E2E fixture，不是生产 graph 的 streaming protocol 改造。

## Phase 2 Project-bound Thread

`app/projects/thread_binding.py` 定义 `project_id` 与 `workspace_binding_version` 的严格 metadata contract。`app/security/auth.py` 在官方 Auth hook 中区分 UI 与 migration principal：UI 只能搜索、读取、更新已绑定且经 api-server 重新校验为 active/available 的 Thread；Project 与 binding version 不可重指派；migration principal 只能写这两个绑定字段和唯一 migration Store namespace。Agent 通过 `agent-internal` API route 验证 Project runtime binding，不直接访问 Project database 或 workspace path。

`app/migrations/thread_project_bindings.py` 在 API、Agent ready 后由 Tauri 触发，使用 checkpoint-safe 的 cursor/status Store 扫描缺少 Project metadata 的 legacy `graph_id=agent` Threads，保证写入 binding 时保留原 metadata、title、archive、message 和 checkpoint，并支持安全重试与幂等重跑。任何 UI `create_run`/run 请求在 Phase 2 都由 server-side admission 返回 `E2B_UNAVAILABLE`；deterministic fixture 的 readiness 注入不改变 production default。

## Todo 状态

`create_deep_agent(...)` 默认装配官方 `TodoListMiddleware`，无需在应用 middleware 列表重复添加。`write_todos` 整体替换 `state.todos`；官方 Todo 字段为 `content` 和 `status`（`pending/in_progress/completed`）。Todo 属于 thread/checkpoint state，出现在 graph 输出 schema 中，但不作为普通消息输入字段。

Desktop 通过现有 LangChain Runtime 的 `useLangChainState("todos")` 读取当前根 graph 的状态，不重建工具参数、不汇总 subagent 的独立计划，也不保存第二份 Todo。`tests/agent/test_todos.py` 用真实官方 middleware 和确定性 model 验证工具选择、流式状态、列表替换和 checkpoint；进程重启验证沿用 integration persistence test。确定性验证不证明真实模型一定会为每条请求创建计划。

## MCP 与 approval

`middleware/runtime/mcp_config.py` 读取忽略的 `.mcp.json`，只接受稳定 connector identity 与 loopback `http`/`sse` connection，拒绝 command/args/env/headers/auth/allowedTools 等字段。`middleware/runtime/mcp.py` 使用 `MultiServerMCPClient` 在每次 run 发现可见 tool，并保留 connector/tool annotation；不把 Provider schema 复制到 Desktop 或 startup list。

`ApprovalPolicyMiddleware` 与官方 Human-in-the-Loop middleware 处理 runtime-discovered MCP call 和 reserved action 的 approve/reject interrupt/resume。审批默认值使用 Store namespace `("approval", "settings")`，tool policy 使用 `("approval", "tools", connector_id)`；内部动作标记位于官方 metadata extension point 的 `metadata.approval.reserved_action`，不信任 Provider `_meta` 冒充。旧 namespace 只由独立迁移脚本读取，正常 runtime 不兼容读取。当前实现覆盖 policy、批量 interrupt、resume gate 和 safe redaction；Frontend 当前 MVP 尚未提供完整 tool/approval product UI。

一次性 Store 切换使用 `scripts/migrate_approval_store.py`：默认 dry run，带 `--apply` 才写入。它先比较目标记录，遇到不同值即停止，目标中相同值跳过，并保留源记录作为回退依据；脚本不属于 runtime request path。

## 参数与扩展边界

skills 和 memories 是只读 instruction resources，不是 Python callable tools；filesystem backend 禁止 Agent 修改其挂载内容。knowledge-graph-researcher 是边界明确的只读 subagent，注册不代表 Neo4j live service 或 credential 已可用。新增能力应继续使用官方 LangChain/LangGraph/Deep Agents/`langchain-mcp-adapters` extension point，避免 custom workflow router 或 shared backend project。

## 验证

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

集成 persistence test 位于 `tests/integration/test_agent_server_persistence.py`。它验证 Agent Server thread/message/todos persistence across restart；Project binding、Auth、migration、E2B admission 与 Desktop/Tauri 限制见仓库 [测试](../../../../docs/development/testing.md)。
