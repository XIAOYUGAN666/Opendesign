# 目标 api-server 架构

状态：目标形态与已实现的 Phase 1/3 Workspace slice。<code>apps/backend/api-server</code> 已实现 Workspace、唯一 primary WorkspaceBinding、短期 FolderIntent、principal separation、snapshot/ChangeSet 与 Thread workspace-task/overlay contract；真实 PostgreSQL migration、并发提交和故障恢复成熟度以代码、configuration、[当前状态](../status.md)与新近测试为准。

最后复核：2026-09-24

## 职责

Knowledge 管理 slice 包含库顺序、文档元数据/启停、七类分块修订、批量逐项结果、完整预览和原件资格。API 继续拥有 PostgreSQL 版本、私有不可变资产及单个 Qdrant collection；Provider 准备不持文档长锁，最终短事务 CAS 发布。PDF 自动分段/合并原页映射，不设确认门。测试语料可按开发授权直接清理，不提供旧模型兼容分支；实际能力以[API 架构](../../apps/backend/api-server/docs/architecture.md)和[当前状态](../status.md)为准。

api-server 是独立的本地 FastAPI business API，拥有 OpenDesign business data、business rule、business database、authentication、authorization、admin、cache、rate limit 与 async business task。

它不代理 LangGraph stream、MCP tool call 或 Provider lifecycle；不拥有 Agent checkpoint、thread、run、interrupt/resume；不管理本地 Agent 或 Provider process。

## 已接受的 Workspace / Workspace aggregate

[ADR 0003](adr/0003-project-workspace-api-ownership.md) 与 [ADR 0005](adr/0005-use-workspace-snapshots-and-changesets.md) 已接受以下目标边界：

- 一个 Workspace 在 v1 恰好拥有一个 active primary WorkspaceBinding；canonical local root 只存在于 api-server 私有存储和内部 service。
- api-server 是 immutable WorkspaceSnapshot、以 Workspace/Thread/binding 为 key 的 WorkspaceTask/private overlay、Thread 内 WorkspaceRunLease、WorkspaceChangeSet、path conflict detection 与 recoverable apply journal 的唯一 owner。
- public API 只返回安全 display data；Tauri 的目录 intent 和 Agent Server 的 snapshot/changeset 协作只走受保护 internal contract。
- Agent Server 只持 `workspace_id`、binding version、lease/snapshot/changeset opaque id 与传输中的 bytes，不 import 本 workspace，也不直接写本机目录。
- LangGraph Thread 仍只拥有不可变 Workspace 引用以及自己的 message/checkpoint/interrupt；api-server 不复制 Agent state。

执行资源与数据隔离遵循 [ADR 0015](adr/0015-use-thread-scoped-execution-environments.md)：api-server 为每个 Workspace Thread 提供独立工作副本；E2B sandbox ID、文件、依赖和进程不写入 api-server public DTO，也不跨 Thread 共享。E2B 不可用不阻断纯回答；首次 workspace tool 才需要 sandbox。

Phase 2 的 Agent-facing contract 只接受 Workspace id 与预期的 binding version，并
返回 `workspaceStatus`、`bindingAvailability`、`workspaceBindingVersion` 和
`syncPolicyVersion` 等安全字段。该 contract 由 `agent-internal` principal 保护；
它不返回 canonical root、binding database id、folder intent、provider secret 或
sandbox data。Agent Server 使用它在 Thread create/retry 时验证不可变 Workspace
binding，api-server 不因此拥有 Thread migration 或 run admission。

## 已接受的 Knowledge aggregate

Knowledge 是 api-server 的 `modules/knowledge` 业务模块。PostgreSQL 拥有目录、文档修订、发布指针与任务回执，私有 artifact store 拥有原件和解析产物。Qdrant 使用共享 collection，以知识库、文档和修订标识定位点。[ADR 0011](adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md)

