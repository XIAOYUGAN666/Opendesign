# Connectors

**职责：** MCP 连接器 manifest、profiles、密钥引用、发现结果、线程连接配置和运行状态。

**禁止：** 不放第三方 SDK 的业务适配实现，不实现智能体工具选择策略，不复制 Agent Server run 状态。

**依赖：** 只能依赖 `app.integrations` 和 `app.platform`；agent 层负责按运行上下文装配工具。

**启用条件：** 已启用。新的外部协议适配优先放入 `app.integrations`，本模块只管理产品配置。
