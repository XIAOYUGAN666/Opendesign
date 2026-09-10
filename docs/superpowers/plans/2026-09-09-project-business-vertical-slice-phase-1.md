# Project Business Vertical Slice Phase 1 Implementation Plan

> **For Codex:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to execute this plan task-by-task in the current session and current branch. The user explicitly requires no subagents and no worktree. Do not stage, commit, merge, or push unless the user separately authorizes those Git mutations; every task still contains a proposed commit checkpoint so the intended review boundary is explicit.

**Goal:** 建立独立 `apps/backend/api-server`，在真实 PostgreSQL 上拥有 Project、唯一 primary WorkspaceBinding 与短期 WorkspaceFolderIntent，并由 Tauri 启动、探测和清理该本机服务；完成 managed / linked create、catalog/detail、rename/sort/archive、relink，以及“原始目录路径永不进入 WebView”的端到端边界。

**Architecture:** api-server 是新的独立 deployable unit，保持 `interfaces -> modules -> infrastructure` 依赖方向；Project aggregate 的公开 HTTP contract 只返回安全 display data，Tauri 通过独立内部身份提交 native picker 产生的路径。Tauri 仍只是本机 lifecycle、typed IPC 与 picker owner，不保存 Project business data；Agent Server 在本阶段只接收已验证的 api-server loopback URL，不读取 Workspace、Project 或文件。Phase 1 使用 Tauri 每次应用进程启动时生成的两个内存 bearer principal，分别限制 WebView public Project API 与 Tauri internal intent API；token 不落盘、不进日志，internal token 不序列化到 IPC。

**Tech Stack:** Python 3.12.10、uv 0.12.10、FastAPI 0.141.1、Pydantic 2.13.5、Pydantic Settings 2.15.0、SQLAlchemy 2.0.52 async、psycopg 3.3.5、Alembic 1.19.2、FastCRUD 0.22.3、operator-managed PostgreSQL 18.6、pytest 9.1.1、pytest-asyncio 1.4.0、Ruff 0.16.6、mypy 2.3.1、Tauri 2、Tokio、Reqwest、tauri-plugin-dialog、Rust 2021、PowerShell。

**Spec:** [Project / Workspace / Sandbox / Approval Spec](../specs/2026-09-07-project-workspace-sandbox-approval-design.md)

**Preconditions:** [Phase 0 Compatibility Plan](2026-09-08-project-workspace-sandbox-approval-phase-0-compatibility.md) and [Phase 0B Compatibility Closure](2026-09-09-project-workspace-sandbox-approval-phase-0b-compatibility-closure.md) are complete with all ten gates at PASS; ADR 0003–0006 are accepted.

## Approved execution amendment — 2026-09-09

The operator approved their existing local PostgreSQL 18.6 container and `opendesign` database as the Phase 1 development database. This amendment supersedes the plan's PostgreSQL 17.6 Compose/Testcontainers references:

- development migration targets `opendesign` through an ignored local `.env`; no credential is committed or injected by Tauri;
- integration tests use a shell-only maintenance URL on the same PostgreSQL instance to create/drop a unique empty `api_server_test_<UUID>` database; they must reject `opendesign` as a test target;
- the project Compose PostgreSQL and Testcontainers dependency are removed because Testcontainers' Windows Docker Desktop readiness probe blocks despite a ready database;
- PostgreSQL provisioning, backup and restore remain operator-owned and out of Phase 1; [ADR 0008](../../architecture/adr/0008-use-operator-managed-postgresql-for-phase-1.md) records this deviation.

**Official implementation references checked on 2026-09-09:**

