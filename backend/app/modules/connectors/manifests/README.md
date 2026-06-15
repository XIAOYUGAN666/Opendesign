# Connector Manifests

**职责：** 内置连接器 manifest 文件，声明连接器名称、能力、配置字段、默认 profiles 和发现规则。

**禁止：** 不放密钥，不保存用户或工作区配置，不实现运行时代码。

**依赖：** 只存放静态声明文件；解析和校验逻辑放在 `app.modules.connectors`。

**启用条件：** 新增一个内置连接器类型时添加对应 manifest。

