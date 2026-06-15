# Knowledge

**职责：** 知识源管理、文档索引、检索、RAG runtime 和知识工具。

**禁止：** 不保存会话设置，不实现通用附件上传，不包含智能体 coordinator。

**依赖：** 只能依赖 `app.integrations` 和 `app.platform`；对外通过 service 或 tools 暴露能力。

**启用条件：** 已启用。新增知识提供商适配器放入 `app.integrations`。
