# Agent Tooling

**职责：** 智能体可调用 LangChain tools 的注册、描述、分组和风险元数据归类。

**禁止：** 不构造具体产品工具，不实现 HTTP 接口，不读取产品 repository，不封装第三方 SDK 或 MCP client 协议细节。

**依赖：** 只依赖 `app.integrations` 中的通用协议命名/类型辅助和 LangChain tool 类型。产品模块应先在 `modules/<feature>/agent/` 中构造工具，再把工具列表传入这里注册。

**启用条件：** 已启用。新增 agent tool 时先在所属产品模块或外部集成中构造工具，这里只负责让 coordinator 能统一识别、分组和应用风险策略。
