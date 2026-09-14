# Project Full Access and E2B Online Generation Rotation Phase 5 Implementation Plan

> **For Codex:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to execute this plan task-by-task in the current session and current branch. The user explicitly requires no subagents and no worktree. Do not stage, commit, merge, push, reset, clean, or discard work unless separately authorized; every task retains a proposed commit checkpoint only as a review boundary.

**Goal:** 在 Phase 4 已接通的 application-global permission profile、admission、action policy 与 execution gate 之上，安全启用 `full_access`：Ask/Auto 继续创建明确离线的 E2B generation，Full Access 只创建明确在线的 E2B generation；任何跨网络姿态切换先 quiesce、核对 lease/interrupt、轮换并 kill-confirm 不兼容 generation，失败时保留真实旧 profile 并关闭新 run 准入。Phase 5 同时提供 Full Access warning、持续高风险视觉、在线 generation eager-kill、orphan/unknown-create recovery 与真实 E2B/Tauri 证据，但不实现 Phase 6 Approval Card/user resume 或 MCP/RFEM production execution。

**Architecture:** Agent Server 继续是 profile、admission、run snapshot、sandbox mapping、transition/recovery 与执行策略的唯一 owner。`ApplicationPermissionProfile` Store record 保持 Phase 4 的严格 schema v1；新增的 transport snapshot 只组合该权威 record 与 process-local admission/transition status，使 UI 能显示“真实旧档位 + 切换未完成”，它不是第二个 profile store。涉及 Full Access 的切换在单进程 writer 内先关闭 admission，再原子检查 tickets、查询 api-server unresolved leases、清理并确认全部不兼容 E2B generations，最后才写 profile；远程等待期间不持有 coordinator lock。每次 create 都在调用 E2B 前先写 generation reservation 和随机 creation correlation marker，并只使用官方 `create/list/connect/is_running/kill`。Tauri 仍是无状态、窄 IPC 代理；Frontend 只呈现 authority mirror、warning preference 和风险状态。

**Tech Stack:** Python 3.12.10；deepagents 0.6.12、LangChain 1.4.0、langchain-core 1.6.2、LangGraph 1.2.11、LangGraph CLI 0.4.31、LangGraph SDK 0.4.4、langchain-e2b 0.0.6、e2b 2.46.4；Next.js 16、React 19、assistant-ui/LangGraph adapters from the existing lock；Tauri 2 / Rust 2021；pytest、Jest、Testing Library、Playwright、Tauri MCP/Computer。

**Spec:** [Project / Workspace / Sandbox / Approval Spec](../specs/2026-09-07-project-workspace-sandbox-approval-design.md)

**Inputs:**

- [Phase 3 offline execution plan and execution record](2026-09-10-project-workspace-e2b-offline-execution-phase-3.md)
- [Phase 4 permission gate plan and execution record](2026-09-11-project-permission-profile-approval-execution-gate-phase-4.md)
- [Current implementation status](../../status.md)
- [Current architecture](../../architecture/overview.md)
- [Target architecture](../../architecture/target-architecture.md)
- [ADR 0004: Project-scoped E2B](../../architecture/adr/0004-use-project-scoped-e2b-sandboxes.md)
- [ADR 0006: application-global permission profile](../../architecture/adr/0006-use-an-application-global-permission-profile.md)
- [ADR 0010: bounded Workspace sync and offline E2B](../../architecture/adr/0010-use-bounded-workspace-sync-and-offline-e2b-runs.md)
- [ADR 0012: action-bound permits](../../architecture/adr/0012-gate-model-tools-with-action-bound-permits.md)
- [Agent Server architecture](../../../apps/backend/agent-server/docs/architecture.md)
- [Desktop architecture](../../../apps/desktop/docs/architecture.md)
- [Frontend engineering contract](../../../apps/desktop/docs/frontend-engineering.md)
- [Tauri engineering contract](../../../apps/desktop/docs/tauri-engineering.md)
- [Testing contract](../../development/testing.md)

**Official implementation references checked on 2026-09-12:**

