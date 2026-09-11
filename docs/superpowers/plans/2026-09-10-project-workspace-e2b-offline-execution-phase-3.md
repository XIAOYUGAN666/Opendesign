# Project Workspace Snapshot and E2B Offline Execution Phase 3 Implementation Plan

> **For Codex:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to execute this plan task-by-task in the current session and current branch. The user explicitly requires no subagents and no worktree. Do not stage, commit, merge, push, reset, clean, or discard work unless separately authorized; every task retains a proposed commit checkpoint only as a review boundary.

**Goal:** 在 Phase 2 已完成 Project 选择、不可变 Thread 归属和发送前置门禁之后，接通首个真实 Project execution plane：api-server 从本机 Workspace 生成不可变 snapshot、持有 Project 单写 lease、接收并校验 E2B result changeset、通过 durable journal 可恢复地回写；Agent Server 使用官方 async graph factory 和官方 AsyncE2BSandbox 在断网 E2B 中读取、修改、执行并同步结果；Desktop 只消费窄 readiness/recovery contract。只有真实本机临时 Workspace + 真实 E2B + 真实 Tauri WebView 的端到端证据通过后，才把 Project 文件读写标为 connected。

**Architecture:** 本机 Workspace 始终由 api-server 独占访问并作为事实源；Agent Server 永远只看 snapshot bytes 和 E2B 内的 POSIX /workspace，不接触 Windows root；E2B 是 v1 唯一文件和 shell execution backend，且 Phase 3 固定 allow_internet_access=false；Tauri Core 只继续管理固定 API/Agent child lifecycle，并新增一个不进入 WebView 的 Agent runtime principal；Desktop Frontend 继续由 MyAssistant.tsx 独占 assistant-ui runtime，只把 server-owned readiness 和明确恢复动作映射到现有空状态 Project bar 或非空对话 header。任何冲突、未知执行结果、回写 journal 不确定或 remote cleanup 失败都 fail closed。

**Tech Stack:** Python 3.12.10；FastAPI 0.141.1、Pydantic 2.13.5、SQLAlchemy 2.0.52 async、psycopg 3.3.5、Alembic 1.19.2、operator-managed PostgreSQL 18；deepagents 0.6.12、LangChain 1.4.0、langchain-core 1.6.2、LangGraph 1.2.11、LangGraph CLI 0.4.31、LangGraph SDK 0.4.4、langchain-e2b 0.0.6、e2b 2.46.4；Next.js 16、React 19、assistant-ui/LangGraph adapters from the existing lock；Tauri 2、Rust 2021；pytest、Jest、Testing Library、Playwright、Tauri MCP。

**Spec:** [Project / Workspace / Sandbox / Approval Spec](../specs/2026-09-07-project-workspace-sandbox-approval-design.md)

**Inputs:**

- [Phase 1 business vertical slice plan](2026-09-09-project-business-vertical-slice-phase-1.md)
- [Phase 2 frontend UX and Thread migration plan](2026-09-09-project-frontend-ux-thread-migration-phase-2.md)
- [Current implementation status](../../status.md)
- [Current architecture](../../architecture/overview.md)
- [Target architecture](../../architecture/target-architecture.md)
- [Target API Server](../../architecture/target-api-server.md)
- [API Server architecture](../../../apps/backend/api-server/docs/architecture.md)
- [Agent Server architecture](../../../apps/backend/agent-server/docs/architecture.md)
- [Desktop architecture](../../../apps/desktop/docs/architecture.md)
- [Testing contract](../../development/testing.md)

**Official implementation references checked on 2026-09-10:**

