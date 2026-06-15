# Database Infrastructure

**职责：** 数据库连接、事务基础设施和 LangGraph 本地开发持久化适配。

**禁止：** 不定义产品业务表和 repository，不把 Agent Server 原生资源复制到 OpenDesign 数据库。

**依赖：** 只能依赖 Python 和第三方基础设施库。

**启用条件：** 已启用 SQLite 本地持久化；生产数据库适配器在此扩展。
