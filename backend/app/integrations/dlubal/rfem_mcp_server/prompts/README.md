# RFEM MCP Prompts

**职责：** RFEM MCP Server 暴露给客户端的 prompt 和工作流模板，描述可复用的 RFEM 操作流程。

**禁止：** 不放 OpenDesign 全局系统提示词，不放 Deep Agents 内置 `backend/skills` 内容，不实现工具执行逻辑。

**依赖：** 只能依赖 RFEM MCP Server 内部类型和基础库。

**启用条件：** 当某个 RFEM 操作流程需要作为 MCP prompt 暴露给客户端时添加。