- [LangGraph — Rebuild graph at runtime](https://docs.langchain.com/langsmith/graph-rebuild)
- [LangGraph CLI configuration and custom HTTP application](https://docs.langchain.com/langsmith/cli)
- [LangGraph custom authentication](https://docs.langchain.com/langsmith/custom-auth)
- [LangGraph authorization](https://docs.langchain.com/langsmith/auth)
- [Deep Agents sandbox backends](https://docs.langchain.com/oss/python/deepagents/sandboxes)
- [Deep Agents production guidance](https://docs.langchain.com/oss/python/deepagents/going-to-production)
- [E2B AsyncSandbox Python SDK](https://e2b.dev/docs/sdk-reference/python-sdk/v2.6.2/sandbox_async)

## Planning Status

**Planned on 2026-09-10; not yet executed.**

Phase 2 is the accepted GO baseline for this plan. The operator has completed and confirmed the remaining visible checks: the empty-state Project picker remains open while interacting and closes only on outside click; an existing local folder creates a Project without requiring a separate Project name; the created linked Project appears in the sidebar and can expand/collapse. The migration-only cleanup and status wording are being reconciled in another current-branch task; Phase 3 execution must start from the final merged worktree and must not recreate or modify legacy migration behavior unless a fresh regression directly blocks a Phase 3 gate.

This document does not prove any Phase 3 runtime capability exists. As of plan authoring:

- api-server owns Project, WorkspaceBinding, WorkspaceFolderIntent and runtime-binding validation, but has no WorkspaceSnapshot, WorkspaceRunLease, WorkspaceChangeSet, apply journal or sync blob store.
- Agent Server exports one static compiled graph; its production UI run admission still fails with E2B_UNAVAILABLE. Existing E2B tests establish dependency compatibility, not Project-bound production composition.
- Tauri starts API then Agent and scopes API public/Tauri/Agent plus Agent UI credentials, but has no separate runtime-control principal.
- Desktop has a fixture-only executionReady seam. Production send remains closed, and existing non-empty conversations must not regain the Project selector/footer.
- Existing public/ resource work and any tests requiring user-provided public assets remain outside this phase and must not be restored.

If a fresh Phase 2 owner suite fails before Phase 3 begins, stop at Task 1 and repair only the regression with its current owner. Do not implement Phase 3 on a moving or failing Project/Thread baseline.

## Phase Boundary

### Included in Phase 3

- Versioned Workspace sync policy with deterministic excludes and hard count/size/path limits.
- api-server-owned private content store, immutable snapshot manifest and byte transport.
- Project-scoped single-write WorkspaceRunLease, heartbeat, stale/recovery states and idempotent acquire/abort/complete.
- Staged WorkspaceChangeSet metadata and raw content upload with optimistic conflict validation.
- Recoverable multi-file apply journal, explicit rollback/recovery, conflict export, abandon and seven-day retention.
- Agent Server runtime principal, supported Thread metadata lookup and API internal client.
- Official async graph factory with side-effect-free introspection and execution-only resource acquisition.
- Project-to-E2B generation mapping in LangGraph Store; official AsyncSandbox create/connect/is_running/kill and official AsyncE2BSandbox composition.
- Per-run snapshot seed, trusted result-manifest collection, bounded download, changeset stage/apply and cleanup.
- Phase 3 fixed-offline execution: E2B network denied, web search and runtime MCP unavailable for Project runs.
- Agent custom readiness/recovery routes with auth-first custom-route authorization.
- Desktop readiness client/hook, send-gate replacement and compact recovery/conflict actions without changing the accepted Phase 2 Project picker placement.
- Deterministic PostgreSQL + fake-provider tests, opt-in real E2B tests, and a disposable real Tauri WebView fixture.

### Explicitly excluded

- Phase 4 application-global permission profile, replacement approval policy, ThreadApprovalGrant and approval migration.
- Phase 5 online E2B generations, dynamic network changes, profile-driven generation rotation and long-lived paused cache.
- Phase 6 Approval Card and Viewport Footer replacement.
- MCP/RFEM production execution, localhost forwarding into E2B, Provider lifecycle or Provider credentials.
- LocalShellBackend, host filesystem tools, Docker bind mounts, Windows execution host, custom SandboxBackendProtocol or fallback execution.
- Multiple Workspaces per Project, partial changeset apply, last-write-wins, background task worker or cross-file atomicity claims.
- E2B beta pause in production. Phase 3 normal completion and abort kill the generation; pause remains future work even if an earlier compatibility probe passed.
- PostgreSQL provisioning/installer work, Git commit/push automation, public asset restoration, and unrelated sidebar/migration cleanup.

## Required Architectural Decision

Task 2 adds ADR 0010, extending accepted ADRs 0003–0005 without replacing them. It must freeze all of the following before production source changes:

1. **api-server is the only local Workspace owner.** Snapshot bytes are captured once into an API-private store. Serving a snapshot never re-reads the live Workspace. Agent Server cannot receive canonical roots.
2. **The transport is manifest plus bounded raw bytes.** JSON carries metadata only; file content uses application/octet-stream item routes. Full Workspace JSON/base64 is forbidden.
3. **A Project has at most one active write lease.** Acquire is idempotent for the same Project/thread/run/binding tuple and rejects every competing run with PROJECT_WORKSPACE_BUSY. A stale heartbeat never silently releases write authority.
4. **A snapshot is immutable.** A two-pass local verification rejects any observed file-set, metadata or content change as WORKSPACE_SNAPSHOT_CHANGED; partially captured blobs are deleted before the transaction is reported failed.
5. **Changesets are staged before validation/apply.** Conflict preserves the complete bounded staged result for export or abandon, never partially updates the Workspace and never becomes an approval request.
6. **Multi-file apply is recoverable, not atomic.** Every OS mutation is preceded by a durable journal step. Individual files use same-volume replace/move; uncertain rollback marks WORKSPACE_APPLY_RECOVERY_REQUIRED and keeps the Project locked.
7. **Phase 3 E2B is always offline and ephemeral.** Each Project has one current generation mapping, but without production pause support a normally completed, aborted or cancelled run kills that generation. A later run creates a new generation and always reseeds /workspace from local truth.
8. **Only execution access creates resources.** Graph/schema/assistant/thread state inspection returns an identical graph topology without acquiring a lease, snapshot or sandbox. Unsupported access-context identity is a STOP gate, not a reason to import langgraph_api privately.
9. **Project runtime control is a separate principal.** Tauri generates AGENT_SERVER_RUNTIME_TOKEN in memory, passes it only to the Agent child and never serializes it to the WebView. Agent UI credentials can read safe readiness and invoke explicit user recovery actions; only runtime credentials can reconcile startup state.
10. **Recovery never replays model work.** Restart can reconnect to the exact offline generation, stage the already-produced remote result, export/abandon it, or clean it up. It does not rerun a node, create a substitute sandbox or auto-apply.

## Frozen Phase 3 Policies

### Resource and transport limits

| Limit                               |                    v1 value | Owner        |
| ----------------------------------- | --------------------------: | ------------ |
| Included regular files per snapshot |                      10,000 | api-server   |
| Single included file                |                      32 MiB | api-server   |
| Total snapshot content              |                     512 MiB | api-server   |
| Total changeset content             |                     512 MiB | api-server   |
| UTF-8 relative path                 |                 1,024 bytes | api-server   |
| Manifest page                       |          at most 64 entries | api-server   |
| Agent file transfer batch           | at most 64 files and 16 MiB | Agent Server |
| Concurrent snapshot downloads       |                   at most 8 | Agent Server |
| Lease heartbeat                     |            every 15 seconds | Agent Server |
| Heartbeat considered stale          |            after 90 seconds | api-server   |
| E2B run timeout                     |               1,800 seconds | Agent Server |
| Staged changeset retention          |                      7 days | api-server   |

MiB means 1,048,576 bytes. Every limit is enforced at both the earliest trusted owner and the receiving boundary. Client-declared lengths are never trusted.

### Default sync policy version 1

The API excludes case-insensitively:

- .env, .env.*, private keys/certificates, token/credential caches and .ssh;
- .git, node_modules, .venv, vendor caches, build, dist, target, coverage and common cache directories;
- symlink, junction, reparse point, device, socket, named pipe and anything outside the canonical Workspace root;
- any file or aggregate that exceeds the frozen limits.

The policy is code-owned and versioned as sync_policy_version=1. Prompt text or files inside the Project cannot modify it. The create-project dialog may expose a compact read-only “同步规则” disclosure; it does not add include overrides in Phase 3.

### Private storage layout

API_SERVER_DATA_DIR resolves before startup to an existing or creatable absolute private directory. The content store uses opaque database-owned keys:

    workspace-sync/snapshots/{snapshot_id}/{entry_id}.blob
    workspace-sync/changesets/{changeset_id}/{operation_id}.blob

Database rows store only validated relative storage keys. Responses, errors and ordinary logs never expose API_SERVER_DATA_DIR, canonical Workspace roots or resolved blob paths. Writes use private temporary files followed by same-volume replace; failed database work removes unreferenced temporary blobs.

### Workspace revisions

- WorkspaceBinding gains workspace_revision, a positive bigint initialized to 1.
- A successfully applied non-empty changeset increments workspace_revision exactly once in the same database transaction that commits the apply result.
- Snapshot records binding_version, workspace_revision and sync_policy_version.
- An empty result completes the lease without incrementing workspace_revision.
- Relink or any binding-version change invalidates unresolved leases, snapshots, staged changesets and sandbox generation mappings for the old binding.

### Runtime states

    WorkspaceRunLease:
      preparing -> active -> staging -> applying -> completed
                    |           |          |
                    +-> interrupted        +-> recovery_required
                    +-> aborted

    WorkspaceChangeSet:
      staging -> ready -> applying -> applied
                   |          |
                   +-> conflicted
                   +-> abandoned
                   +-> expired
                   +-> recovery_required

    WorkspaceApplyJournal:
      preparing -> applying -> committed
                      |
                      +-> rolling_back -> recovered
                      +-> recovery_required

Terminal states are immutable. A Project with interrupted, stale, applying, conflicted or recovery_required work is not ready for a new run.

## Frozen Internal API Contract

All routes are under /api/internal/v1 and require the existing API_SERVER_AGENT_TOKEN. IDs are UUIDs; timestamps are UTC RFC 3339; errors use the existing safe error envelope.

| Method | Route                                                        | Purpose                                                           |
| ------ | ------------------------------------------------------------ | ----------------------------------------------------------------- |
| POST   | /projects/{project_id}/workspace-run-leases                  | Idempotently acquire one write lease for exact thread/run/binding |
| POST   | /workspace-run-leases/{lease_id}/heartbeat                   | Extend liveness only when state/generation match                  |
| POST   | /workspace-run-leases/{lease_id}/snapshots                   | Capture one immutable local baseline                              |
| GET    | /workspace-snapshots/{snapshot_id}/files                     | Page ordered entry metadata; no content                           |
| GET    | /workspace-snapshots/{snapshot_id}/files/{entry_id}          | Return one raw blob with Content-Length and ETag                  |
| POST   | /workspace-run-leases/{lease_id}/changesets                  | Stage ordered add/modify/delete metadata                          |
| PUT    | /workspace-changesets/{changeset_id}/contents/{operation_id} | Upload one add/modify raw result blob                             |
| POST   | /workspace-changesets/{changeset_id}/apply                   | Validate all operations and perform journaled apply               |
| POST   | /workspace-run-leases/{lease_id}/complete                    | Complete a verified zero-change run                               |
| POST   | /workspace-run-leases/{lease_id}/interrupt                   | Preserve exact offline generation for bounded recovery            |
| POST   | /workspace-run-leases/{lease_id}/abort                       | Release commit authority and invalidate the generation            |
| GET    | /workspace-run-leases/unresolved                             | Reconciliation view scoped by project/thread filters              |
| POST   | /projects/{project_id}/workspace-apply-recovery              | Recover or roll back only an existing local journal               |
| GET    | /workspace-changesets/{changeset_id}/export                  | Stream a bounded ZIP for an authorized staged conflict            |
| POST   | /workspace-changesets/{changeset_id}/abandon                 | Delete staged content and release the lease                       |

Acquire request:

    {
      "threadId": "uuid",
      "runId": "uuid",
      "workspaceBindingVersion": 1
    }

Acquire response:

    {
      "schemaVersion": 1,
      "leaseId": "uuid",
      "projectId": "uuid",
      "threadId": "uuid",
      "runId": "uuid",
      "workspaceBindingVersion": 1,
      "workspaceRevision": 1,
      "syncPolicyVersion": 1,
      "state": "preparing",
      "heartbeatDeadline": "2026-09-10T12:00:00Z"
    }

Snapshot file collection response:

    {
      "schemaVersion": 1,
      "snapshotId": "uuid",
      "manifestDigest": "sha256-hex",
      "items": [
        {
          "entryId": "uuid",
          "relativePath": "src/main.py",
          "sizeBytes": 120,
          "sha256": "sha256-hex"
        }
      ],
      "nextCursor": null
    }

The item-content response is raw bytes. entryId is resolved only inside the owning snapshot; arbitrary storage keys are never accepted.

Changeset stage request contains ordered operation metadata only:

    {
      "snapshotId": "uuid",
      "sandboxGeneration": 1,
      "operations": [
        {
          "clientOperationId": "stable-ordinal-id",
          "kind": "modify",
          "relativePath": "src/main.py",
          "baselineSha256": "sha256-hex",
          "resultSha256": "sha256-hex",
          "sizeBytes": 140
        }
      ]
    }

The response maps each clientOperationId to an opaque operationId and reports which add/modify contents remain to upload. Apply rejects incomplete, duplicate, reordered, hash-mismatched, over-limit or path-colliding operation sets.

Conflict export is a ZIP with:

    changeset.json
    workspace/{relative paths for add and modify operations}

Deletes exist only in changeset.json. Server-generated filenames contain only a safe Project display slug, changeset UUID and .zip.

## Frozen Agent Runtime Contract

### Runtime Store mapping

Namespace:

    ("project-runtime", "sandboxes")

Key:

    project UUID

Record:

    {
      "schemaVersion": 1,
      "projectId": "uuid",
      "workspaceBindingVersion": 1,
      "generation": 3,
      "sandboxId": "opaque-vendor-id",
      "networkMode": "offline",
      "state": "creating|running|interrupted|cleanup_required|killed",
      "leaseId": "uuid|null",
      "threadId": "uuid|null",
      "updatedAt": "UTC timestamp"
    }

Only Agent Server stores the opaque sandbox ID. It is never returned to Desktop or api-server. Every mutation uses compare-and-set behavior against generation and current state; a failed CAS cannot kill or reuse a newer generation.

### Project execution readiness

Custom HTTP route:

    GET /project-runtime/projects/{projectId}/readiness?bindingVersion={positive-int}

Safe response:

    type ProjectExecutionReadiness = {
      readonly schemaVersion: 1;
      readonly projectId: string;
      readonly workspaceBindingVersion: number;
      readonly ready: boolean;
      readonly reason:
        | null
        | "E2B_CREDENTIAL_MISSING"
        | "E2B_UNAVAILABLE"
        | "PROJECT_WORKSPACE_BUSY"
        | "WORKSPACE_SYNC_CONFLICT"
        | "WORKSPACE_APPLY_RECOVERY_REQUIRED"
        | "SANDBOX_CLEANUP_REQUIRED"
        | "SANDBOX_SESSION_LOST"
        | "WORKSPACE_BINDING_CHANGED"
        | "PROJECT_UNAVAILABLE";
      readonly occupiedThreadId: string | null;
      readonly changeSetId: string | null;
      readonly expiresAt: string | null;
    };

No lease ID, sandbox ID, root, storage key, provider message or credential crosses this boundary. occupiedThreadId is returned only to the single local UI principal and only when the API confirms the active lease belongs to the requested Project.

Additional custom routes:

| Principal | Method and route                                       | Behavior                                                                          |
| --------- | ------------------------------------------------------ | --------------------------------------------------------------------------------- |
| runtime   | POST /project-runtime/reconcile                        | Startup reconciliation; never auto-apply/resume/re-execute                        |
| UI        | POST /project-runtime/projects/{projectId}/recover     | Reconnect exact offline generation, stage existing result, then request API apply |
| UI        | POST /project-runtime/projects/{projectId}/cleanup     | Kill exact current generation and reconcile mapping                               |
| UI        | GET /project-runtime/changesets/{changeSetId}/export   | Authenticated streaming proxy for API export                                      |
| UI        | POST /project-runtime/changesets/{changeSetId}/abandon | Abandon staged result and release lock                                            |

Every UI route revalidates Project/binding and association through existing Project/Thread contracts. The custom application uses LangGraph public Store client/SDK or injected supported dependencies; it does not call runnable-only get_store and does not import private langgraph_api modules.

### Temporary Phase 3 execution policy

- AsyncSandbox.create receives secure=true, allow_internet_access=false, timeout=1800 and no envs.
- E2B_API_KEY stays only in Agent Server process configuration. Model, API, MCP and provider secrets are not copied into the sandbox.
- Runtime MCP tools and web/Tavily search are absent from production Project graph composition in this phase.
- The model provider still needs its own network from Agent Server; “offline” refers to sandbox/tool egress, not to the model HTTP call.
- Existing approval implementation remains untouched except where composition must avoid bypassing it. Phase 3 neither migrates nor expands old grants and does not add a permission-profile UI.
- skills and memories remain read-only host resources on their existing routes and are never uploaded as Workspace files.

## Runtime Flow

    First send or retry on a Project-bound Thread
      -> Agent Auth validates immutable Thread metadata and binding version
      -> graph factory proves execution access and exact thread_id/run_id
      -> ProjectRuntime acquires/idempotently resumes one API lease
      -> API captures immutable snapshot into private blobs
      -> Agent creates exact offline Project generation
      -> Agent clears /workspace with provider file APIs
      -> Agent uploads bounded snapshot batches
      -> Deep Agent uses official AsyncE2BSandbox as CompositeBackend default
      -> trusted Agent step quiesces E2B commands and builds untrusted result manifest
      -> Agent validates manifest shape, downloads changed bytes and rehashes
      -> API stages complete changeset and validates optimistic local hashes
         -> no changes: complete lease, kill generation
         -> valid: journaled apply, increment workspace_revision, complete, kill
         -> conflict: preserve staged changeset, kill, keep Project blocked
         -> uncertain apply: recovery_required, keep Project blocked
      -> Desktop refreshes narrow readiness

    Cancel/error
      -> abort lease
      -> kill exact generation
      -> never write dirty remote result

    Process crash
      -> Tauri starts API then Agent
      -> runtime-principal reconcile reads unresolved API leases + Store mappings
      -> never auto-runs or auto-applies
      -> UI offers recover, export/abandon or cleanup according to exact state

## Global Execution Constraints

- Start every task with git status --short and git diff --cached --name-only. Treat all pre-existing tracked/untracked changes as user-owned. Modify only the task’s declared files.
- A concurrently edited declared file must be re-read immediately before patching. If ownership overlaps with another task, stop that task rather than overwrite or normalize its edits.
- Use apply_patch for manual edits. Formatter, Alembic and lockfile commands are allowed only as mechanical steps followed by a scoped diff inspection.
- Production code follows RED → minimal GREEN → focused suite → owner suite. A characterization or security Gate failure stops all dependent tasks.
- api-server and Agent Server remain independent Python projects and never import one another. Their only runtime connection is typed loopback HTTP.
- PostgreSQL integration tests use uniquely named temporary databases through API_SERVER_TEST_ADMIN_URL. They never migrate or write the operator’s opendesign database.
- No test can expose a canonical root, secret, token, database URL, child environment, E2B ID or raw command in snapshots or failure output.
- Never weaken Tauri env_clear, WebView IPC surface, capability allowlist, Agent Auth or API principal separation to make a test pass.
- MyAssistant.tsx remains the only useStreamRuntime and AssistantRuntimeProvider owner. No second Thread cache, execution store or Project owner is introduced in React.
- Existing accepted Phase 2 UX is invariant: Project picker only appears in the initial empty state; non-empty conversations have no Project selector/footer; no extra persistent explanatory line or dominant shadow is added.
- Browser fixtures are deterministic evidence only. No NEXT_PUBLIC variable, query parameter, localStorage key or production toggle may fabricate execution readiness.
- A “proposed commit checkpoint” is documentation for review. Without separate authorization, write “checkpoint not committed” and do not run Git mutation commands.

## Gate Map

| Gate                                   | Must be green before            | Evidence                                                                                                            |
| -------------------------------------- | ------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| P3.0 Phase 2 baseline                  | Any Phase 3 source edit         | Current API/Agent/Desktop/Tauri owner suites and accepted operator UX evidence                                      |
| P3.1 official factory/runtime identity | Task 2 onward                   | Real local Agent Server characterization: execution-only resources, stable public thread/run identity, one teardown |
| P3.2 API data model                    | Snapshot or changeset routes    | Alembic upgrade/downgrade/upgrade on temporary PostgreSQL and model invariants                                      |
| P3.3 immutable snapshot                | E2B seed                        | Real filesystem tests for mutation, exclusions, limits, Windows collisions and blob secrecy                         |
| P3.4 lease + staged changeset          | Graph execution                 | PostgreSQL concurrency/idempotency/conflict matrix                                                                  |
| P3.5 recoverable apply                 | Production send enablement      | Injected crash at every journal boundary plus recovery proof                                                        |
| P3.6 runtime principal/auth            | Desktop recovery routes         | Rust credential/launch tests and real custom-route authorization tests                                              |
| P3.7 offline E2B composition           | Graph factory production switch | Official adapter contract, no LocalShell/custom protocol, network denied                                            |
| P3.8 deterministic vertical slice      | Live external tests             | Fake E2B + real PostgreSQL end-to-end read/modify/delete/cancel/conflict/crash                                      |
| P3.9 live E2B                          | Tauri product claim             | Opt-in create/upload/execute/download/offline/kill with zero owned resources afterward                              |
| P3.10 Tauri WebView fixture            | Phase 3 complete                | Tauri MCP run changes a disposable local folder exactly and leaves no remote residue                                |

## Task Dependency Order

Tasks execute strictly in order unless a task explicitly lists independent test cases inside the same owner:

    1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7
                         \              /
                          8 -> 9 -> 10 -> 11 -> 12 -> 13 -> 14 -> 15

Task 4 depends on the schema from Task 3. Tasks 8–10 may begin only after ADR 0010, but Task 11 cannot integrate until API Tasks 4–7 are green. Desktop production readiness cannot be enabled before Tasks 12 and 14.

---

## Task 1: Reconfirm Phase 2 and characterize the official Phase 3 runtime

**Files:**

- Create: apps/backend/agent-server/tests/fixtures/phase3_factory_probe.py
- Create: apps/backend/agent-server/tests/fixtures/phase3_factory_probe_http_app.py
- Create: apps/backend/agent-server/tests/fixtures/phase3_factory_probe.langgraph.json
- Create: apps/backend/agent-server/tests/integration/test_phase3_graph_factory_contract.py
- Modify only if the real locked API demands it: apps/backend/agent-server/tests/support/agent_server_process.py
- Test only: existing Phase 2 owner suites; do not edit migration production files in this task

- [ ] Record git status and cached diff; identify every concurrently modified Phase 2 file and leave it untouched.
- [ ] Run the current focused baselines from their owning directories:

  ```text
  apps/backend/api-server:
    uv run --frozen pytest tests/unit -q
    uv run --frozen pytest tests/integration -q

  apps/backend/agent-server:
    uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
    uv run python -m pytest -q tests/integration/test_phase2_thread_metadata_contract.py tests/integration/test_project_thread_authorization.py

  apps/desktop:
    pnpm run typecheck
    pnpm test -- --runInBand
    pnpm run test:e2e:browser

  apps/desktop/src-tauri:
    cargo test
  ```

- [ ] If a failure belongs to the concurrent migration cleanup or another user-owned edit, stop and report the exact owner/file. Do not absorb that work into Phase 3.
- [ ] Write RED integration assertions against a real local LangGraph server fixture:
  - schema, assistant graph, thread read, state read and state update invoke the factory with execution_runtime absent and create zero leases/sandboxes;
  - create_run exposes an exact public thread UUID and public run UUID through supported RunnableConfig/ServerRuntime fields;
  - retries/resume preserve an identity that can idempotently resolve the same API lease;
  - the async context manager enters once and tears down once for terminal, exception, cancellation and interrupt paths;
  - runtime.store is available only through supported runtime context;
  - http.app custom routes run with auth before route handling when middleware_order=auth_first and enable_custom_route_auth=true.
- [ ] Run the new test before creating the fixture implementation and confirm the expected missing-fixture/contract RED, not an unrelated environment failure.
- [ ] Implement only the probe graph/app and event recorder needed to observe the locked public interfaces. The probe must not import private langgraph_api modules and must not create real E2B resources.
- [ ] Run:

  ```powershell
  uv run python -m pytest -q tests/integration/test_phase3_graph_factory_contract.py
  ```

- [ ] Gate P3.1 passes only if exact thread/run identity, side-effect-free introspection and teardown are all observable through supported interfaces. If any identity is unavailable or unstable, stop Phase 3 and revise the Spec/ADR; do not substitute process globals, private imports or WebView input.
- [ ] Re-run git diff --check on the four probe files.
- [ ] Proposed commit checkpoint: test(agent): characterize supported Phase 3 graph factory contexts. Do not commit unless separately authorized.

---

## Task 2: Freeze Phase 3 transport, lifecycle and recovery decisions

**Files:**

- Create: docs/architecture/adr/0010-use-bounded-workspace-sync-and-offline-e2b-runs.md
- Modify: docs/architecture/adr/README.md
- Modify: docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md
- Test: scripts/tests/check-docs.ps1
- Test: scripts/check-docs.ps1

- [ ] Write ADR 0010 with status Accepted and link ADRs 0003, 0004, 0005, 0007 and 0009.
- [ ] Record the exact limits, raw-byte routes, private storage layout, state machines, workspace_revision rule, 15/90-second heartbeat, seven-day retention and Phase 3 eager-kill behavior from this plan.
- [ ] Record why E2B beta pause, update_network, LocalShell, base64 Workspace payloads, direct Agent host paths, task-worker cleanup and auto-replay were rejected for this phase.
- [ ] Amend only the Spec’s Phase 3 execution record/technical detail where this plan intentionally narrows an earlier option:
  - collection metadata plus per-entry raw bytes replaces “path + bytes in one JSON response”;
  - pause is not production-enabled in Phase 3;
  - conflict export/abandon and explicit recovery routes are mandatory;
  - Phase 2 is an accepted prerequisite, while this plan remains unexecuted.
- [ ] Do not edit migration implementation or claim Phase 3 is connected.
- [ ] Run from repository root:

  ```powershell
  pwsh -NoProfile -File scripts/tests/check-docs.ps1
  pwsh -NoProfile -File scripts/check-docs.ps1
  git diff --check -- docs/architecture/adr/0010-use-bounded-workspace-sync-and-offline-e2b-runs.md docs/architecture/adr/README.md docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md
  ```

- [ ] Proposed commit checkpoint: docs(architecture): accept bounded offline Project execution contract. Do not commit unless separately authorized.

---

## Task 3: Add the PostgreSQL workspace-sync aggregate

**Files:**

- Create: apps/backend/api-server/migrations/versions/0003_create_workspace_sync_records.py
- Modify: apps/backend/api-server/src/modules/projects/models.py
- Modify: apps/backend/api-server/src/modules/projects/enums.py
- Modify: apps/backend/api-server/src/modules/projects/crud.py
- Create: apps/backend/api-server/src/modules/projects/sync_schemas.py
- Modify: apps/backend/api-server/tests/integration/test_project_migrations.py
- Create: apps/backend/api-server/tests/integration/test_workspace_sync_models.py
- Create: apps/backend/api-server/tests/unit/modules/projects/test_sync_schemas.py

- [ ] Write RED tests for:
  - WorkspaceBinding.workspace_revision is positive, defaults to 1 and cannot be decremented;
  - one Project can have only one non-terminal WorkspaceRunLease through a PostgreSQL partial unique index;
  - snapshot entries are ordered and unique by snapshot/relative path and snapshot/case-folded key;
  - changeset operations are ordered and unique by changeset/path and changeset/case-folded key;
  - add/modify operations require a result hash/size and eventually a blob; delete forbids result content;
  - journal and journal-step state constraints reject illegal transitions/data;
  - all foreign keys use explicit restrictive/cascade behavior matching aggregate lifetime;
  - downgrade removes only Phase 3 records/column, and upgrade after downgrade reconstructs the schema.
- [ ] Run the focused tests and confirm RED because the new model/migration does not exist:

  ```powershell
  uv run --frozen pytest tests/unit/modules/projects/test_sync_schemas.py tests/integration/test_workspace_sync_models.py tests/integration/test_project_migrations.py -q
  ```

- [ ] Add enums for lease, snapshot, changeset, operation, journal and journal-step states. Keep serialized values lowercase snake_case and never reuse UI copy as storage values.
- [ ] Add models:
  - WorkspaceSnapshot and WorkspaceSnapshotEntry;
  - WorkspaceRunLease;
  - WorkspaceChangeSet and WorkspaceChange;
  - WorkspaceApplyJournal and WorkspaceApplyJournalStep;
  - WorkspaceBinding.workspace_revision.
- [ ] Keep snapshot_id nullable only while a lease is preparing. Store sandbox generation as an integer, never the vendor sandbox ID.
- [ ] Add typed internal schemas with strict extra=forbid, UUIDs, positive sizes/versions and discriminated operation validation.
- [ ] Generate/review migration 0003 manually. Name all constraints/indexes deterministically and include the partial unique active-lease index.
- [ ] With operator PostgreSQL running and API_SERVER_TEST_ADMIN_URL set only in the shell, run:

  ```powershell
  uv run --frozen pytest tests/unit/modules/projects/test_sync_schemas.py -q
  uv run --frozen pytest tests/integration/test_workspace_sync_models.py tests/integration/test_project_migrations.py -q
  uv run --frozen alembic upgrade head
  uv run --frozen alembic current
  ```

- [ ] Verify head is 0003 and inspect the operator database before any downgrade test; downgrade/upgrade cycling stays inside test-owned temporary databases.
- [ ] Run Ruff format/check and mypy for changed source:

  ```powershell
  uv run --frozen ruff format --check src tests
  uv run --frozen ruff check src tests
  uv run --frozen mypy src
  ```

- [ ] Proposed commit checkpoint: feat(api): add Project workspace sync records. Do not commit unless separately authorized.

---

## Task 4: Capture immutable snapshots into the API-private blob store

**Files:**

- Create: apps/backend/api-server/src/modules/projects/workspace/limits.py
- Create: apps/backend/api-server/src/modules/projects/workspace/blob_store.py
- Create: apps/backend/api-server/src/modules/projects/workspace/snapshot.py
- Modify: apps/backend/api-server/src/modules/projects/workspace/path_policy.py
- Modify: apps/backend/api-server/src/infrastructure/config/settings.py
- Modify: apps/backend/api-server/src/modules/projects/service.py
- Create: apps/backend/api-server/tests/unit/modules/projects/test_workspace_limits.py
- Create: apps/backend/api-server/tests/unit/modules/projects/test_blob_store.py
- Create: apps/backend/api-server/tests/unit/modules/projects/test_workspace_snapshot.py
- Create: apps/backend/api-server/tests/integration/test_workspace_snapshot_service.py

- [ ] Write RED unit tests for every frozen exclusion and limit, including exact-boundary acceptance and one-byte/one-file overflow.
- [ ] Add Windows path tests for absolute paths, drive/UNC/device namespaces, traversal, NUL, ADS, reserved device names, trailing dot/space, invalid components and case-insensitive collisions.
- [ ] Add real filesystem tests proving symlink/junction/reparse entries and any reparse parent are never followed. Platform-specific creation may skip only when the OS denies creating the test fixture; the production guard itself may not skip.
- [ ] Add mutation tests that change, add, delete and replace a file between capture passes; each must return WORKSPACE_SNAPSHOT_CHANGED and leave no committed snapshot/blob.
- [ ] Confirm the new focused tests fail before implementation.
- [ ] Resolve API_SERVER_DATA_DIR once in trusted settings/startup. Reject missing/uncreatable/non-directory roots with a safe startup category and do not echo the path.
- [ ] Implement BlobStore with validated opaque relative keys, exclusive private temporary creation, bounded streaming hash/write, same-volume promotion, exact-length reads and cleanup by owned prefix only.
- [ ] Implement deterministic policy version 1 and ordered case-folded manifest construction. Never use glob expansion supplied by a Project file.
- [ ] Snapshot algorithm:
  1. enumerate an ordered first-pass candidate set without following reparse entries;
  2. open each regular file, stream bytes to a temporary blob while hashing, then re-stat the same handle/path;
  3. run a second ordered enumeration and content/identity verification against captured entries;
  4. only after the full set is stable, promote blobs and commit immutable snapshot rows;
  5. on any mismatch or cancellation, roll back rows and delete owned temporary/promoted-orphan blobs.
- [ ] Snapshot the local Workspace only while the exact lease is preparing. Never expose the root to snapshot schemas or logs.
- [ ] Run:

  ```powershell
  uv run --frozen pytest tests/unit/modules/projects/test_workspace_limits.py tests/unit/modules/projects/test_blob_store.py tests/unit/modules/projects/test_workspace_snapshot.py -q
  uv run --frozen pytest tests/integration/test_workspace_snapshot_service.py -q
  uv run --frozen ruff check src tests
  uv run --frozen mypy src
  ```

- [ ] Gate P3.3 requires the mutation, exclusion, collision, limit, cancellation and orphan-cleanup cases to pass on a real temporary filesystem.
- [ ] Proposed commit checkpoint: feat(api): capture immutable bounded Workspace snapshots. Do not commit unless separately authorized.

---

## Task 5: Expose lease, heartbeat and snapshot byte routes

**Files:**

- Modify: apps/backend/api-server/src/modules/projects/internal_routes.py
- Modify: apps/backend/api-server/src/modules/projects/service.py
- Modify: apps/backend/api-server/src/modules/projects/crud.py
- Modify: apps/backend/api-server/src/interfaces/api/internal/v1/**init**.py
- Create: apps/backend/api-server/tests/integration/test_workspace_run_leases.py
- Create: apps/backend/api-server/tests/integration/test_workspace_snapshot_api.py
- Modify: apps/backend/api-server/tests/integration/test_project_security.py
- Modify: apps/backend/api-server/tests/unit/test_project_boundary.py

- [ ] Write RED tests for exact acquire idempotency and a real concurrent two-transaction race in PostgreSQL: one request succeeds, the other receives PROJECT_WORKSPACE_BUSY.
- [ ] Test that a different run/thread/binding cannot reuse a lease, stale heartbeat cannot auto-release it, and relink/archive/binding change invalidates it.
- [ ] Test heartbeat generation/state matching, 15-second cadence tolerance, 90-second stale classification and terminal-state immutability.
- [ ] Test snapshot collection pagination is stable by ordinal and capped at 64.
- [ ] Test raw entry response headers and exact bytes, including ETag, Content-Length, no content sniffing and 404 for an entry outside the snapshot.
- [ ] Test public and Tauri principals receive 401/403 for every new route; OpenAPI/public response/error/log snapshots contain no root/storage key.
- [ ] Confirm RED, then implement thin routes calling ProjectService. Routes do not operate on ORM or filesystem directly.
- [ ] Make acquire atomic under the database constraint. The service may translate the expected unique violation to PROJECT_WORKSPACE_BUSY but must re-read the winner before responding.
- [ ] Make create-snapshot idempotent for the same lease and return the already committed immutable snapshot; never capture a second baseline for a resumed run.
- [ ] Implement unresolved-list filters by exact projectId and/or threadId, with a small fixed maximum page. It returns state, safe IDs and deadlines only.
- [ ] Run:

  ```powershell
  uv run --frozen pytest tests/integration/test_workspace_run_leases.py tests/integration/test_workspace_snapshot_api.py tests/integration/test_project_security.py -q
  uv run --frozen pytest tests/unit/test_project_boundary.py -q
  ```

- [ ] Gate P3.4 lease portion passes only with real PostgreSQL concurrency; an in-memory fake is not acceptable evidence.
- [ ] Proposed commit checkpoint: feat(api): expose safe Workspace lease and snapshot transport. Do not commit unless separately authorized.

---

## Task 6: Stage and validate complete Workspace changesets

**Files:**

- Create: apps/backend/api-server/src/modules/projects/workspace/changeset.py
- Modify: apps/backend/api-server/src/modules/projects/service.py
- Modify: apps/backend/api-server/src/modules/projects/crud.py
- Modify: apps/backend/api-server/src/modules/projects/internal_routes.py
- Modify: apps/backend/api-server/src/modules/projects/sync_schemas.py
- Create: apps/backend/api-server/tests/unit/modules/projects/test_workspace_changeset.py
- Create: apps/backend/api-server/tests/integration/test_workspace_changeset_api.py
- Create: apps/backend/api-server/tests/integration/test_workspace_changeset_conflicts.py

- [ ] Write the full RED optimistic matrix:
  - modify/delete succeeds only when current local hash equals baseline;
  - add succeeds only while the target and case-folded aliases do not exist;
  - local-only edits to paths absent from the sandbox delta remain untouched;
  - sandbox/local same-path changes conflict;
  - local delete versus sandbox modify conflicts;
  - local add versus sandbox add conflicts;
  - binding/workspace revision mismatch conflicts before apply;
  - one illegal path/collision rejects the whole set.
- [ ] Add metadata-stage tests for duplicate clientOperationId, duplicate path, operation reordering, invalid baseline/result hash, declared-length overflow, missing content and content on delete.
- [ ] Add raw upload tests for exact Content-Length, streamed hash validation, cancellation, retry idempotency and replacement refusal after an operation is complete.
- [ ] Confirm RED before implementation.
- [ ] Implement changeset validation as pure functions where possible; ProjectService owns transaction/state transitions.
- [ ] Stage metadata first, allocate opaque operation IDs, then accept only the corresponding add/modify raw bytes into BlobStore.
- [ ] Rehash every uploaded body and reject the full changeset on mismatch. A rejected/incomplete changeset never reaches apply.
- [ ] Revalidate all local target paths and hashes after content staging. On conflict, preserve the full staged result, transition to conflicted and keep the lease/Project blocked.
- [ ] Set expires_at to seven days at ready/conflicted transition. Expiry is checked at startup and relevant readiness/export/apply operations; no background worker is added.
- [ ] Run:

  ```powershell
  uv run --frozen pytest tests/unit/modules/projects/test_workspace_changeset.py -q
  uv run --frozen pytest tests/integration/test_workspace_changeset_api.py tests/integration/test_workspace_changeset_conflicts.py -q
  ```

- [ ] Gate P3.4 changeset portion requires the entire matrix and partial-upload cleanup/retry tests.
- [ ] Proposed commit checkpoint: feat(api): stage and validate bounded Workspace changesets. Do not commit unless separately authorized.

---

## Task 7: Apply, recover, export and abandon staged changes

**Files:**

- Create: apps/backend/api-server/src/modules/projects/workspace/apply_journal.py
- Modify: apps/backend/api-server/src/modules/projects/service.py
- Modify: apps/backend/api-server/src/modules/projects/internal_routes.py
- Modify: apps/backend/api-server/src/modules/projects/crud.py
- Create: apps/backend/api-server/tests/unit/modules/projects/test_apply_journal.py
- Create: apps/backend/api-server/tests/integration/test_workspace_changeset_apply.py
- Create: apps/backend/api-server/tests/integration/test_workspace_apply_recovery.py
- Create: apps/backend/api-server/tests/integration/test_workspace_changeset_export.py

- [ ] Write RED tests that inject a crash/failure before and after every durable journal boundary for add, modify and delete.
- [ ] For every injection point, assert one of only three outcomes after recovery: complete new set, complete original set, or recovery_required with the Project locked. Never accept a mixed set reported as successful.
- [ ] Test path/reparse/hash/binding/lease validation is repeated immediately before the first mutation and that a late conflict performs zero mutations.
- [ ] Test empty changeset completes the lease without revision increment; non-empty successful apply increments workspace_revision exactly once even after idempotent retry.
- [ ] Test abandon deletes only owned staged blobs, marks terminal state and releases the lease.
- [ ] Test export ZIP order, sanitized name, changeset.json, exact add/modify bytes, delete metadata, size cap, expiry and authorization.
- [ ] Confirm RED before implementation.
- [ ] Implement same-directory hidden staging and backup names with the fixed reserved prefix:

  ```text
  .opendesign-apply-{changeset_uuid}-{ordinal}
  ```

  Resolve each parent again without following reparse points. Refuse to operate if any reserved artifact pre-exists without a matching journal row.

- [ ] Before every os.replace/move/delete, persist and flush the intended journal step. After the mutation, persist completion. Do not claim directory-tree or cross-file atomicity.
- [ ] Commit marker and workspace_revision update happen only after every mutation is durable. Backup cleanup happens after the committed marker and is idempotent.
- [ ] Recovery inspects journal state plus current/staged/backup hashes. A durable committed marker finishes cleanup; otherwise roll back when all evidence is unambiguous. Any ambiguity remains recovery_required.
- [ ] Implement startup/relevant-operation sweep for expired staged changesets and unfinished journals. It never auto-applies a conflicted result.
- [ ] Run:

  ```powershell
  uv run --frozen pytest tests/unit/modules/projects/test_apply_journal.py -q
  uv run --frozen pytest tests/integration/test_workspace_changeset_apply.py tests/integration/test_workspace_apply_recovery.py tests/integration/test_workspace_changeset_export.py -q
  uv run --frozen pytest tests/unit -q
  uv run --frozen pytest tests/integration -q
  ```

- [ ] Gate P3.5 passes only after every injected boundary is recoverable or safely locked, and no test leaves reserved artifacts or private blobs behind.
- [ ] Proposed commit checkpoint: feat(api): journal and recover Workspace changeset apply. Do not commit unless separately authorized.

---

## Task 8: Add the memory-only Agent runtime principal in Tauri

**Files:**

- Modify: apps/desktop/src-tauri/src/agent_server/types.rs
- Modify: apps/desktop/src-tauri/src/agent_server/launcher.rs
- Create: apps/desktop/src-tauri/src/agent_server/client.rs
- Modify: apps/desktop/src-tauri/src/agent_server/mod.rs
- Test: inline Rust tests in the owning modules
- Test: apps/desktop/src-tauri/tests/minimal_ipc_surface.rs, if this integration target exists when execution begins

- [ ] Re-read these files immediately before editing because Agent lifecycle files may have concurrent Phase 2 cleanup changes.
- [ ] Write RED Rust tests proving:
  - UI and runtime tokens are independent 32-byte random values and Debug output is redacted;
  - AgentServerConnection serializes only the UI token;
  - child environment includes AGENT_SERVER_RUNTIME_TOKEN but neither token appears in sanitized logs;
  - runtime token does not enter API child environment, IPC DTO, lifecycle event or public error;
  - the only new HTTP call is a fixed loopback POST /project-runtime/reconcile with the runtime bearer token;
  - no new Tauri command/capability exposes reconcile or a generic Agent HTTP proxy.
- [ ] Confirm RED before implementation.
- [ ] Add AgentRuntimeAccessToken beside AgentUiAccessToken. Generate both in one AgentServerCredentials operation and enforce inequality even under a deterministic test RNG.
- [ ] Add the runtime token to AgentServerLaunchConfig and the cleared child environment. Extend sensitive log markers before adding the variable.
- [ ] Implement a narrow internal reconcile client with:
  - exact canonical 127.0.0.1 Agent endpoint;
  - fixed method/path;
  - bounded request/response body;
  - five-second timeout;
  - safe category-only errors.
- [ ] Do not invoke reconcile from lifecycle yet: the production custom route does not exist until Task 12. Task 8 must leave current Ready semantics intact while making the typed client/token available for the atomic activation in Task 12.
- [ ] Run from apps/desktop/src-tauri:

  ```powershell
  cargo fmt --check
  cargo clippy --all-targets -- -D warnings
  cargo test
  cargo check
  ```

- [ ] Inspect capabilities/default.json and generated IPC types to prove no surface expansion.
- [ ] Gate P3.6 Tauri half passes only when runtime credentials are absent from every WebView-facing serialization/log test.
- [ ] Proposed commit checkpoint: feat(tauri): scope Agent runtime reconciliation credentials. Do not commit unless separately authorized.

---

## Task 9: Build typed Project runtime configuration and HTTP clients

**Files:**

- Create: apps/backend/agent-server/app/project_runtime/**init**.py
- Create: apps/backend/agent-server/app/project_runtime/types.py
- Create: apps/backend/agent-server/app/project_runtime/environment.py
- Create: apps/backend/agent-server/app/project_runtime/resolver.py
- Create: apps/backend/agent-server/app/project_runtime/thread_client.py
- Create: apps/backend/agent-server/app/project_runtime/api_server_client.py
- Create: apps/backend/agent-server/tests/agent/test_project_runtime_types.py
- Create: apps/backend/agent-server/tests/agent/test_project_runtime_environment.py
- Create: apps/backend/agent-server/tests/agent/test_project_runtime_clients.py
- Create: apps/backend/agent-server/tests/agent/test_project_runtime_resolver.py

- [ ] Write RED tests for strict parsing of every API/Store/readiness schema and every safe error category used in Phase 3.
- [ ] Test configuration fails closed for missing/invalid API_SERVER_URL, API_SERVER_AGENT_TOKEN, AGENT_SERVER_URL, AGENT_SERVER_RUNTIME_TOKEN and E2B_API_KEY without echoing values.
- [ ] Test Thread lookup uses only the configured loopback Agent URL, exact /threads/{thread_id}, the runtime token and a bounded response. It rejects redirect, non-loopback URL, wrong Thread ID and mutable/missing Project metadata.
- [ ] Test API client uses only the existing Agent internal principal, exact internal paths, bounded streaming and explicit connect/read/total deadlines.
- [ ] Test resolver compares Project id and workspace_binding_version from supported Thread metadata against runtime-binding response before any lease call.
- [ ] Confirm focused RED.
- [ ] Implement frozen dataclasses/Pydantic models with extra fields rejected. Keep vendor objects and local paths out of shared contract types.
- [ ] Implement one environment loader for Project runtime. Secret values stay SecretStr/private and repr-safe; ordinary modules receive explicit dependencies instead of rereading os.environ.
- [ ] Implement Thread client with the public Agent Server HTTP/SDK contract characterized in Task 1. Do not reuse the UI token and do not import Agent storage internals.
- [ ] Extend the existing projects/api_client.py only when it is the current owner of shared runtime-binding behavior; otherwise have api_server_client.py call that narrow client through composition. Do not duplicate URL/auth validators.
- [ ] Map API errors to exact Agent categories while preserving correlation IDs and dropping path/provider detail.
- [ ] Run:

  ```powershell
  uv run python -m pytest -q tests/agent/test_project_runtime_types.py tests/agent/test_project_runtime_environment.py tests/agent/test_project_runtime_clients.py tests/agent/test_project_runtime_resolver.py
  uv run ruff check app tests
  uv run mypy app
  ```

- [ ] Proposed commit checkpoint: feat(agent): add typed Project runtime boundaries. Do not commit unless separately authorized.

---

## Task 10: Implement the offline E2B generation repository and lifecycle

**Files:**

- Create: apps/backend/agent-server/app/project_runtime/sandbox/**init**.py
- Create: apps/backend/agent-server/app/project_runtime/sandbox/repository.py
- Create: apps/backend/agent-server/app/project_runtime/sandbox/e2b.py
- Create: apps/backend/agent-server/app/project_runtime/sandbox/lifecycle.py
- Modify: apps/backend/agent-server/app/agent/params/backend/factory.py
- Modify: apps/backend/agent-server/.env.example
- Create: apps/backend/agent-server/tests/agent/test_project_sandbox_repository.py
- Create: apps/backend/agent-server/tests/agent/test_project_sandbox_lifecycle.py
- Create: apps/backend/agent-server/tests/agent/test_e2b_backend_composition.py
- Modify: apps/backend/agent-server/tests/agent/test_legacy_backend_removed.py

- [ ] Write RED repository tests for namespace/key shape, schema version, generation monotonicity, compare-and-set conflict, exact-project lookup and redacted representation.
- [ ] Write RED lifecycle tests using an injected fake at the E2B SDK call boundary:
  - create receives secure=true, allow_internet_access=false, timeout=1800 and envs omitted;
  - connect verifies is_running and exact mapping generation before reuse;
  - missing credential fails E2B_CREDENTIAL_MISSING before lease acquisition;
  - provider create/connect/is_running failures map to E2B_UNAVAILABLE;
  - abort/cancel/terminal completion kill the exact generation;
  - failed kill moves only that generation to cleanup_required and never clears a newer mapping;
  - relink/archive/recovery invalidates and kills the exact old generation;
  - sandbox identifier never appears in public exception text.
- [ ] Write RED composition tests proving the supplied official AsyncE2BSandbox is CompositeBackend.default, skills/memories retain current read-only host routes and no LocalShellBackend/custom SandboxBackendProtocol production import exists.
- [ ] Confirm focused RED.
- [ ] Implement two adapters over one typed Store record:
  - runnable-context adapter using ServerRuntime.store;
  - custom-route/reconciliation adapter using the supported public Store client.
- [ ] Implement lifecycle only with official e2b.AsyncSandbox create/connect/is_running/kill. A small injected factory/clock may be used for tests; do not define a replacement file/shell sandbox protocol.
- [ ] Wrap the exact official AsyncSandbox instance with langchain_e2b.AsyncE2BSandbox. Never call synchronous SDK methods in async code.
- [ ] Do not call beta_pause, update_network or inject secrets/envs. Remove no existing dependency and do not loosen locked versions in this task.
- [ ] Add only a blank documented E2B_API_KEY entry to .env.example, with opt-in/live-cost wording; never write a real key.
- [ ] Run:

  ```powershell
  uv run python -m pytest -q tests/agent/test_project_sandbox_repository.py tests/agent/test_project_sandbox_lifecycle.py tests/agent/test_e2b_backend_composition.py tests/agent/test_legacy_backend_removed.py
  uv run python -m pytest -q tests/agent/test_e2b_backend_contract.py tests/agent/test_e2b_live_lifecycle.py tests/agent/test_execution_limits.py
  ```

- [ ] Gate P3.7 passes only if official adapters own file/shell execution and every terminal/error path has an exact cleanup owner.
- [ ] Proposed commit checkpoint: feat(agent): manage offline Project E2B generations. Do not commit unless separately authorized.

---

## Task 11: Seed E2B, compute the result delta and stage/apply it

**Files:**

- Create: apps/backend/agent-server/app/project_runtime/workspace/**init**.py
- Create: apps/backend/agent-server/app/project_runtime/workspace/manifest.py
- Create: apps/backend/agent-server/app/project_runtime/workspace/sync.py
- Create: apps/backend/agent-server/app/project_runtime/session.py
- Create: apps/backend/agent-server/tests/agent/test_project_workspace_manifest.py
- Create: apps/backend/agent-server/tests/agent/test_project_workspace_sync.py
- Create: apps/backend/agent-server/tests/agent/test_project_runtime_session.py

- [ ] Write RED manifest tests for deterministic POSIX paths, sorted order, add/modify/delete comparison, binary bytes, empty files, UTF-8 path length, Windows-illegal results, case-fold collisions, non-regular entries and all frozen limits.
- [ ] Write RED seed tests:
  - /workspace is removed/recreated through fixed provider file APIs, not a user-composed shell path;
  - pages are downloaded from API with concurrency at most 8;
  - upload batches never exceed 64 files or 16 MiB;
  - every FileUploadResponse is matched to an expected path;
  - partial upload, timeout and cancellation abort the lease and kill generation;
  - skills, memories, local .git and secrets are absent from uploaded paths.
- [ ] Write RED result tests:
  - all existing commands/PTys are listed and terminated before the result manifest;
  - a fixed trusted manifest helper outside /workspace emits bounded data;
  - helper output is treated as untrusted and revalidated;
  - only add/modify bytes are downloaded, with bounded batches;
  - every download is rehashed and length checked before API staging;
  - delete sends metadata only;
  - API upload/apply retry is idempotent and never repeats model execution.
- [ ] Write RED session-state tests for normal no-op, successful apply, conflict, exception, cancellation, clean interrupt, reconnect, lost generation and cleanup failure.
- [ ] Confirm focused RED.
- [ ] Implement manifest parsing/comparison without trusting sandbox paths or hashes. The API performs an independent second validation.
- [ ] Seed flow:
  1. page API manifest and stream exact blobs;
  2. clear/create fixed /workspace with provider file APIs;
  3. upload through official AsyncE2BSandbox.aupload_files;
  4. write a diagnostic baseline outside /workspace;
  5. create an E2B-only synthetic Git baseline with a fixed command and local non-secret identity; exclude synthetic .git from result sync.
- [ ] The synthetic Git baseline is diagnostic/convenience only. Manifest comparison remains authoritative and a Git command/output is never accepted as a changeset.
- [ ] Result flow:
  1. quiesce provider commands with bounded kill/wait;
  2. execute the fixed manifest helper from outside /workspace;
  3. reject malformed/oversize output;
  4. compare against API snapshot metadata;
  5. download/re-hash changed bytes;
  6. stage metadata, upload mapped content IDs and request apply or zero-change complete.
- [ ] Session owns heartbeat in an async task. It stops and joins heartbeat before terminal API transition. Heartbeat failure cancels local execution and fails closed.
- [ ] A conflict is terminal for the remote generation after successful staging: kill it, keep the API changeset and surface WORKSPACE_SYNC_CONFLICT.
- [ ] A clean graph interrupt marks lease interrupted and keeps the exact offline generation only until the E2B 1,800-second lifetime/deadline; it never auto-resumes. Exception/cancel abort and kill immediately.
- [ ] Run:

  ```powershell
  uv run python -m pytest -q tests/agent/test_project_workspace_manifest.py tests/agent/test_project_workspace_sync.py tests/agent/test_project_runtime_session.py
  ```

- [ ] Proposed commit checkpoint: feat(agent): synchronize Project snapshots through offline E2B. Do not commit unless separately authorized.

---

## Task 12: Switch production to the official graph factory and secure control routes

**Files:**

- Create: apps/backend/agent-server/app/agent/composition.py
- Rewrite in place: apps/backend/agent-server/app/agent/agent.py
- Modify: apps/backend/agent-server/app/agent/params/assembly.py
- Modify: apps/backend/agent-server/app/agent/params/backend/factory.py
- Modify: apps/backend/agent-server/app/agent/params/middleware/factory.py
- Create: apps/backend/agent-server/app/agent/params/middleware/project_session/**init**.py
- Create: apps/backend/agent-server/app/agent/params/middleware/project_session/factory.py
- Create: apps/backend/agent-server/app/agent/params/middleware/project_session/middleware.py
- Create: apps/backend/agent-server/app/control_api/**init**.py
- Create: apps/backend/agent-server/app/control_api/app.py
- Create: apps/backend/agent-server/app/control_api/project_runtime.py
- Modify: apps/backend/agent-server/app/security/auth.py
- Modify: apps/backend/agent-server/langgraph.json
- Modify: apps/desktop/src-tauri/src/agent_server/lifecycle.rs
- Modify: apps/desktop/src-tauri/src/agent_server/client.rs
- Modify: apps/backend/agent-server/tests/test_langgraph_config.py
- Create: apps/backend/agent-server/tests/agent/test_graph_factory_access_context.py
- Create: apps/backend/agent-server/tests/agent/test_project_session_middleware.py
- Create: apps/backend/agent-server/tests/integration/test_project_runtime_control_api.py
- Create: apps/backend/agent-server/tests/integration/test_project_bound_run_admission.py

- [ ] Re-read auth.py, langgraph.json and agent.py immediately before patching; preserve all current Phase 2 Thread authorization changes that survived the concurrent cleanup.
- [ ] Write RED tests proving the production export is a typed two-argument async context-manager factory and has identical topology/state/middleware names in execution and introspection.
- [ ] Write RED tests proving introspection creates zero API/E2B/Store mapping side effects and execution creates one idempotent session.
- [ ] Write RED middleware/control-plane tests:
  - before_agent starts/attaches the exact session;
  - after_agent performs quiesce/diff/stage/apply before reporting terminal success;
  - factory teardown after completed state performs only cleanup;
  - cancellation/exception aborts and kills;
  - a clean exit without after_agent is treated as interrupt, not success;
  - the factory never guesses retry/resume from undocumented config fields;
  - an explicit authenticated recovery action reconnects only an exact unresolved thread/binding/generation and never creates a replacement.
- [ ] Write RED Auth tests for two roles:
  - UI retains existing authorized Thread/create/search/read/update behavior, may GET safe readiness and invoke exact Project recovery/export/abandon routes;
  - runtime may POST only /project-runtime/reconcile and read the exact supported Thread/Store data needed internally; it cannot create runs, mutate messages or use UI routes.
- [ ] Write RED run-admission tests replacing unconditional E2B_UNAVAILABLE:
  - missing Project/binding still rejected by existing immutable metadata rules;
  - missing E2B key, unavailable provider, busy Project, conflict, apply recovery, cleanup required and binding change return stable categories;
  - ready only means a run may race for a lease; acquire remains authoritative;
  - forged readiness fields in runConfig are ignored/rejected.
- [ ] Write RED custom-route tests for readiness schema, project association, export streaming, recover, cleanup, abandon and runtime-only reconcile. Verify auth runs before route body.
- [ ] Confirm all focused tests are RED for the expected missing factory/routes.
- [ ] Implement agent.py as export-only:

  ```python
  @asynccontextmanager
  async def agent(config: RunnableConfig, runtime: ServerRuntime):
      if runtime.execution_runtime is None:
          yield build_agent_graph(introspection_bindings())
          return

      async with open_project_execution(config=config, runtime=runtime) as session:
          yield build_agent_graph(session.bindings)
  ```

  The exact imports/types come from the locked public packages characterized in Task 1. Do not copy this sketch if a public symbol differs.

- [ ] composition.py explicitly assembles runtime dependencies and create_deep_agent arguments. It is not a singleton, cache or service locator.
- [ ] For introspection, supply a side-effect-free StateBackend as default while preserving identical graph topology. For execution, supply the official AsyncE2BSandbox built by Task 10.
- [ ] Project-session middleware is the only graph-side lifecycle bridge. It delegates Workspace/E2B work to project_runtime and does not own Project catalog or approval policy.
- [ ] Remove web search/Tavily and runtime MCP tools from production Project execution composition for Phase 3. Do not delete their implementation or tests; add an explicit composition test that they are absent only in this fixed-offline path.
- [ ] Configure langgraph.json http.app to app/control_api/app.py, middleware_order=auth_first and enable_custom_route_auth=true using the exact locked CLI schema.
- [ ] Reconcile behavior:
  - query unresolved leases and Store mappings through the canonical loopback URL, runtime principal and official LangGraph SDK Store client;
  - classify exact recoverable/lost/cleanup-required state;
  - kill provably orphaned generations only through generation CAS;
  - never apply, resume or execute automatically.
- [ ] The runtime principal may get/search/put only the typed `project-runtime/sandboxes` namespace needed by the control plane. UI remains denied Store access. The custom route must not use runnable-only `get_store`, infer its own base URL from the request Host header, or import private `langgraph_api` modules.
- [ ] Add explicit UI-authenticated session recover/cleanup/abandon routes. Recover may reconnect and collect/apply the exact existing generation only after the user action; cleanup/abandon never creates a replacement generation. The graph factory remains responsible only for new execution admission.
- [ ] Only after the custom route/auth tests are green, activate the existing narrow Tauri client: after Agent HTTP readiness succeeds, POST reconcile before publishing the Ready lifecycle snapshot. Concurrent setup/retry shares one in-flight start and does not spawn a second Agent. Credential absence or safely classified unresolved work does not fail lifecycle Ready; transport/auth/schema failure does.
- [ ] Replace unconditional Phase 2 run denial only after all new production admission tests are green.
- [ ] Run:

  ```text
  apps/backend/agent-server:
    uv run python -m pytest -q tests/agent/test_graph_factory_access_context.py tests/agent/test_project_session_middleware.py
    uv run python -m pytest -q tests/integration/test_project_runtime_control_api.py tests/integration/test_project_bound_run_admission.py
    uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
    uv run python -m pytest -q

  apps/desktop/src-tauri:
    cargo fmt --check
    cargo clippy --all-targets -- -D warnings
    cargo test
    cargo check
  ```

- [ ] Gate P3.6 Agent half and P3.7 pass only if custom-route auth, factory contexts, admission and cleanup all use supported APIs and the full Agent suite is green.
- [ ] Proposed commit checkpoint: feat(agent): run Project graphs through authenticated offline E2B sessions. Do not commit unless separately authorized.

---

## Task 13: Connect real readiness and recovery to the existing Desktop UX

**Files:**

- Create: apps/desktop/src/lib/agent-server/project-runtime-contract.ts
- Create: apps/desktop/src/lib/agent-server/project-runtime-client.ts
- Create: apps/desktop/src/lib/agent-server/**tests**/project-runtime-contract.test.ts
- Create: apps/desktop/src/lib/agent-server/**tests**/project-runtime-client.test.ts
- Create: apps/desktop/src/hooks/use-project-execution-readiness.ts
- Create: apps/desktop/src/hooks/**tests**/use-project-execution-readiness.test.tsx
- Delete after replacement: apps/desktop/src/lib/projects/project-execution-readiness.ts
- Modify: apps/desktop/src/lib/projects/project-send-gate.ts
- Modify: apps/desktop/src/lib/projects/**tests**/project-send-gate.test.ts
- Modify: apps/desktop/src/components/MyAssistant.tsx
- Modify: apps/desktop/src/components/chat/project-preflight-bar.tsx
- Modify: apps/desktop/src/components/chat/project-recovery-action.tsx
- Modify: apps/desktop/src/components/chat/create-project-dialog.tsx
- Modify: apps/desktop/src/components/chat/conversation/conversation-header.tsx
- Modify: apps/desktop/src/components/chat/**tests**/project-preflight-bar.test.tsx
- Modify: apps/desktop/src/components/chat/**tests**/project-recovery-action.test.tsx
- Modify: apps/desktop/src/components/chat/**tests**/create-project-dialog.test.tsx
- Modify: apps/desktop/src/components/chat/conversation/**tests**/conversation-header.test.tsx
- Modify: apps/desktop/tests/e2e/project-preflight.spec.ts
- Modify: apps/backend/agent-server/tests/fixtures/project_preflight_http_app.py
- Modify: apps/backend/agent-server/tests/fixtures/project_preflight.langgraph.json

- [ ] Re-read every declared file and current screenshots/accepted tests before changing UI. Preserve concurrent Phase 2 fixes instead of reapplying the older plan.
- [ ] Write RED contract/client tests for strict unknown parsing, exact URL construction, UI bearer auth, abort/timeout, safe errors, streaming export filename sanitation and no redirect/non-loopback acceptance.
- [ ] Write RED hook tests for:
  - cache key is Agent connection generation + Project id + binding version;
  - stale requests are aborted when selection/binding changes;
  - ready state refreshes every 30 seconds and on window focus;
  - busy/conflict/recovery/cleanup states refresh every 5 seconds;
  - run completion or explicit action causes immediate refetch;
  - no selected Project performs no request.
- [ ] Expand send-gate RED cases to every readiness reason. API/Agent/Project/binding checks remain earlier than execution readiness, and server lease acquisition remains authoritative after a locally allowed send.
- [ ] Add production-closure tests proving NEXT_PUBLIC_PROJECT_PREFLIGHT_FIXTURE and isBrowserProjectExecutionFixtureEnabled are gone from production source/build and no localStorage/query/env value can force ready.
- [ ] Add component/E2E RED assertions for the accepted Phase 2 placement:
  - empty draft shows the existing Project picker bar directly below the composer;
  - selected managed/linked label remains compact;
  - no persistent paragraph repeats the disabled reason;
  - picker popover remains open while pointer moves within it and closes only on outside interaction/Escape;
  - once a user or assistant message exists, the Project bar is absent;
  - an ordinary existing conversation shows no Project selector, Project footer or readiness copy;
  - only conflict/apply-recovery/cleanup-required states add a compact actionable control to the conversation header;
  - keyboard focus, accessible name, aria-live result and reduced-motion behavior remain valid;
  - composer border/shadow geometry does not change merely because readiness became real.
- [ ] Add create-dialog RED assertion for one compact read-only “同步规则” disclosure. It lists exclusions/limits on demand and does not add include toggles or another form requirement.
- [ ] Confirm focused RED before implementation.
- [ ] Implement the runtime validator/client and hook using the AgentServerConnection already owned by MyAssistantProvider. Components never fetch directly.
- [ ] Replace executionReady boolean input with the typed readiness result. Map reasons to concise Chinese accessible labels:
  - E2B_CREDENTIAL_MISSING: “需要配置 E2B”
  - E2B_UNAVAILABLE: “执行环境不可用”
  - PROJECT_WORKSPACE_BUSY: “项目正在使用”
  - WORKSPACE_SYNC_CONFLICT: “查看更改”
  - WORKSPACE_APPLY_RECOVERY_REQUIRED: “恢复项目”
  - SANDBOX_CLEANUP_REQUIRED: “清理远程环境”
  - SANDBOX_SESSION_LOST: “放弃失效任务”
  - binding/project failures reuse existing Project recovery actions.
- [ ] The initial empty state does not show these as a new explanatory paragraph. The picker/action itself and an associated screen-reader description carry the state.
- [ ] The non-empty header action opens a small controlled popover/dialog with only actions valid for that state: recover, export, abandon or cleanup. Clicking outside/Escape closes it; pointer movement inside does not.
- [ ] Export obtains an authenticated Blob from the Agent custom route and uses a server-sanitized Content-Disposition filename. Revoke the object URL after download.
- [ ] Update deterministic browser fixture routes to return the real readiness schema and action outcomes. The fixture is selected by the existing explicit browser test configuration, not by a production readiness override.
- [ ] Run from apps/desktop:

  ```powershell
  pnpm run typecheck
  pnpm test -- --runInBand
  pnpm run lint
  pnpm run format:check
  pnpm run build
  pnpm run test:e2e:browser
  ```

- [ ] Run the focused Agent fixture tests affected by the browser app:

  ```powershell
  uv run python -m pytest -q tests/integration/test_project_runtime_control_api.py tests/integration/test_project_bound_run_admission.py
  ```

- [ ] Inspect the static out bundle with rg and confirm no fixture-ready environment marker or runtime/control token is embedded.
- [ ] Proposed commit checkpoint: feat(desktop): gate Project sends on real offline execution readiness. Do not commit unless separately authorized.

---

## Task 14: Prove the deterministic cross-service execution vertical slice

**Files:**

- Create: apps/backend/agent-server/tests/fixtures/project_execution_agent.py
- Create: apps/backend/agent-server/tests/fixtures/project_execution_http_app.py
- Create: apps/backend/agent-server/tests/fixtures/project_execution.langgraph.json
- Create: apps/backend/agent-server/tests/support/project_runtime_stack.py
- Create: apps/backend/agent-server/tests/integration/test_project_bound_run.py
- Create: apps/backend/agent-server/tests/integration/test_project_runtime_recovery.py
- Create: apps/desktop/tests/e2e/project-execution.spec.ts
- Create: apps/backend/agent-server/tests/fixtures/start_project_execution_e2e.ps1
- Modify: apps/desktop/playwright.browser.config.ts only if a separate named project is required

- [ ] Build a test-owned stack that starts api-server as a child process against a uniquely named temporary PostgreSQL database and a temporary API_SERVER_DATA_DIR. It communicates over HTTP and never imports the API package into Agent Server.
- [ ] Inject a deterministic fake only at the E2B SDK factory boundary. The production graph/session/API/blob/journal code and official AsyncE2BSandbox composition contract remain under test; the fake cannot bypass path, lease or changeset validation.
- [ ] Ensure all child processes, temporary databases, folders, private blobs and fake generations are tagged by a unique test owner and cleaned in finally. Refuse cleanup outside the resolved test roots.
- [ ] Write RED full-stack cases:
  1. create managed Project, initialize immutable Thread metadata, read a baseline file and complete with no changes;
  2. modify one text file, add one binary file and delete one file; exact bytes appear locally and workspace_revision increments once;
  3. two different Projects execute concurrently without sharing generation/lease;
  4. two Threads in one Project race; exactly one runs and one gets PROJECT_WORKSPACE_BUSY with occupiedThreadId;
  5. local same-file mutation during remote run yields a staged conflict and zero local overwrite;
  6. export the conflict, inspect manifest/bytes, abandon it and verify readiness returns;
  7. cancel after remote modification; local bytes stay unchanged, lease aborts and generation is killed;
  8. partial upload/download fails closed and leaves no applicable changeset;
  9. injected Agent crash leaves an unresolved exact mapping; reconcile performs no execution/apply, explicit recover stages/applies once;
  10. injected API journal crash requires and completes explicit local recovery without a mixed successful result;
  11. relink/binding-version change invalidates old session/generation and never writes to the new root;
  12. missing E2B key/provider outage remains disabled with no lease or local write.
- [ ] Add log/response capture assertions that no canonical temporary root, token, database URL, raw file content, fake sandbox ID or command appears in WebView-visible output.
- [ ] Add Playwright assertions that the empty state becomes sendable only on real fixture readiness, the first send initializes one bound Thread, the Project bar disappears after the first message, and recovery actions refresh without page reload.
- [ ] Confirm RED before completing the stack/harness.
- [ ] Run:

  ```text
  apps/backend/agent-server:
    uv run python -m pytest -q tests/integration/test_project_bound_run.py tests/integration/test_project_runtime_recovery.py

  apps/desktop:
    pnpm exec playwright test tests/e2e/project-execution.spec.ts --config playwright.browser.config.ts
  ```

- [ ] Repeat the same-Project race and crash-recovery cases at least 20 times in one invocation to expose timing/idempotency errors; do not use arbitrary sleeps as synchronization.
- [ ] Run all owner suites:

  ```text
  apps/backend/api-server:
    uv run --frozen pytest -q
    uv run --frozen ruff format --check src tests
    uv run --frozen ruff check src tests
    uv run --frozen mypy src
    uv lock --check

  apps/backend/agent-server:
    uv run python -m pytest -q

  apps/desktop/src-tauri:
    cargo fmt --check
    cargo clippy --all-targets -- -D warnings
    cargo test
    cargo check

  apps/desktop:
    pnpm run typecheck
    pnpm test -- --runInBand
    pnpm run lint
    pnpm run format:check
    pnpm run build
    pnpm run test:e2e:browser
  ```

- [ ] Gate P3.8 passes only when the full deterministic vertical slice and all owner suites are green. Any known unrelated failure must be separately evidenced and cannot be counted as a Phase 3 pass.
- [ ] Proposed commit checkpoint: test(project): prove offline execution and recovery across services. Do not commit unless separately authorized.

---

## Task 15: Run live E2B and real Tauri WebView acceptance, then close documentation

**Files:**

- Create: apps/backend/agent-server/tests/live/test_e2b_project_execution.py
- Modify: apps/backend/agent-server/tests/live/test_e2b_sandbox.py only to share cleanup helpers, not to weaken existing assertions
- Create: apps/desktop/tests/fixtures/prepare_phase3_tauri_smoke.ps1
- Create: apps/desktop/tests/e2e/project-execution-tauri-checklist.md
- Modify: docs/status.md
- Modify: docs/architecture/overview.md
- Modify: docs/architecture/target-architecture.md only if its future/current distinction needs correction
- Modify: docs/development/setup.md
- Modify: docs/development/testing.md
- Modify: apps/backend/api-server/docs/architecture.md
- Modify: apps/backend/agent-server/docs/architecture.md
- Modify: apps/desktop/docs/architecture.md
- Modify: apps/desktop/docs/tauri-engineering.md
- Modify: applicable AGENTS.md files only where the implemented long-term owner/verification commands changed
- Modify: docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md

- [ ] Add an opt-in marker requiring RUN_E2B_LIVE_TESTS=1 and E2B_API_KEY. The test header must state that it creates billable hosted resources.
- [ ] Tag every live sandbox with owner=phase3-workspace-live plus a unique run UUID. Record IDs only in test-private diagnostics and always enter cleanup in finally.
- [ ] Write live assertions using the official SDK/adapter:
  - create secure offline sandbox with no injected envs;
  - upload a bounded fixture to /workspace;
  - read, modify and add files through official AsyncE2BSandbox;
  - execute a Linux command and validate exit/result;
  - download and rehash exact bytes;
  - representative outbound DNS/HTTP fails while ordinary local shell/file work succeeds;
  - E2B/model/API/Provider secrets are absent from sandbox environment and files;
  - connect and is_running match the exact generation;
  - kill makes the generation non-reusable;
  - final owner query finds zero running/paused phase3-workspace-live resources.
- [ ] Run the live adapter smoke explicitly:

  ```powershell
  $env:RUN_E2B_LIVE_TESTS = "1"
  uv run python -m pytest -q -m live_e2b tests/live/test_e2b_project_execution.py
  ```

- [ ] If the product-level run uses a real model, require the configured provider key and a second explicit RUN_PHASE3_MODEL_SMOKE=1. The prompt must be deterministic and bounded:

  ```text
  读取 /workspace/input.txt，把其中整数加一写入 /workspace/output.txt，
  再在 Linux 中计算 output.txt 的 sha256，并只回复结果摘要。
  ```

- [ ] Prepare a disposable test root under the OS temporary directory with a UUID owner marker. The helper prints the exact resolved root, verifies it is outside the repository/operator Workspace and never deletes anything without that marker.
- [ ] Start the normal Tauri development application with real PostgreSQL, real API child, real Agent child, real E2B credential and no browser readiness fixture.
- [ ] Use Tauri MCP to perform the WebView steps; use a single manual native-picker step only if the MCP bridge cannot control the Windows folder dialog:
  1. create/select the disposable managed Project or link the exact marked folder;
  2. verify the Project picker appears only in the initial empty state;
  3. send the bounded prompt;
  4. verify the selector/footer disappears after the first message;
  5. wait for terminal success and inspect output.txt from the trusted host side;
  6. confirm exact expected bytes/hash and that no unrelated file changed;
  7. create a second run only after readiness returns and confirm workspace_revision advances correctly;
  8. verify there is no persistent extra warning copy, misplaced shadow or Project selector in the existing conversation.
- [ ] Capture in the checklist: date/time, commit/dirty baseline, PostgreSQL version, locked package versions, exact commands, test-owned Project/thread IDs, safe hashes, Tauri MCP observations, cleanup result and any manual picker boundary. Do not record tokens, roots beyond the disposable display path, hidden reasoning or raw model/provider payload.
- [ ] Shut down the Tauri-owned processes, verify test-owned E2B resources are zero, verify no test ports/processes remain, and delete only the marked disposable root through a resolved literal path.
- [ ] Gate P3.9 and P3.10 require both the opt-in E2B result and real Tauri product run. A browser fixture, screenshot alone or API-only test cannot substitute.
- [ ] Only after both gates pass, update current docs:
  - status says Project read/write through offline E2B is connected and links exact tests/evidence;
  - architecture names api-server snapshot/apply ownership, Agent E2B orchestration, runtime principal and Desktop readiness;
  - setup documents API_SERVER_DATA_DIR and E2B_API_KEY without values;
  - testing separates deterministic, live billable and Tauri WebView/manual boundaries;
  - Spec Phase 3 execution record lists actual outcomes and keeps Phases 4–6 unimplemented.
- [ ] Do not restore public/ asset tests and do not fold migration cleanup into these documentation edits.
- [ ] Run final verification:

  ```text
  repository root:
    pwsh -NoProfile -File scripts/tests/check-docs.ps1
    pwsh -NoProfile -File scripts/check-docs.ps1
    git diff --check

  apps/backend/api-server:
    uv run --frozen pytest -q
    uv run --frozen ruff format --check src tests
    uv run --frozen ruff check src tests
    uv run --frozen mypy src
    uv lock --check

  apps/backend/agent-server:
    uv run python -m pytest -q
    uv run python -m pytest -q -m live_e2b tests/live/test_e2b_project_execution.py

  apps/desktop/src-tauri:
    cargo fmt --check
    cargo clippy --all-targets -- -D warnings
    cargo test
    cargo check

  apps/desktop:
    pnpm run typecheck
    pnpm test -- --runInBand
    pnpm run lint
    pnpm run format:check
    pnpm run build
    pnpm run test:e2e
    pnpm run test:e2e:browser
  ```

- [ ] Report every command with its actual exit/result. A skipped live test, unavailable MCP bridge, manual step not performed, known test failure or dirty cross-task overlap remains an explicit open Gate.
- [ ] Proposed commit checkpoint: docs(status): record verified Phase 3 offline Project execution. Do not commit unless separately authorized.

---

## Phase 3 Completion Criteria

Phase 3 is complete only when all statements below are backed by fresh evidence:

- [ ] Phase 2 Project creation/selection/sidebar/Thread binding behavior remains green and its accepted empty/non-empty composer placement is unchanged.
- [ ] A real PostgreSQL schema at migration head enforces one non-terminal lease per Project and all sync state constraints.
- [ ] Snapshot bytes are immutable, bounded, deterministically hashed and served without re-reading or revealing the local root.
- [ ] Agent Server never receives a canonical Windows path and Desktop never receives path, storage, lease, sandbox or runtime credential data.
- [ ] Every Project run uses official AsyncE2BSandbox as the default file/shell backend; production imports contain no LocalShell/custom sandbox fallback.
- [ ] Phase 3 sandboxes are created offline, receive no secrets, are killed on completion/abort/cancel and have zero live test-owned residue.
- [ ] A complete staged changeset is independently revalidated by api-server before any local mutation.
- [ ] Conflict performs zero local overwrite and remains exportable/abandonable for seven days.
- [ ] Every injected journal interruption is either recovered to an unambiguous set or leaves Project locked as recovery_required.
- [ ] Cancel, exception, provider loss and application restart never auto-apply, auto-resume or replay model/tool execution.
- [ ] The production send gate consumes authenticated live readiness; all fixture-only readiness bypasses are absent from the production bundle.
- [ ] Initial empty state alone displays Project selection; existing conversations display only compact state-specific recovery controls when needed.
- [ ] Deterministic cross-service, complete owner suites, opt-in live E2B and real Tauri MCP WebView acceptance all pass.
- [ ] Current docs distinguish connected Phase 3 offline execution from still-unimplemented permission profile, approval, online network generations and MCP/RFEM execution.

## Phase 3 Exit / Phase 4 Entry

After every completion criterion is checked, Phase 4 may start from these locked facts:

- Project/Workspace identity and Thread binding are already authoritative.
- api-server owns immutable local snapshot, staged result, lease and recoverable apply.
- Agent Server owns one exact offline E2B generation/session and its cleanup/recovery.
- Desktop owns only user intent and safe readiness/recovery presentation.
- Network remains hard denied and no old approval value can widen it.

Phase 4 must then replace the approval/profile contract as a separate plan. It must not reopen Phase 3 file transport, add host execution, reinterpret conflict as approval or enable online E2B generations.
