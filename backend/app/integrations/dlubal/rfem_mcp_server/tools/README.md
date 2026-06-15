# RFEM MCP Tools

**职责：** RFEM MCP Server 暴露的工具处理器，包括生命周期、建模、对象、分析、schema 和脚本执行工具。

**禁止：** 不放 Deep Agents 工具选择策略，不保存产品业务数据，不直接处理 OpenDesign HTTP 请求。

**依赖：** 可依赖 `rfem` 底层适配、`resources`、`security` 和 MCP Server 内部配置。

**启用条件：** 需要新增一个可被 MCP 客户端调用的 RFEM 操作时，在这里添加对应 tool handler。

