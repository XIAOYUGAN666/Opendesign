# Python 后端

FastAPI 业务 API 与 LangGraph Agent Server 共享后端源码树、依赖锁和 Python 环境，各自运行并保有状态所有权。

- [业务 API](api.md)管理 Workspace、知识库、附件和 PostgreSQL。
- [Agent Server](agent.md)管理图、模型、Thread、Run、子智能体和插件。
- [图参数装配](../src/agent/graphs/README.md)描述 Deep Agents 的唯一参数组装点。
- [开发环境](../../../docs/development/setup.md)包含安装、启动、配置和状态切换。
- [测试](../../../docs/development/testing.md)包含各运行边界的验收方法。
