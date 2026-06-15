# Agent Coordinator

**职责：** Deep Agents 创建、模型选择、middleware、subagents、HITL、prompt、状态后端和运行上下文装配。

**禁止：** 不保存产品业务数据，不实现模块 repository，不直接处理 HTTP 请求，不复制 Agent Server 的 threads、runs 或 checkpoints。

**依赖：** 可依赖 `app.agent.capabilities`、`app.modules`、`app.integrations` 和 `app.platform`。

**启用条件：** 已启用。只有影响智能体运行时编排和执行链路的代码才放在这里。

