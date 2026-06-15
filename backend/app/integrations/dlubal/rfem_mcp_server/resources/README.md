# RFEM MCP Resources

**职责：** RFEM MCP Server 暴露的只读资源，包括模型状态、schema 信息和服务状态。

**禁止：** 不执行写操作，不放工具调用逻辑，不保存 OpenDesign 产品数据。

**依赖：** 可依赖 RFEM 会话、schema 解析和 MCP Server 内部基础类型。

**启用条件：** 当客户端需要读取 RFEM 状态、能力描述或 schema 数据时添加资源。

