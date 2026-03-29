# ADR-002: Agent-only 运行时架构

- 状态：Accepted
- 日期：2026-03-27
- 决策人：OpenDesign Team
- 相关文档：`docs/architecture/backend.md`

## 背景

历史 chat 会话链路与新 Agent Runtime 并存导致维护负担高、行为边界不清晰。

## 决策

采用 Agent-only 单轨架构：

- 保留 execute/status/retry/ws 四条主链路
- 下线 legacy chat 会话接口
- 以 runtime、graphs、tools、state、telemetry 分层组织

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