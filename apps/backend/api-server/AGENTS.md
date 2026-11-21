# api-server 范围说明

本目录是独立的本地 Business API deployable unit。它拥有 Workspace 与 WorkspaceBinding 的数据库事务和业务约束，并为 Agent Server 提供受保护的 runtime-binding 与 Workspace sync route；knowledge 是同一 api-server 中与 `modules/workspaces` 并列的业务模块，不是新的 deployable unit。当前 knowledge 实现状态仍以代码、configuration、tests 与 `docs/status.md` 为准。

## 硬边界

- 本项目单独维护 Python 3.12.10、`pyproject.toml`、`uv.lock`、`.venv`、environment、PostgreSQL database、migration 与 tests；不 import Agent Server 或 MCP Provider package，也不与它们共享 runtime 或 lock。
- 依赖方向固定为 `interfaces -> modules -> infrastructure`。HTTP route 保持薄；Workspace service 是 transaction、binding、intent、relink 与 archive invariant 的唯一 owner。
- PostgreSQL 是唯一关系型、事务型 business database；Qdrant 只作为 knowledge module 的 retrieval/vector store，原件和完整解析产物只属于 artifact store。integration test 仍必须使用真实 PostgreSQL，不增加 SQLite 或 in-memory production fallback。开发使用 operator-managed local PostgreSQL 18；integration test 在同一实例上创建并删除唯一命名的空临时 database，绝不迁移或写入 `opendesign`。
- api-server 拥有 Qdrant 写入、删除和 PostgreSQL 发布。知识检索重构时，Agent Server 内的知识子智能体检索实现拥有 SDK 读端，并应用 Business API 提供的已发布范围；旧查询入口在切换时退役。Qdrant 读写按知识库和相应版本处理，Tauri 和 Frontend 不持有 Qdrant client 或 credential。
- Knowledge 的确定性 E2E 使用 fake provider、真实 disposable PostgreSQL、pytest 临时 artifact root 与 task-owned vector-store double；live provider/Qdrant gate 必须显式 opt-in，使用无敏感合成数据并只删除随机 test collection/database。两类证据不得互相替代。
- public principal 仅可访问 public Workspace API；Tauri internal principal 用于 internal folder-intent 与 workspace-display API；Agent internal principal 用于 Agent binding/sync contract。三个 token 由 Tauri 每次 app lifetime 生成，不落盘、不进日志；internal token 不进入 WebView、IPC DTO、OpenAPI 或 error。
- UI 称“项目”，业务代码称 Workspace。`is_listed` 仅控制目录列表可见性，不参与运行授权或修改 binding。完整路径只允许由 `workspace-display` 返回给 Tauri，再经展示 IPC 提供当前 UI；普通 public API 继续只返回安全路径摘要。
- canonical root、root key、selected raw path、token、database URL、child command/environment 不得进入 public response、OpenAPI、event、log、exception 或 snapshot。公开 workspace 展示仅使用安全 display data。
- Tauri 负责 api-server lifecycle 和 native picker。api-server 不拥有 Tauri state；Agent Server 不读取 Workspace 私有持久化文件或原始路径，只能在 Tauri 成功启动后取得经过验证的 API URL。

## 验证

从本目录运行：

```powershell
uv run --frozen pytest tests/unit -q
uv run --frozen pytest tests/integration -q
uv run --frozen pytest -q
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
uv lock --check
```

涉及迁移和真实生命周期时，先由 operator 确认 PostgreSQL 18 容器已启动、在项目本地 `.env` 配置 `DATABASE_URL`，执行 `uv run --frozen alembic upgrade head`，并运行计划指定的 Tauri owned-child smoke。集成测试前只在 shell 设置 `API_SERVER_TEST_ADMIN_URL`，不把它写入 `.env`。不得将生产安装、真实 WebView picker 或任何未执行的命令描述为已验证能力。
