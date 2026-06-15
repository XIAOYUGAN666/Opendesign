# Connector Adapters

**职责：** 产品连接器层的适配器接口和实现，将 manifest、profile、密钥引用和运行配置转换为可连接的运行时描述。

**禁止：** 不实现第三方 SDK 底层协议，不保存连接器数据库记录，不放智能体工具编排策略。

**依赖：** 可依赖 `app.integrations` 和 `app.platform`。由 `app.modules.connectors` 的 service 调用。

**启用条件：** 某类连接器需要从产品配置转换为运行时连接信息时添加适配器。

