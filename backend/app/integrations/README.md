# External Integrations

**职责：** 外部系统、SDK、协议、MCP Server、桌面程序和第三方 API 的适配实现。

**禁止：** 不放用户可配置的产品功能，不保存租户业务数据，不实现智能体工具选择策略。

**依赖：** 可依赖 `app.platform` 和第三方库。不能依赖 `app.api`；需要产品配置时由 `app.modules` 调用这里。

**启用条件：** 对接新的外部系统、协议或 SDK 时新增子目录；产品侧启用、权限和配置管理放到 `app.modules`。

