# Task-scoped Sandbox Lifecycle Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` in this session, task by task. Track steps with `- [ ]`. Do not dispatch subagents, create a worktree, stage, or commit unless the user changes that instruction.

**Goal:** Make each Project conversation use its own recoverable working copy and E2B instance, while ordinary chat, resource recycling, and Project commits remain automatic.

**Architecture:** API Server owns durable Project snapshots, a private conversation overlay, path-checked ChangeSet commits, and short serialization around local file operations. Agent Server owns the Thread/checkpoint, permission and attempt gates, a conversation-keyed E2B lifecycle, and background reconciliation. Deep Agents binds the official E2B backend only when a file or execution tool needs it; Desktop only presents actionable Project/approval states.

**Tech Stack:** Python 3.12/API Server, FastAPI, SQLAlchemy, Alembic, PostgreSQL 18; Agent Server Python, LangGraph 1.2.11, Deep Agents 0.6.12, `langchain-e2b` 0.0.6, E2B 2.46.4; Next.js/React/assistant-ui; Tauri 2; pytest, Vitest, Playwright.

**Spec:** [对话级执行环境与自动生命周期设计](../specs/2026-09-23-task-scoped-sandbox-lifecycle-design.md)

## Global Constraints

- This plan changes the specified lifecycle only. Preserve unrelated tracked and untracked work, including current dirty Agent control and Desktop files. Inspect the exact diff before editing a dirty file.
- A conversation means the immutable LangGraph `thread_id` plus its Project/binding. Project files live in API Server's Workspace; Thread state lives in LangGraph; E2B is expendable.
- No cross-conversation E2B connection, Project-wide long write lease, local shell fallback, Browser-held private bytes, or new sandbox lifecycle copy. Keep the existing OpenDesign product brand and framework-shaped runtime names.
- Keep `secure=True`, separate offline/online creation, the current 1,800-second E2B timeout backstop, existing Workspace limits, internal principals, and safe error categories. A changed security posture, binding, or Template version cannot reuse an incompatible instance.
- Read all applicable `AGENTS.md` and current architecture/source/tests before each owner change. The user approved this spec, not permission to overwrite concurrent work.
- The initial release remains a single Tauri-owned Agent Server process. The current LangGraph Store `aget`/`aput` API has no conditional write; its process-local lock is not distributed CAS. Enforce one live lifecycle owner for the Agent data directory and test duplicate-process refusal before calling exact-record transitions safe. Multi-host/multi-worker deployment requires a separate transactional owner and is outside this release.
- Never mark a run complete before its Project commit or durable conflict/draft and the LangGraph checkpoint. Background E2B kill may continue after that boundary. Never replay an uncertain MCP/engineering action.
- No fixed idle grace or capacity value is inferred from Codex. The release configuration is populated from Task 1's live measurements using the rule in Task 10; absent or invalid configuration disables E2B execution rather than granting unbounded retention.

## Review Focus

1. **External edit during capture or apply:** Task 3 must serialize API-owned capture/apply, recheck touched paths, and leave a recoverable conflict instead of overwriting a local file.
2. **Two processes or two first-tool calls racing to create:** Task 5 must reject a second process owner; Task 6 must return the same generation to concurrent calls within one conversation, while separate conversations receive separate generations.
3. **Checkpoint failure after a draft is saved:** Task 9 must leave a bounded orphan draft, refuse an approval response without a matching checkpoint/draft, and never dispatch a tool.
4. **Template/profile/binding change while an instance is idle:** Tasks 6 and 10 must refuse connection to the old generation and let exact-ID cleanup proceed without blocking an unrelated conversation.
5. **Changed files in two conversations:** Tasks 3, 4, and 8 must allow disjoint commits, retain same-path conflicts for export, and prevent stale remote content from replacing a newer Project revision.

---

## File and contract map

| Owner | Files | Contract created by this plan |
| --- | --- | --- |
| API Server | `src/modules/projects/models.py`, `sync_schemas.py`, `service.py`, `internal_routes.py`, `workspace/task_overlay.py`, `workspace/write_lock.py`, `migrations/versions/0006_create_workspace_tasks.py` | `WorkspaceTask` keyed by Project, Thread, binding; private overlay rows and blobs; internal task open/refresh/stage/seal/commit/read routes; existing ChangeSet/journal remains commit owner. |
| Agent Server | `app/project_runtime/session.py`, `sandbox/{repository,lifecycle,reconciler,template}.py`, `workspace/sync.py`, `api_server_client.py`, `app/agent/{agent,run_context,composition}.py`, backend and approval middleware | `ProjectRunScope.ensure_workspace()`, `SandboxStoreRepository.get(project_id, thread_id)`, a lazy official backend delegate, checkpointed draft identity, and background exact-ID cleanup. |
| Desktop | `src/lib/projects/project-send-gate.ts`, `src/components/chat/{project-recovery-action,project-preflight-bar}.tsx`, `src/components/chat/conversation/conversation-header.tsx`, `src/components/MyAssistant.tsx` and adjacent contracts/tests | The existing send/approval/conflict presentation without a manual E2B cleanup action or new lifecycle text. |
| Documentation and acceptance | ADRs, current architecture/status/setup/testing, focused/integration/live tests | Current claims only after their corresponding gates pass. |

