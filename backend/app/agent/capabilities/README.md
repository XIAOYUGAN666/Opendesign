# Agent Capabilities

**职责：** 智能体可用能力的目录、策略、工具工厂和 MCP 工具接入，将产品配置转换为运行时可用的 LangChain tools。

**禁止：** 不放具体业务模块的 repository，不实现 HTTP 接口，不把第三方 SDK 的底层协议细节写在这里。

**依赖：** 可依赖 `app.modules`、`app.integrations` 和 `app.platform`；由 `app.agent.coordinator` 在创建智能体时装配。

**启用条件：** 已启用。新增工具能力时先判断是否已有产品模块或外部适配器，这里只负责暴露给智能体使用。

