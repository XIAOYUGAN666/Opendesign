# Dlubal Integration

**职责：** Dlubal / RFEM 相关外部系统适配，包括 RFEM MCP Server、RFEM 会话、对象编码、schema 解析和工具实现。

**禁止：** 不放 OpenDesign 产品侧连接器配置，不保存租户安装关系，不实现用户界面或智能体编排策略。

**依赖：** 可依赖 `app.platform` 和 Dlubal/RFEM 相关第三方库。产品侧通过 `app.modules.connectors` 管理配置后再调用这里。

**启用条件：** 对接 Dlubal/RFEM 能力时使用。其他结构、仿真或设计软件应在 `app.integrations` 下建立独立子目录。