All new API JSON schemas are versioned and `extra="forbid"`; Agent has independent matching Pydantic transport models and verifies IDs, revision, hash, and binding on responses. Routes remain `require_agent_principal` and excluded from public OpenAPI. The task overlay uses existing `BlobStore` and `WorkspaceLimits`; no Project root or private blob key crosses to Desktop.

### Task 1: Capture a safe latency and resource baseline

**Files:** Create `apps/backend/agent-server/app/project_runtime/timing.py`; modify `app/project_runtime/{session,api_server_client}.py`, `sandbox/lifecycle.py`, `workspace/sync.py`; create `tests/agent/test_project_runtime_timing.py` and `tests/live/test_task_sandbox_baseline.py` in the Agent project.

**Interfaces:** `RuntimeTiming(run_id: UUID, thread_id: UUID)`, `mark(phase: str) -> None`, and `summary() -> dict[str, int]` use `time.monotonic_ns()` and allowlisted phase names. The live test emits a redacted JSON measurement file outside the repository with run/thread correlation, segment milliseconds, provider instance count, and billed runtime; no contents, paths, credentials, or commands.

```python
timing = RuntimeTiming(run_id=run_id, thread_id=thread_id)
timing.mark("run_admitted")
timing.mark("first_file_tool")
assert timing.summary()["run_admitted_to_first_file_tool_ms"] >= 0
```

- [ ] Add a failing timing test: `timing.mark("run_admitted"); timing.mark("first_file_tool"); assert timing.summary()["run_admitted_to_first_file_tool_ms"] >= 0`; reject an unknown phase and inspect captured logs for absence of file content and E2B ID.
- [ ] Run `uv run python -m pytest -q tests/agent/test_project_runtime_timing.py` from `apps/backend/agent-server`; expect the missing module test to fail.
- [ ] Implement the allowlisted timing collector and wrap current API snapshot, E2B create/connect, seed, last model output, collect/apply, terminal, and kill calls. Keep timing observational: a measurement exception must not alter run state.
- [ ] Re-run the focused test and the existing `tests/agent/test_project_runtime_session.py` and `tests/agent/test_project_sandbox_lifecycle.py`; expect pass. With explicit live E2B opt-in, measure cold first file use, same-thread follow-up, separate-thread use, and approval resume over at least 20 samples each, stratified by snapshot size. Record p50/p95, follow-up gaps, billable idle cost, and exact correlation evidence; if live credentials are absent, stop at the measurement gate and report it as unverified.

### Task 2: Create API-owned conversation records and private overlay storage

**Files:** Create `apps/backend/api-server/migrations/versions/0006_create_workspace_tasks.py`, `src/modules/projects/workspace/task_overlay.py`; modify `src/modules/projects/{models,sync_schemas,service,internal_routes}.py`; create `tests/integration/test_workspace_tasks.py` and `tests/unit/modules/projects/test_workspace_task_overlay.py`.

**Interfaces:** `WorkspaceTask` has `id`, `project_id`, `workspace_binding_id/version`, `thread_id`, nullable `base_snapshot_id`, `overlay_version`, `last_activity_at`, `expires_at`. `WorkspaceTaskOverlayEntry` has task/path/casefolded key, change kind, baseline SHA, result SHA/size, and private blob key. `ProjectService.open_workspace_task(project_id: UUID, thread_id: UUID, binding_version: int) -> WorkspaceTaskView` is idempotent only for the exact immutable tuple. `WorkspaceTaskView` schema v1 returns task ID, optional snapshot/revision/manifest IDs, and overlay version, never private paths or blob keys. Snapshot capture waits until first file/execute tool.

```python
first = await service.open_workspace_task(project_id, thread_id, binding_version=1)
again = await service.open_workspace_task(project_id, thread_id, binding_version=1)
other = await service.open_workspace_task(project_id, other_thread_id, binding_version=1)
assert first.task_id == again.task_id != other.task_id
```

