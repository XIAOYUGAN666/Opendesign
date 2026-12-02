# Python 后端范围说明

本目录统一维护 Python 3.12.10、uv manifest、依赖锁、环境和测试。FastAPI 业务 API 与 LangGraph Agent Server 各自启动，分别加载 `.env.api` 与 `.env.agent`。各自的生命周期、配置、状态与权限保持独立。Connector 继续独立维护依赖、环境和测试。

- `src/interfaces/api/` 组装 FastAPI、业务路由和生命周期。业务规则位于 `src/modules/`，数据库 session 与配置位于 `src/infrastructure/`。业务事务使用 PostgreSQL。测试使用唯一临时数据库，普通启动只检查 schema readiness。
- Workspace 模块拥有本机路径、绑定、snapshot、lease、overlay 和 ChangeSet。普通响应只发送安全摘要。完整路径只允许经 Tauri 专用 `workspace-display` 与 `get_workspace_display` 展示。
- Knowledge 模块拥有业务记录、不可变资产、发布与 Qdrant 写入。知识研究员按已发布范围使用官方 Qdrant SDK 只读查询。附件原件、引用和提取属于附件业务模块。
- `src/interfaces/langgraph/` 管理官方 Auth、LangGraph HTTP 扩展与 Agent 生命周期。`src/agent/` 拥有图、Run scope、模型、子智能体、插件、工具和审批。LangGraph 运行时负责 Thread、checkpoint 与 Store。`src/agent/graphs/` 保留唯一参数组装点，使用官方框架扩展点。
- Agent 调用业务能力走受保护的 typed HTTP，保持 scoped principal。禁止共享数据库连接、私有路径、token 与其他运行状态。MCP 保留签名声明及标准协议，每个插件保持独立的发行物和工具 schema。
- Tauri 启动两个 loopback 进程并管理 readiness 与退出。业务 API 的 Windows Selector loop 与 Agent 的 stdio 运行条件分别验证。错误、日志和契约只暴露安全信息。
- `skills/` 和 `memories/` 是只读 Agent 指令资源。配置及本机状态均留在 Git 忽略路径中。修改 memories 前读 [资源规则](memories/AGENTS.md)。
- 在后端根运行 `uv lock --check`、`uv run --frozen python -m pytest -q`、业务范围的 Ruff/mypy 和相关集成测试。真实 Provider、Qdrant、Windows MXC、Connector 与 Windows WebView 的证据单独记录。详见[验证](../../docs/development/testing.md)。

入口与归属见 [后端文档](docs/README.md)。