普通上传的解析、分块、嵌入及索引写入只处理目标文档。后台批量写入并回读目标修订的点，随后由 PostgreSQL 切换可见目录。目录变化时重建发布元数据，沿用同一修订已核验的写入回执。检索和词频统计使用同一组已发布修订。超限文本拆为有界检索片段，保留对完整规范条文、表格和页码的引用。[RAGFlow 批量索引实现](https://github.com/infiniflow/ragflow/blob/v0.24.0/rag/svr/task_executor.py#L3713) [Qdrant payload 分区](https://qdrant.tech/documentation/manage-data/multitenancy/)

开发库从旧物理索引升级时，在无并发摄取的窗口内让一个入库操作完成共享索引的首次发布。此次构建复用当前有效目录、已校验原件和解析产物。发布前，旧物理索引的检索由新运行时报告为暂不可用。共享索引发布后，普通上传继承已发布且保持有效的文档回执。旧物理索引不可回滚，清理由运维限定在已核定的开发 collection。

Desktop 只能通过 public typed API 呈现 catalog/job，并由 Tauri 的窄原生 picker 把路径直接提交给 internal intake；路径、provider credential、artifact locator 和 Qdrant client 不进入 WebView 或 Agent Server。当前同一 knowledge module 已实现窄 internal retrieval route，Agent Server 的 `knowledge-researcher` 只调用该 route，不能直连 Qdrant；旧 Neo4j 产品子代理不再作为回退。多文档质量基线、真实 Agent/Tauri 问答与 release-ready 仍须独立验收，当前没有 reranker。

这些是 Phase 0B 接受的目标决策。Phase 1/3 已将 Workspace、唯一 primary WorkspaceBinding、短期 WorkspaceFolderIntent、snapshot、Thread task/overlay、Thread 内 lease、ChangeSet 与 apply journal 接入 api-server；该实现仍需通过真实 PostgreSQL migration、并发提交及 crash recovery gate。admin、cache、rate limit 与通用业务 task queue 仍属后续目标。

## 独立项目边界

```text
apps/backend/api-server/
├── pyproject.toml
├── uv.lock
├── Dockerfile
├── alembic.ini
├── .env.example
├── migrations/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
├── scripts/
├── src/
│   ├── interfaces/
│   ├── infrastructure/
│   └── modules/
└── tests/
    ├── conftest.py
    ├── unit/
    │   ├── infrastructure/
    │   └── modules/
    └── integration/
```

configuration、dependency、migration、script、environment 与 test 全部留在该 workspace 内，不提升到 <code>apps/backend</code>。不得与 Agent Server 或 Provider 共享 Python package、lock、<code>.venv</code>、database 或 environment file。Python 使用仓库政策版本 3.12.10，并由 uv 管理。

Dockerfile 使用 multi-stage build，至少区分 dependency export、base environment、development/production runtime 与 migration task。

## 三层架构

依赖方向固定为：

```text
interfaces -> modules -> infrastructure
```

- interfaces 负责 FastAPI app、lifespan、HTTP、admin、route aggregation 和 middleware composition，不承载 business logic。
- modules 以 business capability 为 vertical slice，拥有 model/schema/CRUD/service/route。
- infrastructure 提供 database、configuration、authentication、cache、rate limit、task queue、security 与 logging，不了解具体 business module。
- modules 可依赖 infrastructure 和受限的 modules/common；module 之间不得直接 import。

## interfaces

- <code>src/interfaces/main.py</code> 是 FastAPI application entry；<code>infrastructure/app_factory.py</code> 提供 Windows Psycopg 所需的 Uvicorn Selector event-loop factory，避免 child 使用 Proactor loop。
- <code>src/interfaces/api/**init**.py</code> 挂载 <code>/api</code>。
- <code>src/interfaces/api/v1/**init**.py</code> 挂载 <code>/v1</code> 并聚合各 module router；只有 aggregator 知道所有 business router。
- <code>src/interfaces/admin/</code> 负责 SQLAdmin，包括 initialize.py、auth.py、mixins.py 与 views/；admin authentication/view 不混入 business module。

## infrastructure

默认核心组合是 FastAPI、Pydantic、Pydantic Settings、SQLAlchemy、Alembic、PostgreSQL、FastCRUD、crudauth、SQLAdmin、Redis/Memcached、Taskiq、Docker、uv、Ruff、mypy、pytest 与 Testcontainers。替换或删除其中结构性组成需要正式架构决策；实现时仍须核实各 library 的当前兼容版本和官方 API。Phase 1 已由 [ADR 0008](adr/0008-use-operator-managed-postgresql-for-phase-1.md) 记录一项受限例外：开发和 integration verification 使用 operator-managed local PostgreSQL 18 的独立临时 database，不使用 Testcontainers。

- <code>infrastructure/app_factory.py</code> 构建 FastAPI app。
- <code>infrastructure/middleware.py</code> 组装 CORS、GZip、cache 与 security header 等通用 middleware。
- <code>infrastructure/config/</code> 以 Pydantic Settings 从 .env 加载 configuration，按 DatabaseSettings、CacheSettings、AuthSettings 等关注点分组，并由 cached <code>get_settings()</code> 提供 Settings。
- <code>infrastructure/database/</code> 拥有 SQLAlchemy engine、session、Base model 与 database dependency。
- <code>infrastructure/auth/</code> 拥有 crudauth composition root、OAuth、current/optional/superuser dependency、authentication route 与 HTTP exception；authentication 是结构性 infrastructure，不放 modules/auth。
- <code>infrastructure/cache/</code> 提供 Redis/Memcached backend 与 decorator。
- <code>infrastructure/rate_limit/</code> 提供 tier-based middleware 与 backend。
- <code>infrastructure/taskiq/</code> 提供 broker、worker entry point 与 task registry。
- <code>infrastructure/security/</code> 执行 production security validation。
- <code>infrastructure/logging/</code> 集中 logging configuration。

默认 database 是 PostgreSQL；integration test 使用真实 PostgreSQL。除非已有更具体 ADR，默认路径是 Testcontainers；Phase 1 依 ADR 0008 使用同一 local PostgreSQL instance 上的 disposable database。SQLite 不是默认替代品，除非有正式 ADR。

## modules vertical slice

每个 business capability 使用 <code>src/modules/&lt;feature&gt;/</code>：

```text
src/modules/<feature>/
├── models.py
├── schemas.py
├── crud.py
├── service.py
├── routes.py
└── enums.py
```

- models.py：SQLAlchemy ORM table model。
- schemas.py：Pydantic request/response model。
- crud.py：FastCRUD instance。
- service.py：协调 CRUD 并实现 business rule。
- routes.py：APIRouter。
- enums.py：按需定义 StrEnum。

不建立全局 models/、schemas/、crud/、services/、routes/ 来拆散同一 feature。<code>modules/common/</code> 仅保存跨 module 稳定共享的 constant、domain exception、schema 与 pure utility；不得放 business service、database session、authentication flow 或任意 implementation detail。

标准 data flow：

```text
HTTP request
  -> interfaces/api/v1
  -> modules/<feature>/routes.py
  -> service.py
  -> crud.py (FastCRUD)
  -> infrastructure/database/session.py
  -> PostgreSQL
```

response 反向通过 Pydantic schema。

## Dependency injection、configuration 与 error

- FastAPI Depends 用于 database session、current user、superuser、optional user、Principal 与 module service factory。
- module route 经 <code>get_&lt;feature&gt;_service()</code> 获取 service，不在 route 内临时创建 client/database/auth mechanism。
- 所有 environment configuration 集中到 Settings composition。
- domain exception 放 <code>modules/common/exceptions.py</code>。
- HTTP-shaped authentication exception 放 infrastructure/auth/http_exceptions.py 或对应 infrastructure。
- 统一 error handler 将 domain exception 转为 HTTP response，且不得暴露 secret、database detail 或 unsafe local context。
- authentication、authorization、resource ownership、rate limit、cache、task 与 admin 都通过 infrastructure 入口接入。

## Migration 与初始化 script

- migrations/env.py 加载全部 ORM model。
- schema change 使用 <code>uv run alembic revision --autogenerate -m "..."</code> 生成并人工审阅。
- 使用 <code>uv run alembic upgrade head</code> 应用。
- scripts/ 至少包含 create_first_superuser.py、create_first_tier.py、create_tables.py 与 setup_initial_data.py。
- 每个 script 可独立运行，也可由统一 initialization entry 组合。

## Test

- tests/conftest.py 统一提供同一 operator-managed PostgreSQL instance 中、唯一命名且可删除的临时 database、FastAPI client 与 generated local principals；不迁移或写入正式 <code>opendesign</code> database。
- tests/unit/ 不依赖 external service 或 Docker。
- tests/integration/ 使用真实 PostgreSQL 验证跨层协作、migration、authentication/authorization 与 failure。
- 目标验证命令：

```powershell
uv run pytest tests/unit
uv run pytest tests/integration
uv run pytest
uv run alembic upgrade head
```

## 新增 module 顺序

1. 创建 <code>src/modules/&lt;feature&gt;/</code>。
2. 定义 models。
3. 定义 schemas。
4. 创建 FastCRUD crud.py。
5. 实现 service。
6. 暴露 routes。
7. 在 interfaces/api/v1/**init**.py 聚合 router。
8. 生成并人工审阅 Alembic migration。
9. 补齐 unit/integration test。

## 后续扩展的触发条件

扩展 snapshot、lease、changeset、admin、cache、rate limit、task 或 production delivery 前必须：

1. 重新核实 product need 和 business data boundary。
2. 阅读本文与[目标架构](target-architecture.md)。
3. 根据当时官方文档核实 dependency compatibility，不凭旧版本记忆实现。
4. 阅读 <code>apps/backend/api-server/AGENTS.md</code> 并保持独立 lock/environment/database boundary。
5. 在[当前状态](../status.md)只把有真实 code、configuration 和 executable verification 的能力从“未实现”移出。
