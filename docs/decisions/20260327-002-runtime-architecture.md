# ADR-002: Agent-only 运行时架构

- 状态：Partially Superseded by ADR-006 and ADR-022
- 日期：2026-03-27
- 决策人：OpenDesign Team
- 相关文档：`docs/architecture/backend.md`

> 当前说明（2026-06-14）：本 ADR 的“单轨 agent runtime”原则保留；具体 execute/status/retry/ws 链路已被 LangGraph Agent Server v2 event streaming 和 Deep Agents clean core 取代。

## 背景

历史 chat 会话链路与新 Agent Runtime 并存导致维护负担高、行为边界不清晰。

## 决策

采用 Agent-only 单轨架构：

- 保留单一 agent runtime 主线，不恢复 legacy chat 双轨
- 下线 legacy chat 会话接口
- 以 LangGraph Agent Server、Deep Agents、tools/middleware、state/checkpointer 和 auxiliary API 分层组织

## 备选方案

1. 双轨并存，逐步迁移
2. 仅包装旧 chat 链路，不重构分层

## 权衡

- 收益：边界清晰、维护成本下降、测试更聚焦
- 成本：短期内需要补齐文档与迁移成本
- 风险：外部集成方如果依赖旧接口需同步迁移

## 后果

- 前端统一围绕 Agent Runtime 面板与事件流展开。
- 相关文档必须明确“legacy 已下线”。

## 回滚/替代路径

若发现关键外部依赖仍依赖旧接口，可临时增加适配层，但不恢复双轨主线。