- [ ] Add a real PostgreSQL test: two thread IDs under one Project yield different task IDs, repeat open returns the same ID, and a stale binding returns `WORKSPACE_BINDING_CHANGED`. Add a unit test that `../`, casefold collisions, symlinks/reparse points, oversized files, and mismatched SHA are rejected by the existing Workspace policies.
- [ ] Run `uv run --frozen pytest tests/integration/test_workspace_tasks.py tests/unit/modules/projects/test_workspace_task_overlay.py -q` from `apps/backend/api-server`; expect failure before the migration/models exist. Use only the disposable test database fixture and `API_SERVER_TEST_ADMIN_URL`.
- [ ] Add the migration and models with `(project_id, thread_id, workspace_binding_version)` uniqueness, a version field for optimistic overlay writes, and bounded indexes for expiry. Implement task open/read through a thin agent-only route, using existing snapshot and private blob storage; initial task creation must not reserve an E2B instance or a Project write lease.
- [ ] Run migration upgrade/downgrade on the disposable integration database, then focused tests. Verify old snapshot/ChangeSet rows survive migration and no private key appears in the JSON response.

### Task 3: Replace the Project-wide execution lease with short file-operation serialization

**Files:** Modify `apps/backend/api-server/migrations/versions/0006_create_workspace_tasks.py`, `src/modules/projects/{models,service}.py`, `src/modules/projects/workspace/changeset.py`; create `src/modules/projects/workspace/write_lock.py`; modify `tests/integration/{test_workspace_run_leases,test_workspace_snapshot_service,test_workspace_changeset_conflicts,test_workspace_changeset_apply}.py`.

**Interfaces:** `project_file_operation_lock(session: AsyncSession, project_id: UUID)` is an async context manager backed by one PostgreSQL advisory transaction/session lock held while API-owned capture or journal apply touches the local Project. The unique lease index becomes `(project_id, thread_id)` for active file-operation states (`preparing|active|staging|applying|recovery_required`); `interrupted` approval leases remain historical and a resume uses a new exact run lease. Run idempotency remains `(project_id, thread_id, run_id, binding_version)`. `revalidate_workspace_changes(root, operations, snapshot_files)` remains the final path-level conflict check.

```python
async with project_file_operation_lock(session, project_id):
    conflicts = await asyncio.to_thread(
        revalidate_workspace_changes, root, operations, snapshot_files
    )
    if conflicts:
        raise WorkspaceSyncConflict()
    for operation in operations:
        await asyncio.to_thread(self._apply_executor.apply, root, changeset_id, operation)
```

- [ ] Add an integration test that acquires two distinct-thread leases for one Project, captures two snapshots, modifies different files, and applies both; assert two commits and both bytes. Add a second test where the same file changes between capture and apply; assert `WORKSPACE_SYNC_CONFLICT`, original/newer bytes preserved, and exportable ChangeSet. Add a capture-vs-apply race and a symlink/reparse-path test.
- [ ] Run `uv run --frozen pytest tests/integration/test_workspace_run_leases.py tests/integration/test_workspace_changeset_conflicts.py tests/integration/test_workspace_changeset_apply.py -q`; expect the distinct-thread test to fail against the Project-wide unique index/global revision check.
- [ ] In migration 0006 drop `workspace_run_leases_one_nonterminal_project_unique`, add `workspace_run_leases_one_active_thread_unique` with the stated active-state predicate, and preserve old unresolved rows. Remove only the global revision equality checks at staging, upload completion, and apply; keep binding ID/version, sync-policy and per-path hash checks. Hold the advisory lock through capture or journaled file apply and its terminal database update; never hold it through a model turn, E2B request, or approval wait.
- [ ] Re-run focused tests. Add a forced crash/retry test at each journal step: exact recovery may complete or roll back, but cannot apply another conversation's bytes or invalidate its lease. Confirm an external local edit yields conflict even if `workspace_revision` did not advance.

### Task 4: Persist, seal, and commit conversation overlays

**Files:** Modify `apps/backend/api-server/src/modules/projects/{service,internal_routes,sync_schemas}.py`, `workspace/task_overlay.py`, `models.py`, `src/infrastructure/app_factory.py`; create `src/modules/projects/workspace/task_expiry.py`, `tests/integration/test_workspace_task_overlay_api.py`, `test_workspace_task_commit.py`, and `test_workspace_task_expiry.py`.

**Interfaces:** `refresh_workspace_task(task_id: UUID, lease_id: UUID) -> WorkspaceTaskView` captures the current Project snapshot under the short API file-operation lock and safely rebases the task overlay before file use. `stage_task_overlay(task_id: UUID, expected_version: int, logical_run_id: UUID, interrupt_id: str | None, operations: tuple[WorkspaceChangeSpec, ...]) -> WorkspaceTaskOverlayStageView`; `upload_task_overlay_content(task_id, operation_id, chunks, content_length) -> WorkspaceTaskOverlayStageView`; `seal_task_overlay(task_id, stage_id) -> WorkspaceTaskView`; `commit_workspace_task(task_id, lease_id, expected_version) -> WorkspaceChangeSetView | None`. The stage view has `stage_id` and ordered `operations` with `operation_id`; the stage key is the exact `(task_id, logical_run_id, interrupt_id, expected_version)`. Stage operations are a delta against the current effective manifest; sealing composes them with prior sealed entries and the base snapshot, preserving untouched overlay files and removing a previously added file if the delta deletes it. Duplicate requests return the same stage and conflicting bodies fail. `None` from commit means no Project change. A sealed overlay is immutable until a versioned replacement; only a journaled applied ChangeSet clears it.

