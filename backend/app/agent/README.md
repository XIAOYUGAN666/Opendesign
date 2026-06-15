# Agent Runtime

**职责：** Deep Agents 和 LangGraph 的智能体运行内核，包括 graph 入口、运行状态、coordinator、middleware、subagents、HITL 和工具装配。

**禁止：** 不放 HTTP router，不保存产品业务元数据，不实现用户、项目、会话、知识库等产品模块的 repository。

**依赖：** 可依赖 `app.modules`、`app.integrations` 和 `app.platform`。不能被 `platform` 反向依赖。

**启用条件：** 已启用。新增智能体运行能力优先判断是运行编排、工具装配还是产品配置，只有运行编排放在这里。

