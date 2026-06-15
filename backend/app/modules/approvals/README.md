# Approvals

**职责：** HITL 待审批列表、`run_id` 映射、审批展示元数据和业务审计。

**禁止：** 不自建 interrupt/resume 协议，执行语义由 LangGraph 和 Deep Agents 持有。

**依赖：** 可依赖 `app.integrations.langgraph_server`、`app.modules.audit` 的公开 service 和 `app.platform`。

**启用条件：** 需要跨会话审批中心或审批通知时实现。