```python
stage = await service.stage_task_overlay(
    task_id, expected_version=task.overlay_version, logical_run_id=run_id,
    interrupt_id=None, operations=changes,
)
await service.upload_task_overlay_content(task_id, stage.operations[0].operation_id, chunks, size)
sealed = await service.seal_task_overlay(task_id, stage.stage_id)
assert sealed.overlay_version == task.overlay_version + 1
```

- [ ] Test stage/upload/seal with a modified file and verify a second API read returns the same bytes/hash after session restart. Add a second delta that leaves that file untouched, a delta that reverts an overlay-only added file, and a new modification of a previously modified file; assert the composed overlay is exact. Test duplicate stage, incomplete upload, mismatched hash, capacity overflow, stale version, and changed binding. Assert no bad stage replaces the last sealed overlay.
- [ ] Run `uv run --frozen pytest tests/integration/test_workspace_task_overlay_api.py -q`; expect missing routes/service methods.
- [ ] Add agent-only routes under `/api/internal/v1/workspace-tasks/{task_id}` for refresh, stage, content upload, seal, manifest/entry read, and commit. Promote blobs only after size/hash validation; use current private blob namespace and cleanup ownership. Construct the existing `WorkspaceChangeSet` and journal from the sealed overlay, rebase only untouched paths against the newest snapshot, and keep a same-path conflict exportable for the existing seven-day retention period. Add a bounded startup/periodic API-owned sweep of expired orphan/retained overlay blobs; never delete committed Project files or a draft before its retention deadline. After expiry, checkpoint references fail closed at resume.
- [ ] Run the three focused integration files. Exercise concurrent disjoint commit, same-path conflict, a commit retry after journal interruption, expired draft refusal, and no premature deletion of a sealed overlay. Verify expiry removes only exact task-owned private blobs after seven inactive days and preserves existing unresolved ChangeSet export/abandon behavior.

### Task 5: Make Agent lifecycle records conversation keyed and enforce one owner process

**Files:** Modify `apps/backend/agent-server/app/project_runtime/sandbox/{repository,lifecycle,discovery}.py`, `app/control_api/{app,project_runtime}.py`; create `app/project_runtime/sandbox/owner_lock.py`; modify `tests/agent/test_project_sandbox_repository.py` and `tests/integration/test_project_runtime_recovery.py`; create `tests/agent/test_sandbox_owner_lock.py`.

**Interfaces:** `sandbox_mapping_key(project_id: UUID, thread_id: UUID) -> str` and `SandboxStoreRepository.get(project_id, thread_id) -> SandboxGenerationRecord | None` use schema v3 records with immutable Project/Thread/binding, network mode, profile revision, Template fingerprint, correlation marker, last activity, and `creating|active|idle|disposing|disposed|quarantined`. `AgentSandboxOwnerLock.acquire(state_dir: Path) -> AgentSandboxOwnerLock` locks the same Agent state directory used by the launched LangGraph runtime for the entire service lifetime; a second owner for that directory fails startup. Within the owner, exact expected-record comparison and one per-key async lock serialize Store read/write. Old schema-v1/v2 Project-keyed mappings are read only by the legacy reconciler.

```python
key = sandbox_mapping_key(project_id, thread_id)
assert key != sandbox_mapping_key(project_id, other_thread_id)
with AgentSandboxOwnerLock.acquire(state_dir):
    record = await repository.get(project_id, thread_id)
    assert record is None or record.thread_id == thread_id
```

- [ ] Test distinct thread keys yield independent records, same-thread concurrent reserve admits one correlation marker, stale expected record cannot replace a newer generation, and a second OS process cannot acquire the same owner lock. Test crash-release of that lock. Test an old Project-keyed mapping is not returned by new `get(project, thread)`.
- [ ] Run `uv run python -m pytest -q tests/agent/test_project_sandbox_repository.py tests/agent/test_sandbox_owner_lock.py`; expect the new tests to fail.
- [ ] Add v3 records and exact transitions without mutating v1/v2 records into another thread's ownership. Resolve the validated Agent state directory from the same launch configuration as LangGraph; acquire the owner lock in the Agent application lifespan before startup reconciliation or accepting Project runs and release it on shutdown. Verify graph factory and control routes share that owner in the actual CLI runtime. Keep Agent Store as the durable mapping and treat unsupported multi-process operation as a startup error, not a best-effort lock.
- [ ] Re-run focused tests. With two separate service processes pointing to the same test data directory, assert only one serves Project execution; after the winner exits, the other may start and reconcile exact IDs. Do not label the Store itself as distributed CAS.

### Task 6: Version the E2B Template and implement exact per-thread create/connect