- [FastAPI bigger applications](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/)
- [FastAPI HTTP bearer security](https://fastapi.tiangolo.com/reference/security/)
- [SQLAlchemy asyncio](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)
- [SQLAlchemy constraints and circular foreign keys](https://docs.sqlalchemy.org/en/20/core/constraints.html)
- [Alembic autogenerate](https://alembic.sqlalchemy.org/en/latest/autogenerate.html)
- [Testcontainers PostgreSQL module](https://testcontainers-python.readthedocs.io/en/latest/modules/postgres/README.html)
- [uv Docker integration](https://docs.astral.sh/uv/guides/integration/docker/)
- [Tauri commands](https://v2.tauri.app/develop/calling-rust/)
- [Tauri permissions](https://v2.tauri.app/security/permissions/)
- [Tauri dialog plugin](https://v2.tauri.app/plugin/dialog/)

## Planning Status

**Executed on 2026-09-09; see Execution Outcome.** Phase 1 API/Tauri boundary is implemented and verified. Project UX、Thread `project_id` metadata、snapshot/lease/changeset、E2B production access、permission profile 与 Approval Card 仍不在本 phase 内。

## Phase Boundary

### Included in Phase 1

- 独立 api-server project、最近作用域说明、lock、environment、migration、unit/integration test。
- PostgreSQL-backed Project、WorkspaceBinding、WorkspaceFolderIntent。
- public Project catalog/detail/create/update/relink API。
- internal folder-intent API 与独立 Tauri principal。
- managed root allocation、linked root canonical identity、intent expiry/single-use、duplicate-root conflict。
- Tauri api-server start/readiness/retry/status/exit cleanup。
- Tauri native folder picker、raw path 内部提交、安全 intent DTO。
- Agent Server child process 的 `API_SERVER_URL` 注入；不注入 token，不消费该 URL。
- current/target architecture、setup、testing、status 与 Spec execution record 更新。

### Explicitly excluded

- Phase 2：ProjectPreflightBar、Project picker UI、Create Project dialog、Project sidebar tree、first-send gate、Thread `project_id` metadata、legacy-default migration。
- Phase 3：WorkspaceSnapshot、WorkspaceRunLease、WorkspaceChangeSet、apply journal、E2B production composition、Agent file/shell access。
- Phase 4–6：application-global permission profile、new approval policy/grants、network generation rotation、Approval Card。
- api-server user accounts、organization RBAC、SQLAdmin UI、Redis/cache/rate limit、Taskiq worker。它们保留为 target architecture，不创建空壳或未使用 dependency；需要这些能力的后续 phase 再按当时官方兼容行接入。
- production installer 中 PostgreSQL 的安装、升级、备份和恢复。Phase 1 只证明 operator-managed PostgreSQL 18 local development/integration 路径，不把 Docker 当作 Windows linked-workspace runtime。
- api-server container 对任意 Windows linked directory 的访问。Desktop runtime 中 api-server 仍是本机 Python child；Dockerfile 只验证可重复构建与 migration target。

## Phase 1 Decisions to Record

1. **Scoped local principals.** Tauri 每次 application process lifetime 生成 `public` 与 `tauri-internal` 两个 256-bit random bearer token。public token 只授权 `/api/v1/projects/**`；internal token 只授权 `/api/internal/v1/workspace-folder-intents`。二者不持久化，重启即轮换；只有 public token 随 `ApiServerConnection` 进入 main WebView，internal token 保持 Rust-private。
2. **No implicit database provisioning.** Tauri 不启动 Docker/PostgreSQL、不读取 `DATABASE_URL`、不运行 Alembic。api-server lifespan 在接受请求前验证 database 可连接且 schema 位于 Alembic head；失败时 child 退出，Tauri 返回 safe lifecycle category。开发者显式启动 project-local PostgreSQL 并执行 migration。
3. **No top-level runtime supervisor.** `lib.rs` 只做最小顺序组合：先等待 api-server start 的确定结果，再启动现有 Agent Server；api-server 失败时 Agent Server 仍启动，但没有 `API_SERVER_URL`。两个 lifecycle 独立 retry、state、event 和 cleanup。
4. **Share only low-level host primitives.** 把现有 Windows process-tree guard 与 loopback port reservation 提升为两个职责明确的 Tauri-private primitive；不抽象通用 lifecycle framework，不建立 `services/` 或 runtime supervisor。
5. **One current binding plus history.** `projects.primary_workspace_binding_id` 指向当前 binding；relink 在一个 database transaction 中把旧 binding 标记 `revoked`、插入 `binding_version + 1` 的新 binding并切换指针。partial unique indexes 保证一个 Project 最多一个 non-revoked primary root、一个 canonical root 最多绑定到一个未释放 Project。
6. **Safe display is deliberately minimal.** public response 的 `displayPath` 使用 `…/{folderName}` 形态；绝不返回 drive、parent segments、UNC host、canonical root 或 managed data directory。duplicate-root conflict 只允许返回 existing `projectId`。

Decision 1–4 should be recorded in a focused ADR before runtime implementation because they define the local authentication and lifecycle boundary left open by ADR 0003.

## Global Constraints

- 每个 task 开始前从仓库根运行 `git status --short` 与 `git diff --cached --name-only`。所有既有 tracked/untracked changes 都属于用户；只修改当前 task 列出的文件，不清理、不格式化、不 stage 它们。
- 执行前重新阅读 root `AGENTS.md`、受影响 scope 的最近 `AGENTS.md`、current/target architecture 和 owning source/test。Task 1 必须先创建 `apps/backend/api-server/AGENTS.md`，此后 api-server task 同时遵循它。
- api-server、Agent Server 和 Provider 不共享 Python package、lock、`.venv`、database、environment 或 runtime import。所有 api-server command 从 `apps/backend/api-server` 运行。
- PostgreSQL 是唯一 Phase 1 database。unit test 不依赖 database；integration test 使用真实 PostgreSQL/Testcontainers。不得加 SQLite fallback、in-memory production repository 或 mock-backed success path。
- public/internal schema 都从 Pydantic typed source 生成；不维护第二份 JSON schema。路由薄、service 拥有事务和 invariant、CRUD 不承载跨步骤 business rule。
- `canonical_root_private`、canonical root key、selected raw path、token、database URL 和 child command/environment 不进入 public API、IPC error、OpenAPI、event、log 或 test snapshot。
- Tauri 只启动固定 `uv run uvicorn src.interfaces.main:app`，固定 audited cwd、loopback host 和 allocated port。Frontend 不获得通用 HTTP proxy、shell、process 或 filesystem command。
- native dialog 只能从 Rust dedicated command 使用；不向 WebView 授予 `dialog:allow-open`。cancel 不发 internal HTTP、不创建 intent 或 Project。
- api-server public token 是 WebView 的受限 capability，不是 internal/service credential。它只能驻留内存；不要放进 localStorage、Thread metadata、URL query、cookie、source、`.env`、error 或 log。
- Phase 1 不修改 `apps/desktop/src/components/MyAssistant.tsx`、assistant-ui runtime、Thread adapter、sidebar、Composer、Agent graph、approval code 或 E2B code。
- `OpenDesign` 只保留在产品可见 brand。新增 env、event、route、database、Store 或 internal sentinel 使用职责名称，例如 `API_SERVER_URL`，不增加 brand prefix。
- 所有 hand-authored edit 使用 `apply_patch`。`uv lock`、`cargo fmt`、Ruff 等机械工具只作用于当前 task 文件/独立 project，并立即复查 diff。
- 每个 proposed commit checkpoint 都是执行边界，不是当前授权。若执行时仍未获得 Git mutation 授权，跳过 `git add`/`git commit`，记录“checkpoint not committed”，继续验证工作树。

## Output Map

```text
apps/backend/api-server/
├── AGENTS.md
├── .python-version
├── .dockerignore
├── .env.example
├── pyproject.toml
├── uv.lock
├── Dockerfile
├── compose.yaml
├── alembic.ini
├── docs/architecture.md
├── migrations/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/*_create_projects_and_workspace_bindings.py
├── src/
│   ├── __init__.py
│   ├── interfaces/
│   │   ├── main.py
│   │   └── api/
│   │       ├── __init__.py
│   │       ├── v1/__init__.py
│   │       └── internal/v1/__init__.py
│   ├── infrastructure/
│   │   ├── app_factory.py
│   │   ├── middleware.py
│   │   ├── config/settings.py
│   │   ├── auth/principals.py
│   │   ├── database/{base.py,session.py,health.py}
│   │   └── logging/configuration.py
│   └── modules/
│       ├── common/{exceptions.py,schemas.py}
│       └── projects/
│           ├── __init__.py
│           ├── enums.py
│           ├── models.py
│           ├── schemas.py
│           ├── crud.py
│           ├── service.py
│           ├── routes.py
│           ├── internal_routes.py
│           └── workspace/{__init__.py,path_policy.py}
└── tests/
    ├── conftest.py
    ├── unit/
    │   ├── infrastructure/
    │   └── modules/projects/
    └── integration/
        ├── test_project_migrations.py
        ├── test_projects_api.py
        ├── test_workspace_intents.py
        ├── test_project_relink.py
        └── test_project_security.py

apps/desktop/src-tauri/
├── Cargo.toml
├── Cargo.lock
├── build.rs
├── capabilities/default.json
├── src/
│   ├── lib.rs
│   ├── loopback_port.rs
│   ├── process_tree.rs
│   ├── agent_server/{launcher.rs,lifecycle.rs,mod.rs,port.rs,process_tree.rs}
│   ├── api_server/{mod.rs,commands.rs,launcher.rs,lifecycle.rs,readiness.rs,types.rs}
│   └── workspace/{mod.rs,commands.rs,dialog.rs,client.rs,types.rs}
└── tests/
    ├── agent_server_launcher.rs
    ├── api_server_commands.rs
    ├── api_server_launcher.rs
    ├── api_server_lifecycle.rs
    ├── api_server_readiness.rs
    ├── workspace_commands.rs
    └── minimal_ipc_surface.rs

docs/
├── README.md
├── status.md
├── architecture/
│   ├── overview.md
│   ├── target-api-server.md
│   ├── target-architecture.md
│   └── adr/{README.md,0007-use-scoped-local-api-principals.md}
├── development/{setup.md,testing.md}
└── superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md

AGENTS.md                                             # modify: register implemented api-server scope
```

`apps/desktop/src-tauri/src/agent_server/port.rs` and `process_tree.rs` are deleted only after their tests pass against the exact moved primitives. No frontend source, Agent Server Python source, Provider source, snapshot/changeset file, permission-profile file, or E2B production file belongs in this map.

## Public Contract

### Safe response model

```json
{
  "id": "uuid",
  "systemKey": null,
  "name": "Bridge Study",
  "kind": "linked",
  "status": "active",
  "sortOrder": 0,
  "primaryWorkspace": {
    "id": "uuid",
    "kind": "linked",
    "displayName": "bridge-study",
    "displayPath": "…/bridge-study",
    "status": "active",
    "bindingVersion": 1,
    "syncPolicyVersion": 1,
    "lastValidatedAt": "2026-09-09T00:00:00Z"
  },
  "createdAt": "2026-09-09T00:00:00Z",
  "updatedAt": "2026-09-09T00:00:00Z"
}
```

### Routes

| Principal | Method | Route | Result |
| --- | --- | --- | --- |
| health | GET | `/ok` | exact service/readiness marker; no business data |
| public | GET | `/api/v1/projects` | active/unavailable catalog; `includeArchived=true` is explicit |
| public | POST | `/api/v1/projects` | managed create or linked create consuming `workspaceIntentId` |
| public | GET | `/api/v1/projects/{project_id}` | safe detail and refreshed binding availability |
| public | PATCH | `/api/v1/projects/{project_id}` | rename, `sortOrder`, or one-way `archive: true` |
| public | POST | `/api/v1/projects/{project_id}/relink` | linked Project consumes a fresh intent and increments binding version |
| tauri-internal | POST | `/api/internal/v1/workspace-folder-intents` | accepts selected native path; returns only opaque/safe summary |

Internal routes use `include_in_schema=False`. `/docs`, `/redoc`, and public OpenAPI are disabled outside development and must never expose an internal request schema or path value.

### Phase 1 domain errors

| Category | HTTP | Retryable | Safe detail |
| --- | ---: | --- | --- |
| `PROJECT_NOT_FOUND` | 404 | false | none |
| `PROJECT_UNAVAILABLE` | 409 | true | `projectId` only |
| `PROJECT_ARCHIVED` | 409 | false | `projectId` only |
| `PROJECT_KIND_MISMATCH` | 409 | false | `projectId` only |
| `WORKSPACE_INTENT_EXPIRED` | 409 | true | none |
| `WORKSPACE_INTENT_CONSUMED` | 409 | true | none |
| `WORKSPACE_ROOT_ALREADY_BOUND` | 409 | false | `existingProjectId` only |
| `WORKSPACE_SELECTION_INVALID` | 422 | true | reason enum only, never path |
| `API_AUTHENTICATION_REQUIRED` | 401 | false | none |
| `API_AUTHORIZATION_DENIED` | 403 | false | none |
| `API_DATABASE_UNAVAILABLE` | 503 | true | correlation id only |
| `API_CONTRACT_VIOLATION` | 500 | true | correlation id only |

The shared error envelope is:

```json
{
  "error": {
    "category": "WORKSPACE_INTENT_EXPIRED",
    "retryable": true,
    "correlationId": "uuid",
    "details": {}
  }
}
```

---

### Task 1: Freeze the Execution Boundary and Record the Local API Decision

**Files:**

- Create: `apps/backend/api-server/AGENTS.md`
- Create: `apps/backend/api-server/docs/architecture.md`
- Create: `docs/architecture/adr/0007-use-scoped-local-api-principals.md`
- Modify: `docs/architecture/adr/README.md`
- Modify: `docs/architecture/target-api-server.md`

**Interfaces introduced:** no runtime interface; this task fixes ownership, security, and verification rules before code exists.

- [ ] **Step 1: Reconfirm the clean ownership boundary.**

Run from repository root:

```powershell
git status --short
git diff --cached --name-only
Test-Path apps/backend/api-server
rg -n "Phase 1|Project business vertical slice|public Project API|workspace-folder-intents" docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md
```

Expected: no staged files; `apps/backend/api-server` is absent; existing Phase 0/0B and unrelated dirty files remain untouched. If anything is staged, do not unstage it—record the boundary before proceeding.

- [ ] **Step 2: Create the nearest api-server instructions before any Python source.**

`AGENTS.md` must restate: independent project/lock/env/database; Python 3.12.10; PostgreSQL only; `interfaces -> modules -> infrastructure`; public/internal principal separation; raw-path/log prohibition; service-owned transactions; unit tests without Docker and integration tests with Testcontainers; no Agent/Provider import; exact verification commands.

`docs/architecture.md` must distinguish the Phase 1 implemented slice from future snapshot/changeset/auth-admin/cache/task work. It must name Project service as the invariant owner and Tauri as lifecycle/picker owner.

- [ ] **Step 3: Record the scoped principal and startup decision.**

ADR 0007 must include:

```text
Tauri app lifetime
  ├─ public token -> ApiServerConnection -> main WebView -> /api/v1/projects/**
  └─ internal token -> Rust-only WorkspaceIntentClient -> /api/internal/v1/**

api-server failure -> safe API lifecycle failure
                  -> existing Agent Server still starts without API_SERVER_URL
```

It must reject a shared token, persistent token in `.env`, unauthenticated loopback, raw-path IPC, general Tauri HTTP proxy, Tauri-owned Project data, and a new generic runtime supervisor.

- [ ] **Step 4: Validate documentation.**

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check -- apps/backend/api-server/AGENTS.md apps/backend/api-server/docs/architecture.md docs/architecture/adr/0007-use-scoped-local-api-principals.md docs/architecture/adr/README.md docs/architecture/target-api-server.md
```

Expected: all exit 0. Do not change current status to implemented in this task.

- [ ] **Step 5: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/AGENTS.md apps/backend/api-server/docs/architecture.md docs/architecture/adr/0007-use-scoped-local-api-principals.md docs/architecture/adr/README.md docs/architecture/target-api-server.md
git commit -m "docs: define phase 1 local api boundary"
```

Run only with separate Git authorization; otherwise leave the files unstaged.

---

### Task 2: Scaffold the Independent api-server Project and Freeze Dependencies

**Files:**

- Create: `apps/backend/api-server/.python-version`
- Create: `apps/backend/api-server/.dockerignore`
- Create: `apps/backend/api-server/.env.example`
- Create: `apps/backend/api-server/pyproject.toml`
- Create with uv: `apps/backend/api-server/uv.lock`
- Create: `apps/backend/api-server/Dockerfile`
- Create: `apps/backend/api-server/compose.yaml`
- Create: package `__init__.py` files under `src/` and `tests/`
- Create: `apps/backend/api-server/tests/unit/test_project_boundary.py`

**Interfaces introduced:** independent Python project metadata and the local PostgreSQL development prerequisite. No HTTP route yet.

- [ ] **Step 1: Write the boundary test first.**

The test reads only project files and asserts:

```python
EXPECTED_RUNTIME = {
    "alembic": "1.19.2",
    "fastapi": "0.141.1",
    "fastcrud": "0.22.3",
    "psycopg": "3.3.5",
    "pydantic": "2.13.5",
    "pydantic-settings": "2.15.0",
    "sqlalchemy": "2.0.52",
    "uvicorn": "0.52.4",
}

def test_api_server_is_an_independent_python_project() -> None:
    assert Path("pyproject.toml").is_file()
    assert Path("uv.lock").is_file()
    assert not Path("../pyproject.toml").exists()
    assert not Path("../.venv").exists()
```

Also assert `.env.example` has empty token/data-dir values, no credential is committed, and no dependency imports `agent-server` or `mcp-providers` as a local package.

Run:

```powershell
Set-Location apps/backend/api-server
uv run --python 3.12.10 pytest tests/unit/test_project_boundary.py -q
```

Expected: RED because project metadata does not exist yet.

- [ ] **Step 2: Create exact project metadata.**

Use `requires-python = ">=3.12,<3.13"`, `.python-version` containing `3.12.10`, and these exact direct dependencies:

```toml
dependencies = [
  "alembic==1.19.2",
  "fastapi==0.141.1",
  "fastcrud==0.22.3",
  "psycopg[binary]==3.3.5",
  "pydantic==2.13.5",
  "pydantic-settings==2.15.0",
  "sqlalchemy[asyncio]==2.0.52",
  "uvicorn[standard]==0.52.4",
]

[dependency-groups]
dev = [
  "httpx==0.28.1",
  "mypy==2.3.1",
  "pytest==9.1.1",
  "pytest-asyncio==1.4.0",
  "ruff==0.16.6",
  "testcontainers[postgres]==4.15.0",
]
```

Configure pytest `asyncio_mode = "auto"`, Ruff target `py312`, and strict mypy with the SQLAlchemy plugin. Set `[tool.uv] package = false` so this application is not accidentally treated as a shared library.

- [ ] **Step 3: Resolve and verify the lock with uv only.**

```powershell
uv lock --python 3.12.10
uv sync --frozen --python 3.12.10
uv run --frozen python -c "from importlib.metadata import version; print(version('fastapi')); print(version('sqlalchemy')); print(version('psycopg')); print(version('testcontainers'))"
uv run --frozen pytest tests/unit/test_project_boundary.py -q
```

Expected: exact versions above and GREEN. If the resolver cannot produce this row on Python 3.12.10, stop; update this plan with the observed official compatibility result instead of loosening pins ad hoc.

- [ ] **Step 4: Add reproducible local infrastructure without claiming production packaging.**

`compose.yaml` contains only task-owned `postgres:17.6-alpine`, bound to `127.0.0.1:55432`, with a project-local named volume and healthcheck. `.env.example` contains:

```dotenv
DATABASE_URL=postgresql+psycopg://api_server:dev-only@127.0.0.1:55432/api_server
API_SERVER_PUBLIC_TOKEN=
API_SERVER_TAURI_TOKEN=
API_SERVER_DATA_DIR=
API_SERVER_ENVIRONMENT=development
API_SERVER_ALLOWED_ORIGINS=http://localhost:3000,http://tauri.localhost,tauri://localhost
```

The multi-stage Dockerfile uses `ghcr.io/astral-sh/uv:0.12.10` and `python:3.12.10-slim-bookworm`, runs `uv sync --locked`, and exposes separate `development`, `production`, and `migration` targets. `.dockerignore` excludes `.env`, `.venv`, cache, test output, and local data.

Run:

```powershell
docker compose config
docker build --target production -t api-server:phase1 .
docker build --target migration -t api-server-migration:phase1 .
```

Expected: both builds pass. If Docker is unavailable, unit work may continue but Phase 1 cannot reach GO until these checks and the later PostgreSQL integration gates run.

- [ ] **Step 5: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server
git commit -m "build: scaffold independent api server"
```

Only add the exact Task 1–2 api-server files, never an environment file or `.venv`.

---

### Task 3: Build the FastAPI Composition, Settings, Authentication, and Safe Error Shell

**Files:**

- Create: `src/infrastructure/config/settings.py`
- Create: `src/infrastructure/auth/principals.py`
- Create: `src/infrastructure/database/{base.py,session.py,health.py}`
- Create: `src/infrastructure/logging/configuration.py`
- Create: `src/infrastructure/{app_factory.py,middleware.py}`
- Create: `src/modules/common/{exceptions.py,schemas.py}`
- Create: `src/interfaces/{main.py,api/__init__.py,api/v1/__init__.py,api/internal/v1/__init__.py}`
- Create: `tests/unit/infrastructure/{test_settings.py,test_principals.py,test_errors.py}`

**Interfaces introduced:**

```python
get_settings() -> Settings
get_session() -> AsyncIterator[AsyncSession]
require_public_principal(credentials: BearerCredentials) -> Principal
require_tauri_principal(credentials: BearerCredentials) -> Principal
create_app(settings: Settings | None = None) -> FastAPI
```

- [ ] **Step 1: Add failing settings and principal tests.**

Cover missing token, token equality, cross-principal denial, `SecretStr` redacted repr, allowed-origin parsing, exact loopback database configuration, and stable error envelope. Use values generated inside the test; never inspect the developer’s `.env`.

```python
def test_public_token_cannot_use_internal_principal(settings: Settings) -> None:
    with pytest.raises(ApiAuthorizationDenied):
        authenticate("public", settings.api_server_tauri_token)
```

Expected RED: imports do not exist.

- [ ] **Step 2: Implement strict Settings and constant-time principal checks.**

Use `pydantic.SecretStr` for both tokens and `secrets.compare_digest` after validating `Authorization: Bearer`. `SettingsConfigDict(env_file=".env", extra="forbid")` is project-local. Do not log or include settings repr in exceptions.

The principals are exact literals:

```python
PrincipalName = Literal["public", "tauri-internal"]
```

Public token on an internal route and internal token on a public route both return 403; missing/malformed/wrong token returns 401. Do not silently grant a shared super-principal.

- [ ] **Step 3: Implement the application factory and error boundary.**

The app exposes only:

```python
@app.get("/ok", include_in_schema=False)
async def ok() -> dict[str, object]:
    return {"ok": True, "service": "api-server", "schemaVersion": 1}
```

Install correlation-id middleware, trusted-host validation, explicit CORS origins with `allow_credentials=False`, and domain/request-validation handlers that omit raw input and `ctx`. Uvicorn access logging may include method/status/path, never headers or body.

- [ ] **Step 4: Add unit HTTP tests and reach GREEN.**

Use FastAPI dependency overrides and an in-memory fake health port; unit tests must not instantiate SQLite or Docker.

```powershell
uv run --frozen pytest tests/unit/infrastructure -q
uv run --frozen ruff check src tests/unit
uv run --frozen mypy src
```

Expected: all exit 0.

- [ ] **Step 5: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src apps/backend/api-server/tests/unit/infrastructure
git commit -m "feat(api-server): add secure application shell"
```

---

### Task 4: Model the Project Aggregate and Create the PostgreSQL Migration

**Files:**

- Create: `src/modules/projects/{__init__.py,enums.py,models.py,crud.py}`
- Create: `migrations/{env.py,script.py.mako}`
- Create with Alembic then review: `migrations/versions/*_create_projects_and_workspace_bindings.py`
- Create: `alembic.ini`
- Create: `tests/integration/test_project_migrations.py`
- Modify: `tests/conftest.py`
- Modify: `src/infrastructure/database/health.py`
- Modify: `src/infrastructure/app_factory.py`

**Interfaces introduced:** SQLAlchemy `Project`, `WorkspaceBinding`, `WorkspaceFolderIntent`; `project_crud = FastCRUD(Project)` and focused binding/intent CRUD instances.

- [ ] **Step 1: Start a real PostgreSQL fixture and write RED migration tests.**

The session-scoped fixture starts `PostgresContainer("postgres:17.6-alpine")`, rewrites its sync URL to `postgresql+psycopg`, and runs Alembic against an empty database. Do not use `Base.metadata.create_all()` as a migration substitute.

Tests must assert:

- all three tables, named foreign keys/checks/indexes, UUID primary keys, UTC timestamps;
- `projects.primary_workspace_binding_id` references a binding belonging to the same Project;
- one Project cannot have two non-revoked primary bindings;
- one normalized canonical root cannot belong to two non-revoked bindings;
- `binding_version > 0`, `sync_policy_version > 0`, `expires_at > created_at`;
- `alembic upgrade head` is safely repeatable and current revision equals head.

Run:

```powershell
uv run --frozen pytest tests/integration/test_project_migrations.py -q
```

Expected RED before models/migration exist.

- [ ] **Step 2: Define the database model without weakening the domain.**

Use PostgreSQL UUID and timezone-aware `DateTime`. Store these private-only columns on WorkspaceBinding/Intent:

```python
canonical_root_private: Mapped[str]
canonical_root_key_private: Mapped[str]
```

Use named, deferrable foreign keys for the Project/current-binding cycle. The initial create pre-generates both UUIDs so both rows can be inserted in one transaction. Use a partial unique index covering all non-revoked binding states, not only `active`, so missing/changed/archived workspaces cannot be silently rebound elsewhere.

- [ ] **Step 3: Generate, inspect, and apply the migration.**

```powershell
uv run --frozen alembic revision --autogenerate -m "create projects and workspace bindings"
git diff -- migrations/versions
uv run --frozen alembic upgrade head
uv run --frozen alembic current
```

Manually review that the generated revision contains only the three Phase 1 tables and their exact constraints. It must not create snapshot, lease, changeset, auth-user, admin, cache, or task tables.

Wire application lifespan to open a real connection, execute a trivial query, and compare the database's current Alembic revision with the script directory head before readiness can succeed. It must not run migrations automatically. A connection or revision mismatch prevents application startup with a safe category and no database URL in output.

- [ ] **Step 4: Reach GREEN on real PostgreSQL.**

```powershell
uv run --frozen pytest tests/integration/test_project_migrations.py -q
uv run --frozen ruff check src tests
uv run --frozen mypy src
```

Expected: all pass. A Docker/Testcontainers failure remains a blocking external prerequisite, not a reason to substitute SQLite.

- [ ] **Step 5: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/alembic.ini apps/backend/api-server/migrations apps/backend/api-server/src/modules/projects apps/backend/api-server/tests/conftest.py apps/backend/api-server/tests/integration/test_project_migrations.py
git commit -m "feat(api-server): model project workspace aggregate"
```

---

### Task 5: Define Path Identity and Public/Internal Schemas Without Path Leakage

**Files:**

- Create: `src/modules/projects/schemas.py`
- Create: `src/modules/projects/workspace/{__init__.py,path_policy.py}`
- Create: `tests/unit/modules/projects/{test_schemas.py,test_path_policy.py}`

**Interfaces introduced:**

```python
@dataclass(frozen=True, slots=True)
class CanonicalWorkspaceRoot:
    private_path: Path
    private_key: str
    display_name: str
    display_path: str

class WorkspacePathPolicy:
    canonicalize_selected_directory(selected_path: str) -> CanonicalWorkspaceRoot
    allocate_managed_root(data_dir: Path, project_id: UUID) -> CanonicalWorkspaceRoot
```

- [ ] **Step 1: Write RED table-driven path tests.**

Cover absolute existing directory, relative path rejection, missing/file rejection, Windows case-insensitive duplicate key, trailing separator normalization, managed UUID-only layout, and safe display. Use a temp root containing a unique secret marker and assert that marker never appears in serialized schemas, exception text, or captured logs.

- [ ] **Step 2: Implement the minimum Phase 1 path policy.**

`canonicalize_selected_directory` uses `Path.resolve(strict=True)`, verifies directory type, derives the private key with platform case semantics, and returns only `…/{basename}` as display path. It does not enumerate files or follow entries inside the folder; reparse traversal/exclude/snapshot rules remain Phase 3.

Managed allocation is exactly:

```python
workspace = data_dir / "projects" / str(project_id) / "workspace"
```

Project display name must never participate in the physical path.

- [ ] **Step 3: Implement strict request/response schemas.**

Use camelCase aliases, `extra="forbid"`, bounded trimmed names, and discriminated create validation:

```python
class ProjectCreate(BaseModel):
    kind: ProjectKind
    name: str | None = None
    workspace_intent_id: UUID | None = None
```

Managed create rejects an intent and requires a name; linked create requires an intent and may default name from the folder. `ProjectPatch` allows only `name`, `sortOrder`, and `archive: Literal[True]`; `ProjectRelink` allows only `workspaceIntentId`. Public response has no private-root field or permissive extra map.

- [ ] **Step 4: Reach GREEN.**

```powershell
uv run --frozen pytest tests/unit/modules/projects/test_schemas.py tests/unit/modules/projects/test_path_policy.py -q
uv run --frozen ruff check src/modules/projects tests/unit/modules/projects
uv run --frozen mypy src/modules/projects
```

- [ ] **Step 5: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src/modules/projects apps/backend/api-server/tests/unit/modules/projects
git commit -m "feat(api-server): define safe project contracts"
```

---

### Task 6: Implement Managed Project Create, Catalog, Detail, Rename, Sort, and Archive

**Files:**

- Create: `src/modules/projects/{service.py,routes.py}`
- Modify: `src/interfaces/api/v1/__init__.py`
- Create: `tests/unit/modules/projects/test_project_service.py`
- Create: `tests/integration/test_projects_api.py`

**Interfaces introduced:**

```python
class ProjectService:
    create_managed(request: ProjectCreate) -> Awaitable[ProjectView]
    list(include_archived: bool = False) -> Awaitable[list[ProjectView]]
    get(project_id: UUID) -> Awaitable[ProjectView]
    patch(project_id: UUID, request: ProjectPatch) -> Awaitable[ProjectView]
```

- [ ] **Step 1: Write RED service and HTTP behavior tests.**

Unit tests use fake repository/path ports to cover UUID path allocation, name-independent root, archive without directory deletion, allowed patch fields, and managed-empty-directory cleanup after a simulated database failure. Integration tests use public bearer auth and assert 201/200/404/409/422 behavior plus ordering by `sortOrder`, then creation time.

- [ ] **Step 2: Implement service-owned transactions.**

The route obtains `ProjectService` through `Depends`; it never calls ORM/CRUD directly. `create_managed` pre-generates Project/binding UUIDs, creates only the exact empty UUID directory, inserts both rows in one transaction, and on rollback calls `rmdir()` only on the task-created empty `workspace` and UUID parent. It never recursively deletes and never touches a linked folder.

Use FastCRUD for simple get/list/update operations; use explicit SQLAlchemy Core/ORM statements inside the service where the cyclic insert and archive invariant require one transaction.

- [ ] **Step 3: Mount the public routes with exact response models.**

```python
router = APIRouter(
    prefix="/projects",
    tags=["projects"],
    dependencies=[Depends(require_public_principal)],
)
```

Return 201 for create. List excludes archived by default. Archive is one-way in Phase 1, keeps the binding and filesystem intact, and is idempotent only when the same archived resource is addressed; no delete route exists.

- [ ] **Step 4: Reach GREEN.**

```powershell
uv run --frozen pytest tests/unit/modules/projects/test_project_service.py -q
uv run --frozen pytest tests/integration/test_projects_api.py -q
```

Additionally inspect one managed row directly in the integration test and assert the private root contains the Project UUID and not its name.

- [ ] **Step 5: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src/modules/projects apps/backend/api-server/src/interfaces/api/v1 apps/backend/api-server/tests/unit/modules/projects/test_project_service.py apps/backend/api-server/tests/integration/test_projects_api.py
git commit -m "feat(api-server): add managed project api"
```

---

### Task 7: Implement Tauri-only Folder Intents and Linked Project Create

**Files:**

- Create: `src/modules/projects/internal_routes.py`
- Modify: `src/modules/projects/{schemas.py,service.py}`
- Modify: `src/interfaces/api/internal/v1/__init__.py`
- Create: `tests/unit/modules/projects/test_workspace_intent_service.py`
- Create: `tests/integration/test_workspace_intents.py`

**Interfaces introduced:**

```python
class ProjectService:
    create_workspace_intent(selected_path: str) -> Awaitable[WorkspaceFolderIntentSummary]
    create_linked(request: ProjectCreate) -> Awaitable[ProjectView]
```

- [ ] **Step 1: Write RED intent/auth/consumption tests.**

Cover:

- internal token succeeds; public/missing/wrong token fails before service invocation;
- intent response contains only id, displayName, displayPath, expiresAt;
- configurable 300-second TTL and exact expiry boundary;
- one intent consumed once under two concurrent transactions—exactly one create succeeds;
- duplicate canonical root returns `WORKSPACE_ROOT_ALREADY_BOUND` with only existing Project ID;
- linked create failure leaves the user folder untouched and the intent unconsumed unless the Project transaction committed;
- Project name defaults to selected folder basename but may be overridden.

- [ ] **Step 2: Implement the internal route and locked consumption.**

The request body field is `selectedPath`, but the route is excluded from OpenAPI. The service canonicalizes immediately, stores private path/key only in PostgreSQL, and returns safe display. Linked create loads the intent with `select(WorkspaceFolderIntent).with_for_update()`, checks expiry/consumed state, checks the non-revoked root reservation, inserts Project/binding, and sets `consumed_at` in the same transaction.

Do not mark the intent consumed on validation error, duplicate-root conflict, or transaction rollback.

- [ ] **Step 3: Make duplicate-root races database-safe.**

Catch only the named canonical-root unique constraint, roll back, query the existing safe Project ID in a new transaction, and map to `WORKSPACE_ROOT_ALREADY_BOUND`. Do not catch all `IntegrityError` as a domain conflict.

- [ ] **Step 4: Reach GREEN.**

```powershell
uv run --frozen pytest tests/unit/modules/projects/test_workspace_intent_service.py -q
uv run --frozen pytest tests/integration/test_workspace_intents.py -q
```

The concurrency test must use real PostgreSQL connections; a sequential fake does not prove single-use.

- [ ] **Step 5: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src/modules/projects apps/backend/api-server/src/interfaces/api/internal apps/backend/api-server/tests/unit/modules/projects/test_workspace_intent_service.py apps/backend/api-server/tests/integration/test_workspace_intents.py
git commit -m "feat(api-server): add linked workspace intents"
```

---

### Task 8: Implement Atomic Relink and Conservative Availability Refresh

**Files:**

- Modify: `src/modules/projects/{service.py,routes.py}`
- Create: `tests/unit/modules/projects/test_project_relink_service.py`
- Create: `tests/integration/test_project_relink.py`

**Interfaces introduced:**

```python
class ProjectService:
    relink(project_id: UUID, request: ProjectRelink) -> Awaitable[ProjectView]
    refresh_availability(project_id: UUID) -> Awaitable[ProjectView]
```

- [ ] **Step 1: Write RED relink and availability tests.**

Cover active linked Project relink, missing linked Project recovery, old binding `revoked`, new binding version `old + 1`, pointer switch, intent consumption, same/other Project duplicate root, managed Project rejection, archived Project rejection, and rollback at each write boundary. A failed relink must leave the old binding current and the intent reusable.

Availability tests may probe only root existence/type. They map missing directory to binding `missing` plus Project `unavailable`, and restoration at the same canonical root back to `active`. They do not claim file identity/change detection; `changed` remains reserved for Phase 3.

- [ ] **Step 2: Implement one-transaction relink.**

Lock Project, current binding, and intent rows. Validate all preconditions, mark the old binding revoked, insert the new binding, update `primary_workspace_binding_id`, set Project active, then consume intent—all before commit. Use the database unique constraints as the final race authority.

- [ ] **Step 3: Refresh detail safely.**

`GET /projects/{id}` performs a bounded metadata-only directory probe through an injectable port before producing the view. It never enumerates child files or logs the path. Catalog uses stored last-known status so listing many Projects does not turn into unbounded filesystem I/O; Phase 2 can explicitly refresh a selected Project through detail.

- [ ] **Step 4: Reach GREEN.**

```powershell
uv run --frozen pytest tests/unit/modules/projects/test_project_relink_service.py -q
uv run --frozen pytest tests/integration/test_project_relink.py -q
```

- [ ] **Step 5: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src/modules/projects apps/backend/api-server/tests/unit/modules/projects/test_project_relink_service.py apps/backend/api-server/tests/integration/test_project_relink.py
git commit -m "feat(api-server): add atomic project relink"
```

---

### Task 9: Close the api-server Security and Public-contract Gates

**Files:**

- Modify: `src/infrastructure/{app_factory.py,middleware.py}`
- Modify: `src/infrastructure/logging/configuration.py`
- Modify: `src/modules/common/{exceptions.py,schemas.py}`
- Create: `tests/integration/test_project_security.py`

**Interfaces introduced:** no new business route; this task makes authentication, OpenAPI, CORS, Host, validation, and logging behavior executable contracts.

- [ ] **Step 1: Write RED adversarial tests.**

Use a unique marker in a selected temp path and unique token values. Exercise every public/internal route plus malformed JSON, schema validation, 404, duplicate root, expired/consumed intent, database failure, wrong Host, disallowed Origin, and wrong-principal matrices. Capture response bodies, headers, structured logs, Uvicorn access logs, and `/openapi.json`; assert none contains the marker, token, `canonicalRootPrivate`, `canonicalRootKeyPrivate`, `selectedPath`, or database URL.

- [ ] **Step 2: Add explicit safe exception conversion and logging filters.**

Only safe category/retryability/correlation ID and whitelisted opaque IDs may cross the boundary. Validation handlers must reconstruct errors from `loc`, `type`, and safe reason enums instead of returning Pydantic's raw `input`/`ctx`. Logging filters redact bearer/token/authorization/database markers before emission and cap payload size.

- [ ] **Step 3: Freeze the generated public OpenAPI.**

Assert the exact five public Project operations exist, internal routes do not, every response references the Pydantic safe model, and no additional-property bag can smuggle private state. Keep `/ok` outside the schema.

- [ ] **Step 4: Run the complete api-server gate.**

```powershell
uv run --frozen pytest tests/unit -q
uv run --frozen pytest tests/integration -q
uv run --frozen pytest -q
uv run --frozen alembic upgrade head
uv run --frozen alembic current
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
uv lock --check
```

Expected: all pass on the same lock. Stop here if raw path/token leakage, migration drift, or any PostgreSQL invariant remains unproven.

- [ ] **Step 5: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server
git commit -m "test(api-server): close project security gates"
```

Review `git diff --cached` before commit and ensure `.env`, `.venv`, database data, coverage, and container output are absent.

---

### Task 10: Add an Independent Tauri api-server Lifecycle

**Files:**

- Modify: `apps/desktop/src-tauri/Cargo.toml`
- Modify with Cargo: `apps/desktop/src-tauri/Cargo.lock`
- Move: `src/agent_server/process_tree.rs` -> `src/process_tree.rs`
- Move: `src/agent_server/port.rs` -> `src/loopback_port.rs`
- Modify: `src/agent_server/{mod.rs,launcher.rs,lifecycle.rs}`
- Create: `src/api_server/{mod.rs,commands.rs,launcher.rs,lifecycle.rs,readiness.rs,types.rs}`
- Create: `tests/{api_server_commands.rs,api_server_launcher.rs,api_server_lifecycle.rs,api_server_readiness.rs}`
- Modify: existing Agent Server lifecycle/launcher tests affected by the primitive move

**Interfaces introduced:**

```rust
pub struct ApiServerConnection {
    pub api_server_url: String,
    pub public_access_token: PublicApiAccessToken,
}

pub enum ApiServerLifecycleSnapshot {
    Stopped,
    Starting,
    WaitingForReadiness,
    Ready { connection: ApiServerConnection },
    Failed { error: ApiServerPublicError },
}
```

- [ ] **Step 1: Protect the existing Agent Server before moving primitives.**

Add/adjust tests proving its command, preferred-port fallback, process-tree cleanup, lifecycle concurrency, and safe logs are unchanged. Run the existing Rust suite and record the starting count:

```powershell
Set-Location apps/desktop/src-tauri
cargo test agent_server
cargo test minimal_ipc_surface
```

- [ ] **Step 2: Move only the two low-level primitives.**

Use `loopback_port.rs` for address reservation and `process_tree.rs` for Windows Job Object cleanup. Parameterize their error conversion narrowly; do not extract lifecycle state machines, launchers, readiness, commands, or logging into a generic supervisor.

Run the Agent Server tests again before adding api-server code. Expected: identical behavior.

- [ ] **Step 3: Write RED api-server lifecycle tests.**

Cover construction is stopped/no spawn, OS-allocated loopback port, one in-flight start, ready retry returns same child, failed retry creates one new child, process exit transitions failed, readiness timeout cleans its tree, token repr is redacted, internal token is non-serializable, and exit cleanup is bounded.

- [ ] **Step 4: Implement fixed launch and readiness.**

Add exact direct dependencies using current Tauri 2-compatible releases selected by Cargo: `getrandom`, `reqwest` with `json`/`rustls-tls` and no default features, and `tauri-plugin-dialog`. The launcher command is structurally:

```text
uv run --frozen uvicorn src.interfaces.main:app --host 127.0.0.1 --port {allocated_port}
cwd = apps/backend/api-server
env = API_SERVER_PUBLIC_TOKEN, API_SERVER_TAURI_TOKEN, API_SERVER_DATA_DIR
```

It must not inherit arbitrary parent environment values. Resolve the audited `uv` executable during preflight, clear the child environment, restore only reviewed Windows process essentials (`SystemRoot`, `PATH`, `TEMP`, `TMP`) plus a project-local `UV_CACHE_DIR`, and set the three API variables explicitly. In particular, model, E2B, Provider, database, authorization, and other token variables from the Desktop parent must not enter the api-server child. Generate both 32-byte tokens inside Tauri, encode to lowercase hex, retain them for the application lifetime, and use a custom redacted `Debug` implementation. The data directory comes from Tauri `app_local_data_dir()` and is passed only to the child; `DATABASE_URL` remains owned by the api-server's project-local `.env`.

Readiness accepts only HTTP 200 with exact JSON `{ok:true, service:"api-server", schemaVersion:1}` from the allocated loopback address while the owned child is alive.

- [ ] **Step 5: Reach GREEN for the new lifecycle.**

```powershell
cargo test api_server
cargo test agent_server
cargo fmt --check
cargo clippy --all-targets -- -D warnings
```

- [ ] **Step 6: Proposed commit checkpoint.**

```powershell
git add apps/desktop/src-tauri/Cargo.toml apps/desktop/src-tauri/Cargo.lock apps/desktop/src-tauri/src apps/desktop/src-tauri/tests
git commit -m "feat(tauri): manage local api server lifecycle"
```

Review the staged diff so it contains no generated `target/` output and no unrelated Tauri file.

---

### Task 11: Add the Native Folder-intent Command Without Exposing the Path

**Files:**

- Create: `src/workspace/{mod.rs,commands.rs,dialog.rs,client.rs,types.rs}`
- Create: `tests/workspace_commands.rs`

**Interfaces introduced:**

```text
WorkspaceFolderSelectionOutcome = Cancelled | Selected { intent: WorkspaceFolderIntentSummary }
pick_workspace_folder(app, api_server_state) -> Result<WorkspaceFolderSelectionOutcome, WorkspacePublicError>
```

- [ ] **Step 1: Write RED command tests against fake dialog/client ports.**

Cover cancel makes zero HTTP calls; selection makes exactly one internal call; request receives the exact path but response serialization cannot contain it; API unavailable, timeout, wrong contract, intent rejected, and dialog failure preserve typed safe categories; duplicate click calls do not share or replay an intent.

- [ ] **Step 2: Implement a Rust-only dialog adapter.**

Use `tauri_plugin_dialog::DialogExt` from Rust and its non-blocking callback bridged through a one-shot channel. Convert the returned desktop file path to `PathBuf` inside the adapter. Do not install/import `@tauri-apps/plugin-dialog` in frontend source and do not return the `FilePath` object across IPC.

- [ ] **Step 3: Implement the internal HTTP client.**

Build one `reqwest::Client` with redirect policy `none`, bounded connect/request timeout, JSON response size bound, and the Rust-private internal bearer. The endpoint is composed only from the lifecycle-owned loopback URL:

```text
POST {api_server_url}/api/internal/v1/workspace-folder-intents
Authorization: Bearer {tauriInternalToken}
{"selectedPath":"D:\\example\\workspace"}
```

Never accept URL/token/path from WebView arguments. Map api-server error categories by allowlist; unknown bodies become `contractViolation` without including the body.

- [ ] **Step 4: Reach GREEN and audit serialization.**

```powershell
cargo test workspace_commands
cargo test api_server
cargo fmt --check
cargo clippy --all-targets -- -D warnings
```

Inspect all `Serialize` derives in `src/workspace` and `src/api_server`; only safe intent fields and the public token are serializable. Internal token and native path types are not.

- [ ] **Step 5: Proposed commit checkpoint.**

```powershell
git add apps/desktop/src-tauri/src/workspace apps/desktop/src-tauri/tests/workspace_commands.rs
git commit -m "feat(tauri): create safe workspace folder intents"
```

---

### Task 12: Compose Startup, Agent Endpoint Injection, and Fine-grained IPC Permissions

**Files:**

- Modify: `src/lib.rs`
- Modify: `src/agent_server/{launcher.rs,lifecycle.rs,types.rs}`
- Modify: `tests/{agent_server_launcher.rs,agent_server_lifecycle.rs,minimal_ipc_surface.rs}`
- Modify: `build.rs`
- Modify: `capabilities/default.json`

**Interfaces introduced:** existing Agent Server launcher accepts an optional validated `ApiServerEndpoint`; new IPC commands are `retry_api_server`, `get_api_server_status`, and `pick_workspace_folder`.

- [ ] **Step 1: Write RED startup/injection tests.**

Assert:

- api-server ready -> Agent Server child environment contains exactly an `API_SERVER_URL` such as `http://127.0.0.1:8124`;
- no api-server token/data-dir/database URL is injected into Agent Server;
- api-server failure -> existing Agent Server still starts and receives no `API_SERVER_URL`;
- application exit stops Agent Server first, then api-server, with both process trees reaped;
- retry/status remain independently scoped; no combined stop/restart/log command exists.

- [ ] **Step 2: Implement the minimal startup sequence in `lib.rs`.**

Keep `lib.rs` as the sole composition root:

```rust
let api_result = api_server.start_on_app_setup(&app_handle).await;
let endpoint = api_result.as_ref().ok().map(ApiServerConnection::endpoint);
agent_server
    .start_on_app_setup(&app_handle, endpoint)
    .await;
```

Log only lifecycle category; never format a connection or environment. This sequencing is acceptable in Phase 1 because api-server lifespan exits promptly on database/migration failure. Do not add auto-restart.

- [ ] **Step 3: Generate fine-grained application command permissions.**

Change `build.rs` to use:

```rust
tauri_build::try_build(
    tauri_build::Attributes::new().app_manifest(
        tauri_build::AppManifest::new().commands(&[
            "retry_agent_server",
            "get_agent_server_status",
            "retry_api_server",
            "get_api_server_status",
            "pick_workspace_folder",
        ]),
    ),
)
.expect("failed to build Tauri permissions");
```

Grant those five `allow-*` permissions only to window label `main` in `capabilities/default.json`. Do not grant dialog JS open, HTTP plugin, filesystem, shell, process, or wildcard permissions.

- [ ] **Step 4: Update and pass the minimal-surface test.**

`minimal_ipc_surface.rs` must assert the exact Rust file map, exact five app commands in `build.rs`/`invoke_handler`, exact capability permission set, unchanged OpenDesign product name/identifier, and absence of general execution/fs/http proxy tokens. Replace the obsolete assertion that forbids `getrandom` with assertions that token types do not derive unsafe serialization/debug.

- [ ] **Step 5: Run the complete Tauri gate.**

```powershell
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

Expected: all pass. Then from `apps/desktop`:

```powershell
pnpm tauri build --no-bundle
```

Expected: static export succeeds and final binary remains `OpenDesign.exe`. This does not prove a real picker/WebView flow.

- [ ] **Step 6: Proposed commit checkpoint.**

```powershell
git add apps/desktop/src-tauri
git commit -m "feat(tauri): compose project api boundary"
```

Only stage the reviewed Tauri source/config/test/lock files.

---

### Task 13: Run the Real Vertical-slice Smoke, Regressions, and Documentation Closure

**Files:**

- Add or modify focused live smoke under: `apps/desktop/src-tauri/src/api_server/lifecycle.rs` test module
- Modify: `docs/README.md`
- Modify: `docs/status.md`
- Modify: `docs/architecture/{overview.md,target-api-server.md,target-architecture.md}`
- Modify: `apps/desktop/docs/{architecture.md,tauri-engineering.md}`
- Modify: `docs/development/{setup.md,testing.md}`
- Modify: `docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md`
- Modify: `AGENTS.md`
- Modify: this plan's `Execution Outcome` only after all evidence exists

**Interfaces introduced:** no new production interface. The ignored live test is an explicit opt-in verification owner, not a normal unit-test dependency.

- [ ] **Step 1: Add an opt-in real lifecycle/intent smoke before declaring completion.**

The ignored Rust test must use the production launcher with a temp application-data directory, start the real api-server child against the project-local PostgreSQL, wait for exact readiness, call the production WorkspaceIntentClient with a temp linked folder, assert only safe summary serialization, then shut down and verify the child is gone in `finally`/RAII cleanup.

It must be named and gated so ordinary `cargo test` skips it without side effects:

```text
ignored test: real_api_server_lifecycle_creates_a_safe_workspace_intent
requirements: API_SERVER_LIVE_SMOKE=1, uv, and project PostgreSQL
```

- [ ] **Step 2: Start only the project-owned PostgreSQL and migrate.**

From `apps/backend/api-server`:

```powershell
docker compose up -d postgres
docker compose ps
uv run --frozen alembic upgrade head
uv run --frozen alembic current
```

Expected: healthy PostgreSQL and current migration at head.

- [ ] **Step 3: Run a real public/internal HTTP vertical slice.**

Run the integration scenario with generated test tokens and temp roots. It must perform:

1. managed create -> list -> detail -> rename/sort -> archive;
2. native-path intent -> linked create;
3. second intent -> relink -> binding version increments;
4. expired/consumed/duplicate-root and wrong-principal negative cases;
5. database inspection proving private root exists only in private columns;
6. response/log scan proving the unique path/token markers are absent.

```powershell
uv run --frozen pytest tests/integration/test_projects_api.py tests/integration/test_workspace_intents.py tests/integration/test_project_relink.py tests/integration/test_project_security.py -q
```

- [ ] **Step 4: Run the real Tauri-owned child smoke.**

From `apps/desktop/src-tauri` with the project PostgreSQL healthy:

```powershell
$env:API_SERVER_LIVE_SMOKE = "1"
cargo test real_api_server_lifecycle_creates_a_safe_workspace_intent -- --ignored --exact --nocapture
Remove-Item Env:API_SERVER_LIVE_SMOKE
```

Expected: one pass, safe redacted output, zero child process after test. If interrupted, query and terminate only the PID recorded by the test owner; never kill by broad process name.

- [ ] **Step 5: Run the full same-lock verification matrix.**

api-server:

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit -q
uv run --frozen pytest tests/integration -q
uv run --frozen pytest -q
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
uv lock --check
```

Tauri:

```powershell
Set-Location ../../desktop/src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

Desktop and existing Agent Server regression:

```powershell
Set-Location ..
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:browser
pnpm tauri build --no-bundle

Set-Location ../backend/agent-server
uv run --frozen python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run --frozen python -m pytest -q
```

Known pre-Phase-1 broad findings must be classified honestly if they reproduce unchanged: `MyAssistant.tsx:192` full-lint hook error and the two standard E2E failures (model-selector duplicate text; missing user public resource). Do not fix them inside Phase 1 and do not report those commands as passing. Any new failure in touched API/Tauri/lifecycle/security behavior blocks GO.

- [ ] **Step 6: Tear down only the task-owned database resources.**

From `apps/backend/api-server`, first verify the Compose project and volume names, then:

```powershell
docker compose down -v
docker compose ps -a
```

Expected: only this compose project's container/network/volume are removed. This local test data is disposable; never target another Docker project or user database.

- [ ] **Step 7: Update durable documentation from fresh evidence.**

Record:

- api-server is implemented for Phase 1 Project/Workspace binding CRUD and folder intents;
- exact dependency/lock/migration and PostgreSQL verification;
- Tauri owns api-server lifecycle and native picker; Agent Server gets URL only;
- root `AGENTS.md` now registers `apps/backend/api-server/**`, its nearest instructions, and its local architecture without changing any other scope rule;
- no Frontend Project UX, Thread migration, snapshot/E2B production access, profile, or Approval Card exists;
- local development prerequisites and exact start/migrate/test commands;
- production PostgreSQL delivery, installer, and real user-visible picker flow remain unverified/out of scope;
- exact pass/fail/skip counts and known unrelated failures.

Do not mark Phase 2 authorized unless every Phase 1 completion gate below is satisfied.

- [ ] **Step 8: Update graph and run documentation/diff gates.**

From repository root:

```powershell
graphify update .
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check -- apps/backend/api-server apps/desktop/src-tauri docs
git diff --check
git status --short
git diff --cached --name-only
```

Expected: graph update and focused docs/diff checks pass; cached diff remains empty unless Git mutation was separately authorized. A failure caused by pre-existing unrelated dirty content is recorded separately, never silently repaired.

- [ ] **Step 9: Proposed final commit checkpoint.**

```powershell
git add apps/backend/api-server apps/desktop/src-tauri docs AGENTS.md graphify-out
git diff --cached --stat
git diff --cached
git commit -m "feat: complete phase 1 project vertical slice"
```

Run only with separate Git authorization. Because `graphify-out` is ignored, add it only if repository policy and explicit authorization require generated graph artifacts; otherwise do not force-add it.

## Completion Gates

| Gate | Required fresh evidence | Blocks Phase 2 when |
| --- | --- | --- |
| 1. Independent unit | own AGENTS/architecture/pyproject/lock/env; no cross-project import or shared venv/db | boundary test or lock check fails |
| 2. Real persistence | Alembic head on operator-managed PostgreSQL 18; named FK/check/index constraints | SQLite/mock substitutes or migration drift exists |
| 3. Managed Project | create/list/detail/rename/sort/archive; UUID-only root; rollback cleanup | name enters root or archive deletes data |
| 4. Linked Project | Tauri-only intent, TTL, single-use, duplicate-root, linked create | raw path reaches public/WebView or concurrency is unproven |
| 5. Relink | old binding revoked, pointer atomically switches, version increments, rollback preserves old state | partial relink or stale intent consumption is possible |
| 6. API security | public/internal principal separation, safe errors/logs/OpenAPI/CORS/Host | token/path/database detail leaks or loopback is treated as auth |
| 7. Tauri lifecycle | fixed child, exact readiness, independent retry/state/event, tree cleanup | unowned process, broad command, or false-ready responder remains |
| 8. Picker boundary | cancel creates nothing; selection performs one internal call; serialized result is safe | dialog/path exposed directly to JS |
| 9. Agent compatibility | existing Agent Server still starts; URL injected only when API ready; no API token injected | Project/file state is copied into Agent or chat regresses |
| 10. Product truth | docs/tests reflect only verified Phase 1; known broad failures and production gaps stay explicit | target/plan/mock evidence is presented as production capability |

## Terminal Outcome

Phase 1 may be marked **GO** only when all ten gates pass on one reviewed dependency lock, the real PostgreSQL and real Tauri-owned child smokes pass, no task-owned process/container remains, and durable docs have fresh evidence. GO authorizes writing a separate Phase 2 Frontend Project UX and Thread migration plan; it does not authorize directly implementing Phase 2–6.

If any security, path secrecy, database invariant, migration, lifecycle cleanup, or cross-principal gate fails, the terminal result is **NO-GO**. Keep implemented partial code accurately documented, do not add a mock fallback, and write a narrow closure plan for the failed boundary.

## Execution Outcome

2026-09-09 execution reached the Phase 1 **GO** boundary; this is not authorization to implement Phase 2–6.

- The independent `apps/backend/api-server` was created with its own AGENTS, Python 3.12/uv lock, ignored local configuration, Alembic migrations `0001` and `0002`, and the Project/WorkspaceBinding/FolderIntent modules. `alembic upgrade head` and `alembic current` against the operator-managed PostgreSQL 18 formal database ended at `0002_project_unavailable (head)`.
- API verification on the same lock: unit `39 passed`, integration `10 passed`, full `49 passed` (only two documented third-party deprecation warnings), Ruff format/check, mypy for 36 source files, and `uv lock --check` passed. Integration used only disposable `api_server_test_*` databases through shell-only maintenance access.
- Tauri now owns independent fixed API and Agent child lifecycles, exact API `/ok` readiness, URL-only API endpoint injection, narrow five-command permissions, and Rust-only folder intent submission. `cargo fmt --check`, Clippy, `cargo test` (`18 passed, 1 ignored`) and `cargo check` passed. The ignored live smoke was explicitly run with `API_SERVER_LIVE_SMOKE=1`: it launched the production API child, created a safe internal intent, shut down the owned child, and its single short-lived formal-database intent was then removed by exact ID (`remaining=0`).
- Desktop `typecheck`, Jest (`26 suites / 102 tests`), Prettier, browser E2E (`1 passed`) and `pnpm tauri build --no-bundle` passed; the last command produced `OpenDesign.exe`. Standard E2E remained `11 passed, 2 failed`, exactly the pre-existing model-selector duplicate text and missing user public resource failures. A full `pnpm run lint` rerun made no progress output for two minutes and was stopped as the known broad lint limitation, so it is not reported as pass/fail evidence. Agent Server focused regression passed `254`; full regression passed `289, 9 skipped`.
- Deliberate limits: no Frontend Project catalog/picker, Thread metadata integration, snapshot/lease/changeset, E2B production run, profile/Approval Card, production PostgreSQL delivery/backup, installer, real WebView picker or real-model UX is claimed. No commit, staging, merge, push, container teardown, or user database removal was performed.
