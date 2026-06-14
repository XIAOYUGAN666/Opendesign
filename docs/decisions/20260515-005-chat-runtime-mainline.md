# ADR-005: Chat Runtime v1 作为唯一产品主线

> 状态更新（2026-06-14）：本 ADR 仅保留为历史记录。当前运行主线为 `20260611-022-deep-agents-clean-core.md`：Deep Agents `create_deep_agent` 运行在 LangGraph Agent Server v2 event streaming 上，前端使用 `@langchain/react` `useStream`。

> 状态更新（2026-05-19）：本 ADR 已被 `20260519-006-langgraph-agent-server-v2-streaming.md` 取代。当前运行主线为 LangGraph Agent Server v2 event streaming，`/api/v1/chat/*` 不再作为前端主链路。

- 状态：Superseded
- 日期：2026-05-15
- 决策人：OpenDesign Team
- 相关文档：`docs/architecture/overview.md`、`docs/architecture/backend.md`

## 背景

项目历史上同时保留了 `/api/agent/*` 与 `/api/v1/chat/*` 两条运行时路径。前者来自早期 Agent Runtime，后者来自桌面聊天产品化需求。双路径继续并行扩展会造成前端接入、状态模型、重试取消、审计配置和文档维护上的混乱。

## 决策

以 `/api/v1/chat/*` 作为唯一产品主线，统一围绕 `thread_id/run_id` 设计运行、重试、取消、事件流、审计和配置能力。

`/api/agent/*` 曾短期降级为 legacy/compat 入口；迁移完成后已删除，不再作为后端或前端可调用路径。

执行层必须优先采用 LangChain 官方生态中的方法：

- 复杂流程控制使用 LangGraph `StateGraph`、显式 state schema、nodes、edges、`compile()`。
- 会话状态和恢复能力通过 LangGraph checkpointer 与 `thread_id` 执行。
- 模型、工具、MCP、提示词等基础能力使用 LangChain/LangGraph 官方组件或适配器。
- Deep Agents 作为后续高层 harness 参考，不作为第二条产品入口并行扩展。

## 迁移顺序

1. 将现有 Chat Runtime 的 `GraphRuntime` 改成真实 LangGraph `StateGraph`。
2. 将 `/api/agent/*` 标注为 legacy/compat，迁移完成后删除。
3. 将取消、重试、WS、审计、配置逐步迁移到 `thread_id/run_id` 模型；取消入口迁移到 `/api/v1/chat/sessions/{thread_id}/runs/{run_id}/cancel`。
4. 前端统一接入 `runtimeClient` 和 `/api/v1/chat/*`。
5. 完成迁移后删除旧 `/api/agent/*` 入口及其前后端测试。

## 后果

- 新功能只允许进入 Chat Runtime 主线。
- 旧 Agent Runtime 不再维护为可调用入口；历史实现只保留在版本控制记录中。
- 后端运行时状态以 thread/run 为核心，不再新增 task_id 形态的产品能力。