**Files:** Create `apps/backend/agent-server/app/project_runtime/sandbox/template.py` and `apps/backend/agent-server/templates/workspace/build.py`; modify `sandbox/{lifecycle,repository,discovery}.py`, `workspace/sync.py`, and `tests/agent/{test_project_sandbox_lifecycle,test_project_sandbox_repository}.py`; create `tests/live/test_task_sandbox_template.py`.

**Interfaces:** `TemplateIdentity(template_id: str, fingerprint: str)` is loaded from a pinned deployment manifest. `ProjectSandboxLifecycle.acquire(project_id, thread_id, binding_version, network_mode, profile_revision, template_identity) -> ManagedProjectSandbox` returns one compatible active/idle generation for that exact conversation or reserves/creates a new one with `AsyncSandbox.create(template=..., secure=True, allow_internet_access=..., timeout=1800, metadata=creation_metadata(...))`. An incompatible or ambiguous generation is quarantined/reconciled by exact marker/ID; it is never rebound to a different conversation.

```python
sandbox = await AsyncSandbox.create(
    template=template_identity.template_id,
    secure=True,
    allow_internet_access=network_mode == "online",
    timeout=1800,
    metadata=creation_metadata(record.creation_correlation_id),
)
```

- [ ] Add fake-provider tests for two threads in one Project returning distinct IDs, two concurrent acquire calls in one thread returning one ID, and changed binding/profile/network/template refusing warm connect. Verify online and offline parameters explicitly and ambiguous create never triggers an unscoped provider scan.
- [ ] Run `uv run python -m pytest -q tests/agent/test_project_sandbox_lifecycle.py`; expect the new assertions to fail.
- [ ] Define the generic toolchain and existing manifest helper with the pinned SDK's `Template`/`Template.build` API in `templates/workspace/build.py`, following [E2B Build System 2.0](https://changelog.e2b.dev/resources/introducing-build-system-2-0). Include no Project data, credentials, or Thread scratch. Compute a build-content fingerprint and pin the resulting provider Template ID in a private deployment manifest. Pass `template=` through the pinned E2B SDK, retain secure/network/timeout parameters, and verify metadata on connect. Do not make a project dependency layer a correctness prerequisite.
- [ ] Re-run focused tests and the opt-in live Template test. In live E2B, inspect that fresh conversations share the Template version yet have different instance IDs and cannot read each other's scratch file, temporary package, or process. Verify offline cannot reach the network and online posture stays isolated. Record Template creation and cold-start cost.

### Task 7: Synchronize only changed Project files and preserve the conversation overlay

**Files:** Modify `apps/backend/agent-server/app/project_runtime/workspace/{sync,manifest}.py`, `app/project_runtime/api_server_client.py`; create `tests/agent/test_project_workspace_delta_sync.py` and `tests/live/test_task_workspace_delta.py`.

**Interfaces:** `WorkspaceSynchronizer.prepare(task_id: UUID, snapshot_id: UUID, overlay_version: int, sandbox: AsyncSandbox, backend: AsyncE2BSandbox, applied_manifest_digest: str | None) -> WorkspaceManifest` reads the API effective manifest (new Project snapshot plus sealed overlay), verifies each transfer's size/SHA, and applies add/modify/delete delta under `/workspace`. Store the last applied digest only after verification. `/workspace` is the managed mirror; transient command output goes under a separate scratch directory and never enters the overlay.

```python
desired = WorkspaceManifest.from_entries(effective_entries)
operations = compare_manifests(applied_manifest, desired)
if applied_manifest.entries == desired.entries:
    assert operations == ()
```

- [ ] Test first prepare uploads the full effective manifest once; a warm prepare with the same digest performs zero clears/uploads; a changed file transfers only that file; a deletion removes only the tracked path. Test conflicting local/other-thread edit rejects rebase before overwriting the active conversation's sealed overlay. Test scratch files are absent from `collect_result`.
- [ ] Run `uv run python -m pytest -q tests/agent/test_project_workspace_delta_sync.py`; expect failures against `seed()`'s full clear and same-thread reconnect skip.
- [ ] Replace unconditional `_clear_workspace()` and the reconnect skip with verified delta preparation. Download only changed source blobs through the new API task routes; validate manifest pages and transfer responses. Before collecting a result, stop workspace-writing commands and rescan the managed mirror, retaining existing path/size/hash limits.
- [ ] Re-run focused tests and opt-in live E2B delta test. A same-thread follow-up after another conversation commits must read the new Project revision without a second E2B create or whole-directory clear; a conflicting touched path must remain a recoverable conflict.

### Task 8: Bind Deep Agents to E2B on first file/execute tool