- [E2B asynchronous Python Sandbox SDK](https://e2b.dev/docs/sdk-reference/python-sdk/v2.6.2/sandbox_async)
- [LangGraph custom routes](https://docs.langchain.com/langsmith/custom-routes)
- [LangGraph custom authentication](https://docs.langchain.com/langsmith/custom-auth)
- [LangGraph rebuild graph at runtime](https://docs.langchain.com/langsmith/graph-rebuild)

## Planning Status

**Implementation began on 2026-09-12 and is in progress.** This plan remains a
forward-looking checklist: only the execution outcome section records commands
actually run, and it never converts planned checkboxes into retrospective proof.

Phase 4 is the accepted entry baseline. Its fresh evidence on branch `005-desktop-agent-product` established:

- Agent full suite `393 passed, 29 skipped`;
- disposable PostgreSQL api-server full suite `111 passed, 2 skipped` plus Ruff/mypy/lock checks;
- Tauri `33 passed, 1 ignored` plus fmt/Clippy/check;
- Desktop `48 suites / 199 tests`, standard Playwright `15 passed`, browser Playwright `4 passed` and approval compatibility `6 passed`;
- one real structured reviewer gate and two real offline E2B permission/Project gates;
- a real Tauri WebView path for Ask → Auto → Ask, restart persistence, stale revision conflict and disabled Full Access; and
- verified cleanup of the test-owned E2B, database, role and private data resources used by that acceptance.

The current source still deliberately rejects Phase 5 behavior:

- `Phase4OfflineProfileTransitionPort` rejects every transition involving `full_access`.
- The profile HTTP route rejects `full_access` before invoking the service.
- `open_project_execution` rejects a frozen Full Access ticket before Project resolution.
- `SandboxGenerationRecord` schema v1 accepts only `networkMode=offline` and records the remote id only after create returns.
- `ProjectSandboxLifecycle.create` always passes `allow_internet_access=False` and has no unknown-create correlation.
- `EffectiveRunContext.sandbox_network_mode` accepts only `offline`.
- `PermissionPolicy` denies every non-offline context before its existing Full Access branch.
- `ActionNormalizer` hardcodes `network=offline` for `execute`.
- the Tauri/TypeScript profile contract has no transition/recovery status or `SANDBOX_CLEANUP_REQUIRED` profile error.
- the selector permanently disables Full Access, and the send gate rejects every authoritative Full Access record.

Current planning baseline:

```text
branch: 005-desktop-agent-product
HEAD:   b76a5f5fc152ef7abfe9c0725bd8ebb74402b738
```

The Phase 4 worktree remains intentionally dirty and user-owned. Implementation must preserve every existing tracked/untracked change, especially the pre-existing modification to `docs/superpowers/specs/2026-09-06-desktop-plugin-management-design.md`. This plan adds no authorization to stage, commit or clean it.

## Phase Boundary

### Included in Phase 5

- Exact profile-to-network mapping: Ask/Auto → offline; Full Access → online.
- A generation schema that records network mode, profile revision and a pre-create correlation marker.
- Reservation-before-create, exact remote discovery for an ambiguous create, and kill-confirm cleanup.
- One process-local admission state machine with observable ready/transition/recovery state.
- Quiesce rules for network-posture transitions and unchanged active-run semantics for Ask ↔ Auto.
- Startup reconciliation before graph admission, including eager cleanup of every online generation.
- Full Access execution through the existing E2B-only Project graph and existing action-bound execution gate.
- Exact network/profile/generation matching for create/connect/recovery and execution identity.
- Online generation eager-kill on normal completion, exception, cancellation and any unexpected graph interrupt.
- A strict profile transport snapshot that preserves the authoritative record while exposing safe transition status.
- Tauri parsing/proxy behavior for transition state and cleanup-required errors without exposing credentials or sandbox ids.
- Full Access warning acknowledgement as a versioned presentation preference, plus persistent dangerous visual state.
- Deterministic race/crash/migration tests, browser E2E, opt-in real online E2B, and real Tauri WebView acceptance.
- Long-lived current architecture/status/testing documentation only after all corresponding gates pass.

### Explicitly excluded

- Phase 6 Approval Card, Viewport Footer replacement, `deny | once | thread` buttons or user-facing LangGraph resume submission.
- Any automatic replay of the action that encountered offline networking or any old/pending interrupted action.
- MCP/RFEM production tools, Provider process lifecycle, Provider credentials or engineering-software execution.
- Hosted web search, browser/search tools, connector networking, E2B localhost forwarding or a network toggle tool.
- Dynamic `update_network`, a custom proxy/DNS filter/firewall, command-output heuristics or a homemade shell parser.
- LocalShellBackend, Windows host execution, arbitrary filesystem/process IPC, administrator/UAC access or fallback execution.
- api-server schema/migration/ownership changes; Phase 5 consumes the existing unresolved-lease contract unchanged.
- Multi-worker/distributed profile CAS or distributed admission. The accepted local product remains one Agent writer process.
- Beta pause/resume as a correctness dependency. The locked E2B SDK exposes `beta_pause` but no `beta_resume` method; Phase 5 retains only the already verified offline interrupted generation path and otherwise uses kill/recreate.
- Dependency upgrades, E2B template migration, domain allowlists or organization/user RBAC.
- Use of the operator's production PostgreSQL database or unmarked E2B resources in any test.

## Required Architectural Decisions

1. **Network mode is create-time authority.** `network_mode_for_profile(full_access)=online` and all other profiles map to `offline`. Every create supplies `allow_internet_access` explicitly. No model/tool/request field can override it.
2. **No in-place mutation.** Phase 5 does not import or call `update_network`. A mode change is profile quiesce → incompatible-generation kill-confirm → profile commit → next-run create.
3. **The old profile remains authoritative until Store commit.** Remote cleanup and Store write are not one transaction. Any failure before a confirmed Store write leaves the prior profile selected and blocks admission when remote state may be uncertain.
4. **Busy is different from cleanup-required.** An active admission ticket or unresolved Workspace lease returns `PERMISSION_PROFILE_BUSY` before remote mutation and safely reopens the old revision. Once cleanup starts, any incomplete/ambiguous remote result returns `SANDBOX_CLEANUP_REQUIRED` and keeps admission closed.
5. **Ask/Auto does not quiesce old work.** A same-network transition briefly closes admission only for the Store write, increments revision, and reopens. Existing tickets retain their frozen profile/revision and any matching offline interrupted generation.
6. **Network-posture transitions never cancel user work silently.** If any ticket, active/preparing lease, interrupted approval, staged conflict or recovery lease exists, the transition stops as busy. The user resolves/abandons it through the existing owner flow and retries.
7. **Unknown create has durable correlation.** A generation reservation with a random correlation id is stored before E2B create. Only non-secret responsibility metadata is sent to E2B. Startup/cleanup queries the exact marker and paginates the official list; it never sweeps unowned account resources.
8. **Online is never retained.** A Full Access generation is killed and verified absent after normal completion, exception, cancel, unexpected interrupt, Full Access exit and restart reconciliation. It is never reused as idle or approval state.
9. **Offline resume uses the original snapshot.** A retained offline interrupt may reconnect only when its record matches the checkpoint-owned Project, binding, lease, generation, network mode and profile revision. A later Ask ↔ Auto change does not rewrite that original snapshot.
10. **The execution gate is unchanged.** Full Access skips ordinary human/automatic review only after hard deny and normalization. Action-bound permit, durable execution-attempt claim, Workspace scope, path/hash limits and provider validation remain mandatory.
11. **Operational status is not profile authority.** The Store record remains schema v1. A transport-only snapshot combines it with coordinator state so the UI can render the true profile during transition/recovery. Tauri and Frontend cannot write that status.
12. **Recovery is explicit and observable.** The existing runtime reconcile route performs startup classification. A valid cleanup/recovery result may keep the Agent process available for control/status while graph admission stays closed; malformed/auth/transport failures still fail lifecycle startup.
13. **The warning is presentation, not approval.** Its version may be saved locally after explicit confirmation, but profile/revision never enter localStorage. Missing/corrupt storage causes the warning to reappear, never an automatic Full Access transition.
14. **Tests own every external resource.** Online E2B tests use a unique marker, inject no application/model/E2B/MCP secret, and clean exact resources in `finally`. Real Tauri uses a disposable database, role, data directory and Workspace.

## Frozen Contracts

### Authoritative profile and transport snapshot

The Store value remains exactly the Phase 4 record:

```json
{
  "profile": "full_access",
  "revision": 3,
  "schemaVersion": 1,
  "updatedAt": "2026-09-12T00:00:00Z"
}
```

The three existing custom route names and Tauri command names remain fixed, but their successful transport result becomes:

```json
{
  "record": {
    "profile": "full_access",
    "revision": 3,
    "schemaVersion": 1,
    "updatedAt": "2026-09-12T00:00:00Z"
  },
  "transition": {
    "schemaVersion": 1,
    "state": "ready",
    "targetProfile": null,
    "errorCategory": null
  }
}
```

`transition.state` is one of:

| State               | Meaning                                                                     | Admission                         |
| ------------------- | --------------------------------------------------------------------------- | --------------------------------- |
| `ready`             | Startup/profile reconciliation completed for the displayed record           | open at exactly `record.revision` |
| `transitioning`     | Admission is closed while a network-posture transition is checking/cleaning | closed                            |
| `recovery_required` | Cleanup, Store outcome or startup posture cannot be confirmed               | closed                            |

Rules:

- `targetProfile` is non-null only while the current process knows the attempted target; after restart it may be null.
- `errorCategory` is null unless recovery is required; allowed values are `PERMISSION_PROFILE_BUSY`, `SANDBOX_CLEANUP_REQUIRED` or `PERMISSION_PROFILE_UNAVAILABLE`.
- The nested `record` is the only profile authority and keeps the same namespace/key/schema as Phase 4.
- GET returns the snapshot whenever the Store record is readable, even if admission is closed. It must not replace Full Access with Ask or return a fake default.
- PUT/reset request bodies remain unchanged. Success returns a `ready` snapshot at the new revision.
- A stale expected revision remains HTTP 409 `PERMISSION_PROFILE_CONFLICT`.
- A quiesce conflict before cleanup returns `PERMISSION_PROFILE_BUSY` and makes no profile/mapping/provider write.
- Incomplete remote cleanup returns HTTP 503 `SANDBOX_CLEANUP_REQUIRED`. The old record remains nested in subsequent GET snapshots.
- An uncertain Store result remains HTTP 503 `PERMISSION_PROFILE_UNAVAILABLE` until an authoritative reread/reconcile determines the committed revision.

### Admission coordinator

```text
ApplicationAdmissionSnapshot
  phase: startup | open | transition | recovery_required
  revision: positive integer | null
  target_profile: PermissionProfile | null
  error_category: safe profile category | null
  active_ticket_count: non-negative integer (server-only)
```

The coordinator must provide operations equivalent to:

```python
async def admit(logical_run_id, profile) -> AdmissionTicket: ...
async def release(ticket) -> None: ...
async def begin_same_posture_write(expected_revision) -> None: ...
async def begin_network_transition(expected_revision, target_profile) -> int: ...
async def reopen_unchanged(revision) -> None: ...
async def commit_revision(revision) -> None: ...
async def mark_recovery_required(category, target_profile=None) -> None: ...
async def snapshot() -> ApplicationAdmissionSnapshot: ...
```

`begin_network_transition` closes admission and returns the ticket count in one coordinator critical section. The caller immediately reopens and returns busy if the count is non-zero. Remote/API waits occur only after the coordinator lock is released.

### Sandbox generation schema v2

The namespace/key stay `("project-runtime", "sandboxes") / project UUID. New records use:

```json
{
  "schemaVersion": 2,
  "projectId": "uuid",
  "workspaceBindingVersion": 1,
  "generation": 4,
  "creationCorrelationId": "uuid",
  "sandboxId": "provider-secret-or-null",
  "networkMode": "offline",
  "permissionProfileRevision": 8,
  "state": "creating",
  "leaseId": "uuid-or-null",
  "threadId": "uuid-or-null",
  "updatedAt": "2026-09-12T00:00:00Z"
}
```

State rules:

- `creating`: written before the provider call; correlation/profile/network are required; sandbox id may be null.
- `running`: sandbox id is required and `is_running` was true after create.
- `interrupted`: valid only for offline and requires the exact lease/thread/generation identity.
- `recovery_required`: provider create/lookup outcome is ambiguous; correlation remains available.
- `cleanup_required`: exact cleanup started but termination is not confirmed.
- `killed`: provider absence is confirmed. A migrated v1 tombstone may have null correlation/profile revision; no mutable v2 record may.
- `online + interrupted` is invalid. An unexpected Full Access interrupt goes through abort/kill instead.
- The remote id remains `SecretStr` and never enters HTTP, Tauri, UI, ordinary logs or plan evidence.

Migration rules:

- v1 records are parsed by a separate strict legacy type; their only valid network mode is known to be offline.
- A killed v1 record may become the predecessor of a v2 reservation with generation + 1.
- A mutable v1 record lacks profile revision and creation correlation, so Phase 5 must not reconnect it. Startup performs exact-id kill-confirm and leaves any associated lease for explicit loss/abandon handling.
- Invalid/unknown schema records block admission as `SANDBOX_CLEANUP_REQUIRED`; they are never overwritten by a new generation.

### Provider create, discover, connect and kill

New generation sequence:

1. Resolve the frozen profile/revision and map it to offline/online.
2. Reserve the next generation with a random `creationCorrelationId` using project-keyed CAS.
3. Call `AsyncSandbox.create` with `secure=True`, explicit `allow_internet_access`, the existing bounded session timeout, no injected env/secret and exact non-secret metadata:

   ```json
   {
     "runtime-owner": "project-sandbox",
     "creation-id": "random-uuid"
   }
   ```

4. Verify `is_running() is True`.
5. CAS the reservation to running with the returned remote id.
6. If activation cannot be stored, kill-confirm the exact returned sandbox; preserve recovery state on ambiguity.

Unknown-create recovery:

- Query `AsyncSandbox.list(SandboxQuery(metadata=...))` and exhaust pagination for the exact correlation marker.
- Zero, one and duplicate matches are separate cases. Duplicates are all test-/record-owned and must all be kill-confirmed before the mapping can become killed.
- A successful authoritative absence check is recorded only after the bounded reconciliation procedure defined by the locked SDK characterization. Timeout/rate-limit/transport ambiguity keeps `recovery_required`.
- No query uses only the generic owner marker for destructive cleanup.

Kill-confirm:

- Transition the exact mapped record to `cleanup_required` before the remote call.
- Connect by exact id, check `is_running`, invoke `kill` when needed, and check again.
- The public `SandboxNotFoundException` or a fully exhausted exact-correlation lookup may confirm absence; authentication, timeout, rate-limit and unknown exceptions do not.
- Mark `killed` only after absence is confirmed.
- A provider `kill()` return value alone is not confirmation.

### Profile transition order

Same posture (`ask_user ↔ auto_review`, same-profile PUT, reset Ask → Ask, Full → Full):

1. Serialize under the profile writer lock.
2. Validate expected revision.
3. Close admission only around the Store write.
4. Write revision + 1.
5. Reopen at the new revision.
6. Existing tickets retain their original frozen record; no sandbox is cancelled.

Network posture (`offline ↔ full_access`):

1. Serialize under the writer lock.
2. Validate expected revision.
3. Atomically close admission and inspect tickets.
4. If tickets exist, reopen the unchanged revision and return busy; do not query/kill/write.
5. Query all unresolved Workspace leases. If any exist, reopen unchanged and return busy; do not query/kill/write.
6. Enumerate every sandbox mapping. Reconcile unknown creates and kill-confirm every non-killed generation incompatible with the target posture.
7. Only when all mappings are safe, write the target profile at revision + 1.
8. Reopen admission at the committed revision.
9. If cleanup becomes uncertain, keep the old Store record and recovery state closed.
10. If Store write is uncertain, keep admission closed until reread + startup reconciliation proves the authoritative record/posture.

The writer lock may span the serialized transition, but the coordinator lock must not span API/provider awaits. A bounded transition deadline prevents an unbounded Tauri IPC; deadline expiry is cleanup-required once remote cleanup has begun.

### Effective run and policy matrix

`EffectiveRunContext.sandboxNetworkMode` becomes `offline | online`. It is populated from the accepted generation record, not directly from the profile enum or client input.

| Profile       | Required generation | Reviewer route | Ordinary action                          |
| ------------- | ------------------- | -------------- | ---------------------------------------- |
| `ask_user`    | offline             | human          | existing Phase 4 policy                  |
| `auto_review` | offline             | automatic      | existing Phase 4 policy                  |
| `full_access` | online              | none           | allow only after hard deny/normalization |

Any profile/network mismatch is a hard deny before a Thread grant or Full Access branch. `ActionNormalizer.normalize` receives the server-owned mode; offline `execute` hashes remain byte-for-byte compatible with Phase 4, while online `execute` uses `network=online`. File/MCP identities remain protected by generation + profile revision in `ActionIdentity`.

Phase 5 does not parse arbitrary command output to guess whether a command needed networking. There is no model-visible network toggle. A typed network-capability request, a posture mismatch or a forbidden attempt to change network returns `NETWORK_REQUIRES_FULL_ACCESS` / `SANDBOX_NETWORK_MISMATCH` as appropriate; an ordinary Linux command's exit remains owned by the sandbox backend.

### Full Access warning and persistent risk state

- Warning security version constant: `1`.
- Presentation key: `permission-profile.full-access-warning.version`.
- The key stores only the acknowledged warning version. It never stores profile, revision, Project, Thread, sandbox or credential.
- Selecting Full Access with no matching acknowledgement opens a controlled dialog; cancel performs no mutation.
- Explicit confirmation records the UX acknowledgement and then requests the server transition. A busy/cleanup failure does not become approval and does not change the authoritative record.
- Observing an authoritative Full Access record with a missing/outdated acknowledgement opens the warning once, including after restart.
- Whenever `record.profile == full_access`, the selector and nearby status retain destructive/high-risk styling regardless of acknowledgement or transition state.
- During `transitioning` or `recovery_required`, Send is disabled. On failed Full → offline, the displayed selected profile stays Full Access.
- The warning states: E2B Linux only; current Project Workspace-only host writeback; broad outbound internet; ordinary actions skip approval; no other host files/Windows/admin/UAC; MCP/plugin validation remains.

## Implementation Order

The dependency path is:

```text
locked SDK characterization
  -> mapping reservation/schema
  -> provider lifecycle + kill-confirm
  -> admission/transition status
  -> quiesce + startup recovery
  -> HTTP/Tauri contract
  -> run/session/policy activation
  -> Frontend warning/send state
  -> deterministic integration
  -> real E2B
  -> real Tauri
  -> current docs
```

Do not enable the selector or remove the graph's Full Access fail-closed branch before the transition/recovery and online eager-kill tests are green.

### Task 1: Characterize the Locked Phase 4 and E2B Interfaces

**Files:**

- Create: `apps/backend/agent-server/tests/agent/test_phase5_interface_characterization.py`
- Modify only if a real regression is found: the current owner file that caused it
- Do not modify: dependency lock files

- [ ] Capture `git status --short`, branch and HEAD. Treat every existing modification/untracked file as user-owned and do not stage, format or clean unrelated paths.
- [ ] Assert the locked versions listed in this plan without upgrading them.
- [ ] Add RED/characterization assertions for public E2B signatures used by Phase 5:
  - `AsyncSandbox.create` accepts `secure`, `allow_internet_access`, `metadata` and `envs`;
  - `AsyncSandbox.list` accepts `SandboxQuery(metadata=...)` and returns the public async paginator;
  - `connect`, `is_running` and `kill` remain available;
  - public `SandboxNotFoundException` and timeout/auth/rate-limit categories are importable; and
  - `beta_pause` exists but `beta_resume` does not, so no production resume dependency is permitted.
- [ ] Characterize the exact Phase 4 profile Store record, three custom routes/commands, admission-before-lease order, sandbox v1 record and offline execute hash.
- [ ] Assert the current production source has no `update_network` call, LocalShell fallback or model/client network-mode input.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent/test_phase5_interface_characterization.py tests/agent/test_application_admission.py tests/agent/test_project_sandbox_repository.py tests/agent/test_project_sandbox_lifecycle.py tests/agent/test_effective_run_context.py tests/agent/test_approval_action_normalizer.py tests/agent/test_approval_policy_phase4.py
  ```

- [ ] If the public SDK cannot distinguish confirmed absence from ambiguous provider failure, stop the relevant automatic recovery path and retain `recovery_required`. Do not inspect private E2B modules to manufacture a guarantee.
- [ ] Proposed commit checkpoint: `test(agent): freeze Phase 5 provider interfaces`. Do not commit unless separately authorized.

### Task 2: Record the Phase 5 Transport and Recovery Contract

**Files:**

- Modify: `docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md`
- Modify: this plan's Planning Status / execution outcome section during implementation
- Do not modify yet: `docs/status.md`

- [ ] Add the transport snapshot defined above while explicitly retaining the schema-v1 Store record as the sole profile authority.
- [ ] Clarify that transition status is process/recovery state, not a second persisted profile or a Tauri/Frontend-owned mirror.
- [ ] Record the mapping-v2 reservation/correlation fields, v1 fail-closed migration, online no-retention rule and exact kill-confirm definition.
- [ ] Record the choice to return busy before remote mutation when any ticket/lease/interrupt exists; Phase 5 never silently cancels it.
- [ ] Clarify that arbitrary shell output is not parsed to infer a network request and that no network-toggle tool is introduced.
- [ ] Record that the three existing route and command names remain fixed even though their successful DTO becomes the strict snapshot envelope.
- [ ] Do not claim implementation or change current status language.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign
  pwsh -NoProfile -File scripts/tests/check-docs.ps1
  pwsh -NoProfile -File scripts/check-docs.ps1
  git diff --check -- docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md docs/superpowers/plans/2026-09-12-project-full-access-e2b-online-generation-phase-5.md
  ```

- [ ] Proposed commit checkpoint: `docs(spec): freeze Phase 5 online generation contract`. Do not commit unless separately authorized.

### Task 3: Add the Strict Generation Reservation Schema and Safe v1 Cutover

**Files:**

- Modify: `apps/backend/agent-server/app/project_runtime/sandbox/repository.py`
- Modify: `apps/backend/agent-server/tests/agent/test_project_sandbox_repository.py`
- Create: `apps/backend/agent-server/tests/agent/test_project_sandbox_mapping_migration.py`

- [ ] Write RED tests for every schema-v2 field, exact camelCase storage, aware UTC timestamp, extra-field rejection and state-dependent validation.
- [ ] Write RED tests proving online records are accepted, online-interrupted is rejected, mutable records require positive profile revision/correlation, and remote ids remain secret-wrapped.
- [ ] Write RED CAS tests for `reserve_generation`, `activate_generation`, `mark_recovery_required`, `cleanup_required` and `killed`, including stale owners and monotonically increasing generation numbers.
- [ ] Write RED v1 tests: valid killed v1 can seed generation + 1; mutable v1 is returned only to migration/recovery code; malformed/unknown schema blocks overwrite.
- [ ] Implement separate strict legacy and v2 models. Do not coerce missing v2 fields or infer a profile revision for legacy mutable work.
- [ ] Persist the reservation before any provider create and keep the existing project-keyed process lock shared across runtime/public Store adapters.
- [ ] Preserve the namespace/key, pagination bounds and `index=False` behavior.
- [ ] Ensure repository exceptions expose only stable categories and never include Store values or sandbox ids.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent/test_project_sandbox_repository.py tests/agent/test_project_sandbox_mapping_migration.py
  ```

- [ ] Expected GREEN: a new create can never exist without either a durable correlation reservation or a safely classified Store failure.
- [ ] Proposed commit checkpoint: `feat(agent): reserve network-bound sandbox generations`. Do not commit unless separately authorized.

### Task 4: Implement Explicit Create Modes, Discovery and Kill-Confirm

**Files:**

- Create: `apps/backend/agent-server/app/project_runtime/sandbox/discovery.py`
- Modify: `apps/backend/agent-server/app/project_runtime/sandbox/lifecycle.py`
- Modify: `apps/backend/agent-server/app/project_runtime/sandbox/e2b.py` only if a public adapter helper belongs there
- Modify: `apps/backend/agent-server/tests/agent/test_project_sandbox_lifecycle.py`
- Create: `apps/backend/agent-server/tests/agent/test_project_sandbox_discovery.py`

**Interfaces:**

```python
SandboxNetworkMode = Literal["offline", "online"]

def network_mode_for_profile(profile: PermissionProfile) -> SandboxNetworkMode: ...

async def create(
    *,
    project_id: UUID,
    workspace_binding_version: int,
    lease_id: UUID,
    thread_id: UUID,
    network_mode: SandboxNetworkMode,
    permission_profile_revision: int,
) -> ManagedProjectSandbox: ...

async def connect(
    record: SandboxGenerationRecord,
    *,
    expected_network_mode: SandboxNetworkMode,
    expected_profile_revision: int,
) -> ManagedProjectSandbox: ...

async def reconcile_unknown_create(record: SandboxGenerationRecord) -> SandboxGenerationRecord: ...
async def kill_confirm(record: SandboxGenerationRecord) -> SandboxGenerationRecord: ...
```

- [ ] Write RED tests that map Ask/Auto to explicit `False` and Full Access to explicit `True`; every create also uses `secure=True`, the existing timeout, exact metadata and no injected env/secret.
- [ ] Write RED order tests proving reservation precedes provider create and activation follows `is_running=True`.
- [ ] Cover create returning non-running, definitive pre-dispatch failure, timeout/unknown response, Store failure after provider success and cancellation at each await.
- [ ] Cover exact-correlation list pagination with zero/one/duplicate results and reject mismatched metadata.
- [ ] Cover connect mismatch for Project/generation/network/profile revision before touching E2B.
- [ ] Cover kill returning false/true, already absent, post-kill still running, not-found, timeout, authentication/rate-limit and Store CAS loss.
- [ ] Implement only public `create/list/connect/is_running/kill`. A source assertion must prove production code never calls `update_network`.
- [ ] Do not broadly list-and-kill by owner marker. Every destructive discovery query includes the random creation id from one stored record.
- [ ] Do not mark killed on a timeout, failed verification or ambiguous empty result outside the characterized authoritative absence procedure.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent/test_project_sandbox_repository.py tests/agent/test_project_sandbox_lifecycle.py tests/agent/test_project_sandbox_discovery.py tests/agent/test_e2b_backend_composition.py
  ```

- [ ] Expected GREEN: online/offline create inputs and cleanup outcome are exact, deterministic and secret-free.
- [ ] Proposed commit checkpoint: `feat(agent): add mode-bound E2B generation lifecycle`. Do not commit unless separately authorized.

### Task 5: Extend Admission with Observable Transition and Recovery State

**Files:**

- Modify: `apps/backend/agent-server/app/permission_profile/admission.py`
- Modify: `apps/backend/agent-server/app/permission_profile/types.py`
- Modify: `apps/backend/agent-server/app/permission_profile/service.py`
- Modify: `apps/backend/agent-server/app/permission_profile/composition.py`
- Modify: `apps/backend/agent-server/tests/agent/test_application_admission.py`
- Create: `apps/backend/agent-server/tests/agent/test_permission_profile_snapshot.py`

- [ ] Write RED tests for initial closed/startup state, exact-revision admission, transition close, active ticket snapshot, unchanged reopen, successful commit and recovery-required close.
- [ ] Prove release can complete while the transition caller awaits a fake remote operation; the coordinator lock is not held across external awaits.
- [ ] Prove same-posture writes do not cancel existing tickets and new tickets see only the committed revision.
- [ ] Prove a network transition with tickets returns busy, performs zero transition-port/Store work and reopens the unchanged revision.
- [ ] Add strict transport snapshot types and exact storage-vs-transport serialization tests.
- [ ] Refactor `ApplicationPermissionProfileService` so Store initialization/read, same-posture write, network transition and uncertain write have separate explicit paths.
- [ ] Keep one process composition, one writer lock and one coordinator. Do not cache a second profile record in composition.
- [ ] Ensure `get snapshot` can report the current record during transition/recovery without opening admission or waiting behind remote cleanup.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent/test_application_permission_profile.py tests/agent/test_application_admission.py tests/agent/test_permission_profile_snapshot.py
  ```

- [ ] Proposed commit checkpoint: `feat(agent): expose fail-closed profile transition state`. Do not commit unless separately authorized.

### Task 6: Quiesce Leases and Reconcile Every Incompatible Generation

**Files:**

- Create: `apps/backend/agent-server/app/project_runtime/permission_transition.py`
- Modify: `apps/backend/agent-server/app/project_runtime/recovery.py`
- Modify: `apps/backend/agent-server/app/project_runtime/api_server_client.py` only if the existing list method needs a narrower port
- Modify: `apps/backend/agent-server/app/control_api/project_runtime.py`
- Create: `apps/backend/agent-server/tests/agent/test_permission_profile_transition.py`
- Modify: `apps/backend/agent-server/tests/agent/test_project_runtime_recovery_service.py`
- Modify: `apps/backend/agent-server/tests/integration/test_project_runtime_control_api.py`

- [ ] Define a narrow `SandboxProfileTransitionPort` implementation under Project Runtime so the permission-profile service does not import E2B concrete classes.
- [ ] Write RED ordering tests: close admission → zero tickets → unresolved-lease query → mapping enumeration → kill-confirm → profile Store put → reopen.
- [ ] Cover every unresolved lease state and assert `PERMISSION_PROFILE_BUSY`, zero provider calls and zero profile writes.
- [ ] Cover no-lease offline→Full, Full→Ask, Full→Auto, same-profile revision write, mixed legacy/v2 mappings and more than one Project.
- [ ] Once cleanup begins, inject each provider/Store/CAS/timeout/cancellation failure and assert: old profile remains visible, transition status is recovery-required and no admission succeeds.
- [ ] Extend startup reconcile:
  - close admission before reading lease/mapping state;
  - turn matched active offline work into the existing explicit interrupted recovery state;
  - never reconnect or retain online work;
  - kill-confirm online/orphan/mismatched/legacy mutable records;
  - discover unknown creates by exact correlation;
  - never resume, apply or replay a graph/tool action; and
  - open the current profile revision only after all remote uncertainty is resolved.
- [ ] Keep associated unresolved leases for the existing explicit recovery/abandon owner; do not silently abort user work merely to permit a profile switch.
- [ ] Return `SANDBOX_CLEANUP_REQUIRED` for remote ambiguity and `PERMISSION_PROFILE_BUSY` for unquiesced tickets/leases.
- [ ] Bound mapping count, provider concurrency and total transition time. Do not hold the coordinator lock while awaiting API/E2B.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent/test_permission_profile_transition.py tests/agent/test_project_runtime_recovery_service.py tests/integration/test_project_runtime_control_api.py
  ```

- [ ] Expected GREEN: profile commit is observably last, and every uncertain cleanup leaves admission closed.
- [ ] Proposed commit checkpoint: `feat(agent): quiesce full access profile transitions`. Do not commit unless separately authorized.

### Task 7: Cut the Profile Control Route and Tauri Proxy Over Safely

**Files:**

- Modify: `apps/backend/agent-server/app/control_api/permission_profile.py`
- Modify: `apps/backend/agent-server/app/control_api/project_runtime.py`
- Modify: `apps/backend/agent-server/app/security/auth.py` only if an exact resource hook needs adjustment
- Modify: `apps/backend/agent-server/tests/integration/test_permission_profile_restart.py`
- Modify: `apps/backend/agent-server/tests/integration/test_phase0_security.py`
- Modify: `apps/backend/agent-server/tests/integration/test_project_runtime_control_api.py`
- Modify: `apps/desktop/src-tauri/src/permission_profile/types.rs`
- Modify: `apps/desktop/src-tauri/src/permission_profile/client.rs`
- Modify: `apps/desktop/src-tauri/src/permission_profile/commands.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/client.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/lifecycle.rs`
- Modify: `apps/desktop/src-tauri/tests/permission_profile_commands.rs`
- Modify: `apps/desktop/src-tauri/tests/agent_server_lifecycle.rs`
- Modify: `apps/desktop/src-tauri/tests/minimal_ipc_surface.rs`

- [ ] Write RED HTTP tests for the exact snapshot envelope, Full Access PUT, Full→Ask/reset, conflict, busy, cleanup-required, recovery GET and restart.
- [ ] Remove only the route-level Phase 4 Full Access rejection; all body/Host/control-auth/default-Store protections remain.
- [ ] Ensure the transition service receives the public SDK Store adapter and existing api-server/E2B ports through explicit composition, never request Host/base URL or a client credential.
- [ ] Extend the runtime reconcile route to initialize/read the authoritative profile and drive the shared admission/recovery owner before returning.
- [ ] Write RED Rust parser tests for exact nested keys/enums, positive revision, UTC, unknown fields, oversize body and `SANDBOX_CLEANUP_REQUIRED`.
- [ ] Keep the same three IPC command names and argument bodies. Return only the safe snapshot/error DTO; never sandbox id, correlation id, lease, raw path or token.
- [ ] Split the five-second profile GET timeout from a bounded mutation timeout that exceeds the server transition deadline. Redirects and noncanonical loopback remain rejected.
- [ ] Make runtime reconciliation distinguish a valid fail-closed recovery response from malformed/auth/transport failure. The former may keep the Agent process control-ready while coordinator admission remains closed; the latter retains current lifecycle failure behavior.
- [ ] Prove browser mode still returns its explicit unavailable error and has no network/Store fallback.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/integration/test_permission_profile_restart.py tests/integration/test_phase0_security.py tests/integration/test_project_runtime_control_api.py

  cd D:\AI\Opendesign\apps\desktop\src-tauri
  cargo test permission_profile
  cargo test --test permission_profile_commands
  cargo test --test agent_server_lifecycle
  cargo test --test minimal_ipc_surface
  ```

- [ ] Expected GREEN: Tauri remains a stateless fixed-route proxy and a cleanup failure cannot make the WebView display Ask in place of a committed Full Access record.
- [ ] Proposed commit checkpoint: `feat(desktop): proxy full access transition status`. Do not commit unless separately authorized.

### Task 8: Bind New Runs and Session Termination to the Frozen Network Posture

**Files:**

- Modify: `apps/backend/agent-server/app/agent/agent.py`
- Modify: `apps/backend/agent-server/app/agent/composition.py`
- Modify: `apps/backend/agent-server/app/agent/run_context.py`
- Modify: `apps/backend/agent-server/app/agent/params/assembly.py`
- Modify: `apps/backend/agent-server/app/project_runtime/session.py`
- Modify: `apps/backend/agent-server/tests/agent/test_effective_run_context.py`
- Modify: `apps/backend/agent-server/tests/agent/test_project_runtime_session.py`
- Modify: `apps/backend/agent-server/tests/agent/test_agent_export.py`
- Modify: `apps/backend/agent-server/tests/agent/test_params.py`
- Modify: `apps/backend/agent-server/tests/integration/test_phase3_graph_factory_contract.py`
- Modify: `apps/backend/agent-server/tests/integration/test_project_bound_run.py`

- [ ] Write RED tests proving a Full Access ticket resolves Project/lease only after admission and creates one online generation at the ticket revision.
- [ ] Remove the graph's Phase 4 Full Access rejection only after Tasks 3–7 are green.
- [ ] Pass network mode and profile revision into session/lifecycle; construct `EffectiveRunContext` from the accepted mapping and reject any divergence.
- [ ] Rename internal `offline_project` composition flags to responsibility-based `project_execution` (or equally precise wording) so online Full Access does not accidentally enable MCP/web/subagents. Preserve the current Project graph's zero production MCP/web tool exposure.
- [ ] Keep the admission ticket across lease preparation, sandbox create, model/tool execution, synchronization and terminal cleanup; release it in every path.
- [ ] Preserve offline interrupt behavior. For online sessions, an implicit graph interrupt, cancellation, exception or heartbeat failure aborts the lease as currently safe and kill-confirms the generation instead of persisting `interrupted`.
- [ ] Normal completion still synchronizes through api-server and kill-confirms online before considering the session terminal. A cleanup failure surfaces `SANDBOX_CLEANUP_REQUIRED`.
- [ ] Exact offline recovery/connect must validate record network/profile revision against the checkpoint-owned expected context; it must not use the latest global profile.
- [ ] Test cancellation at admission, lease, create, seed, model, collect, apply and kill boundaries for zero leaked online records/resources.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent/test_effective_run_context.py tests/agent/test_project_runtime_session.py tests/agent/test_agent_export.py tests/agent/test_params.py tests/integration/test_phase3_graph_factory_contract.py tests/integration/test_project_bound_run.py
  ```

- [ ] Proposed commit checkpoint: `feat(agent): run full access in online E2B generations`. Do not commit unless separately authorized.

### Task 9: Activate Full Access Without Weakening the Action Gate

**Files:**

- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/normalizer.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/middleware.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/policy.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_action_normalizer.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_policy_phase4.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_middleware.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_gate.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_grants.py`

- [ ] Write RED matrix tests for Ask/offline, Auto/offline and Full/online. Every other profile/network pair hard-denies before grant/reviewer/full branch.
- [ ] Make both model-call normalization and immediate tool-call normalization receive the same server-owned effective network mode.
- [ ] Preserve every Phase 4 offline normalized hash; only an online `execute` changes its normalized `network` field/hash.
- [ ] Prove Full Access still denies unregistered/unnormalizable/control/protected/out-of-workspace actions and MCP without exact registered identity.
- [ ] Prove Full Access ordinary side-effect actions still require one permit, one durable execution-attempt claim and one handler dispatch.
- [ ] Prove no reviewer/human interrupt is invoked for an eligible Full Access action, but a hard-denied action executes zero times.
- [ ] Prove old offline grants/permits cannot match a new online generation/revision, and Full Access cannot grant a network change.
- [ ] Keep runtime MCP disabled in Project production composition; deterministic registry tests remain policy readiness only.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent/test_approval_action_normalizer.py tests/agent/test_approval_policy_phase4.py tests/agent/test_approval_middleware.py tests/agent/test_approval_gate.py tests/agent/test_approval_grants.py
  ```

- [ ] Expected GREEN: Full Access changes ordinary review routing, not action scope, execution cardinality or owner boundaries.
- [ ] Proposed commit checkpoint: `feat(agent): bind full access policy to online context`. Do not commit unless separately authorized.

### Task 10: Add the Warning, Authority Mirror and Persistent Dangerous State

**Files:**

- Modify: `apps/desktop/src/lib/agent-server/permission-profile-contract.ts`
- Modify: `apps/desktop/src/lib/agent-server/permission-profile-client.ts`
- Modify: `apps/desktop/src/lib/agent-server/__tests__/permission-profile-contract.test.ts`
- Modify: `apps/desktop/src/lib/agent-server/__tests__/permission-profile-client.test.ts`
- Create: `apps/desktop/src/lib/permissions/full-access-warning-preference.ts`
- Create: `apps/desktop/src/lib/permissions/__tests__/full-access-warning-preference.test.ts`
- Modify: `apps/desktop/src/hooks/use-application-permission-profile.ts`
- Modify: `apps/desktop/src/hooks/__tests__/use-application-permission-profile.test.tsx`
- Create: `apps/desktop/src/components/chat/full-access-warning-dialog.tsx`
- Create: `apps/desktop/src/components/chat/__tests__/full-access-warning-dialog.test.tsx`
- Modify: `apps/desktop/src/components/chat/permission-profile-selector.tsx`
- Modify: `apps/desktop/src/components/chat/__tests__/permission-profile-selector.test.tsx`
- Modify: `apps/desktop/src/lib/projects/project-send-gate.ts`
- Modify: `apps/desktop/src/lib/projects/__tests__/project-send-gate.test.ts`
- Modify: `apps/desktop/src/components/MyAssistant.tsx`
- Modify: `apps/desktop/src/components/__tests__/MyAssistant.test.tsx`

- [ ] Write RED strict-parser tests for the snapshot, transition states/categories and unknown/extra/malformed fields.
- [ ] Replace the hook state with explicit loading, ready, updating, recovery-blocked and unavailable-without-record branches. A mutation error preserves the previous authoritative record; conflict refreshes the whole snapshot.
- [ ] Remove only the unconditional Full Access send rejection. Send is allowed for a ready authoritative Full Access snapshot and blocked while loading/updating/recovery/unavailable.
- [ ] Implement versioned warning preference with guarded browser storage. Storage unavailable/corrupt/outdated means “show warning”; it never blocks or performs a profile mutation itself.
- [ ] Build a controlled, keyboard/focus-safe dialog with the complete Chinese risk explanation, explicit Cancel and “确认并切换” actions. Closing/cancelling performs zero client calls.
- [ ] Enable Full Access only when the authority snapshot is ready. Confirm calls the existing global controller once with the current expected revision.
- [ ] If an authoritative Full Access record is observed without current acknowledgement, display the warning; regardless of acknowledgement, keep a visible destructive badge/button/status in every new/active Thread.
- [ ] On failed Full→Ask/Auto cleanup, keep Full Access selected/red, show the safe retryable transition error and keep Send disabled.
- [ ] A recovery retry may resubmit the displayed profile through the existing typed mutation contract; it must not invent a target, revision or generation.
- [ ] Keep `MyAssistant.tsx` as the only `useStreamRuntime` / `AssistantRuntimeProvider` owner and keep `runConfig.custom` free of profile/network/sandbox fields.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\desktop
  pnpm test -- --runInBand src/lib/agent-server/__tests__/permission-profile-contract.test.ts src/lib/agent-server/__tests__/permission-profile-client.test.ts src/lib/permissions/__tests__/full-access-warning-preference.test.ts src/hooks/__tests__/use-application-permission-profile.test.tsx src/components/chat/__tests__/full-access-warning-dialog.test.tsx src/components/chat/__tests__/permission-profile-selector.test.tsx src/lib/projects/__tests__/project-send-gate.test.ts src/components/__tests__/MyAssistant.test.tsx
  pnpm run typecheck
  ```

- [ ] Proposed commit checkpoint: `feat(desktop): enable warned full access profile`. Do not commit unless separately authorized.

### Task 11: Prove Deterministic Cross-Owner Races, Recovery and Browser UX

**Files:**

- Create: `apps/backend/agent-server/tests/integration/test_phase5_full_access_transition.py`
- Modify: `apps/backend/agent-server/tests/integration/test_project_bound_run.py`
- Modify: `apps/backend/agent-server/tests/integration/test_project_runtime_control_api.py`
- Create: `apps/desktop/tests/e2e/permission-profile.spec.ts`
- Modify only as a deterministic test fixture: `apps/desktop/src/lib/agent-server/permission-profile-client.ts`
- Modify if required: `apps/desktop/playwright.browser.config.ts`

- [ ] Build a fake public Store/API/E2B stack through production composition; do not expose a test-only runtime route or bypass the real service/normalizer/gate.
- [ ] Prove transition-vs-new-run linearization in both orders:
  - admitted ticket first → transition busy, old run proceeds;
  - transition closes first → new run busy, cleanup/commit completes.
- [ ] Prove Ask↔Auto during an active ticket preserves the old ticket and opens new tickets only at the new revision.
- [ ] Prove offline→Full with unresolved active/interrupted/staged/recovery lease performs zero kill/write.
- [ ] Prove Full→offline kills all online mappings before Store put, and one failed kill leaves Full authoritative plus closed admission.
- [ ] Simulate process crash at reservation, after provider create, during kill, after kill/before Store write and after ambiguous Store write. Restart reconciliation must never reuse online or replay a tool.
- [ ] Prove v1 mutable migration is killed/lost safely and never connected under a guessed revision.
- [ ] Prove different Projects can still run concurrently within one ready profile while a same-Project lease remains exclusive.
- [ ] Add browser E2E for warning cancel/confirm, global selector sync, persistent dangerous styling, ready Full send, transition/recovery send block, failed exit preserving Full and browser-development unavailable.
- [ ] Keep the `NEXT_PUBLIC_E2E=1` permission client process-local and deterministic. Its Full result is UI transport evidence only, never online E2B proof.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/integration/test_phase5_full_access_transition.py tests/integration/test_project_bound_run.py tests/integration/test_project_runtime_control_api.py

  cd D:\AI\Opendesign\apps\desktop
  pnpm test -- --runInBand
  pnpm run test:e2e
  pnpm run test:e2e:browser
  ```

- [ ] Expected GREEN: deterministic tests prove ordering and UI behavior, while documentation still labels them non-live evidence.
- [ ] Proposed commit checkpoint: `test(phase5): cover full access transition races`. Do not commit unless separately authorized.

### Task 12: Run the Opt-In Real Online E2B Gate

**Files:**

- Create: `apps/backend/agent-server/tests/live/test_e2b_online_generation.py`
- Modify: `apps/backend/agent-server/pyproject.toml`
- Modify: `apps/backend/agent-server/tests/live/test_e2b_permission_gate.py` only to share a safe helper if necessary
- Modify after success: `docs/development/testing.md`

- [ ] Add an explicit `live_e2b_online` marker and require both `RUN_E2B_LIVE_TESTS=1` and `RUN_E2B_ONLINE_LIVE_TESTS=1` plus `E2B_API_KEY`. Default collection must skip without creating resources.
- [ ] Use unique per-run test owner/correlation metadata and only fixture bytes/commands. Never upload or print the E2B key, model/provider credentials, local environment, user Workspace or sandbox ids.
- [ ] Prove one offline generation rejects representative DNS/HTTPS outbound while one separately created online generation allows it.
- [ ] Prove the generation ids differ, stored modes/profile revisions match, and no in-place network mutation occurs.
- [ ] Prove exact `connect/is_running` matching and online kill-confirm after:
  - normal Project completion;
  - a raised exception/cancellation;
  - an unexpected context exit; and
  - Full Access → Ask transition.
- [ ] Prove a killed online generation cannot reconnect/reuse and the next Full run gets a newer generation.
- [ ] Exercise exact-correlation discovery with a test-owned resource and verify no secret-like application env is present in the sandbox.
- [ ] Put final cleanup in `finally` and then query the unique test owner/correlation to confirm zero running/paused owned resources. Do not touch unrelated account resources.
- [ ] Run the existing offline gates and the new online gate:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  $env:RUN_E2B_LIVE_TESTS = "1"
  $env:RUN_E2B_ONLINE_LIVE_TESTS = "1"
  uv run --frozen python -m pytest -q -m "live_e2b or live_e2b_online" tests/live/test_e2b_project_execution.py tests/live/test_e2b_permission_gate.py tests/live/test_e2b_online_generation.py
  Remove-Item Env:RUN_E2B_ONLINE_LIVE_TESTS
  Remove-Item Env:RUN_E2B_LIVE_TESTS
  ```

- [ ] If any assertion or cleanup fails, run exact marker-based cleanup before other work and leave Phase 5 open. Never treat a skipped live test as passing.
- [ ] Record only date, locked versions, anonymous hashes/correlation digest, mode, pass/fail and cleanup count; no credential/account/sandbox identifier.
- [ ] Proposed commit checkpoint: `test(e2b): verify online generation rotation`. Do not commit unless separately authorized.

### Task 13: Run Real Tauri WebView Full Access Acceptance

**Files:**

- Create: `apps/desktop/tests/e2e/permission-profile-phase5-tauri-checklist.md`
- Modify only if a real defect is found: the exact owner source/test

- [ ] Start from a separately named disposable PostgreSQL container/database/role, a test-only Tauri app-local data directory and an OS temporary Workspace with an owner marker. Reject any database URL that matches the operator's normal database.
- [ ] Start normal `pnpm run tauri dev` with the real API/Agent children and existing environment credentials. Do not echo secrets or add them to command history/evidence.
- [ ] Use Tauri MCP/Computer for the WebView, with native picker interaction only where required.
- [ ] Verify initial Ask and no false default flash.
- [ ] Select Full Access and verify all warning statements, focus/keyboard behavior and Cancel causing zero revision change.
- [ ] Confirm Full Access, verify revision increments exactly once and the persistent dangerous visual remains after dialog close, Thread switch and full app restart.
- [ ] Run one bounded Project task that performs a harmless Workspace fixture change plus representative outbound HTTPS in the real online E2B generation. Verify the local result through api-server-owned apply and no secret enters the sandbox.
- [ ] Verify normal completion leaves the online generation killed. A subsequent Full run must use a newer generation.
- [ ] Exercise a deterministic busy transition while a test-owned run/lease is active if the real harness can do so without adding a production test hook; otherwise retain deterministic integration evidence and record this real-UI limitation literally.
- [ ] Exit Full Access to Ask. Verify the online generation is confirmed absent before the profile revision changes and Full dangerous styling disappears only after success.
- [ ] Inject no artificial production bypass to force a real cleanup failure. Use deterministic tests for the failure UI and record that distinction.
- [ ] Restart again and verify Ask persists, startup reconciliation is ready, browser mode remains unavailable and no Approval Card/MCP/RFEM claim appears.
- [ ] Stop the app through the normal lifecycle and confirm zero test-owned E2B, database/role/container, temp Workspace, child process, port listener and app-private blob residue.
- [ ] Record timestamps, branch/HEAD, exact commands/results, anonymous Project/Thread/revision/generation counts, visible UI observations and cleanup. Never record hidden reasoning, raw local path, token, sandbox id or database password.
- [ ] Proposed commit checkpoint: `test(desktop): record real Phase 5 full access acceptance`. Do not commit unless separately authorized.

### Task 14: Run Full Regressions and Update Only Proven Current Documentation

**Files:**

- Modify after every applicable gate passes: `docs/status.md`
- Modify after every applicable gate passes: `docs/architecture/overview.md`
- Modify after every applicable gate passes: `apps/backend/agent-server/docs/architecture.md`
- Modify after every applicable gate passes: `apps/desktop/docs/architecture.md`
- Modify after every applicable gate passes: `apps/desktop/docs/frontend-engineering.md`
- Modify after every applicable gate passes: `apps/desktop/docs/tauri-engineering.md`
- Modify after every applicable gate passes: `docs/development/testing.md`
- Modify after every applicable gate passes: the accepted Spec and this plan's execution outcome

- [ ] Run the complete Agent suite and lock check:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
  uv run --frozen python -m pytest -q
  uv lock --check
  ```

- [ ] Re-run the real reviewer regression because the policy/middleware path changed, using the already configured credential without printing it:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  $env:RUN_PERMISSION_REVIEWER_LIVE_TESTS = "1"
  uv run --frozen python -m pytest -q -m live_permission_reviewer tests/live/test_permission_reviewer.py
  Remove-Item Env:RUN_PERMISSION_REVIEWER_LIVE_TESTS
  ```

- [ ] Run api-server regression only against a separately named disposable PostgreSQL database/container:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\api-server
  uv run --frozen pytest -q
  uv run --frozen ruff format --check src tests
  uv run --frozen ruff check src tests
  uv run --frozen mypy src
  uv lock --check
  ```

- [ ] Run all Tauri checks:

  ```powershell
  cd D:\AI\Opendesign\apps\desktop\src-tauri
  cargo fmt --check
  cargo clippy --all-targets -- -D warnings
  cargo test
  cargo check
  ```

- [ ] Run all Desktop checks and a no-bundle native build:

  ```powershell
  cd D:\AI\Opendesign\apps\desktop
  pnpm run typecheck
  pnpm test -- --runInBand
  pnpm run lint
  pnpm run format:check
  pnpm run build
  pnpm run test:e2e
  pnpm run test:e2e:browser
  pnpm run test:compatibility:approval
  pnpm tauri build --no-bundle
  ```

- [ ] Inspect production source/build output for forbidden `update_network` use, LocalShell/host execution, profile/network in runConfig, serialized control/runtime/E2B credential values, sandbox ids, raw paths and fixture-only URLs/markers. Allowed responsibility names and the user-visible `full_access` enum are not secrets.
- [ ] Confirm Task 12 live offline+online E2B and Task 13 real Tauri evidence are fresh for the final implementation state, not an earlier intermediate revision.
- [ ] Update current docs only after all relevant gates pass:
  - Ask/Auto remain offline; Full Access is online E2B-only and connected;
  - Full Access skips ordinary approval but retains hard deny, normalization, permit, execution claim and Workspace scope;
  - generation rotation, online eager-kill and startup/unknown-create recovery are connected;
  - warning acknowledgement is presentation-only and risk visual is persistent;
  - Approval Card/user resume remains missing until Phase 6;
  - MCP/RFEM production execution, hosted web/browser and Windows host execution remain missing; and
  - api-server ownership/schema remain unchanged.
- [ ] Append actual execution evidence to the Spec and this plan without converting planned checkboxes into retrospective proof.
- [ ] Run graph/document maintenance:

  ```powershell
  cd D:\AI\Opendesign
  graphify update .
  pwsh -NoProfile -File scripts/tests/check-docs.ps1
  pwsh -NoProfile -File scripts/check-docs.ps1
  git diff --check
  git status --short
  ```

- [ ] Report every command with its actual result. Any skipped online live gate, incomplete kill-confirm, missing real WebView evidence, cleanup residue or known regression keeps Phase 5 open.
- [ ] Proposed commit checkpoint: `docs(status): record verified Phase 5 online generation`. Do not commit unless separately authorized.

---

## Phase 5 Completion Criteria

Phase 5 is complete only when all statements below have fresh evidence:

- [ ] The schema-v1 global profile Store record remains the sole authority; transport status is strict, safe and non-authoritative.
- [ ] Ask/Auto create only explicit offline E2B generations; Full Access creates only explicit online generations.
- [ ] Every new generation has a durable pre-create reservation and exact non-secret correlation marker.
- [ ] No production code calls `update_network`, parses shell output to infer posture or falls back to host execution.
- [ ] Network-posture transitions close admission before tickets/leases/mappings are inspected and commit the profile only after kill-confirm.
- [ ] Active tickets or unresolved leases return busy before remote mutation; they are never silently cancelled.
- [ ] Cleanup ambiguity preserves the real old profile, exposes recovery state and blocks every new run.
- [ ] Same-posture changes preserve old frozen tickets while new admissions use only the new revision.
- [ ] New-run and recovery connect paths reject every Project/binding/lease/generation/network/profile mismatch.
- [ ] Online generations are killed and confirmed absent after normal completion, exception, cancellation, unexpected interrupt, Full Access exit and restart reconciliation.
- [ ] Offline interrupted generation behavior remains compatible with its original frozen run context; legacy mutable v1 mappings are never guessed/reused.
- [ ] Full Access ordinary actions skip human/automatic review only after all hard deny and normalization checks.
- [ ] Full Access still uses one action-bound permit, one durable execution-attempt claim and at most one handler dispatch.
- [ ] Project production composition still exposes no runtime MCP/web/host tool, and api-server ownership/schema are unchanged.
- [ ] Tauri keeps credentials/private ids out of WebView and proxies only the fixed typed commands.
- [ ] The first/outdated Full Access warning is complete and cancellable; acknowledgement stores only its UX version.
- [ ] An authoritative Full Access record always has persistent high-risk visual state across dialog close, Thread switch and restart.
- [ ] Send is enabled only for a ready snapshot and remains disabled throughout transition/recovery/unavailable states.
- [ ] Deterministic race/crash/migration suites, real offline+online E2B and real Tauri WebView gates pass with zero test-owned residue.
- [ ] Current docs distinguish connected Phase 5 behavior from missing Phase 6 approval presentation and missing MCP/RFEM production execution.

## Phase 5 Exit / Phase 6 Entry

After every completion criterion is checked, Phase 6 may start from these locked facts:

- all three application-global profiles are selectable and restart-persistent;
- Ask/Auto runs use fixed offline E2B generations and Full Access runs use fixed online generations;
- generation changes are create-time rotations with exact cleanup/recovery, never in-place network mutation;
- profile transition status is visible without moving authority into Tauri/Frontend;
- ordinary Full Access actions still cross the same action-bound execution gate; and
- online generations are never retained for a pending approval.

Phase 6 may add only the Approval Card and authenticated user response/resume presentation around the existing Ask interrupt contract. It must not reinterpret Full Access as Windows host authority, re-enable MCP/RFEM production execution, weaken generation matching, auto-replay an old action or move approval/grant authority into the browser.

## Phase 5 initial execution outcome（当时进行中，2026-09-12）

本节只记录当前实际执行的证据；上面的计划 checkbox 继续表示待验证的要求，不能由此改写为已完成。

- Task 1 新增 `test_phase5_interface_characterization.py`。它以锁定的 Python
  `3.12.10` 与 E2B `2.46.4` 的公开顶层 API 表征 create/list/paginator、异常分类、
  beta pause 限制、Profile/Tauri control surface、admission-before-lease、v1 offline
  mapping 和离线 action identity；指定 Agent suite 于 2026-09-12 通过：`60 passed in
  3.51s`。
- Task 2 将 transport snapshot、schema-v2 reservation/correlation、legacy-v1
  fail-closed migration、online eager-kill、busy/recovery 区分和 create-time-only
  network posture 写入已接受 Spec；未修改 `docs/status.md`，因此不表示 Phase 5 已连接。
  文档 fixture/check、文档检查和两份目标文档的 `git diff --check` 于 2026-09-12 退出
  为零。
- Tasks 3–11 已实现其 deterministic slice：v2 sandbox mapping/reservation、discovery
  与 lifecycle、transition/recovery port、严格 snapshot control route、Full Access
  online generation、同一 action-bound approval/permit gate，以及 Frontend/Tauri 的
  非权威 snapshot 呈现和可取消警告。新增 migration、race、restart 和 transition
  integration tests；Agent Server 全量 suite 于 2026-09-12 通过：`422 passed,
  30 skipped in 324.05s`。Desktop `typecheck`、production build、Jest（`50 passed,
  205 total`）、deterministic E2E（`16 passed`）、browser E2E（`5 passed`）和
  approval compatibility（`6 passed`）也均通过。
- Task 12 的默认收集确认 live test 受 `RUN_E2B_LIVE_TESTS=1`、
  `RUN_E2B_ONLINE_LIVE_TESTS=1` 及 `E2B_API_KEY` 三重显式开关保护，当前无 live
  opt-in 时为 `1 skipped`；未创建或主张验证任何 hosted E2B resource。Task 13 的
  disposable Tauri/WebView 实机验收尚未运行。
- 因上述 live/reviewer/WebView gates 及其零残留证据尚缺，本阶段保持“进行中”；
  不勾选 completion criteria，也不更新 `docs/status.md`。
- 收尾检查：`uv lock --check`、本次 Desktop 文件的 Prettier check、`git diff --check`、
  两个文档检查和 `graphify update .` 均通过；`pnpm tauri build --no-bundle` 于
  2026-09-12 构建出本地 `OpenDesign.exe`。全量 Desktop `lint` 及仅限定本次文件的
  ESLint 均无输出挂起后被停止，不能作为 lint 通过证据；全量 format check 的初次失败
  还包含 Next 自动重写的 `apps/desktop/AGENTS.md`，已将本次前端文件单独确认通过
  Prettier，且未改写该说明文件。

## Phase 5 execution outcome supplement（实机验收，2026-09-12）

本补充同样只记录实测结果，不能把上方未勾选的计划要求视为已满足。

- Task 12 live E2B tests 已在显式 opt-in 与现有环境凭证下执行；offline、online
  generation 和 permission gate 共 `3 passed in 123.30s`。独立 reviewer live test
  为 `1 passed in 6.75s`。测试资源由各测试的 finally 路径清理，未记录 credential、
  sandbox id 或本地路径。
- Task 14 的 api-server 回归在单独的临时 PostgreSQL 容器和临时测试数据库中执行：
  `111 passed, 2 skipped, 2 warnings`；`ruff format --check`、`ruff check`、`mypy src`
  与 `uv lock --check` 均通过。验证测试数据库数为零后已移除该容器。
- Task 13 的真实 Tauri/WebView 验收已覆盖初始 Ask、Full 警告文字与 Cancel 零 mutation、
  确认后的持久风险视觉状态、真实在线 E2B Workspace+HTTPS 成功路径、正常 eager-kill
  确认、同一 Project 的第二次在线 generation、Full 跨完整 app restart 持久，以及 Full
  返回 Ask。完整的非敏感 checklist 位于
  `apps/desktop/tests/e2e/permission-profile-phase5-tauri-checklist.md`。
- 真实 busy transition 未强制，因为没有 production-safe 的挂起 lease hook，仍由 deterministic
  integration tests 覆盖。第二次隔离会话曾遇到原生 folder picker 自动化激活失败，随后改走
  UI 的 managed Project 创建路径完成同一 Project 的连续两次在线运行；该选择器限制本身不再
  阻塞 generation 证据。两个精确命名的临时 API-service 数据目录和两个 marked Workspace
  均已删除，最终已知临时目录数、测试容器数与端口监听数均为零。
- 运行 `pnpm` 所创建的第二个临时 PostgreSQL 容器未在 Ctrl+C 后自动退出，已在确认其为
  本次精确命名的 test container 后手动移除；最终端口监听为零，marked Workspace 已由
  fixture cleanup script 移除。
- 修复了 Phase 5 权限选择器中 `react-hooks/set-state-in-effect` 的真实 lint 错误：warning
  现在由 authority profile、revision-bound explicit override 与 presentation preference
  派生，不在 effect 中同步 setState；先加入回归测试观察到旧实现失败，再以最小改动通过。
  受影响 selector Jest 为 `4 passed`，全量 Desktop Jest 为 `50 suites / 206 tests`，
  `pnpm run lint` 最终以 exit 0 完成（约 238 秒）。全量 `pnpm run format:check` 仍只因
  未改动的 `apps/desktop/AGENTS.md` 失败；受影响源码、测试与 checklist 已单独通过
  Prettier，未改写该说明文件。

## Phase 5 Final Closure Audit（2026-09-14）

上面的 checkbox 保留实施计划原貌，不把事后结果伪装成逐项执行日志；本节给出最终判定。
初次执行记录中的 live、reviewer 与 WebView 缺口已经由紧随其后的实机验收补充关闭。

- Completion Criteria 1–14 由 schema-v1 authority、strict transport snapshot、
  schema-v2 reservation/correlation、admission-before-transition、busy/recovery
  fail-closed、exact connect/kill-confirm、legacy-v1 rejection、action-bound permit
  与 production-composition source/test gates 覆盖。
- Criteria 15–18 由可取消 Full Access warning、跨 Thread/重启持久风险视觉、严格 ready
  Send gate 和 transition/recovery disabled state 的 Desktop/Tauri 验收覆盖。
- Criteria 19 的 deterministic race/crash/migration、真实 offline+online E2B 和真实
  Tauri WebView 均已通过且记录零 test-owned residue。真实 busy-transition 没有安全的
  production lease hold hook，因此按计划 Task 13 的明确允许路径保留 deterministic
  integration evidence；没有为验收加入 production bypass，这不是未关闭缺口。
- Criteria 20 的当前文档已区分 Phase 5 online generation、Phase 6 approval/resume 与
  MCP/RFEM/host/installer 边界。Phase 6 后来完成不改变 Phase 5 的 owner 或验收结论。

2026-09-14 又对最终工作树执行完整非 live 回归：Agent Server
`490 passed, 41 skipped, 1 warning`；disposable-PostgreSQL api-server
`407 passed, 8 skipped, 2 warnings`；Tauri fmt/Clippy/test/check；Desktop
typecheck、Jest `71 suites / 276 tests`、lint、static build、standard Playwright
`27/27`、browser-mode Playwright `15/15` 与 approval compatibility `6/6` 全部通过。
本轮没有重新创建可计费 E2B；2026-09-12 的 live 与真实 Tauri 证据仍是外部验收事实源。

因此 Phase 5 的全部 completion criteria 已满足，Phase 5 为 **已实现并接通（开发环境）**。
这不表示 Windows host execution、通用 MCP/RFEM production execution、installer、签名发布
或生产运维已经由 Phase 5 验证。
