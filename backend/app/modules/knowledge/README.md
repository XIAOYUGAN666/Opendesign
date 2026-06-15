# Knowledge

**职责：** 文件、目录、网址来源管理，文档解析、混合检索、引用生成和知识子智能体工具。

**禁止：** 不保存会话设置，不实现通用附件上传，不包含智能体 coordinator。

**分层：** `api / storage / ingestion / indexing / retrieval / agent`，对外通过 API、service 或 tools 暴露能力。

**启用条件：** 已启用。新增知识提供商适配器放入 `app.integrations`。