**Files:** Modify `apps/backend/agent-server/app/agent/{agent,composition,run_context}.py`, `app/agent/params/{assembly,backend/factory, middleware/project_session/middleware}.py`, `app/project_runtime/{session,environment,api_server_client}.py`; create `app/agent/params/backend/lazy_project.py`, `tests/agent/test_lazy_project_backend.py`, `tests/agent/test_project_graph_factory.py`.

**Interfaces:** `ProjectRunScope` is created after Thread/binding/profile admission with no E2B connection or Project write lease. `ensure_workspace() -> ProjectExecutionSession` opens the API task/run lease, calls `refresh_workspace_task(task_id, lease_id)` for a fresh snapshot and rebase, acquires the exact E2B generation, and runs `WorkspaceSynchronizer.prepare` once per concurrent first-tool wave. `LazyProjectBackend` implements the async methods used by pinned Deep Agents `BackendProtocol` and delegates each call to the official `AsyncE2BSandbox` returned by `ensure_workspace`; it does not implement file or shell semantics itself. `EffectiveRunContext` schema v2 carries Project/Thread/binding/profile/logical run and task workspace identity, with optional workspace generation fields; no E2B ID is checkpointed.

```python
async def aread(self, file_path: str, offset: int = 0, limit: int = 2000):
    session = await self._scope.ensure_workspace()
    return await session.managed.backend.aread(file_path, offset=offset, limit=limit)
```

- [ ] Add a graph test that state/schema introspection and pure model answer call neither API lease nor E2B create/connect; first `aread` or `aexecute` calls `ensure_workspace()` once, and two concurrent calls await the same result. Pass the per-run backend instance through the pinned Deep Agents contract; compare graph input/output topology before and after lazy construction.
- [ ] Run `uv run python -m pytest -q tests/agent/test_lazy_project_backend.py tests/agent/test_project_graph_factory.py`; expect failures because `open_project_execution()` currently calls `ProjectExecutionSession.open()` before yielding the graph.
- [ ] Make graph construction side-effect-free for Project resources. Keep one graph topology and pass a preconstructed `LazyProjectBackend` instance through the official `SandboxBackendProtocol`; route built-in async operations through it, preserving official `AsyncE2BSandbox` results/errors. Load E2B credential only in `ensure_workspace`; Project binding/profile validation remains at run admission. When no workspace was opened, terminal middleware closes no lease and scans no remote manifest.
- [ ] Re-run focused tests plus existing graph/permission tests. A missing E2B credential must allow a pure answer and fail closed at the first file/execute attempt; unrelated MCP-only reads must not create E2B.

### Task 9: Persist approval drafts and keep action identity stable across recycling

**Files:** Modify `apps/backend/agent-server/app/agent/{run_context,approval_state}.py`, `app/agent/params/middleware/approval/{types,middleware,gate,grants,policy}.py`, `app/project_runtime/{approval_resume,session}.py`, API task overlay service/routes, and `tests/agent/test_project_approval_resume.py`; create `tests/integration/test_task_draft_resume.py`.

**Interfaces:** `ActionIdentity` schema v2 keys an action by logical run, Thread, tool call, Project/binding, profile revision, and normalized action hash, not E2B generation; schema-v1 claims remain readable only for exact legacy recovery and are never reissued. `ThreadApprovalGrant` schema v2 also binds to Thread/Project/binding/profile/policy and its action descriptor, not an E2B generation; old generation-bound grants are not silently promoted. `ProjectRunScope.seal_pending_draft(interrupt_id: str) -> DraftReference | None` stores a versioned API overlay and returns a typed reference with `(task_id, overlay_version, logical_run_id, interrupt_id)` plus `storage_value()`. The approval middleware calls it before the official `interrupt(...)`; the pending checkpoint stores that reference. The old run lease becomes historical `interrupted`, without a Project file-operation lock. `ApprovalResumeResolver.resolve(...)` checks the exact reference and existing attempt claim before any tool dispatch, then starts a new run lease/snapshot and may attach a compatible hot E2B or recreate from Template.

```python
reference = await scope.seal_pending_draft(interrupt_id)
checkpoint_update = {"workspace_draft": None if reference is None else reference.storage_value()}
assert "sandboxId" not in str(checkpoint_update)
```

- [ ] Test file changes followed by human approval: the API draft is sealed before the interrupt checkpoint; after forced E2B kill and resume, the same bytes, action identity, and v2 Thread grant return, the original MCP attempt claim remains single-use, and no Project write lease stays held while waiting. Test approval before any file use with no E2B creation; old generation-bound grants cannot authorize a v2 action.
- [ ] Run `uv run python -m pytest -q tests/agent/test_project_approval_resume.py tests/integration/test_task_draft_resume.py`; expect the old reconnect-only path to fail.
- [ ] Wire the draft barrier into existing approval middleware and checkpoint state without adding a second approval system. On checkpoint write failure, leave the sealed draft marked orphan for bounded expiry; on missing/mismatched/expired draft, reject resume and tool execution. Keep old unresolved ChangeSet export/abandon and exact legacy mapping recovery available during migration, but never transfer an old generation to another Thread.
- [ ] Re-run focused tests. Inject API unavailable, checkpoint failure, repeated/stale approval, permission change, provider loss, and ambiguous external tool result. Verify fail-closed states and zero automatic replay of already claimed engineering actions. Run the production-like PostgreSQL checkpoint hard-kill gate before claiming crash-safe approval recovery.

