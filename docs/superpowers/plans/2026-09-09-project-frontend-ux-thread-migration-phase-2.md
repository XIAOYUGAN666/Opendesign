# Project Frontend UX and Thread Migration Phase 2 Implementation Plan

> **For Codex:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to execute this plan task-by-task in the current session and current branch. The user explicitly requires no subagents and no worktree. Do not stage, commit, merge, or push unless the user separately authorizes those Git mutations; every task still contains a proposed commit checkpoint so the intended review boundary is explicit.

**Goal:** 把 Phase 1 已完成的 Project / Workspace business API 接入 Desktop 的真实用户流程，使每个新 Thread 在第一次发送前选择一个可用 Project，并把不可变 `project_id` 与 `workspace_binding_version` 写入 LangGraph Thread metadata；同时将历史 Thread 幂等归入系统 `legacy-default` Project，并把侧栏从全局平铺历史改为 Project 投影。在 Phase 3 的 E2B execution plane 尚未实现前，允许用户完成创建、关联、选择和查看，但发送必须以明确中文原因 fail closed。

**Architecture:** API Server 继续拥有 Project、WorkspaceBinding 与 availability；Agent Server 继续拥有 Thread、checkpoint、run 和 migration Store；Tauri Core 只生成并分发最小内存凭据、按既定顺序启动服务、触发一次幂等迁移并保留 raw folder path 边界；Desktop Frontend 只持有 Project catalog、安全 draft selection 和 assistant-ui 投影。生产 Agent Server 使用官方 LangGraph Auth 执行 Thread create/read/search/update 与 run admission，不能把 `project_id` 仅当作前端约定。`MyAssistant.tsx` 仍是唯一 `useStreamRuntime` / `AssistantRuntimeProvider` owner，Project sidebar 复用 assistant-ui Thread store，不创建第二份 Thread 数据源。

**Tech Stack:** Phase 0B 锁定的 LangGraph CLI 0.4.31、LangGraph API 0.10.0、LangGraph Runtime In-Memory 0.30.0、LangGraph SDK Python 0.4.4、`@langchain/langgraph-sdk` 1.9.31、`@langchain/react` 1.0.32、`@assistant-ui/react-langchain` 0.0.28；Phase 1 锁定的 Python 3.12.10、FastAPI 0.141.1、Pydantic 2.13.5、SQLAlchemy 2.0.52 async、psycopg 3.3.5、operator-managed PostgreSQL 18.6；Next.js 16、React 19、Tauri 2、Rust 2021、Jest、Testing Library、Playwright、pytest。

**Spec:** [Project / Workspace / Sandbox / Approval Spec](../specs/2026-09-07-project-workspace-sandbox-approval-design.md)

**Inputs:**

- [Completed Phase 0B compatibility closure](2026-09-09-project-workspace-sandbox-approval-phase-0b-compatibility-closure.md)
- [Completed Phase 1 business vertical slice](2026-09-09-project-business-vertical-slice-phase-1.md)
- [Current implementation status](../../status.md)
- [Current architecture](../../architecture/overview.md)
- [Target architecture](../../architecture/target-architecture.md)
- [Target API Server](../../architecture/target-api-server.md)
- [Testing contract](../../development/testing.md)

**Official implementation references checked on 2026-09-09:**

