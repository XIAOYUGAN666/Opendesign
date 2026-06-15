# Agents

**职责：** 智能体配置、版本、发布状态以及 `assistant_id` 业务映射。

**禁止：** 不复制 Deep Agents 编排代码，不保存 run、checkpoint 或 todo 状态。

**依赖：** 可依赖 `app.integrations.langgraph_server` 和 `app.platform`。

**启用条件：** 支持多个可配置智能体或智能体版本管理时实现。