### Task 10: Reconcile idle instances and make cleanup background work

**Files:** Create `apps/backend/agent-server/app/project_runtime/sandbox/{reconciler,policy}.py`; modify `sandbox/{repository,lifecycle}.py`, `app/control_api/{app,project_runtime}.py`, `app/project_runtime/{recovery,permission_transition,session}.py`; modify `apps/desktop/src-tauri/src/agent_server/lifecycle.rs` only if necessary to start/stop the Agent-owned reconciler; create `tests/agent/test_task_sandbox_reconciler.py` and `tests/integration/test_task_sandbox_reconcile.py`.

**Interfaces:** `SandboxRetentionPolicy(idle_grace_seconds: int, max_live_instances: int)` is validated at startup (`0 < idle_grace_seconds < 1800`, `max_live_instances > 0`). `TaskSandboxReconciler.reconcile_once() -> ReconcileSummary` scans all v3 records and legacy Project-key records, confirms exact provider ID/marker, expires the oldest safe idle records first, and retries `disposing/quarantined` with bounded backoff. The worker changes `active` to `idle` only after an official Thread/run read-back confirms terminal status and the expected checkpoint draft/commit reference; if read-back is unavailable, it retains the active/unknown record for reconciliation and the provider timeout backstop. Active and ambiguous instances are never evicted to make room.

```python
policy = SandboxRetentionPolicy(
    idle_grace_seconds=min(1799, max(1, ceil(p75_follow_up_gap_seconds))),
    max_live_instances=min(provider_quota, max(1, ceil(p95_simultaneous_live_instances) + 1)),
)
assert policy.max_live_instances <= provider_quota
```

- [ ] Test kill latency does not extend a safely settled run; failed kill remains `disposing` and is retried automatically; an active or uncertain instance is never killed; one old thread's cleanup does not block a new thread. Test startup reconciliation, exit, provider outage, stale profile/template, and a legacy Project-key mapping with unresolved ChangeSet.
- [ ] Run `uv run python -m pytest -q tests/agent/test_task_sandbox_reconciler.py tests/integration/test_task_sandbox_reconcile.py`; expect failures before the worker exists.
- [ ] Add one Agent-owned startup/periodic/exit reconciler; use exact-record transitions and provider marker discovery only. Derive release values from Task 1: set grace to `min(1799, max(1, ceil(p75_follow_up_gap_seconds)))`; set the live cap to `min(provider_quota, max(1, ceil(p95_simultaneous_live_instances) + 1))`. Reject zero quota. Record selected integers, sample counts, p50/p95, provider quota, estimated monthly idle cost, and date in a private deployment configuration validated by `sandbox/policy.py`; missing measurements/configuration disable E2B execution. Do not store E2B IDs in UI state.
- [ ] Re-run focused tests and live outage/slow-kill checks. Confirm cleanup has an E2B-timeout upper bound, bounded Store scan/backoff, and no manual routine cleanup path. Record any retained quarantine and exact next retry; do not declare cost bounded if provider list/kill could not be verified.

### Task 11: Remove routine sandbox controls from readiness and Desktop

**Files:** Modify `apps/backend/agent-server/app/control_api/project_runtime.py`, `tests/integration/test_project_runtime_control_api.py`; modify `apps/desktop/src/lib/agent-server/{project-runtime-contract,project-runtime-client}.ts`, `src/hooks/use-project-execution-readiness.ts`, `src/lib/projects/project-send-gate.ts`, `src/components/chat/{project-recovery-action,project-preflight-bar}.tsx`, `src/components/chat/conversation/conversation-header.tsx`, `src/components/MyAssistant.tsx`; update adjacent `__tests__` files for those modules.

**Interfaces:** Project readiness is based on Project/binding, Agent/API availability, permission transition, and a same-Thread actionable conflict/draft. The readiness request adds optional selected `threadId`; before a new Thread exists it checks binding only, and any Thread-specific state is returned only after validating that Thread's immutable Project binding. Another Thread's `idle|disposing|quarantined` mapping is an internal lifecycle state. The UI never exposes a `cleanupSession` action or “清理远程环境”; it retains explicit approval, conflict export/abandon, and binding recovery actions. E2B availability is checked when an execution tool actually needs it, so a pure Project answer is not blocked at Send.

```tsx
expect(screen.queryByRole("button", { name: "清理远程环境" })).toBeNull();
expect(evaluateProjectSendGate({
  apiState: readyApi, agentState: readyAgent, selection, project,
  execution: null, permissionProfile: readyProfile,
}).allowed).toBe(true);
```

