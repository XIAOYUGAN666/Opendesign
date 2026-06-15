# RFEM MCP Server

**职责：** 面向 Dlubal RFEM 的 MCP Server 实现，提供 tools、resources、prompts、鉴权、限流、会话和响应封装。

**禁止：** 不保存 OpenDesign 租户业务数据，不实现产品连接器目录，不复制智能体运行状态。

**依赖：** 可依赖本目录下的 `rfem`、`tools`、`resources`、`prompts`、`security` 以及必要的基础设施库。

**启用条件：** 需要让智能体通过 MCP 调用 RFEM 建模、分析、脚本和 schema 能力时启用。