- [assistant-ui Threads](https://www.assistant-ui.com/docs/runtimes/concepts/threads)
- [assistant-ui persistence adapters](https://www.assistant-ui.com/docs/api-reference/adapters/persistence)
- [LangGraph custom authentication](https://docs.langchain.com/langsmith/custom-auth)
- [LangGraph authorization](https://docs.langchain.com/langsmith/auth)
- [LangGraph custom routes](https://docs.langchain.com/langsmith/custom-routes)
- [LangGraph CLI configuration](https://docs.langchain.com/langsmith/cli)
- [LangGraph Threads](https://docs.langchain.com/langsmith/use-threads)
- [LangGraph JS ThreadsClient](https://langchain-ai.github.io/langgraphjs/reference/classes/langgraph-sdk.client.ThreadsClient.html)

## Planning Status

**Planned on 2026-09-09; not yet executed.** Phase 0B and Phase 1 are GO. Phase 2 may begin only from their current locked dependency and runtime boundaries. This document is an implementation plan, not evidence that Project UX、Thread binding、production Agent authorization 或 legacy migration 已经存在。

## Phase Boundary

### Included in Phase 2

- API Server 的第三个 `agent-internal` principal、安全 runtime-binding validation endpoint 和幂等 `legacy-default` system Project endpoint。
- 生产 Agent Server 的官方 Auth 配置与 UI / migration 两类最小 principal。
- UI Thread create/read/search/update/delete authorization，以及 `project_id` / `workspace_binding_version` create-time validation 和不可变约束。
- Phase 2 明确拒绝新 run 的 server-side admission；拒绝原因稳定为 `E2B_UNAVAILABLE`。
- 历史 `graph_id=agent` Thread 的可恢复、可重入、可审计 migration；只补缺失 metadata，不改 messages、checkpoints、title 或 archive state。
- Tauri 生成 Agent UI / migration token，把 Agent internal token 传给 API Server，并在 API + Agent ready 后触发 migration。
- Desktop API lifecycle client、Project catalog、Project draft selection、ProjectPreflightBar、picker、create/link dialog、recovery action。
- assistant-ui RemoteThreadListAdapter 的 Project metadata 映射与 first-create consistency validation。
- Project 分组 sidebar、每组默认五条、按组展开、archived 分区、migration/unavailable 状态。
- `Thread` 的通用空态后置 slot 与 composer disabled reason；Project domain component 不进入通用 assistant-ui primitive。
- deterministic browser fixture、真实 Agent/API integration、Tauri unit/integration 与人工 Tauri WebView smoke。
- current architecture、status、setup、testing、scope guidance、ADR 与 Spec execution record 的同步。

### Explicitly excluded

- Phase 3：WorkspaceSnapshot、WorkspaceRunLease、WorkspaceChangeSet、apply journal、真实 E2B sandbox create/connect/kill/recreate、文件与 shell tool execution。
- Phase 4–6：application-global permission profile、network generation rotation、Approval Card、approval grants 与 RFEM production execution。
- 在 E2B 不可用时使用 local shell、host filesystem、Docker bind mount、mock sandbox 或“暂时允许发送”的 fallback。
- Thread 在 Project 之间移动。首条消息后 `project_id` 永远不可变；错误选择通过创建新 Thread 纠正。
- WebView 获取 raw path、canonical root、managed data directory、API internal token、Agent migration token、database URL 或 E2B credential。
- API Server 直接读取 LangGraph storage，Agent Server 直接读取 PostgreSQL，Tauri 直接操作任一 service database。
- 第二个 assistant-ui runtime、第二份 Thread list fetch/cache、手写 LangGraph wire protocol或导入 `langgraph_api` 私有包。
- PostgreSQL provisioning、Docker Desktop 自动管理、installer 中数据库安装/升级/备份恢复。
- 完整恢复历史 Thread 当年的真实工作目录。legacy migration 只建立安全归属，不伪造历史 workspace 证据。

## Required Architectural Decisions

Task 2 必须新增 ADR 0009，并在任何 production auth 或 migration source 修改前记录以下决策：

1. **Project binding is a server-enforced Thread invariant.** UI 创建 Thread 时必须同时提交 `graph_id=agent`、`project_id`、`workspace_binding_version`、`archived=false`；Agent Auth 经 API Server 安全 internal endpoint 验证 Project active、binding available、version current。创建后 UI 只能修改 `title` / `archived`，不能新增、删除或改变 Project binding。
2. **Three runtime trust boundaries, no shared super-token.** API Server 有 public、tauri-internal、agent-internal 三个 token；Agent Server 有 ui、migration 两个 token。所有 token 每次 application process 启动生成、只驻留内存、彼此不同、日志脱敏。WebView 只得到 API public 与 Agent ui。
3. **Migration belongs to Agent Server.** 迁移使用官方 Thread SDK 和官方 Store，不读内部 DB；Tauri 只做 startup trigger，API Server 只提供幂等 system Project 与 binding validation。
4. **Phase 2 run admission is intentionally closed.** Project 可创建和选择不代表 execution backend ready。Frontend 的 send gate 与 Agent Auth 的 run gate同时拒绝，直到 Phase 3 用真实 E2B readiness contract 替换固定 `E2B_UNAVAILABLE`。
5. **Sidebar is a projection, not an owner.** API catalog 拥有 Project；assistant-ui runtime 拥有 Thread list、active Thread、pagination、archive 与 selection。sidebar 只按 `RemoteThreadMetadata.custom.projectId` 投影现有 state。

## Global Constraints

- 每个 task 开始前从仓库根运行 `git status --short` 与 `git diff --cached --name-only`。所有既有 tracked/untracked changes 都属于用户；只修改当前 task 列出的文件，不清理、不 stage、不覆盖其他改动。
- 执行前重新阅读 root `AGENTS.md` 与每个受影响 scope 最近的 `AGENTS.md`、current architecture、owning source/config/test。跨 API Server、Agent Server、Tauri 和 Frontend 的 task 必须分别验证 owner。
- 所有 production contract 先写 RED test，再做最小 GREEN 实现。characterization gate 与安全 gate 失败时停止当前 dependent task，不能用 mock 或 private API 绕过。
- 手写修改只用 `apply_patch`。formatter、lock generator 和 Graphify 仅作为机械步骤，运行后立即检查 diff。
- API Server、Agent Server 保持独立 Python project、`uv.lock`、`.venv`、env 与 runtime import。Agent 通过 HTTP contract 调 API，不 import `apps/backend/api-server`。
- 只使用官方 LangGraph Auth、Thread SDK、Store、custom route extension point 和 assistant-ui adapter/runtime API。不得按 URL 正则模拟一套生产 authorization middleware，除非 Task 1 证明锁定版本的官方 Auth 不能表达所需 handler；该情况必须先回到 Spec/ADR 重新评审，不得静默改方案。
- public/internal response 都必须是窄 typed schema。`project_id`、`workspace_binding_version` 可以进入 Thread metadata；raw path、`workspace_binding_id`、canonical identity、token、E2B identifiers 和 permission profile 不可以。
- API、Agent、Tauri 的错误 owner 保持不变。边界只输出稳定 category/code 和安全中文映射，不透出 local path、request body、credential、child command/environment 或 traceback。
- `MyAssistant.tsx` 保持唯一 runtime owner。Project selection controller 可以作为 runtime 外部 store 注入 adapter，但不能拥有 Thread messages/history。
- draft Project selection 只在当前进程内按 assistant-ui local thread id 保存；`New` 必须重置为 null。只允许把“最近 Project id 列表”和“sidebar 展开状态”存入 localStorage，且值必须按当前 API catalog 重新校验。
- Phase 2 production build 没有任何环境变量、query parameter、localStorage key 或 UI toggle 可以绕过 `E2B_UNAVAILABLE`。deterministic E2E readiness 只能通过 test-owned dependency injection/fixture entry，且 build test 必须证明该 injection 不出现在 production path。
- 现有 shadcn `Popover`、`Command`、`Dialog`、`Input`、`Collapsible`、`Alert`、`Button` 足够；不运行 registry install，不复制组件。
- 每个 proposed commit checkpoint 都只是 review boundary。未获得新的 Git mutation 授权时，执行者写明“checkpoint not committed”并继续，不运行 `git add` / `git commit`。

## Runtime and Data Flow

```text
Tauri process start
  ├─ generate API public / Tauri internal / Agent internal tokens
  ├─ start API Server against operator-managed PostgreSQL 18.6
  ├─ generate Agent UI / migration tokens
  ├─ start Agent Server with API URL + Agent-internal token
  └─ when both are ready, POST one idempotent migration trigger

Desktop WebView
  ├─ API public token -> Project catalog/create/update/relink
  ├─ Agent UI token -> assistant-ui Thread read/search/create/update
  ├─ native picker IPC -> Tauri internal token -> short-lived folder intent
  └─ never receives Agent migration/API internal tokens or raw folder path

New local Thread
  ├─ Project selection remains local draft state
  ├─ send gate checks API ready + Agent ready + Project active + binding current
  ├─ Phase 2 execution readiness = E2B_UNAVAILABLE -> Send disabled
  └─ adapter initialize is nevertheless contract-tested:
       stable UUID + exact Project metadata + server revalidation

Legacy migration
  ├─ ensure API system_key=legacy-default Project
  ├─ search graph_id=agent Threads through public SDK
  ├─ patch only Threads missing project_id
  ├─ save cursor/count/status in Agent Store
  └─ rescan from zero before declaring complete
```

## Public Contracts to Freeze Before UI Work

### Thread metadata

```json
{
  "graph_id": "agent",
  "project_id": "8f07b550-0471-4f6f-9fa7-d38f3c347f65",
  "workspace_binding_version": 1,
  "archived": false,
  "title": "optional title"
}
```

Rules:

- remote create requires exactly one valid Project binding and a client-generated stable UUID;
- `project_id` is a UUID string, `workspace_binding_version` is a positive integer;
- `graph_id` must equal the configured assistant id;
- retry with `ifExists: "do_nothing"` must fetch/revalidate the existing Thread rather than trusting the attempted metadata;
- UI update allows only `title` and `archived` and must preserve all other metadata;
- Thread without `project_id` is legacy/pending, readable but not runnable or user-editable until migrated;
- unknown Project id is displayed as unavailable, never silently placed into the active Project.

### API internal runtime binding

```json
{
  "projectId": "8f07b550-0471-4f6f-9fa7-d38f3c347f65",
  "workspaceBindingVersion": 1,
  "projectStatus": "active",
  "bindingAvailability": "available",
  "syncPolicyVersion": 1
}
```

The internal route accepts only Project id plus expected binding version. It never returns root path、binding database id、folder intent、provider secret 或 sandbox data。Expected safe failures are `PROJECT_NOT_FOUND`、`PROJECT_UNAVAILABLE`、`PROJECT_ARCHIVED` and `WORKSPACE_BINDING_CHANGED`。

### Frontend Project wire view and normalized summary

```ts
type ProjectApiView = {
  readonly id: string;
  readonly systemKey: string | null;
  readonly name: string;
  readonly kind: "managed" | "linked";
  readonly status: "active" | "unavailable" | "archived";
  readonly sortOrder: number;
  readonly primaryWorkspace: {
    readonly id: string;
    readonly kind: "managed" | "linked";
    readonly displayName: string;
    readonly displayPath: string;
    readonly status:
      | "active"
      | "unavailable"
      | "missing"
      | "changed"
      | "revoked";
    readonly bindingVersion: number;
    readonly syncPolicyVersion: number;
    readonly lastValidatedAt: string | null;
  };
  readonly createdAt: string | null;
  readonly updatedAt: string | null;
};

type ProjectSummary = {
  readonly projectId: string;
  readonly name: string;
  readonly systemKey: "legacy-default" | null;
  readonly workspaceKind: "managed" | "linked";
  readonly displayPath: string;
  readonly workspaceBindingVersion: number;
  readonly bindingStatus:
    | "active"
    | "unavailable"
    | "missing"
    | "changed"
    | "revoked";
  readonly status: "active" | "unavailable" | "archived";
  readonly sortOrder: number;
  readonly updatedAt: string | null;
};

type ProjectDraftSelection = {
  readonly projectId: string;
  readonly workspaceBindingVersion: number;
};
```

Every network response is parsed from `unknown` with a narrow runtime validator, then mapped from `ProjectApiView` to `ProjectSummary`. The wire validator accepts all and only the existing Phase 1 public fields; the normalized summary deliberately drops `primaryWorkspace.id` and fields the Project picker/sidebar do not consume. Frontend types are consumers of the API contract, not a duplicate source for database or private workspace schema.

### Send gate

```ts
type ProjectSendGate =
  | { readonly allowed: true }
  | {
      readonly allowed: false;
      readonly reason:
        | "PROJECT_REQUIRED"
        | "API_SERVER_UNAVAILABLE"
        | "AGENT_SERVER_UNAVAILABLE"
        | "PROJECT_UNAVAILABLE"
        | "WORKSPACE_BINDING_CHANGED"
        | "MIGRATION_IN_PROGRESS"
        | "E2B_UNAVAILABLE"
        | "RECOVERY_REQUIRED";
    };
```

The UI maps the reason to one visible Chinese explanation and exposes the same text as the disabled Send button's accessible description. `allowed: true` is impossible in production Phase 2 because E2B is not implemented.

### Migration Store record

Namespace: `("migrations", "thread-project-bindings")`; key: `"current"`.

```json
{
  "schemaVersion": 1,
  "status": "idle | running | failed | complete",
  "legacyProjectId": "uuid-or-null",
  "cursor": 0,
  "scannedCount": 0,
  "migratedCount": 0,
  "skippedCount": 0,
  "remainingCount": 0,
  "lastErrorCode": "safe-code-or-null",
  "startedAt": "iso-or-null",
  "updatedAt": "iso",
  "completedAt": "iso-or-null"
}
```

The cursor is resumable progress, not proof of completion. A completion transition requires a fresh orphan rescan from offset zero.

## Output Map

```text
apps/backend/api-server/
├── src/infrastructure/config/settings.py                         # modify: agent token
├── src/infrastructure/auth/principals.py                         # modify: third principal
├── src/modules/projects/{schemas.py,crud.py,service.py}          # modify
├── src/modules/projects/internal_routes.py                       # modify
└── tests/
    ├── unit/infrastructure/{test_settings.py,test_principals.py}
    ├── unit/modules/projects/test_project_system_service.py      # create
    └── integration/test_project_runtime_binding.py               # create

apps/backend/agent-server/
├── langgraph.json                                                # modify: auth/custom app
├── app/
│   ├── security/{__init__.py,auth.py}                            # create
│   ├── projects/{__init__.py,api_client.py,thread_binding.py}    # create
│   ├── migrations/{__init__.py,thread_project_bindings.py}       # create
│   └── http_app.py                                               # create
├── scripts/migrate_thread_project_bindings.py                    # create
└── tests/
    ├── integration/
    │   ├── test_phase2_thread_metadata_contract.py               # create
    │   ├── test_project_thread_authorization.py                  # create
    │   └── test_thread_project_migration.py                      # create
    ├── agent/test_project_binding.py                             # create
    └── test_langgraph_config.py                                  # modify

apps/desktop/src-tauri/
├── src/api_server/{types.rs,launcher.rs,lifecycle.rs}            # modify
├── src/agent_server/{types.rs,launcher.rs,lifecycle.rs}          # modify
├── src/project_migration/{mod.rs,client.rs}                      # create
├── src/lib.rs                                                    # modify
└── tests/
    ├── api_server_lifecycle.rs                                   # modify
    ├── agent_server_lifecycle.rs                                 # modify
    └── project_migration_startup.rs                              # create

apps/desktop/src/
├── components/MyAssistant.tsx                                   # modify, sole runtime owner
├── components/app-sidebar.tsx                                   # modify, composition only
├── components/chat/
│   ├── project-preflight-bar.tsx                                # create
│   ├── project-picker.tsx                                       # create
│   ├── create-project-dialog.tsx                                # create
│   ├── project-thread-tree.tsx                                  # create
│   └── project-recovery-action.tsx                              # create
├── components/assistant-ui/elements/thread.aui.tsx              # modify, generic slots
├── hooks/
│   ├── use-api-server-lifecycle.ts                              # create
│   ├── use-project-catalog.ts                                   # create
│   └── use-project-selection.ts                                 # create
├── lib/api-server/
│   ├── api-server-contract.ts                                   # create
│   ├── api-server-lifecycle.ts                                  # create
│   ├── projects-client.ts                                       # create
│   └── project-contract.ts                                      # create
├── lib/desktop/workspace.ts                                     # create
├── lib/projects/
│   ├── project-selection-store.ts                               # create
│   ├── project-send-gate.ts                                     # create
│   └── project-thread-projection.ts                             # create
└── lib/agent-server/thread-list-adapter.ts                       # modify

apps/desktop/src/**/__tests__/                                    # focused tests beside owners
apps/desktop/tests/e2e/project-preflight.spec.ts                  # create
apps/desktop/tests/e2e/browser-development.spec.ts                # modify fixture auth
apps/backend/agent-server/tests/fixtures/                         # modify/add deterministic auth fixture

docs/
├── architecture/adr/{README.md,0009-enforce-project-bound-thread-metadata.md}
├── architecture/{overview.md,target-architecture.md,target-api-server.md}
├── development/{setup.md,testing.md}
├── status.md
└── superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md

AGENTS.md                                                         # modify stale current claims only
apps/{desktop,backend}/**/{AGENTS.md,docs/*.md}                   # exact files listed in Task 13
```

No new database migration is expected: Phase 1 already stores `projects.system_key` and current binding version. If Task 3 proves a schema change is required, stop and amend this plan before generating Alembic files.

## Gate-to-Task Matrix

| Completion gate | Evidence owner | Task |
| --- | --- | --- |
| Locked Thread update/create semantics characterized | Agent integration | 1 |
| Project-binding/security decision accepted in ADR | Architecture | 2 |
| agent-internal Project validation is safe and real-Postgres backed | API Server | 3 |
| UI cannot forge/reassign Project metadata or start a run | Agent Server | 4 |
| all legacy Threads migrate once without content/state drift | Agent Server | 5 |
| tokens stay scoped/redacted and startup migration is idempotent | Tauri Core | 6 |
| Project catalog/lifecycle/picker contracts are runtime validated | Frontend | 7 |
| New resets selection and initialize writes/revalidates binding | Frontend adapter | 8 |
| empty-state preflight UX is keyboard accessible and fail-closed | Frontend UI | 9–10 |
| sidebar groups the one authoritative Thread store by Project | Frontend sidebar | 11 |
| one runtime; deterministic end-to-end flow; no production bypass | Desktop integration | 12 |
| all owner suites/docs/current claims agree | Cross-scope | 13 |

## Task 1: Freeze Locked LangGraph Thread Semantics

**Files:**

- Create: `apps/backend/agent-server/tests/integration/test_phase2_thread_metadata_contract.py`
- Modify only if fixture support is insufficient: `apps/backend/agent-server/tests/support/agent_server_process.py`
- Read, do not modify: `apps/desktop/src/lib/agent-server/thread-list-adapter.ts`

**Step 1: Reconfirm the clean execution boundary**

Run from repository root:

```powershell
git status --short
git diff --cached --name-only
```

Record pre-existing changes. Do not add this plan or prior Phase files to the index.

**Step 2: Write public-SDK characterization tests**

Start the locked real LangGraph server and cover:

- create with the exact four required metadata keys and an optional title;
- retry the same UUID with `if_exists="do_nothing"` and conflicting attempted Project metadata;
- partial title update;
- partial archive update;
- search by `graph_id` and by metadata Project id;
- fetch after each operation.

Assert that retry returns/preserves the originally stored Project binding and that title/archive operations do not delete `graph_id`, `project_id` or `workspace_binding_version`.

**Step 3: Run the focused characterization**

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/integration/test_phase2_thread_metadata_contract.py
```

Expected: PASS on the locked Phase 0B stack. If partial update replaces metadata, do not continue with the planned partial update calls: amend Tasks 4, 5 and 8 to perform SDK fetch + validated full-metadata update with optimistic recheck. If `if_exists` does not preserve the original metadata, stop Phase 2 and amend the stable-retry contract.

**Step 4: Lock the no-private-API rule**

Add a source assertion to the same test or `test_langgraph_config.py` that production `app/**` and migration script never import `langgraph_api` or access its database.

**Step 5: Re-run and inspect**

Expected: the test remains green without changing production code. Save exact package versions and output in the eventual Execution Outcome.

**Proposed commit checkpoint:** `test(agent): characterize locked thread metadata semantics`

## Task 2: Record the Project-Bound Thread Security Decision

**Files:**

- Create: `docs/architecture/adr/0009-enforce-project-bound-thread-metadata.md`
- Modify: `docs/architecture/adr/README.md`
- Modify: `docs/architecture/overview.md`
- Modify: `docs/architecture/target-architecture.md`
- Modify: `docs/architecture/target-api-server.md`

**Step 1: Write the failing documentation expectation**

Extend the docs test fixture, if one exists for ADR indexes, so an accepted 0009 entry and reciprocal links are required. Otherwise use `rg` assertions in the task notes:

```powershell
rg -n "0009|project_id|agent-internal|E2B_UNAVAILABLE" docs/architecture
```

Expected before edit: the production decision is absent or described only as target/spec.

**Step 2: Write ADR 0009**

Record context, decision, considered alternatives, consequences and rollback boundary for:

- API / Agent principal split;
- create-time Project validation;
- immutable Project binding;
- migration ownership;
- server-side run denial during Phase 2;
- sidebar as projection.

Explicitly reject “frontend-only metadata convention”, “Tauri writes Thread DB”, “API Server owns Thread migration”, and “temporarily permit local execution”.

**Step 3: Update architecture claims**

Describe the post-Phase-2 current flow conditionally as an intended change while executing; convert it to current-state wording only in Task 13 after tests pass. Do not describe Phase 3 snapshot/lease/E2B as implemented.

**Step 4: Validate docs**

```powershell
cd D:\AI\Opendesign
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check -- docs/architecture
```

Expected: both doc checks exit 0 and ADR index is contiguous.

**Proposed commit checkpoint:** `docs(architecture): decide project-bound thread authorization`

## Task 3: Add API Server Agent-Internal Project Validation

**Files:**

- Modify: `apps/backend/api-server/src/infrastructure/config/settings.py`
- Modify: `apps/backend/api-server/src/infrastructure/auth/principals.py`
- Modify: `apps/backend/api-server/src/modules/projects/schemas.py`
- Modify: `apps/backend/api-server/src/modules/projects/crud.py`
- Modify: `apps/backend/api-server/src/modules/projects/service.py`
- Modify: `apps/backend/api-server/src/modules/projects/internal_routes.py`
- Modify: `apps/backend/api-server/tests/conftest.py`
- Modify: `apps/backend/api-server/tests/unit/infrastructure/test_settings.py`
- Modify: `apps/backend/api-server/tests/unit/infrastructure/test_principals.py`
- Create: `apps/backend/api-server/tests/unit/modules/projects/test_project_system_service.py`
- Create: `apps/backend/api-server/tests/integration/test_project_runtime_binding.py`

**Step 1: Write RED principal tests**

Require `api_server_agent_token`, reject equality among any pair of the three tokens, and prove:

- public token cannot call agent-internal endpoints;
- Tauri token cannot call agent-internal endpoints;
- agent token cannot call public Project mutation or folder-intent endpoints;
- absent/wrong bearer is 401 while known wrong-role bearer is 403;
- credentials never appear in error serialization or logs.

Run:

```powershell
cd apps\backend\api-server
uv run --frozen pytest tests/unit/infrastructure/test_settings.py tests/unit/infrastructure/test_principals.py -q
```

Expected: RED because the third principal does not exist.

**Step 2: Implement the third principal minimally**

Extend `PrincipalName` with `"agent-internal"`, use constant-time comparisons against all three values, and add `require_agent_principal`. Keep one typed resolver rather than duplicating endpoint-specific bearer parsing.

**Step 3: Write RED system Project service tests**

Specify:

```python
legacy = await service.ensure_system_project(
    system_key="legacy-default",
    display_name="OpenDesign",
    workspace_kind="managed",
)
```

Assert concurrent/repeated calls return the same Project and active primary binding; a normal user Project named `OpenDesign` remains distinct; when that collision exists, the system `legacy-default` Project is presented as `OpenDesign（默认）` and identity is still determined by `system_key`. No caller may set arbitrary `system_key` through public create/update.

**Step 4: Implement idempotent system Project creation**

Use the existing unique `system_key` constraint and transaction/retry behavior. Do not add a second legacy table or hard-code a database UUID. Reuse managed workspace allocation policy without returning its private root.

**Step 5: Write RED real-Postgres binding tests**

Add:

- `PUT /api/internal/v1/projects/legacy-default` idempotency;
- `GET /api/internal/v1/projects/{project_id}/runtime-binding?bindingVersion=1` success;
- not found, archived, unavailable and stale version failures;
- filesystem availability refresh before success;
- exact response-field allowlist;
- no raw path/canonical root/binding id/token in body or OpenAPI.

Run only against a unique `api_server_test_*` database:

```powershell
$env:API_SERVER_TEST_ADMIN_URL = '<operator-provided maintenance URL>'
uv run --frozen pytest tests/integration/test_project_runtime_binding.py -q
Remove-Item Env:API_SERVER_TEST_ADMIN_URL
```

Expected: RED until service/routes exist. Never point this command at `opendesign`.

**Step 6: Implement safe internal routes**

Both routes require only `agent-internal`. The runtime-binding route accepts a validated UUID and positive binding version, refreshes linked-root availability using Phase 1 policy, and returns only the frozen safe schema.

**Step 7: Run API gates**

```powershell
uv run --frozen pytest tests/unit -q
$env:API_SERVER_TEST_ADMIN_URL = '<operator-provided maintenance URL>'
uv run --frozen pytest tests/integration -q
Remove-Item Env:API_SERVER_TEST_ADMIN_URL
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
uv lock --check
```

Expected: all commands exit 0. No Alembic revision is generated.

**Proposed commit checkpoint:** `feat(api): expose agent-scoped project binding validation`

## Task 4: Enforce Project-Bound Thread Authorization in Agent Server

**Files:**

- Modify: `apps/backend/agent-server/langgraph.json`
- Create: `apps/backend/agent-server/app/security/__init__.py`
- Create: `apps/backend/agent-server/app/security/auth.py`
- Create: `apps/backend/agent-server/app/projects/__init__.py`
- Create: `apps/backend/agent-server/app/projects/api_client.py`
- Create: `apps/backend/agent-server/app/projects/thread_binding.py`
- Modify: `apps/backend/agent-server/tests/test_langgraph_config.py`
- Create: `apps/backend/agent-server/tests/agent/test_project_binding.py`
- Create: `apps/backend/agent-server/tests/integration/test_project_thread_authorization.py`

**Step 1: Write RED config and pure validation tests**

Require `langgraph.json` to reference the official Auth object, keep exact CORS, enable auth for custom routes, and disable any development bypass. Pure tests cover exact metadata keys/types, allowed UI patch keys, immutable comparison, and safe error mapping.

Run:

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/test_langgraph_config.py tests/agent/test_project_binding.py
```

Expected: RED because production Auth is absent.

**Step 2: Implement authentication**

Create one official `Auth` instance. `@auth.authenticate` accepts exactly:

- bearer matching `AGENT_SERVER_UI_TOKEN` -> identity/role `ui`;
- bearer matching `AGENT_SERVER_MIGRATION_TOKEN` -> identity/role `migration`.

Use constant-time comparison, fail unknown tokens as unauthenticated, and never return or log token values.

**Step 3: Implement authorization handlers**

Default deny. Add explicit handlers for the locked server's official resources/actions:

- UI search/read only `graph_id=agent` Threads;
- UI create only exact Project metadata after calling the API internal runtime-binding endpoint with `API_SERVER_AGENT_TOKEN`;
- UI update only `title` / `archived` while preserving binding;
- UI delete only bound, non-migrating Threads;
- UI Store access denied;
- migration principal Thread search/read/update and the one migration Store namespace only;
- migration principal create/delete/run denied;
- UI create_run/run/resume denied with safe `E2B_UNAVAILABLE` in Phase 2.

Do not trust `requested_project_id` in run context as authorization; at most compare it to the already stored metadata.

**Step 4: Write real-server authorization tests**

The fixture must launch a real locked Agent server plus a real API Server test database. Cover:

- missing/wrong/cross-role token;
- valid UI create;
- malformed/extra metadata;
- forged Project id;
- archived/unavailable/stale binding;
- retry UUID with a different Project;
- title/archive preserving the binding;
- attempted Project reassignment/removal;
- search cannot escape `graph_id=agent`;
- UI and migration Store boundaries;
- direct create_run/stream/command is rejected even if a caller bypasses the disabled button.

Run:

```powershell
uv run python -m pytest -q tests/integration/test_project_thread_authorization.py
```

Expected: GREEN only against official public server/API contracts. If the locked official Auth handler vocabulary cannot express one rule, stop and amend the ADR/plan rather than installing a private middleware.

**Step 5: Regression**

```powershell
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
```

Expected: existing Agent behavior stays green; no model credential is required.

**Proposed commit checkpoint:** `feat(agent): enforce immutable project-bound threads`

## Task 5: Implement Resumable Legacy Thread Migration

**Files:**

- Create: `apps/backend/agent-server/app/migrations/__init__.py`
- Create: `apps/backend/agent-server/app/migrations/thread_project_bindings.py`
- Create: `apps/backend/agent-server/app/http_app.py`
- Create: `apps/backend/agent-server/scripts/migrate_thread_project_bindings.py`
- Create: `apps/backend/agent-server/tests/integration/test_thread_project_migration.py`
- Modify: `apps/backend/agent-server/langgraph.json`

**Step 1: Write RED migration tests**

Seed:

- legacy Threads with missing `project_id` and varied title/archive/message/checkpoint state;
- already-bound Threads across multiple Projects;
- a partially completed job record;
- a simulated failure after one page;
- a Thread created between the last page and completion rescan.

Snapshot each Thread's messages, checkpoints, title, archive state and non-Project metadata before migration.

**Step 2: Implement the migration service**

The service must:

1. acquire one process-local execution lock;
2. load/validate the versioned Store record;
3. ensure `legacy-default` through API internal HTTP;
4. search only `graph_id=agent` Threads in stable order and bounded pages;
5. skip already-bound Threads;
6. patch only missing `project_id` / `workspace_binding_version` using Task 1's proven update semantics;
7. persist progress after every successful page;
8. mark failure with a safe code and resumable cursor;
9. rescan from zero for orphans before `complete`;
10. make a repeated trigger a no-op after a zero-orphan rescan.

It must never write Thread state/messages/checkpoints or infer an old cwd.

**Step 3: Add narrow custom routes**

`app/http_app.py` exposes:

- `POST /application/migrations/thread-project-bindings`: migration role only; starts/joins the idempotent job and returns safe status;
- `GET /application/migrations/thread-project-bindings`: UI may read only the safe status needed for “正在迁移”.

Keep `http.enable_custom_route_auth=true`. Route code still checks the authenticated role defensively and never accepts Project ids, cursors or raw metadata from the caller.

**Step 4: Add a dry-run-first operator script**

The script calls the same public custom route/SDK boundary; default output is counts only and performs no update. `--apply` is required to trigger. It accepts URL/token from environment, never command-line values, and redacts errors.

**Step 5: Run migration tests**

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/integration/test_thread_project_migration.py
```

Expected assertions:

- every original missing-binding Thread lands under the one legacy Project;
- existing binding stays unchanged;
- title/archive/messages/checkpoints are byte/structure equivalent;
- restart resumes from stored progress;
- completion rescan catches the late orphan;
- rerun produces zero new updates;
- UI cannot trigger or alter migration;
- migration token cannot run the graph.

**Step 6: Run full non-live Agent suite**

```powershell
uv run python -m pytest -q
```

Expected: all non-live tests pass; existing live markers remain skipped unless explicitly opted in.

**Proposed commit checkpoint:** `feat(agent): migrate legacy threads into the system project`

## Task 6: Wire Scoped Credentials and Startup Migration Through Tauri

**Files:**

- Modify: `apps/desktop/src-tauri/src/api_server/types.rs`
- Modify: `apps/desktop/src-tauri/src/api_server/launcher.rs`
- Modify: `apps/desktop/src-tauri/src/api_server/lifecycle.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/types.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/launcher.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/lifecycle.rs`
- Create: `apps/desktop/src-tauri/src/project_migration/mod.rs`
- Create: `apps/desktop/src-tauri/src/project_migration/client.rs`
- Modify: `apps/desktop/src-tauri/src/lib.rs`
- Modify: `apps/desktop/src-tauri/tests/api_server_lifecycle.rs`
- Modify: `apps/desktop/src-tauri/tests/agent_server_lifecycle.rs`
- Create: `apps/desktop/src-tauri/tests/project_migration_startup.rs`

**Step 1: Write RED token-scope tests**

Require:

- API credentials generate three distinct 256-bit values;
- Agent credentials generate distinct UI and migration values;
- `ApiServerConnection` serializes only API public token;
- `AgentServerConnection` serializes only Agent UI token;
- Rust-private wrappers redact `Debug`;
- launcher env includes the precise child-only tokens;
- sanitizer redacts every new env marker/value.

Run:

```powershell
cd apps\desktop\src-tauri
cargo test --test api_server_lifecycle --test agent_server_lifecycle
```

Expected: RED on missing credentials/DTO field.

**Step 2: Extend launch contracts**

API child env:

```text
API_SERVER_PUBLIC_TOKEN
API_SERVER_TAURI_TOKEN
API_SERVER_AGENT_TOKEN
```

Agent child env:

```text
API_SERVER_URL
API_SERVER_AGENT_TOKEN
AGENT_SERVER_UI_TOKEN
AGENT_SERVER_MIGRATION_TOKEN
AGENT_SERVER_URL
```

`AGENT_SERVER_URL` is the canonical self loopback URL required only by its custom app/migration SDK. It must be derived by Tauri, not accepted from ambient env.

**Step 3: Fix retry composition narrowly**

The existing Agent retry loses the API endpoint. Store only the last validated loopback API endpoint plus agent-internal credential in Rust-private lifecycle state, or reacquire them from the ready API lifecycle in the retry command. Do not introduce a generic supervisor. A retry after API recovery must launch Agent with the same scoped contract as initial startup.

**Step 4: Write RED migration startup tests**

Cover:

- no trigger until both services are ready;
- exactly one in-flight trigger for concurrent readiness;
- retry on safe transient failure with bounded attempts during the same startup;
- no trigger when API failed;
- no raw status/token in public lifecycle events;
- migration failure does not claim Agent unavailable, but Frontend receives migration status and remains read-only;
- app exit cancels trigger work before child cleanup.

**Step 5: Implement the narrow migration client**

After sequential API then Agent readiness, Tauri POSTs the fixed route with its private migration token. Tauri does not enumerate Threads or parse migration business state beyond safe status/category. If API was unavailable at startup, an explicit API retry followed by Agent retry may retrigger; no background daemon is added.

**Step 6: Run Tauri gates**

```powershell
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

Expected: all commands exit 0. Existing ignored real-child smoke remains opt-in.

**Proposed commit checkpoint:** `feat(tauri): scope agent credentials and trigger project migration`

## Task 7: Build Typed Frontend API and Workspace Clients

**Files:**

- Create: `apps/desktop/src/lib/api-server/api-server-contract.ts`
- Create: `apps/desktop/src/lib/api-server/api-server-lifecycle.ts`
- Create: `apps/desktop/src/lib/api-server/project-contract.ts`
- Create: `apps/desktop/src/lib/api-server/projects-client.ts`
- Create: `apps/desktop/src/lib/desktop/workspace.ts`
- Create: `apps/desktop/src/hooks/use-api-server-lifecycle.ts`
- Create: `apps/desktop/src/hooks/use-project-catalog.ts`
- Create: `apps/desktop/src/lib/api-server/__tests__/api-server-contract.test.ts`
- Create: `apps/desktop/src/lib/api-server/__tests__/projects-client.test.ts`
- Create: `apps/desktop/src/lib/desktop/__tests__/workspace.test.ts`
- Create: `apps/desktop/src/hooks/__tests__/use-api-server-lifecycle.test.tsx`
- Create: `apps/desktop/src/hooks/__tests__/use-project-catalog.test.tsx`

**Step 1: Write RED runtime-contract tests**

Reject:

- non-loopback API URL;
- malformed lifecycle phase/connection/token;
- wildcard or unknown Project status/kind;
- missing required fields, unknown fields, or a private field such as `canonicalRoot`;
- invalid UUID/version/timestamp;
- malformed picker IPC results.

Accept only the Phase 1 safe public DTO and picker `selected | cancelled` union.

**Step 2: Implement the API lifecycle client/hook**

Mirror the established Agent lifecycle structure: Tauri invoke/status/event/retry in Tauri mode and a test/browser fixture provider only where existing browser-development architecture allows it. Keep the public token in React memory, never localStorage, URL, cookie or error.

**Step 3: Implement the Project client**

Provide narrow methods:

```ts
listProjects({ includeArchived }): Promise<readonly ProjectSummary[]>
createManagedProject({ name }): Promise<ProjectSummary>
createLinkedProject({ name, folderIntentId }): Promise<ProjectSummary>
renameProject(projectId, name): Promise<ProjectSummary>
archiveProject(projectId): Promise<ProjectSummary>
relinkProject(projectId, folderIntentId): Promise<ProjectSummary>
```

Use bearer headers, explicit timeout/abort, stable error categories and runtime parsing from `unknown`. Do not create a generic authenticated fetch client exposed outside `lib/api-server`.

**Step 4: Implement Project catalog ownership**

`useProjectCatalog` owns load/reload/request state and derives:

- active Projects in API order;
- archived Projects separately;
- id map for projection;
- unavailable state;
- safe retry action.

It does not own Thread data or selected messages.

**Step 5: Implement the native picker bridge**

`pickWorkspaceFolder()` invokes only the existing Tauri command and returns the safe folder-intent summary. Browser test mode uses an injected fixture function; production browser fallback returns a typed unavailable error, never a fake local path.

**Step 6: Run focused Frontend tests**

```powershell
cd apps\desktop
pnpm exec jest --runInBand src/lib/api-server/__tests__/api-server-contract.test.ts src/lib/api-server/__tests__/projects-client.test.ts src/lib/desktop/__tests__/workspace.test.ts src/hooks/__tests__/use-api-server-lifecycle.test.tsx src/hooks/__tests__/use-project-catalog.test.tsx
pnpm run typecheck
```

Expected: all focused tests and typecheck pass.

**Proposed commit checkpoint:** `feat(desktop): add typed project API lifecycle and catalog`

## Task 8: Add Draft Selection and Project Metadata to the Thread Adapter

**Files:**

- Create: `apps/desktop/src/lib/projects/project-selection-store.ts`
- Create: `apps/desktop/src/hooks/use-project-selection.ts`
- Modify: `apps/desktop/src/lib/agent-server/thread-list-adapter.ts`
- Modify: `apps/desktop/src/lib/agent-server/__tests__/thread-list-adapter.test.ts`
- Create: `apps/desktop/src/lib/projects/__tests__/project-selection-store.test.ts`
- Create: `apps/desktop/src/hooks/__tests__/use-project-selection.test.tsx`

**Step 1: Write RED selection-store tests**

Cover:

- selection keyed by assistant-ui local Thread id;
- New local Thread begins null even if the previous Thread had a Project;
- changing selection before first message replaces the draft only;
- remote/started Thread derives immutable selection from metadata;
- no Project id is persisted as a default;
- catalog removal/unavailable invalidates a draft;
- retries return the same snapshot/version until explicit reselection.

**Step 2: Implement a minimal external store**

The adapter is constructed outside the inner runtime hooks, so inject a stable controller:

```ts
type ProjectSelectionPort = {
  getForInitialize(localThreadId: string): ProjectDraftSelection | null;
  bindRemote(localThreadId: string, remoteId: string, binding: ProjectDraftSelection): void;
  reset(localThreadId: string): void;
  subscribe(listener: () => void): () => void;
};
```

This store holds only draft/binding identity. It must not copy Thread title, status, messages or pagination.

**Step 3: Write RED adapter tests**

Require `toRemoteThreadMetadata` to map:

```ts
custom: {
  projectId?: string;
  workspaceBindingVersion?: number;
  migrationState?: "pending";
}
```

Test initialize with no selection (`PROJECT_REQUIRED`), exact metadata on create, stable UUID retry, `ifExists` collision revalidation, wrong existing Project (`THREAD_PROJECT_MISMATCH`), stale version, title/archive preservation, legacy pending mapping and authorization header forwarding to every SDK call.

**Step 4: Implement adapter changes**

Create the LangGraph `Client` with `defaultHeaders.Authorization = Bearer <ui token>`. On initialize:

1. read the immutable draft snapshot;
2. require Project;
3. reuse stable remote UUID;
4. create with exact metadata and `ifExists: "do_nothing"`;
5. validate returned/fetched metadata equals the draft;
6. bind local to remote only after validation.

List/fetch expose `custom` through official `RemoteThreadMetadata`. Rename/archive/unarchive remain partial metadata updates only because Task 1 proved preservation.

**Step 5: Run focused tests**

```powershell
cd apps\desktop
pnpm exec jest --runInBand src/lib/projects src/hooks/__tests__/use-project-selection.test.tsx src/lib/agent-server/__tests__/thread-list-adapter.test.ts
pnpm run typecheck
```

Expected: all pass; adapter has no API Server client and selection store has no LangGraph client.

**Proposed commit checkpoint:** `feat(desktop): bind remote threads to project drafts`

## Task 9: Add Generic Thread Slots and the Preflight Picker

**Files:**

- Modify: `apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx`
- Create: `apps/desktop/src/components/chat/project-preflight-bar.tsx`
- Create: `apps/desktop/src/components/chat/project-picker.tsx`
- Create: `apps/desktop/src/lib/projects/project-send-gate.ts`
- Create: `apps/desktop/src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx`
- Create: `apps/desktop/src/components/chat/__tests__/project-preflight-bar.test.tsx`
- Create: `apps/desktop/src/components/chat/__tests__/project-picker.test.tsx`
- Create: `apps/desktop/src/lib/projects/__tests__/project-send-gate.test.ts`

**Step 1: Write RED generic Thread tests**

Extend `ThreadComponents` / `ThreadProps` with domain-neutral contracts:

```ts
type ThreadComponents = {
  // existing slots...
  EmptyStateAfterComposer?: ComponentType;
};

type ThreadProps = {
  // existing props...
  sendDisabledReason?: string;
};
```

Assert empty order is Welcome -> Composer -> after-composer slot, the slot is absent after the first message, and disabled reason is announced/accessibly associated without replacing editable composer input.

**Step 2: Implement the generic slot**

Keep Project imports out of `thread.aui.tsx`. Preserve current responsive widths, auto-focus, model selector, Send/Stop behavior and non-empty sticky footer.

**Step 3: Write RED send-gate tests**

Use a table covering every reason and precedence:

1. migration/recovery;
2. API/Agent lifecycle;
3. selection absent;
4. Project archived/unavailable/version mismatch;
5. execution readiness.

For an otherwise valid Phase 2 selection, expected final reason is always `E2B_UNAVAILABLE`.

**Step 4: Write RED picker/preflight tests**

Require:

- bar appears only on empty Thread and remains after selection;
- label shows “选择项目” or selected Project name;
- active Projects ordered by recent selection then API order;
- kind/unavailable text is visible;
- keyboard open/search/select/Escape works;
- unavailable Project cannot be selected;
- fixed “新建托管项目” and “关联本地文件夹” actions;
- reason text is visible and linked to disabled Send;
- no Project auto-selection on New.

**Step 5: Implement with existing primitives**

Use existing `Popover` + `Command` + `Button`. Persist only a bounded recent Project-id array, sanitize against catalog on read, and do not store binding version/path/token.

**Step 6: Run focused tests**

```powershell
cd apps\desktop
pnpm exec jest --runInBand src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx src/components/chat/__tests__/project-preflight-bar.test.tsx src/components/chat/__tests__/project-picker.test.tsx src/lib/projects/__tests__/project-send-gate.test.ts
pnpm run typecheck
```

Expected: all pass, including editable textarea with disabled Send.

**Proposed commit checkpoint:** `feat(desktop): add project preflight picker and send gate`

## Task 10: Implement Create, Link, and Recovery UX

**Files:**

- Create: `apps/desktop/src/components/chat/create-project-dialog.tsx`
- Create: `apps/desktop/src/components/chat/project-recovery-action.tsx`
- Create: `apps/desktop/src/components/chat/__tests__/create-project-dialog.test.tsx`
- Create: `apps/desktop/src/components/chat/__tests__/project-recovery-action.test.tsx`
- Modify: `apps/desktop/src/components/chat/project-preflight-bar.tsx`
- Modify only if contract requires: `apps/desktop/src/hooks/use-project-catalog.ts`

**Step 1: Write RED dialog tests**

Cover:

- managed form validates trimmed Chinese-visible name;
- linked flow calls native picker first, passes only `folderIntentId` to API;
- picker cancel leaves dialog/data unchanged and sends no API request;
- dialog explains linked directory stays local now and future execution uses E2B snapshot, without claiming Phase 3 exists;
- duplicate-root conflict selects the returned existing Project;
- successful create selects exact returned id/version and closes;
- request failure preserves input and offers retry;
- double submit creates one in-flight request.

**Step 2: Implement managed and linked variants**

Use one dialog with an explicit mode, not two separate owners. Never render or log raw folder path; show only API/picker safe `displayPath`. Do not accept folder input as text.

**Step 3: Write RED recovery tests**

Map:

- API unavailable -> retry API;
- Agent unavailable -> retry Agent;
- Project unavailable -> relink action;
- binding changed -> reload Project and require explicit reselection;
- migration in progress -> status only;
- recovery required -> safe restart/retry guidance;
- E2B unavailable -> explanation only, no fake repair button.

**Step 4: Implement recovery actions**

Recovery components invoke only the owning hook/IPC/API method. No component receives internal tokens, and no “继续发送” override exists.

**Step 5: Run focused tests**

```powershell
cd apps\desktop
pnpm exec jest --runInBand src/components/chat/__tests__/create-project-dialog.test.tsx src/components/chat/__tests__/project-recovery-action.test.tsx
pnpm run typecheck
```

Expected: all pass.

**Proposed commit checkpoint:** `feat(desktop): create link and recover project selections`

## Task 11: Project the Authoritative Thread Store Into the Sidebar

**Files:**

- Create: `apps/desktop/src/lib/projects/project-thread-projection.ts`
- Create: `apps/desktop/src/components/chat/project-thread-tree.tsx`
- Modify: `apps/desktop/src/components/app-sidebar.tsx`
- Modify: `apps/desktop/src/components/__tests__/app-sidebar.test.tsx`
- Create: `apps/desktop/src/lib/projects/__tests__/project-thread-projection.test.ts`
- Create: `apps/desktop/src/components/chat/__tests__/project-thread-tree.test.tsx`

**Step 1: Write RED pure projection tests**

Given API Projects plus `state.threads.threadItems`, require:

- active Project auto-expanded;
- active Projects ordered by API order;
- five loaded regular Threads per collapsed group;
- expansion shows all currently loaded matching Threads;
- legacy missing metadata in a “正在迁移” read-only group;
- unknown Project id in “项目不可用” group;
- archived Threads in a separate archived section;
- empty Project renders a stable empty state;
- system `legacy-default` displays `OpenDesign` when unambiguous; when a same-name ordinary Project exists, the system Project displays `OpenDesign（默认）` while the ordinary Project keeps its own name;
- projection never mutates or duplicates Thread items.

**Step 2: Write RED assistant-ui composition tests**

Use `ThreadListPrimitive.Items` render context and prove:

- each Thread item is rendered through the official primitive;
- selection/rename/archive/unarchive still call the existing runtime;
- “展开显示” first expands loaded items, then invokes the one global `loadMore` when more remote rows may exist;
- pagination request remains globally deduplicated;
- sidebar Project expansion preference is the only persisted sidebar state;
- New calls selection reset and then official `switchToNewThread` exactly once.

**Step 3: Implement the tree**

`ProjectThreadTree` receives Project catalog state and reads assistant-ui Thread items through public state. It may render `ThreadListPrimitive.Items` once per visible group with an id filter, but it cannot call LangGraph directly. `app-sidebar.tsx` remains layout/composition and keeps existing footer/header behavior.

**Step 4: Handle migration and unavailable rows honestly**

Pending legacy rows are navigable for read-only history if official runtime can fetch them, but rename/archive/run controls are disabled with “正在迁移”. Unknown/unavailable Project rows remain visible with recovery context; never reassign them in UI.

**Step 5: Run focused tests**

```powershell
cd apps\desktop
pnpm exec jest --runInBand src/lib/projects/__tests__/project-thread-projection.test.ts src/components/chat/__tests__/project-thread-tree.test.tsx src/components/__tests__/app-sidebar.test.tsx
pnpm run typecheck
```

Expected: all pass and no second `Client.threads.search` exists outside the RemoteThreadListAdapter/migration test fixture.

**Proposed commit checkpoint:** `feat(desktop): group authoritative threads by project`

## Task 12: Compose the Single Runtime and Prove the Vertical UX

**Files:**

- Modify: `apps/desktop/src/components/MyAssistant.tsx`
- Modify: `apps/desktop/src/components/__tests__/MyAssistant.test.tsx`
- Modify: `apps/desktop/tests/e2e/browser-development.spec.ts`
- Create: `apps/desktop/tests/e2e/project-preflight.spec.ts`
- Create: `apps/backend/agent-server/tests/fixtures/project_preflight_agent.py`
- Create: `apps/backend/agent-server/tests/fixtures/project_preflight_http_app.py`
- Create: `apps/backend/agent-server/tests/fixtures/project_preflight.langgraph.json`
- Create: `apps/backend/agent-server/tests/fixtures/start_project_preflight_e2e.ps1`

**Step 1: Write RED provider tests**

Require:

- API and Agent readiness are both consumed;
- Agent UI bearer reaches `useStreamRuntime.defaultHeaders` and adapter;
- one stable Project selection controller is shared by picker and adapter;
- `isSendDisabled` reflects the gate;
- Thread receives only generic slot/reason props;
- lifecycle failure renders existing shell plus recovery state without constructing a second runtime;
- active remote Thread reads Project from metadata, not prior draft state.

**Step 2: Compose in `ReadyAssistantRuntime`**

Preserve the single `useStreamRuntime` call. Pass:

```ts
useStreamRuntime({
  apiUrl,
  assistantId,
  defaultHeaders: { Authorization: bearer },
  isSendDisabled: !sendGate.allowed,
  unstable_threadListAdapter: threadListAdapter,
});
```

The exact option name must be confirmed against installed types during Task 1/implementation. Do not cast through `any`. Bridge assistant-ui `mainThreadId` to the external selection controller inside the one provider.

**Step 3: Upgrade deterministic browser fixtures**

The fixture must supply:

- scoped API public and Agent UI tokens;
- one active Project and binding;
- controlled migration status;
- an explicit test-only execution-readiness port.

Production code defaults to E2B unavailable. Test injection is imported only from the fixture/browser-development boundary and is impossible through production env or WebView input.

**Step 4: Write real-browser Phase 2 cases**

Cover:

1. New has no selection and disabled Send;
2. picker keyboard selection updates the bar but Send remains disabled for E2B;
3. managed create selects returned Project;
4. linked cancel sends nothing;
5. linked success never exposes raw path;
6. another New resets selection;
7. adapter fixture readiness can create exactly one bound Thread and stream one deterministic reply;
8. refresh groups the Thread under the Project;
9. Project unavailable disables Send and offers relink;
10. legacy migration status appears read-only then resolves after fixture completion;
11. direct unauthenticated/forged run is rejected by Agent;
12. there is one runtime and no duplicate Thread fetch.

**Step 5: Run focused Desktop gates**

```powershell
cd apps\desktop
pnpm exec jest --runInBand src/components/__tests__/MyAssistant.test.tsx
pnpm run typecheck
pnpm run test:e2e:browser -- tests/e2e/project-preflight.spec.ts
```

Expected: focused unit/type/browser tests pass. The fixture proves wiring, not production E2B.

**Step 6: Run structural ownership checks**

```powershell
rg -n "useStreamRuntime|AssistantRuntimeProvider" apps/desktop/src
rg -n "new Client|threads\\.search" apps/desktop/src
rg -n "rawPath|canonicalRoot|API_SERVER_AGENT_TOKEN|AGENT_SERVER_MIGRATION_TOKEN" apps/desktop/src
```

Expected:

- one production `useStreamRuntime` and one `AssistantRuntimeProvider` owner in `MyAssistant.tsx`;
- production Thread search stays in the one adapter;
- no internal token or raw workspace field in Frontend source.

**Proposed commit checkpoint:** `feat(desktop): compose project preflight in the single runtime`

## Task 13: Full Verification, Real Smoke, and Current-State Documentation

**Files:**

- Modify: `AGENTS.md`
- Modify: `apps/desktop/AGENTS.md`
- Modify: `apps/desktop/src/AGENTS.md`
- Modify: `apps/desktop/src-tauri/AGENTS.md`
- Modify: `apps/backend/agent-server/AGENTS.md`
- Modify if current claims changed: `apps/backend/api-server/AGENTS.md`
- Modify: `apps/desktop/docs/architecture.md`
- Modify: `apps/desktop/docs/frontend-engineering.md`
- Modify: `apps/desktop/docs/tauri-engineering.md`
- Modify: `apps/backend/agent-server/docs/architecture.md`
- Modify: `apps/backend/api-server/docs/architecture.md`
- Modify: `docs/status.md`
- Modify: `docs/development/setup.md`
- Modify: `docs/development/testing.md`
- Modify: `docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md`
- Modify: this plan's `Execution Outcome` only after evidence exists

**Step 1: Run all owner suites from their owning directories**

API Server:

```powershell
cd D:\AI\Opendesign\apps\backend\api-server
uv run --frozen pytest tests/unit -q
$env:API_SERVER_TEST_ADMIN_URL = '<operator-provided maintenance URL>'
uv run --frozen pytest tests/integration -q
Remove-Item Env:API_SERVER_TEST_ADMIN_URL
uv run --frozen pytest -q
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
uv lock --check
```

Agent Server:

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

Tauri:

```powershell
cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

Desktop:

```powershell
cd D:\AI\Opendesign\apps\desktop
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e:browser
pnpm run test:e2e
pnpm tauri build --no-bundle
```

Do not hide known or new failures. The existing broad lint `MyAssistant.tsx` hook issue and standard E2E model-selector failure must be rechecked: if still reproduced and untouched, report it as a pre-existing limitation; the temporarily out-of-scope public-resource test is removed per operator direction and is not a Phase 2 gate.

**Step 2: Perform an authorized real Tauri WebView smoke**

Prerequisites:

- operator-managed PostgreSQL 18.6 container is running;
- `opendesign` database is at Alembic head;
- project-local ignored env contains the operator-approved database URL;
- no real E2B resources are created in Phase 2.

Verify manually with `pnpm tauri dev`:

- API then Agent become ready;
- existing legacy Threads migrate and retain title/history/archive;
- create managed Project;
- link a real folder through native picker without raw path entering DevTools/network/Thread metadata;
- choose Project on a new Thread;
- New resets selection;
- sidebar grouping/pagination/archive;
- unavailable linked directory/relink;
- Send remains disabled with E2B explanation;
- a direct forged Agent run request is rejected;
- restart causes no duplicate legacy updates.

Record exact test-owned Project/intent/Thread identifiers before cleanup. Delete only explicit smoke records that the operator authorizes; never delete by broad name or touch the user's formal Projects/Threads.

**Step 3: Update durable documentation**

Only after green evidence:

- mark Phase 2 capabilities as current in `status.md` with source/config/test links;
- update architecture owner/protocol/error/state diagrams;
- document all five memory-only token roles without values;
- document normal startup and retry/migration behavior;
- document Project picker/sidebar/first-send UX;
- update Frontend engineering guidance to allow direct `components/chat/project-*` domain composition while keeping `assistant-ui/elements` generic;
- update testing commands and deterministic-vs-real limits;
- record Phase 2 outcome in the Spec;
- leave snapshot/lease/E2B/approval claims as missing/future.

**Step 4: Run docs and diff gates**

```powershell
cd D:\AI\Opendesign
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
git status --short
git diff --cached --name-only
```

Expected: docs checks and diff check exit 0; staged diff remains empty unless the user separately authorized staging.

**Step 5: Update Graphify after code execution**

```powershell
graphify update .
```

Then query the final owner path:

```powershell
graphify path "Project" "Thread"
graphify path "MyAssistant" "WorkspaceBinding"
```

Use Graphify only as navigation evidence; current source/config/tests remain authoritative. Generated `graphify-out/**` changes are reviewed separately and never used to conceal source changes.

**Step 6: Write the Execution Outcome**

Append exact dated results to this plan:

- actual test counts and exit codes by owner;
- real PostgreSQL version/database boundary used;
- real Tauri WebView observations;
- legacy migrated/skipped/remaining counts without user content;
- known failures and unverified external checks;
- final `GO` only if every mandatory gate below passes.

**Proposed commit checkpoint:** `docs(project): record phase 2 implementation evidence`

## Completion Gates

Phase 2 is `GO` only when all of the following are true:

1. API Server validates Project active/available/current binding for Agent via a credential unavailable to WebView.
2. Production Agent Auth rejects missing/wrong roles, forged create metadata, Project reassignment and every UI run while E2B is absent.
3. Every new remote Thread created through the adapter contains the immutable Project contract and stable retry revalidates the stored binding.
4. Every legacy `graph_id=agent` Thread missing Project metadata is assigned to the one `legacy-default` Project; messages/checkpoints/title/archive are unchanged; rerun is idempotent.
5. Tauri serializes only API public and Agent UI tokens to WebView; all other credentials and raw paths stay private and redacted.
6. New resets draft selection to null; inactive/unavailable/stale/migrating/busy states disable Send with an accessible Chinese reason.
7. A valid Project still cannot enable production Send in Phase 2; the visible and server-side terminal reason is `E2B_UNAVAILABLE`.
8. ProjectPreflightBar appears only on empty Threads, stays after selection until first message, and create/link/cancel/duplicate-root flows follow the Spec.
9. Sidebar groups the one assistant-ui Thread store by Project, preserves official selection/archive/pagination, and handles empty/unavailable/migrating/archive states.
10. Production source has exactly one `useStreamRuntime` / `AssistantRuntimeProvider` owner and no second Thread search/cache.
11. API, Agent, Tauri, Desktop focused/full suites and docs gates pass, or any inherited unrelated failure is reproduced and recorded with precise scope.
12. Real Tauri WebView smoke confirms native picker secrecy, startup migration, restart idempotency and honest disabled execution state.

Any failure in gates 1–10 is `NO-GO` and blocks Phase 3 planning. Gate 11 or 12 may be marked `UNVERIFIED` only for a clearly external prerequisite, but the plan must not claim full Phase 2 completion until the missing evidence is obtained.

## Execution Outcome

2026-09-10 fresh execution evidence:

- API Server: operator-managed `postgres_opendesign` was started on `127.0.0.1:5432`; `uv run --frozen alembic upgrade head` succeeded against PostgreSQL 18.6. The formal `opendesign` database is at Alembic head and contains only the existing `legacy-default` system Project after the automated gates. `uv run --frozen pytest tests/integration -q` completed with `11 passed`; `uv run --frozen pytest -q` completed with `55 passed`. Ruff format/check, mypy (36 source files), and `uv lock --check` passed.
- Agent Server: `uv run python -m pytest -q` completed with `296 passed, 12 skipped`; the focused Windows process-tree regression completed with `4 passed`. The skipped live E2B tests remain unverified and no E2B resource was created for Phase 2.
- Tauri Core: `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test`, and `cargo check` passed. The Rust library test group reported `28 passed, 1 ignored`; integration targets passed. `pnpm tauri build --no-bundle` completed and produced `src-tauri/target/release/OpenDesign.exe`. The child environment now explicitly enables Python UTF-8 mode for Windows locale-safe Agent startup.
- Desktop Frontend: `pnpm run typecheck`, `pnpm test` (`42 suites, 155 tests passed`), full `pnpm run lint`, `pnpm run format:check`, `pnpm run build`, and `pnpm run test:e2e:browser` (`3 passed`) passed. After removing the temporarily out-of-scope public-resource test, standard `pnpm run test:e2e` ran 14 tests and completed with `13 passed, 1 failed`; the only failure is the pre-existing, untouched model-selector duplicate-text assertion.
- Real Tauri dev: Next, API child, and Agent child became ready in API-then-Agent order. Agent custom auth loaded; startup migration issued a successful `legacy-default` ensure request and migration status polling returned 200. The visible WebView interactions required by Gate 12 (native picker secrecy/cancel, create/link, New reset, sidebar grouping/archive, unavailable relink, disabled Send, forged run rejection, and restart idempotency) were not observed by the operator during this run.

Gates 1–11 are implemented and covered by the owner suites, with the two unrelated standard E2E failures recorded above. Gate 12 is `UNVERIFIED` pending operator-visible WebView interaction evidence. Phase 2 therefore remains not-full-`GO`; this outcome does not authorize Phase 3 planning and does not claim snapshot/lease/changeset, E2B production access, profile, Approval Card, real model, or RFEM support.

## Final Closure Audit（2026-09-14）

The preceding execution outcome remains the accurate point-in-time record for
2026-09-10. Gate 12 was subsequently closed by later acceptance runs against the
same Phase 2 ownership boundary:

- the [Phase 3 real Tauri checklist](../../../apps/desktop/tests/e2e/project-execution-tauri-checklist.md)
  records a real Windows native picker selecting a marked temporary folder while
  the WebView retained only the safe linked-Project presentation; the Project was
  created and selected, the preflight appeared only on the empty Thread, and two
  real sends completed through the immutable Project/Thread binding;
- the original startup migration and rerun-idempotency contracts remained covered
  by the Phase 2 owner suites until the completed one-shot migration runtime was
  retired. There is no current migration process to exercise on restart, so this
  subcase is closed as a retired acceptance object rather than being represented
  as a later real-Tauri observation;
- current API/Agent authorization tests reject forged Project metadata,
  reassignment and stale binding, while current Desktop tests retain create/link,
  cancel, duplicate-root, relink, New-reset, sidebar projection and accessible
  disabled-Send coverage.

The 2026-09-14 final audit re-ran the current owner suites: Agent Server
`490 passed, 41 skipped, 1 warning`; disposable-PostgreSQL api-server
`407 passed, 8 skipped, 2 warnings`; Desktop typecheck, Jest
`71 suites / 276 tests`, lint, static build, standard Playwright `27/27`,
browser-mode Playwright `15/15` and approval compatibility `6/6`; Tauri
fmt, Clippy with warnings denied, test and check. The skips are opt-in external
or native gates and were not counted as passes.

Therefore Gates 1–12 are accepted and Phase 2 is **GO for the development
environment boundary**. This closure combines later real Tauri evidence for the
still-current picker/Project/Thread behavior with explicit retirement of the
one-shot migration subcase; it does not pretend that the missing interactions
occurred in the 2026-09-10 run. It does not claim production packaging, installer
acceptance or any capability owned by a later phase.