- [ ] Add failing Agent control and Desktop tests: another Thread's idle/disposing mapping still yields readiness for a new Thread; pure chat with no E2B credential can send; no rendered text or button contains `清理远程环境`; same-Thread conflict still shows its existing export/abandon path. Test no provider ID/path leaks in readiness JSON.
- [ ] Run `uv run python -m pytest -q tests/integration/test_project_runtime_control_api.py` from Agent and `pnpm test -- src/lib/projects/__tests__/project-send-gate.test.ts src/components/chat/conversation/__tests__/conversation-header.test.tsx src/components/chat/__tests__/project-preflight-bar.test.tsx` from Desktop; expect the new assertions to fail.
- [ ] Remove the routine cleanup branch, props, and copy across the listed components and typed contracts. Narrow readiness classification to the selected Thread's actionable state; retain internal safe diagnostics for lifecycle repair. Do not add replacement lifecycle prose or a new spinner label.
- [ ] Re-run focused tests, Desktop `pnpm run typecheck`, and Agent control tests. Verify approval and conflict flows still route to their existing actions and Send is not held by a different conversation's E2B record.

### Task 12: Migration, end-to-end gates, and durable documentation

**Files:** Create `docs/architecture/adr/0015-use-conversation-scoped-execution-workspaces.md`; modify `docs/architecture/adr/0004-use-project-scoped-e2b-sandboxes.md`, `docs/architecture/adr/0005-use-workspace-snapshots-and-changesets.md`, `docs/architecture/{overview,target-architecture}.md`, `docs/status.md`, `docs/development/{setup,testing}.md`, `apps/backend/{api-server,agent-server}/docs/architecture.md`, `apps/desktop/docs/{architecture,frontend-engineering}.md`; update live/E2E tests in each owner. Touch `apps/desktop/docs/tauri-engineering.md` only if the Tauri lifecycle contract actually changes.

**Interfaces:** Migration is expand → dual-read legacy records → new-thread-only v3 creation → exact legacy reconcile/export → retire legacy controls. A rollback may switch off new task creation only while no v3 task has an unresolved overlay/ChangeSet; otherwise it must retain new readers and export capability. No migration deletes a user Project file, old unresolved ChangeSet, or retained draft.

```powershell
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
git status --short
```

- [ ] Add an integration migration fixture with a schema-v2 Project-keyed instance plus unresolved ChangeSet and a new conversation. Upgrade the disposable PostgreSQL database and start Agent reconciliation; assert the old record cannot become the new conversation's E2B, its ChangeSet can still export/abandon, and new v3 records remain independent. Test rollback gate refuses unresolved v3 data.
- [ ] Run API `uv run --frozen pytest tests/unit -q`, `uv run --frozen pytest tests/integration -q`, `uv run --frozen ruff format --check src tests`, `uv run --frozen ruff check src tests`, `uv run --frozen mypy src`, `uv lock --check`; Agent `uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings`, then full `uv run python -m pytest -q`; Desktop `pnpm run typecheck`, `pnpm test`, `pnpm run lint`, `pnpm run format:check`, `pnpm run build`, `pnpm run test:e2e`. Report each result separately.
- [ ] Run opt-in live E2B cold/warm/two-thread/network/cleanup tests, real PostgreSQL concurrent commit and hard-kill checkpoint tests, and the real Tauri WebView send/approval/conflict flow with the measured policy. Verify the seven acceptance points in the spec using exact instance and revision evidence; simulated tests and HTTP 200 do not substitute for these gates.
- [ ] Write the ADR superseding ADR 0004 and revising ADR 0005, then update long-lived current/target docs according to observed results. Run `pwsh -NoProfile -File scripts/check-docs.ps1` from repo root and `git diff --check` on tracked edits; check untracked plan/spec/ADR whitespace separately. Inventory changed files and preserve unrelated dirty work. Do not stage or commit.

## Release order and stop conditions

1. Tasks 1–4 establish measurement and durable API data/commit semantics. Until the PostgreSQL concurrency and recovery tests pass, keep the current execution route fail-closed.
2. Tasks 5–7 establish exact conversation isolation and synchronization. Old v1/v2 mappings remain legacy-only; no new conversation may connect them.
3. Tasks 8–10 switch the Agent graph to lazy creation, durable approval, and automatic retention. Keep E2B capability disabled if the measured retention policy, single owner, Template identity, or checkpoint gate is missing.
4. Task 11 removes user cleanup controls only after automatic reconciliation works. Task 12 enables release only after owner-focused, live E2B, real PostgreSQL, and native Tauri evidence exists.

At every gate, distinguish implemented code, deterministic tests, live E2B/PostgreSQL, real Tauri behavior, and production persistence. An unrun gate remains unverified; it never becomes a capability claim through this plan.
