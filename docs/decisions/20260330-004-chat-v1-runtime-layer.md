# ADR-004: 引入 Chat Runtime v1 分层而不回退到 legacy chat

> 状态更新（2026-06-14）：本 ADR 仅保留为历史记录。当前运行主线为 `20260611-022-deep-agents-clean-core.md`：Deep Agents `create_deep_agent` 运行在 LangGraph Agent Server v2 event streaming 上，前端使用 `@langchain/react` `useStream`。

> 状态更新（2026-05-19）：本 ADR 已被 `20260519-006-langgraph-agent-server-v2-streaming.md` 取代。Chat Runtime v1 分层属于历史实现，当前前端主链路不再调用自定义 `/api/v1/chat/*` 或 `/ws/v1/chat/*`。

- 状态：Superseded
- 日期：2026-03-30
- 决策人：OpenDesign Team
- 相关文档：`docs/architecture/overview.md`、`docs/architecture/backend.md`

## 背景

ADR-002 采用了 Agent-only 单轨运行时，降低了维护复杂度。
在 spec `005-desktop-agent-product` 的 US1/US2 中，新增了“线程会话 + 多轮上下文 + 引用来源”的产品路径，需要一条面向用户任务的 chat v1 API，但不应恢复旧 legacy chat 接口与历史耦合。

## 决策

在保持 Agent Runtime 主链路不变的前提下，新增 Chat Runtime v1 分层：

- 新增 API：`/api/v1/chat/sessions`、`/api/v1/chat/sessions/{thread_id}/runs`、`/api/v1/chat/sessions/{thread_id}/runs/{run_id}`
- 执行最小图：`planning -> tool_call(web_research) -> synthesis`
- 使用 `run_state_store` 维护 thread/run/step/citation 与消息历史
- 多轮追问通过 thread 历史拼装上下文注入执行图

明确不恢复：`/api/sessions`、`/ws/chat/*` 等 legacy chat 旧链路。

## 备选方案

1. 继续 Agent-only，不新增 chat v1 路径
2. 直接恢复旧 legacy chat 接口并做增量补丁

## 权衡

- 收益：
  - 满足产品化会话需求，支持多轮上下文与引用返回
  - 与 Agent Runtime 并行演进，避免强耦合改动
- 成本：
  - 短期存在双路径文档与验证成本
- 风险：
  - 若边界不清晰，可能造成 API 选择混乱

## 后果

- 架构文档需明确“Agent Runtime”与“Chat Runtime v1”边界。
- API/配置/runbook 需要同步维护两条路径。
- 后续 US4+ 若引入 chat WS，应在 v1 范围内演进，不回退 legacy。

## 回滚/替代路径

若 chat v1 质量不达标，可临时关闭 chat 路径入口，仅保留 Agent Runtime 主链路，不恢复 legacy chat。
