# 目标 api-server 架构

状态：已接受的目标形态；<code>apps/backend/api-server</code> 当前尚未实现。

最后复核：2026-08-28

## 职责

api-server 是独立的本地 FastAPI business API，拥有 OpenDesign business data、business rule、business database、authentication、authorization、admin、cache、rate limit 与 async business task。

它不代理 LangGraph stream、MCP tool call 或 Provider lifecycle；不拥有 Agent checkpoint、thread、run、interrupt/resume；不管理本地 Agent 或 Provider process。

## 独立项目边界

~~~text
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
~~~

configuration、dependency、migration、script、environment 与 test 全部留在该 project 内，不提升到 <code>apps/backend</code>。不得与 Agent Server 或 Provider 共享 Python package、lock、<code>.venv</code>、database 或 environment file。Python 使用仓库政策版本 3.12.10，并由 uv 管理。

Dockerfile 使用 multi-stage build，至少区分 dependency export、base environment、development/production runtime 与 migration task。

## 三层架构

依赖方向固定为：

~~~text
interfaces -> modules -> infrastructure
~~~

- interfaces 负责 FastAPI app、lifespan、HTTP、admin、route aggregation 和 middleware composition，不承载 business logic。
- modules 以 business capability 为 vertical slice，拥有 model/schema/CRUD/service/route。
- infrastructure 提供 database、configuration、authentication、cache、rate limit、task queue、security 与 logging，不了解具体 business module。
- modules 可依赖 infrastructure 和受限的 modules/common；module 之间不得直接 import。

## interfaces

- <code>src/interfaces/main.py</code> 是 FastAPI application entry，负责 app instance、lifespan 与 top-level middleware。
- <code>src/interfaces/api/__init__.py</code> 挂载 <code>/api</code>。
- <code>src/interfaces/api/v1/__init__.py</code> 挂载 <code>/v1</code> 并聚合各 module router；只有 aggregator 知道所有 business router。
- <code>src/interfaces/admin/</code> 负责 SQLAdmin，包括 initialize.py、auth.py、mixins.py 与 views/；admin authentication/view 不混入 business module。

## infrastructure

默认核心组合是 FastAPI、Pydantic、Pydantic Settings、SQLAlchemy、Alembic、PostgreSQL、FastCRUD、crudauth、SQLAdmin、Redis/Memcached、Taskiq、Docker、uv、Ruff、mypy、pytest 与 Testcontainers。替换或删除其中结构性组成需要正式架构决策；实现时仍须核实各 library 的当前兼容版本和官方 API。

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

默认 database 是 PostgreSQL；integration test 使用 Testcontainers 启动真实 PostgreSQL。SQLite 不是默认替代品，除非有正式 ADR。

## modules vertical slice

每个 business capability 使用 <code>src/modules/&lt;feature&gt;/</code>：

~~~text
src/modules/<feature>/
├── models.py
├── schemas.py
├── crud.py
├── service.py
├── routes.py
└── enums.py
~~~

- models.py：SQLAlchemy ORM table model。
- schemas.py：Pydantic request/response model。
- crud.py：FastCRUD instance。
- service.py：协调 CRUD 并实现 business rule。
- routes.py：APIRouter。
- enums.py：按需定义 StrEnum。

不建立全局 models/、schemas/、crud/、services/、routes/ 来拆散同一 feature。<code>modules/common/</code> 仅保存跨 module 稳定共享的 constant、domain exception、schema 与 pure utility；不得放 business service、database session、authentication flow 或任意 implementation detail。

标准 data flow：

~~~text
HTTP request
  -> interfaces/api/v1
  -> modules/<feature>/routes.py
  -> service.py
  -> crud.py (FastCRUD)
  -> infrastructure/database/session.py
  -> PostgreSQL
~~~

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

- tests/conftest.py 统一提供 Postgres Testcontainer、database session、FastAPI client、authentication 与 mock fixture。
- tests/unit/ 不依赖 external service 或 Docker。
- tests/integration/ 使用真实 PostgreSQL 验证跨层协作、migration、authentication/authorization 与 failure。
- 目标验证命令：

~~~powershell
uv run pytest tests/unit
uv run pytest tests/integration
uv run pytest
uv run alembic upgrade head
~~~

## 新增 module 顺序

1. 创建 <code>src/modules/&lt;feature&gt;/</code>。
2. 定义 models。
3. 定义 schemas。
4. 创建 FastCRUD crud.py。
5. 实现 service。
6. 暴露 routes。
7. 在 interfaces/api/v1/__init__.py 聚合 router。
8. 生成并人工审阅 Alembic migration。
9. 补齐 unit/integration test。

## 开始实现时的触发条件

创建 api-server 代码前必须：

1. 重新核实 product need 和 business data boundary。
2. 阅读本文与[目标架构](target-architecture.md)。
3. 根据当时官方文档核实 dependency compatibility，不凭旧版本记忆实现。
4. 创建 <code>apps/backend/api-server/AGENTS.md</code>，把本文中的 active hard rule 下沉到最近作用域。
5. 在[当前状态](../status.md)继续标为未实现，直到真实 code、configuration 和 executable verification 存在。
