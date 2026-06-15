# RFEM Adapter Core

**职责：** RFEM 底层适配能力，包括会话管理、模型锁、对象编码、schema 解析和 RFEM API 调用边界。

**禁止：** 不定义 MCP tool handler，不放 OpenDesign 产品配置，不实现智能体 prompt 或业务用例。

**依赖：** 可依赖 Dlubal/RFEM SDK、Python 标准库和本 MCP Server 的基础类型。

**启用条件：** 需要新增或调整 RFEM 底层 API 访问、对象转换或会话控制时修改这里。

