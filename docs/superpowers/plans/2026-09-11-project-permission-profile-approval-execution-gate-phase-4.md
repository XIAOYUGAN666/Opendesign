# Project Permission Profile and Approval Execution Gate Phase 4 Implementation Plan

> **For Codex:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to execute this plan task-by-task in the current session and current branch. The user explicitly requires no subagents and no worktree. Do not stage, commit, merge, push, reset, clean, or discard work unless separately authorized; every task retains a proposed commit checkpoint only as a review boundary.

**Goal:** 在已接通的 Project-bound offline E2B execution plane 上，建立 Agent Server-owned application-global permission profile、不可由客户端覆盖的 run snapshot、覆盖所有模型可见工具的规范化审批策略与一次性 execution gate、可跨重启但严格受限的 ThreadApprovalGrant，以及 Tauri 无状态控制代理和全局 Composer selector。Phase 4 完成后可以安全运行 `ask_user` 与 `auto_review` 后端合同；不会把尚未实现的 Approval Card、online E2B generation 或 MCP/RFEM production execution 宣称为已接通。

**Architecture:** Agent Server 是 profile、policy、review、interrupt、permit、Thread grant 和 execution-attempt journal 的唯一 owner；graph factory 在取得任何 Workspace lease 或 E2B generation 前，经单进程 admission coordinator 冻结 profile/revision，并在 approval resume 时只重连 checkpoint 绑定的原 snapshot/lease/generation。所有 Deep Agents built-in file/execute、未来重新启用的 MCP tool 以及任何应用 tool 都走 `ActionNormalizer -> hard deny -> PermissionPolicy -> human/automatic review -> persisted permit -> ExecutionGate -> real handler`；Deep Agents `permissions` 只保留为文件路由的纵深防御。Tauri 仅用独立 memory-only control credential 代理固定 GET/PUT/reset，Frontend 只持权威记录的 mirror。api-server 的 snapshot/lease/changeset/apply owner 与 Phase 3 offline E2B transport 不变。

**Tech Stack:** Python 3.12.10；deepagents 0.6.12、LangChain 1.4.0、langchain-core 1.6.2、LangGraph 1.2.11、LangGraph CLI 0.4.31、LangGraph SDK 0.4.4、langchain-e2b 0.0.6、e2b 2.46.4；Next.js 16、React 19、assistant-ui/LangGraph adapters from the existing lock；Tauri 2 / Rust 2021；pytest、Jest、Testing Library、Playwright、Tauri MCP。

**Spec:** [Project / Workspace / Sandbox / Approval Spec](../specs/2026-09-07-project-workspace-sandbox-approval-design.md)

**Inputs:**

- [Phase 0B compatibility closure](2026-09-09-project-workspace-sandbox-approval-phase-0b-compatibility-closure.md)
- [Phase 3 offline execution plan and execution record](2026-09-10-project-workspace-e2b-offline-execution-phase-3.md)
- [Current implementation status](../../status.md)
- [Current architecture](../../architecture/overview.md)
- [Target architecture](../../architecture/target-architecture.md)
- [ADR 0002: runtime MCP discovery](../../architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md)
- [ADR 0004: Project-scoped E2B](../../architecture/adr/0004-use-project-scoped-e2b-sandboxes.md)
- [ADR 0006: application-global permission profile](../../architecture/adr/0006-use-an-application-global-permission-profile.md)
- [ADR 0010: bounded Workspace sync and offline E2B](../../architecture/adr/0010-use-bounded-workspace-sync-and-offline-e2b-runs.md)
- [Agent Server architecture](../../../apps/backend/agent-server/docs/architecture.md)
- [Desktop architecture](../../../apps/desktop/docs/architecture.md)
- [Frontend engineering contract](../../../apps/desktop/docs/frontend-engineering.md)
- [Testing contract](../../development/testing.md)

**Official implementation references checked on 2026-09-11:**

- [LangChain human-in-the-loop middleware](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [LangGraph custom routes](https://docs.langchain.com/langsmith/custom-routes)
- [LangGraph custom authentication](https://docs.langchain.com/langsmith/custom-auth)
- [Deep Agents permissions](https://docs.langchain.com/oss/python/deepagents/permissions)
- [Deep Agents sandbox backends](https://docs.langchain.com/oss/python/deepagents/sandboxes)

## Planning Status

**Planned on 2026-09-11; not yet executed.**

Phase 3 is the accepted entry baseline. Current code, configuration and fresh tests establish that api-server owns immutable local snapshots, single-write leases, staged ChangeSets and recoverable apply; Agent Server owns one fixed-offline E2B execution session; Desktop consumes safe readiness/recovery and the real Tauri WebView path has passed. This plan does not reopen those contracts.

Current approval code is not the Phase 4 target:

- `AgentRuntimeContext.approval_mode` still accepts `manual | auto | skip`, and checkpoint state can override it.
- `ApprovalPolicyMiddleware` is only inserted when runtime MCP discovery is enabled. The current Project graph disables runtime MCP, so built-in `write_file`, `edit_file` and `execute` do not pass through that middleware.
- The old policy matches connector/tool names rather than a Project/snapshot/generation/action identity, treats reviewer failures as a route to human approval, and allows a tool handler without a single-use execution claim.
- The old Store namespaces `("approval", "settings")` and `("approval", "tools", connector_id)` are not an application-global profile contract.
- Desktop has no application permission profile client, hook or selector; Tauri has UI/runtime credentials but no separate control principal.
- Phase 0B proved the locked public Store/custom-route/auth, conditional interrupt, durable checkpoint barrier and assistant-ui response transport. Its fixture code is evidence to promote, not production code to import.

## Phase Boundary

### Included in Phase 4

- Agent Server `ApplicationPermissionProfile` record in LangGraph Store with initialization, strict validation, revision compare, reset and restart persistence.
- One process-local admission coordinator shared by graph execution and the profile control route; admission occurs before Workspace lease or sandbox creation.
- A separate Tauri control credential, exact Store/default-route authorization and a fixed custom GET/PUT/reset contract.
- Tauri stateless profile proxy and three narrow IPC commands; no token is serialized to the WebView.
- A global Composer selector for `ask_user` and `auto_review`, with one authority mirror across new/active Threads and no `runConfig` field.
- A typed `EffectiveRunContext` frozen per new user task and restored for approval resume.
- Stable normalization and hashing for built-in file tools, `execute`, application tools and runtime-discovered MCP tools.
- Table-driven hard deny / allow / human review / automatic review policy.
- Explicit automatic reviewer lifecycle: `reviewing | approved | denied | timed_out | failed | aborted`.
- Server-issued `ThreadApprovalGrant` descriptors, checkpoint persistence, exact matching and logical invalidation.
- Safe human interrupt payload and backend `deny | once | thread` response processing; no Approval Card.
- A durable, hash-only execution-attempt claim before every side-effecting handler, plus `EXECUTION_RESULT_UNKNOWN` instead of blind replay.
- Middleware ordering that covers Deep Agents built-ins and disables automatic retry for side-effecting tools.
- Deterministic MCP policy integration using registered tool identity/annotations, while Project production composition continues to expose no MCP tool.
- Migration/cutover from the old approval implementation without changing historical messages/checkpoints.

### Explicitly excluded

- Phase 5 online E2B generation creation, offline/online rotation, quiesce/kill-confirm transition, retained generation policy or network recovery.
- A production transition into or out of `full_access`. The enum and policy branch exist for contract completeness, but Phase 4's production transition port rejects any transition involving `full_access`; the selector shows that option disabled.
- `full-access-warning-dialog.tsx`. It is added with the enabled transition in Phase 5, not as a dialog that can acknowledge an unavailable security posture.
- Phase 6 Approval Card, Viewport Footer replacement, approval buttons or user-facing resume flow.
- Any claim that a backend human interrupt is currently actionable from the product UI. Phase 4 may leave a protected run pending; Phase 6 provides the presentation and submission surface.
- MCP/RFEM production execution, Provider lifecycle, Provider credentials, hosted browser/search enablement or E2B localhost forwarding.
- api-server schema, migration, Project/Workspace ownership, apply-time approval or conflict reinterpretation.
- LocalShellBackend, host filesystem/shell access, Windows execution, custom SandboxBackendProtocol or an E2B fallback.
- Organization/user RBAC, multi-worker/distributed CAS, permanent/global tool grants, shell-prefix grants or model-defined scopes.
- Dependency upgrades. The locked Phase 0B/Phase 3 package line is the implementation target.
- Use of the operator's production PostgreSQL database for tests, migrations or validation. Every database-backed check uses a separately named disposable test database/container.

## Required Architectural Decisions

Task 2 adds ADR 0012, extending ADR 0006 rather than replacing it. It must freeze these decisions before production source changes:

1. **Phase 4 releases Ask/Auto, not online Full Access.** `full_access` is a valid stored/type value and a fully tested policy input, but the Phase 4 production transition port rejects it before Store mutation, lease acquisition or sandbox work. Frontend renders the option disabled with a Chinese explanation. Phase 5 is the only phase allowed to enable the option after online generation rotation and kill-confirm gates pass.
2. **A profile is application-global and server-owned.** The only namespace is `("application", "permission-profile")`, key `current`. Missing initializes `ask_user` at revision 1; corrupt/unavailable Store fails closed. Reset increments revision even when the value is already `ask_user` so every old grant becomes stale.
3. **Admission precedes execution resources.** A new task obtains an admission ticket containing the frozen profile/revision before acquiring a Workspace lease or creating/connecting E2B. `ask_user <-> auto_review` changes briefly close new admission while Store commits but do not rewrite active tickets. A failed uncertain write leaves admission closed until explicit startup reconciliation.
4. **The client cannot choose policy.** Thread metadata, run input, `runConfig.custom`, context, checkpoint update, resume payload, model text and tool output cannot set profile, grant, permit, action hash, run context, sandbox identity or policy result.
5. **Every model-visible tool is normalized.** An unregistered/unnormalizable call is denied. Built-in file/read/write, execute, native application tool and registered MCP identities use one canonical JSON/sha256 algorithm; raw content and credentials never enter audit records.
6. **Every side-effect attempt is claimed before the handler.** A durable execution-attempt record is written before a write/edit/execute/MCP handler. Claim failure means zero calls. A pre-existing `claimed` or `unknown` record returns `EXECUTION_RESULT_UNKNOWN`; it is never retried automatically. This is at-most-one attempted dispatch, not an exactly-once external side-effect claim.
7. **Human grants cross a checkpoint boundary.** `thread` persists a server-created grant and an exact one-time permit in the middleware state update. LangGraph sync durability commits that state before the separate tool step. A failed checkpoint means zero handler calls.
8. **Old state cannot widen authority.** `manual | auto | skip`, task mode, tool-wide grant, always-allow tool policy, reviewer degradation and failure-to-human fallback disappear from production imports. Historical checkpoint fields may remain stored but are ignored.
9. **MCP policy is ready before MCP execution is enabled.** Runtime registry identity, canonical args and annotation revision participate in normalization and deterministic tests. Phase 4 does not re-enable runtime MCP in the Project graph and therefore does not claim RFEM/provider execution.
10. **The UI is presentation only.** Tauri has a distinct control token and fixed route client; the WebView receives only typed record/error DTOs. Browser development returns unavailable. The selector never writes localStorage, never changes a Thread and never adds profile to run configuration.

## Frozen Contracts

### Application permission profile

Store value and HTTP/IPC response use one strict camelCase wire shape:

```json
{
  "profile": "ask_user",
  "revision": 1,
  "schemaVersion": 1,
  "updatedAt": "2026-09-11T00:00:00Z"
}
```

Rules:

- `revision >= 1`; `schemaVersion == 1`; timestamp must be timezone-aware UTC.
- GET initializes an absent record to `ask_user`; an invalid record is `PERMISSION_PROFILE_UNAVAILABLE`, never “missing”.
- PUT body is exactly `{ "profile": ..., "expectedRevision": ... }`.
- reset body is exactly `{ "expectedRevision": ... }`.
- PUT/reset success increments revision once. A stale expected revision returns HTTP 409 `PERMISSION_PROFILE_CONFLICT` and does not write.
- A Phase 4 request involving `full_access` returns HTTP 409 `PERMISSION_PROFILE_UNAVAILABLE` and leaves the record/admission state unchanged. This deterministic unsupported transition is not retried as a transient Store failure.
- An uncertain Store write returns HTTP 503 `PERMISSION_PROFILE_UNAVAILABLE` and keeps new-run admission closed until server reconciliation.

Custom routes:

```text
GET  /application/permission-profile
PUT  /application/permission-profile
POST /application/permission-profile/reset
```

Tauri commands:

```text
get_application_permission_profile()
set_application_permission_profile(profile, expected_revision)
reset_application_permission_profile(expected_revision)
```

### Effective run context

```text
EffectiveRunContext
  schema_version: 1
  thread_id: UUID
  logical_run_id: UUID
  project_id: UUID
  workspace_binding_version: positive integer
  workspace_snapshot_id: UUID
  workspace_run_lease_id: UUID
  sandbox_generation: positive integer
  sandbox_network_mode: offline
  permission_profile: ask_user | auto_review | full_access
  permission_profile_revision: positive integer
  reviewer_route: human | automatic | none
```

For a new task, `logical_run_id` is the public run id. For a resume, the new transport run id is not allowed to replace the persisted logical id. The resolver must find one pending OpenDesign approval interrupt, one interrupted lease and one exact sandbox mapping; any mismatch returns `SANDBOX_SESSION_LOST` or `PERMISSION_REVIEW_REQUIRED` without creating a generation.

### Normalized actions and identity

```text
NormalizedAction
  schema_version: 1
  kind: internal | file_read | file_write | execute | mcp
  tool_name: exact adapter-visible name
  normalized_payload: typed hash-only/safe fields
  normalized_action_hash: sha256(canonical JSON)
  risk: read_only | write | destructive | unknown
  grant_descriptor: server-issued descriptor or absent

ActionIdentity
  logical_run_id
  thread_id
  tool_call_id
  project_id
  workspace_snapshot_id
  sandbox_generation
  permission_profile_revision
  normalized_action_hash
```

Canonical JSON uses UTF-8, sorted keys, `ensure_ascii=False`, separators `(',', ':')`, no floats/NaN, and sha256 lowercase hex. Normalization rules are exact:

- `ls`, `read_file`, `glob`, `grep`: validate their locked Deep Agents schema and normalize an absolute POSIX path under `/workspace`, `/skills/` or `/memories/`; reads are allowed only for those mounts.
- `write_file`, `edit_file`: path must be under `/workspace`; content/old/new strings contribute sha256 values rather than raw text to the stored payload; `/skills/`, `/memories/` and non-workspace paths hard deny.
- `execute`: bind exact UTF-8 command bytes hash, exact timeout value/class and `offline`; do not trim, re-quote or interpret equivalence. Only this byte-for-byte allowlist is “provably read-only” in Phase 4: `pwd`, `git status --short`, `git diff --stat`, `python --version`, `python3 --version`, `node --version`. Every other command is reviewable or denied; no general shell parser is introduced.
- `write_todos` is an internal checkpoint-only action and is allowed. `task`, `web_search`, profile controls and unknown native actions are unavailable/hard denied in the Project graph.
- MCP binds `connector_instance_id`, native tool name, canonical args hash and annotation revision hash. An adapter-name-only match is insufficient; registry refresh immediately before the gate must produce the same identity.

### Policy matrix

Hard deny is evaluated before profile or grant:

- invalid/unknown action or changed identity;
- path outside the allowed virtual mounts;
- write/edit outside `/workspace` or into protected `/skills/`/`/memories/`;
- network-dependent native action while the run is offline;
- model-visible control-plane operation;
- unavailable connector, changed MCP identity/schema/annotation revision;
- stale/replayed permit or a grant descriptor not issued by the server;
- changeset/path/hash/binding invariant errors owned by api-server.

After hard deny:

| Action                                      | ask_user    | auto_review | full_access policy branch |
| ------------------------------------------- | ----------- | ----------- | ------------------------- |
| internal `write_todos`                      | allow       | allow       | allow                     |
| file read under allowed mount               | allow       | allow       | allow                     |
| ordinary write/edit under `/workspace`      | allow       | allow       | allow                     |
| exact read-only execute allowlist           | allow       | allow       | allow                     |
| other offline execute                       | human       | reviewer    | allow                     |
| registered read-only MCP                    | allow       | allow       | allow                     |
| registered write/destructive/unknown MCP    | human       | reviewer    | allow                     |
| network-required action in offline sandbox  | deny        | deny        | deny until Phase 5        |
| hard deny / non-delegable control operation | deny        | deny        | deny                      |

The `full_access` column is covered by pure policy tests, but production admission cannot produce that context in Phase 4.

### Thread grant and permit

```text
ThreadApprovalGrant
  grant_id: UUID
  schema_version: 1
  thread_id: UUID
  project_id: UUID
  workspace_binding_version: positive integer
  sandbox_generation: positive integer
  permission_profile_revision: positive integer
  descriptor: exact_action | file_operation_scope | mcp_tool_scope
  descriptor_hash: sha256
  source_interrupt_id: string
  source_action_hash: sha256
  state: active | revoked
  created_at: UTC datetime
  revoked_at: UTC datetime | null

ExecutionPermit
  permit_id: UUID
  schema_version: 1
  action_identity: ActionIdentity
  source: baseline | reviewer | human_once | thread_grant
  issued_at: UTC datetime
```

`exact_action` matches only the same normalized action hash. Generic `execute` can issue only `exact_action`. `file_operation_scope` uses an exact operation plus normalized POSIX subtree boundary; `mcp_tool_scope` uses an exact connector/native tool plus a policy-owned structured scope. No prefix command, glob, regex, editable JSON rule, natural-language similarity or model-created descriptor is valid.

A grant matches only when Thread, Project, binding version, sandbox generation, profile revision, descriptor hash and policy schema all match. The gate also re-reads the current global revision before using a grant. Relink, new generation, profile change, archive/delete, policy upgrade or explicit revoke therefore makes it non-matching without rewriting old checkpoints.

### Human interrupt backend contract

One interrupt contains an ordered batch:

```json
{
  "kind": "approval_required",
  "schema_version": 1,
  "actions": [
    {
      "tool_call_id": "call-id",
      "action_hash": "sha256",
      "display": {
        "title": "执行命令",
        "summary": "将在离线 E2B 沙箱中执行"
      },
      "reason": "该命令不在确定性只读白名单中。",
      "allowed_options": ["deny", "once", "thread"],
      "grant_descriptor": {
        "descriptor_hash": "sha256",
        "display": "仅在本对话中允许这一精确命令"
      }
    }
  ]
}
```

The external response contains only the pending interrupt id and one option per action, in the same order. The HTTP boundary verifies the real pending interrupt before the graph receives it. The graph maps `deny` to official reject semantics and `once | thread` to official approve semantics; `thread` first persists the server-held descriptor. Frontend does not submit descriptor, action hash, state update or `goto`.

### Store/checkpoint namespaces

| Data                                | Owner / location                                      |
| ----------------------------------- | ----------------------------------------------------- |
| ApplicationPermissionProfile        | Store `("application", "permission-profile")/current` |
| Sandbox generation mapping          | existing Store `("project-runtime", "sandboxes")`      |
| Execution-attempt claim             | Store `("approval", "execution-attempts", thread_id)`  |
| EffectiveRunContext                 | Thread checkpoint state                               |
| Pending approval/evaluations/permit | Thread checkpoint state                               |
| ThreadApprovalGrant                 | Thread checkpoint state                               |
| Legacy approval settings/tools      | ignored after cutover; migration report only          |

UI and control principals cannot use default Store/state APIs for these namespaces. The runtime credential used by the custom profile route can get/put only the profile and sandbox namespaces; execution-attempt claims are written through injected `ServerRuntime.store`, not exposed as a Tauri operation.

## Target File Map

```text
apps/backend/agent-server/
├── app/
│   ├── agent/
│   │   ├── agent.py                              # modify: admission, new/resume resolution
│   │   ├── composition.py                        # modify: inject EffectiveRunContext
│   │   ├── run_context.py                        # create
│   │   └── params/
│   │       ├── assembly.py                       # modify: policy middleware always present
│   │       ├── coverage.py                       # modify
│   │       ├── README.md                         # modify
│   │       ├── context_schema/{schema,types}.py  # modify: remove approval_mode
│   │       ├── permissions/factory.py            # modify: defense in depth only
│   │       └── middleware/
│   │           ├── factory.py                    # modify: fixed middleware ordering
│   │           ├── retry.py                      # modify: read-only tools only
│   │           └── approval/
│   │               ├── types.py                  # rewrite
│   │               ├── state.py                  # rewrite
│   │               ├── normalizer.py             # create
│   │               ├── policy.py                 # rewrite
│   │               ├── grants.py                 # create
│   │               ├── reviewer.py               # rewrite
│   │               ├── hitl.py                   # rewrite
│   │               ├── gate.py                   # create
│   │               ├── audit.py                  # create
│   │               ├── middleware.py             # rewrite
│   │               ├── factory.py                # rewrite
│   │               ├── redaction.py              # retain after matrix tests
│   │               └── store_repository.py       # delete after migration cutover
│   ├── permission_profile/
│   │   ├── __init__.py                           # create
│   │   ├── types.py                              # create
│   │   ├── repository.py                         # create
│   │   ├── admission.py                          # create
│   │   ├── service.py                            # create
│   │   └── composition.py                        # create: one narrow process owner
│   ├── project_runtime/
│   │   ├── session.py                            # modify: exact approval reconnect inputs
│   │   └── thread_client.py                      # modify: pending state read
│   ├── control_api/
│   │   ├── app.py                                # modify: routes + boundary middleware
│   │   ├── auth.py                               # create: shared exact control boundary
│   │   └── permission_profile.py                 # create
│   └── security/auth.py                          # modify: control role/store/run allowlist
├── scripts/migrate_permission_profile.py         # create
├── tests/agent/test_application_permission_profile.py
├── tests/agent/test_application_admission.py
├── tests/agent/test_approval_action_normalizer.py
├── tests/agent/test_approval_policy.py            # rewrite
├── tests/agent/test_approval_grants.py            # create
├── tests/agent/test_approval_reviewer.py          # rewrite
├── tests/agent/test_approval_gate.py              # create
├── tests/agent/test_approval_middleware.py        # rewrite
├── tests/agent/test_approval_hitl_integration.py  # rewrite
├── tests/integration/test_permission_profile_restart.py
├── tests/integration/test_approval_execution_flow.py
├── tests/live/test_permission_reviewer.py
└── tests/live/test_e2b_permission_gate.py

apps/desktop/src-tauri/
├── build.rs
├── capabilities/default.json
├── src/
│   ├── lib.rs
│   ├── agent_server/{types,launcher,lifecycle,mod}.rs
│   └── permission_profile/
│       ├── mod.rs
│       ├── types.rs
│       ├── client.rs
│       └── commands.rs
└── tests/
    ├── permission_profile_commands.rs
    └── minimal_ipc_surface.rs

apps/desktop/src/
├── components/
│   ├── MyAssistant.tsx
│   ├── assistant-ui/elements/thread.aui.tsx
│   └── chat/
│       ├── permission-profile-selector.tsx
│       └── __tests__/permission-profile-selector.test.tsx
├── hooks/
│   ├── use-application-permission-profile.ts
│   └── __tests__/use-application-permission-profile.test.tsx
└── lib/agent-server/
    ├── permission-profile-contract.ts
    ├── permission-profile-client.ts
    └── __tests__/
        ├── permission-profile-contract.test.ts
        └── permission-profile-client.test.ts

docs/
├── architecture/adr/0011-gate-model-tools-with-action-bound-permits.md
├── architecture/adr/README.md
├── architecture/{overview,target-architecture}.md
├── development/testing.md
├── status.md
└── superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md
```

`apps/backend/api-server/**` has no Phase 4 feature file. Its suites are regression gates only.

## Task Dependency Order and Gates

Execute tasks in numeric order in the current session. Do not parallelize them with subagents.

```text
P4.0 Phase 3 baseline
  -> Task 2 ADR 0012
  -> Tasks 3-5 profile owner + protected HTTP
  -> Task 6 Tauri control proxy
  -> Task 7 Frontend mirror + selector
  -> Task 8 effective run admission
  -> Tasks 9-12 normalizer + policy/grants + reviewer + gate
  -> Task 13 durable HITL middleware
  -> Task 14 production graph/resume/MCP cutover
  -> P4.8 deterministic owner suites
  -> P4.9 live reviewer/E2B
  -> P4.10 real Tauri WebView
  -> Task 15 current docs
```

Required gates:

| Gate  | Requirement                                                                 |
| ----- | --------------------------------------------------------------------------- |
| P4.0  | Phase 3 owner baseline remains green; no production database is touched     |
| P4.1  | Profile strict type/repository/init/restart/CAS/reset tests pass             |
| P4.2  | Admission race/store-failure/full-access-disabled tests pass                 |
| P4.3  | HTTP auth/default-route bypass and Tauri secret/IPC tests pass               |
| P4.4  | Normalizer/policy/grant/reviewer/gate table tests pass                       |
| P4.5  | Durable interrupt/grant checkpoint and replay tests pass                     |
| P4.6  | Production Project graph covers all exposed tools and reconnects exact run   |
| P4.7  | Frontend global mirror/selector/runConfig/browser-unavailable tests pass      |
| P4.8  | Agent, Tauri, Desktop and api-server deterministic/full regressions pass     |
| P4.9  | Opt-in real reviewer and real offline E2B gate leave zero owned resources    |
| P4.10 | Real Tauri selector/restart/Ask-Auto execution evidence is recorded          |

Any failed gate stops dependent tasks. Do not replace a failed locked public interface with a private `langgraph_api` import, custom execution backend, direct Store database access or host fallback.

---

## Execution Record

### P4.0 — 2026-09-11 (current branch `005-desktop-agent-product`, HEAD `dbdbe65c07e3cc9990663228ec01d7640766adbe`)

- Preserved the pre-existing user-owned dirty baseline; no files were staged, reset, cleaned, committed, merged or pushed.
- Confirmed the locked Agent Server package line remains `deepagents 0.6.12`, `langchain 1.4.0`, `langchain-core 1.6.2`, `langgraph 1.2.11`, `langgraph-cli 0.4.31`, `langgraph-sdk 0.4.4`, `langchain-e2b 0.0.6`, and `e2b 2.46.4`; no dependency changed.
- Added the public-interface characterization and ran `uv run python -m pytest -q tests/agent/test_phase4_interface_characterization.py tests/agent/test_official_api_compatibility.py tests/agent/test_official_approval_compatibility.py tests/integration/test_phase0_security.py tests/integration/test_phase0_server_contracts.py tests/integration/test_phase0_grant_restart.py`: `40 passed in 188.78s`.
- Ran `uv run python -m pytest -q tests/agent/test_graph_factory_access_context.py tests/agent/test_project_runtime_session.py tests/agent/test_project_sandbox_lifecycle.py tests/integration/test_phase3_graph_factory_contract.py tests/integration/test_project_bound_run.py`: `31 passed, 12 skipped in 71.78s`. The skipped cases are explicitly non-live; no production database or provider resource was touched.
- The pre-existing untracked `0011-use-qdrant-for-multimodal-knowledge-indexes.md` reserves ADR 0011. Phase 4 therefore uses ADR 0012 and retains the planned decision content unchanged.

### Deterministic execution outcome — 2026-09-11

- Implemented Tasks 1–14 in the current branch without staging, committing, resetting, cleaning, merging or pushing. The Agent Server now owns strict global profile persistence and admission, frozen effective context, normalized actions, policy/grants, reviewer terminal outcomes, checkpointed permits and Store-backed side-effect claims; the old mode/tool-wide-policy runtime path was removed.
- Agent checks actually run: focused P4.1–P4.6 suites passed; `uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings` passed `342`; then `uv run python -m pytest -q` initially exposed two legacy context-harness assertions that expected client-independent runtime MCP approval. They were replaced with the Phase 4 fail-closed no-effective-context case and `uv run python -m pytest -q tests/evals/test_context_v1_harness.py` passed `7`. The fresh entire post-fix `uv run python -m pytest -q` passed `393`, with `27` explicitly skipped non-live/optional cases, in `327.35s`.
- Desktop checks actually run: `pnpm run typecheck`, `pnpm run format:check`, `pnpm test -- --runInBand` (`48` suites / `198` tests), `pnpm run lint`, `pnpm run build`, and `pnpm run test:compatibility:approval` (`6 passed`) passed. Tauri `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test` (`29 passed`, one opt-in API/PostgreSQL smoke ignored), and `cargo check` passed.
- Not run: disposable api-server PostgreSQL regression, opt-in real reviewer, opt-in real E2B, production `tauri dev`/WebView/Tauri-MCP checklist, browser E2E and compatibility suite. Therefore P4.8–P4.10 are open and this record does not claim a connected product approval experience, human resume UI, Full Access transition, MCP/RFEM production execution, or zero external residue.

### Task 1: Record the Phase 3 Baseline and Characterize Locked Interfaces

**Files:**

- Create: `apps/backend/agent-server/tests/agent/test_phase4_interface_characterization.py`
- Modify only if a real regression is found: the current owner file that caused that regression
- Do not modify: `apps/backend/api-server/migrations/**`

**Interfaces:** locked `create_deep_agent`/`FilesystemMiddleware` tool names and schemas; LangChain `HumanInTheLoopMiddleware(interrupt_on=...)`; LangGraph `interrupt`/`Command(resume=...)`; `ServerRuntime.store` and `execution_runtime`.

- [ ] Capture `git status --short`, current branch and current HEAD. Label all pre-existing tracked/untracked changes as user-owned; do not stage, clean, format or edit unrelated files.
- [ ] Confirm the Python and Desktop dependency locks still contain the versions listed in this plan. Do not update a dependency during Phase 4.
- [ ] Add a characterization test that asserts:
  - the built-in tool names are exactly `ls`, `read_file`, `write_file`, `edit_file`, `glob`, `grep`, `execute` for a sandbox backend;
  - locked schemas still use `path`, `file_path`, `content`, `old_string`, `new_string`, `replace_all`, `pattern`, `glob`, `output_mode`, `command` and `timeout` as characterized in the Frozen Contracts;
  - `HumanInTheLoopMiddleware` accepts `interrupt_on`, and only official `approve | edit | reject` decision types are treated as framework decisions;
  - the existing middleware-order fixture still proves first-listed wrapper enters first and exits last;
  - Deep Agents file permissions do not claim to cover `execute`, custom tools or MCP.
- [ ] Run the characterization and existing Phase 0B approval compatibility tests:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent/test_phase4_interface_characterization.py tests/agent/test_official_api_compatibility.py tests/agent/test_official_approval_compatibility.py tests/integration/test_phase0_security.py tests/integration/test_phase0_server_contracts.py tests/integration/test_phase0_grant_restart.py
  ```

- [ ] Run the Phase 3 regression entry gate without any live provider:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent/test_graph_factory_access_context.py tests/agent/test_project_runtime_session.py tests/agent/test_project_sandbox_lifecycle.py tests/integration/test_phase3_graph_factory_contract.py tests/integration/test_project_bound_run.py
  ```

- [ ] If a locked interface differs, stop and update this plan/ADR before feature code. Do not “adapt” by probing private modules.
- [ ] Record P4.0 result in the execution section added to this plan during implementation.
- [ ] Proposed commit checkpoint: `test(agent): freeze Phase 4 public interface baseline`. Do not commit unless separately authorized.

### Task 2: Accept ADR 0012 and Long-Lived Ownership Boundaries

**Files:**

- Create: `docs/architecture/adr/0012-gate-model-tools-with-action-bound-permits.md`
- Modify: `docs/architecture/adr/README.md`
- Modify: `docs/architecture/target-architecture.md`
- Modify: `apps/backend/agent-server/docs/architecture.md`
- Modify: `apps/desktop/docs/architecture.md`
- Modify: `apps/desktop/docs/frontend-engineering.md`
- Modify: `apps/desktop/src/AGENTS.md`

- [ ] Write ADR 0012 with status Accepted and link ADR 0002, 0004, 0006 and 0010.
- [ ] State that Agent Server owns normalized action identity, profile snapshot, reviewer result, grant, permit and execution-attempt claim; the tool/provider remains the real side-effect owner.
- [ ] State that a durable claim before handler gives a safe at-most-one dispatch boundary and deliberately returns `EXECUTION_RESULT_UNKNOWN` after ambiguity; it does not claim external exactly-once.
- [ ] State the Phase 4/5 split exactly: `full_access` remains a valid target contract but production mutation and Send are unavailable until Phase 5 proves online generation rotation/kill-confirm.
- [ ] Update Agent architecture with the new `permission_profile` and approval capability owners, Store/checkpoint locations and dependency direction. Keep api-server ownership unchanged.
- [ ] Update Desktop architecture with the separate control token, stateless proxy and global selector mirror; explicitly state that Tauri never owns profile state.
- [ ] Update Frontend engineering and its scoped `AGENTS.md` directory rule so `components/chat/permission-profile-selector.tsx` is an approved direct chat product component. Keep `thread.aui.tsx` generic and `MyAssistant.tsx` the only runtime owner.
- [ ] Do not edit `docs/status.md` yet; ADR acceptance is not implementation evidence.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign
  pwsh -NoProfile -File scripts/tests/check-docs.ps1
  pwsh -NoProfile -File scripts/check-docs.ps1
  git diff --check -- docs/architecture apps/backend/agent-server/docs apps/desktop/docs apps/desktop/src/AGENTS.md
  ```

- [ ] Proposed commit checkpoint: `docs(architecture): accept action-bound permission gate`. Do not commit unless separately authorized.

### Task 3: Build the Strict ApplicationPermissionProfile Type and Store Adapters

**Files:**

- Create: `apps/backend/agent-server/app/permission_profile/__init__.py`
- Create: `apps/backend/agent-server/app/permission_profile/types.py`
- Create: `apps/backend/agent-server/app/permission_profile/repository.py`
- Create: `apps/backend/agent-server/tests/agent/test_application_permission_profile.py`

**Interfaces:**

```python
PermissionProfile = Literal["ask_user", "auto_review", "full_access"]
PROFILE_NAMESPACE = ("application", "permission-profile")
PROFILE_KEY = "current"

class ApplicationPermissionProfile(BaseModel):
    profile: PermissionProfile
    revision: int = Field(gt=0, strict=True)
    schema_version: Literal[1] = Field(alias="schemaVersion")
    updated_at: datetime = Field(alias="updatedAt")

class PermissionProfileRepository:
    async def get(self) -> ApplicationPermissionProfile | None: ...
    async def put(self, record: ApplicationPermissionProfile) -> None: ...

class PublicPermissionProfileStoreAdapter:
    """Adapt the official async SDK Store client to the same repository port."""
```

- [ ] Write RED tests for strict enum/casing, positive revision, exact schema version, timezone-aware UTC, extra-field rejection and the exact camelCase storage value.
- [ ] Write RED repository tests for absent, valid, invalid, unavailable and contract-invalid Store results. Invalid/unavailable must raise only `PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")`.
- [ ] Write RED adapter tests against the public `client.store.get_item/put_item` shape already characterized by Phase 0B; reject a response without `value`.
- [ ] Implement one strict Pydantic authority type and one repository. Do not duplicate profile models under approval, control API or project runtime.
- [ ] Use the public `BaseStore.aget/aput` and SDK `get_item/put_item` contracts only. Do not import `langgraph_api`, inspect persistence files or open the Store database.
- [ ] Serialize only `profile`, `revision`, `schemaVersion`, `updatedAt`; use `index=False`.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent/test_application_permission_profile.py
  ```

- [ ] Expected GREEN: malformed records fail closed; the two adapters round-trip one identical record shape.
- [ ] Proposed commit checkpoint: `feat(agent): add application permission profile repository`. Do not commit unless separately authorized.

### Task 4: Add Single-Process Admission and Profile Mutation Semantics

**Files:**

- Create: `apps/backend/agent-server/app/permission_profile/admission.py`
- Create: `apps/backend/agent-server/app/permission_profile/service.py`
- Create: `apps/backend/agent-server/app/permission_profile/composition.py`
- Create: `apps/backend/agent-server/tests/agent/test_application_admission.py`
- Modify: `apps/backend/agent-server/tests/agent/test_application_permission_profile.py`

**Interfaces:**

```python
@dataclass(frozen=True, slots=True)
class AdmissionTicket:
    ticket_id: UUID
    logical_run_id: UUID
    profile: ApplicationPermissionProfile

class ApplicationAdmissionCoordinator:
    async def admit(self, logical_run_id: UUID, profile: ApplicationPermissionProfile) -> AdmissionTicket: ...
    async def release(self, ticket: AdmissionTicket) -> None: ...
    async def close_for_write(self) -> None: ...
    async def commit_revision(self, revision: int) -> None: ...
    async def reconcile(self, revision: int) -> None: ...

class SandboxProfileTransitionPort(Protocol):
    async def prepare(self, current: PermissionProfile, target: PermissionProfile) -> None: ...

class ApplicationPermissionProfileService:
    async def get_or_initialize(self) -> ApplicationPermissionProfile: ...
    async def update(self, profile: PermissionProfile, expected_revision: int) -> ApplicationPermissionProfile: ...
    async def reset(self, expected_revision: int) -> ApplicationPermissionProfile: ...
```

- [ ] Write RED tests for first initialization to `ask_user/revision=1`, restart/read without revision change, ordinary `ask_user <-> auto_review` updates, reset revision increment and concurrent stale-writer conflict.
- [ ] Port the Phase 0B event-based admission race tests into production types: a ticket is registered before a fake lease/provider create, a profile write closes admission before a late run, and an active old ticket retains its frozen revision.
- [ ] Test Store read failure, write failure and ambiguous commit separately. A failure before any attempted write may reopen after a confirmed reread; an attempted/unknown write leaves admission closed until `reconcile` reads one valid authoritative revision.
- [ ] Implement a single module-owned `ApplicationAdmissionCoordinator` in `permission_profile/composition.py`. It is a narrowly named process owner shared by graph and control route, not a general service locator.
- [ ] Serialize profile writers with one `asyncio.Lock`. Document and test the single-process/single-worker assumption; do not describe it as distributed CAS.
- [ ] For an ordinary Ask/Auto switch, close new admission, compare revision, write once, publish the new revision and reopen. Do not cancel or rewrite existing tickets.
- [ ] Implement `Phase4OfflineProfileTransitionPort`. It deterministically raises `PERMISSION_PROFILE_UNAVAILABLE` before any transition involving `full_access`; this path must leave the Store and admission openness unchanged.
- [ ] Make reset an explicit write to `ask_user` with `revision + 1`, not a delete and not a silent no-op.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent/test_application_permission_profile.py tests/agent/test_application_admission.py
  ```

- [ ] Expected GREEN: P4.1/P4.2 unit portion passes, including deterministic race loops of at least 20 iterations without sleep-based ordering guesses.
- [ ] Proposed commit checkpoint: `feat(agent): coordinate global permission profile admission`. Do not commit unless separately authorized.

### Task 5: Protect the Profile HTTP Contract and Default APIs

**Files:**

- Create: `apps/backend/agent-server/app/control_api/auth.py`
- Create: `apps/backend/agent-server/app/control_api/permission_profile.py`
- Modify: `apps/backend/agent-server/app/control_api/app.py`
- Modify: `apps/backend/agent-server/app/control_api/project_runtime.py`
- Modify: `apps/backend/agent-server/app/security/auth.py`
- Modify: `apps/backend/agent-server/app/project_runtime/environment.py`
- Create: `apps/backend/agent-server/tests/integration/test_permission_profile_restart.py`
- Modify: `apps/backend/agent-server/tests/integration/test_phase0_security.py`
- Modify: `apps/backend/agent-server/tests/integration/test_phase0_server_contracts.py`
- Modify: `apps/backend/agent-server/tests/support/agent_server_process.py`

**HTTP response/error contract:**

```json
{"error":{"category":"PERMISSION_PROFILE_CONFLICT","retryable":true}}
```

Safe categories are `PERMISSION_PROFILE_UNAVAILABLE`, `PERMISSION_PROFILE_CONFLICT` and `PERMISSION_PROFILE_BUSY`. No detail, token, URL, Store value, local path or exception text crosses the route.

- [ ] Write RED integration tests against a real test-owned Agent Server for GET initialization, PUT, reset, stale revision, parallel writers, graceful restart and corrupted Store item.
- [ ] Add RED bypass tests for missing/wrong token, UI token on profile routes, control token on `/store`, forged Host, forbidden Origin, oversized/malformed/extra-key body and method mismatch.
- [ ] Add RED run-boundary tests proving UI cannot submit `approval_mode`, `permission_profile`, grant, permit, action hash, effective context, sandbox id/generation, checkpoint, `Command(update=...)` or `goto`. Preserve the existing allowlist for messages plus model/reasoning/time-zone fields.
- [ ] Extend `security/auth.py` with an `AGENT_SERVER_CONTROL_TOKEN` identity whose only permission is `permission-profile:control`. The `deny_all` fallback remains first-principle behavior.
- [ ] Allow the runtime principal through default Store get/put only for the exact profile namespace in addition to the existing sandbox namespace. Do not allow delete, batch or arbitrary namespace access. UI/control principals remain denied from Store.
- [ ] Extract the existing custom-route bearer/Host/body-boundary logic from `project_runtime.py` into `control_api/auth.py` without broadening any existing Project route.
- [ ] In `permission_profile.py`, construct the official SDK client only from canonical `AGENT_SERVER_URL` and `AGENT_SERVER_RUNTIME_TOKEN` loaded from trusted environment. Never derive the internal client URL from `request.base_url` or `Host`, and never forward the request's control Authorization as Store identity.
- [ ] Register only the three Frozen Contract routes in `app.py`. Keep the existing project runtime routes unchanged.
- [ ] Add a startup/lazy reconciliation path that opens admission only after one valid profile record is read or safely initialized. A corrupt/unavailable record keeps runs closed.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent/test_application_permission_profile.py tests/agent/test_application_admission.py tests/integration/test_permission_profile_restart.py tests/integration/test_phase0_security.py tests/integration/test_phase0_server_contracts.py
  ```

- [ ] Expected GREEN: P4.1/P4.2 server portion passes; every unauthorized route returns before a Store/service spy is called.
- [ ] Proposed commit checkpoint: `feat(agent): expose protected permission profile control routes`. Do not commit unless separately authorized.

### Task 6: Add a Distinct Tauri Control Credential and Stateless IPC Proxy

**Files:**

- Modify: `apps/desktop/src-tauri/src/agent_server/types.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/launcher.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/lifecycle.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/mod.rs`
- Create: `apps/desktop/src-tauri/src/permission_profile/mod.rs`
- Create: `apps/desktop/src-tauri/src/permission_profile/types.rs`
- Create: `apps/desktop/src-tauri/src/permission_profile/client.rs`
- Create: `apps/desktop/src-tauri/src/permission_profile/commands.rs`
- Modify: `apps/desktop/src-tauri/src/lib.rs`
- Modify: `apps/desktop/src-tauri/build.rs`
- Modify: `apps/desktop/src-tauri/capabilities/default.json`
- Create: `apps/desktop/src-tauri/tests/permission_profile_commands.rs`
- Modify: `apps/desktop/src-tauri/tests/minimal_ipc_surface.rs`
- Modify: `apps/desktop/src-tauri/tests/agent_server_commands.rs`

**Rust DTO boundary:**

```rust
#[derive(Clone, Copy, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum PermissionProfile {
    AskUser,
    AutoReview,
    FullAccess,
}

#[derive(Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ApplicationPermissionProfile {
    pub profile: PermissionProfile,
    pub revision: u64,
    pub schema_version: u64,
    pub updated_at: String,
}
```

- [ ] Write RED tests requiring UI, runtime and control tokens to be 64-character, pairwise distinct, redacted from `Debug`, absent from `AgentServerConnection` serialization and absent from terminal output.
- [ ] Add `AgentControlAccessToken` and `AgentServerControlConnection` as crate-private, non-serializable types. Generate all three tokens together and reject repeated RNG output.
- [ ] Add `AGENT_SERVER_CONTROL_TOKEN` to the exact child environment and `SENSITIVE_LOG_MARKERS`; update existing environment-count tests. Do not pass it to Next, WebView events or E2B.
- [ ] Expose one crate-private lifecycle accessor that returns the canonical ready loopback endpoint plus cloned control token. It must not start a second Agent process or cache profile data.
- [ ] Write RED client tests with a test-owned TCP listener for exact method/path/body/Authorization, no redirects, canonical `127.0.0.1`, five-second deadline, bounded response body and strict error mapping.
- [ ] Implement the stateless client and three commands. Each command obtains current control connection from `AgentServerLifecycleState`, sends one fixed request and returns a typed DTO/error.
- [ ] Register exactly `get_application_permission_profile`, `set_application_permission_profile`, `reset_application_permission_profile` in `lib.rs`, `build.rs` and `capabilities/default.json`.
- [ ] Extend `minimal_ipc_surface.rs` to assert the full app-owned command set and continue rejecting general filesystem, shell, process, HTTP, stop/restart/log commands. Debug-only `mcp-bridge:default` remains separately scoped.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\desktop\src-tauri
  cargo fmt --check
  cargo clippy --all-targets -- -D warnings
  cargo test permission_profile
  cargo test --test permission_profile_commands
  cargo test --test minimal_ipc_surface
  cargo check
  ```

- [ ] Expected GREEN: P4.3 Tauri portion passes; no secret appears in JSON/debug/log assertions.
- [ ] Proposed commit checkpoint: `feat(tauri): proxy application permission profile`. Do not commit unless separately authorized.

### Task 7: Add the Frontend Authority Mirror and Global Composer Selector

**Files:**

- Create: `apps/desktop/src/lib/agent-server/permission-profile-contract.ts`
- Create: `apps/desktop/src/lib/agent-server/permission-profile-client.ts`
- Create: `apps/desktop/src/lib/agent-server/__tests__/permission-profile-contract.test.ts`
- Create: `apps/desktop/src/lib/agent-server/__tests__/permission-profile-client.test.ts`
- Create: `apps/desktop/src/hooks/use-application-permission-profile.ts`
- Create: `apps/desktop/src/hooks/__tests__/use-application-permission-profile.test.tsx`
- Create: `apps/desktop/src/components/chat/permission-profile-selector.tsx`
- Create: `apps/desktop/src/components/chat/__tests__/permission-profile-selector.test.tsx`
- Modify: `apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx`
- Modify: `apps/desktop/src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx`
- Modify: `apps/desktop/src/components/MyAssistant.tsx`
- Modify: `apps/desktop/src/components/__tests__/MyAssistant.test.tsx`
- Modify: `apps/desktop/src/lib/projects/project-send-gate.ts`
- Modify: `apps/desktop/src/lib/projects/__tests__/project-send-gate.test.ts`

**Frontend state contract:**

```typescript
type ApplicationPermissionProfileState =
  | { readonly phase: "loading" }
  | { readonly phase: "ready"; readonly record: ApplicationPermissionProfile }
  | {
      readonly phase: "updating";
      readonly record: ApplicationPermissionProfile;
    }
  | {
      readonly phase: "unavailable";
      readonly record: ApplicationPermissionProfile | null;
      readonly error: PermissionProfileClientError;
    };
```

- [ ] Write RED parser tests for exact keys, strict profile values, positive revision/schema version, valid timestamp and rejection of malformed/extra data.
- [ ] Write RED client-selection tests proving Tauri calls only the three exact commands and normal browser development returns `browserDevelopmentUnavailable`; do not add a browser HTTP/profile fixture that pretends persistence.
- [ ] Write RED hook tests for initial loading without a fake Ask flash, authoritative fetch, single in-flight update, revision conflict refresh, reset, error preservation and unmount safety.
- [ ] Add one provider under `ReadyAssistantRuntime` in `MyAssistant.tsx`. Every Thread reads that same provider instance; no thread id participates in its key and no localStorage is used.
- [ ] Add a generic `ComposerActionBarLeading?: ComponentType` slot to `ThreadComponents`, render it immediately before the model selector, and test it in empty and non-empty Threads. `thread.aui.tsx` must not import permission/profile code.
- [ ] Implement `PermissionProfileSelector` as a controlled product component under `components/chat/`. Show the exact Chinese labels and descriptions from the Spec:
  - 请求批准 — 在 E2B 离线隔离环境内工作；风险动作询问你
  - 帮我批准 — 相同离线 E2B 与 Workspace 边界；由独立 reviewer 审查可委托动作
  - 完全访问权限 — 在 E2B 和已连接工具范围内自动执行；不代表整个 Windows 主机
- [ ] Keep `full_access` visible but disabled with `aria-disabled=true` and the additional explanation `需要 Phase 5 在线沙箱代际切换后启用`. Do not create or show a warning dialog in this phase.
- [ ] Loading/unavailable selectors are non-interactive and have an accessible reason. If an unexpected authoritative `full_access` record is read, preserve its high-risk visual and disable Send rather than silently showing Ask.
- [ ] Extend Send composition so profile loading/unavailable/unusable state fails closed before the existing Project readiness reason. Keep the Project picker/footer condition unchanged.
- [ ] Assert `setRunConfig` still contains only `model` and `reasoning_effort`. Profile, revision, path, grant, action and sandbox fields must be absent.
- [ ] Confirm source still contains exactly one `useStreamRuntime` and one `AssistantRuntimeProvider` owner.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\desktop
  pnpm test -- --runInBand src/lib/agent-server/__tests__/permission-profile-contract.test.ts src/lib/agent-server/__tests__/permission-profile-client.test.ts src/hooks/__tests__/use-application-permission-profile.test.tsx src/components/chat/__tests__/permission-profile-selector.test.tsx src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx src/components/__tests__/MyAssistant.test.tsx src/lib/projects/__tests__/project-send-gate.test.ts
  pnpm run typecheck
  ```

- [ ] Expected GREEN: P4.7 focused portion passes; switching/new Thread does not change the displayed global revision.
- [ ] Proposed commit checkpoint: `feat(desktop): add global Ask Auto permission selector`. Do not commit unless separately authorized.

### Task 8: Freeze Profile Before Workspace/E2B Admission

**Files:**

- Create: `apps/backend/agent-server/app/agent/run_context.py`
- Modify: `apps/backend/agent-server/app/agent/agent.py`
- Modify: `apps/backend/agent-server/app/agent/composition.py`
- Modify: `apps/backend/agent-server/app/project_runtime/session.py`
- Modify: `apps/backend/agent-server/tests/agent/test_graph_factory_access_context.py`
- Create: `apps/backend/agent-server/tests/agent/test_effective_run_context.py`
- Modify: `apps/backend/agent-server/tests/integration/test_project_bound_run.py`

- [ ] Write RED tests proving admission ticket creation occurs before API lease acquisition and before E2B create/connect. Use events/barriers, not sleeps.
- [ ] Add strict `EffectiveRunContext` with the Frozen Contract fields and a storage representation containing no sandbox id, canonical host path or credential.
- [ ] Refactor `open_project_execution` to resolve identities, get/initialize the global profile, register an admission ticket, then resolve Project and open the Phase 3 session. Release the ticket in `finally` after the graph factory context exits.
- [ ] Build the effective context only after lease/snapshot/generation are known, using the ticket's frozen profile/revision. Pass it explicitly through `build_agent_graph`; do not place it in public runtime context.
- [ ] Reject a Phase 4 `full_access` ticket before `acquire_workspace_run_lease` with `PERMISSION_PROFILE_UNAVAILABLE`. Assert API lease and E2B create spies remain zero.
- [ ] Preserve side-effect-free assistant/schema/thread read/update factory contexts. They return the same topology/state schema without initializing a profile or registering admission.
- [ ] Add cancellation/error tests proving tickets always release and existing Phase 3 session cleanup remains authoritative.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent/test_effective_run_context.py tests/agent/test_graph_factory_access_context.py tests/agent/test_project_runtime_session.py tests/integration/test_project_bound_run.py tests/integration/test_phase3_graph_factory_contract.py
  ```

- [ ] Expected GREEN: a new run cannot observe one revision and create resources under another; non-execution access creates zero profile/lease/provider side effects.
- [ ] Proposed commit checkpoint: `feat(agent): freeze permission profile before Project execution`. Do not commit unless separately authorized.

### Task 9: Normalize Every Model-Visible Action

**Files:**

- Rewrite: `apps/backend/agent-server/app/agent/params/middleware/approval/types.py`
- Create: `apps/backend/agent-server/app/agent/params/middleware/approval/normalizer.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/runtime/mcp.py`
- Rewrite: `apps/backend/agent-server/tests/agent/test_approval_types.py`
- Create: `apps/backend/agent-server/tests/agent/test_approval_action_normalizer.py`
- Modify: `apps/backend/agent-server/tests/agent/test_runtime_mcp_middleware.py`

**Canonical helper:**

```python
def canonical_hash(value: Mapping[str, object]) -> str:
    payload = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
```

- [ ] Write RED table tests for every built-in name and every locked argument schema, including extra/missing/wrong-type args.
- [ ] Test POSIX path normalization for exact roots, repeated separators, `.`, `..`, backslash, NUL, relative path, case, `/workspace2`, `/skills/`, `/memories/` and UTF-8. Reject rather than repair ambiguous input.
- [ ] Test that write/edit hashes change when any content, replacement, `replace_all`, path or tool-call argument changes, while stored/safe payloads contain no raw content.
- [ ] Test execute byte identity: whitespace, quoting, timeout and shell operators all change the hash. Assert only the six exact read-only strings match the allowlist.
- [ ] Extend MCP registry entries with `annotation_revision = sha256(canonical validated annotations)`. Test connector/native name, args or annotation change invalidates identity; adapter name alone never authenticates a tool.
- [ ] Implement a pure `ActionNormalizer` with explicit handlers per known tool. It may inspect the trusted runtime MCP registry and locked tool schema; it must not call a model, filesystem, shell, E2B or Provider.
- [ ] Unknown/unregistered tools return a typed normalization failure consumed as hard deny. Do not fall through to the handler.
- [ ] Keep `ToolIdentity` in one module and remove any approval/runtime circular import introduced by the old implementation.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent/test_approval_types.py tests/agent/test_approval_action_normalizer.py tests/agent/test_runtime_mcp_middleware.py
  ```

- [ ] Expected GREEN: P4.4 normalizer portion passes; raw secret/content sentinel count in serialized action/audit fixtures is zero.
- [ ] Proposed commit checkpoint: `feat(agent): normalize action identities for permission policy`. Do not commit unless separately authorized.

### Task 10: Replace the Policy and Implement Exact Thread Grants

**Files:**

- Rewrite: `apps/backend/agent-server/app/agent/params/middleware/approval/policy.py`
- Create: `apps/backend/agent-server/app/agent/params/middleware/approval/grants.py`
- Rewrite: `apps/backend/agent-server/tests/agent/test_approval_policy.py`
- Create: `apps/backend/agent-server/tests/agent/test_approval_grants.py`

**Interfaces:**

```python
PolicyRouteKind = Literal["allow", "human", "review", "deny"]

@dataclass(frozen=True, slots=True)
class PermissionPolicyDecision:
    route: PolicyRouteKind
    reason_code: str
    grant_descriptor: GrantDescriptor | None

class PermissionPolicy:
    def evaluate(
        self,
        *,
        profile: PermissionProfile,
        action: NormalizedAction,
        effective: EffectiveRunContext,
        matching_grant: ThreadApprovalGrant | None,
    ) -> PermissionPolicyDecision: ...
```

- [ ] Write one table containing every row of the Frozen Policy Matrix for all three profiles, plus hard-deny precedence over profile and grant.
- [ ] Add tests for `NETWORK_REQUIRES_FULL_ACCESS`, control action denial, unavailable MCP, changed annotations and unnormalizable action. These outcomes must never become human/reviewer routes.
- [ ] Implement a small versioned policy object. Do not read Store, checkpoint, UI state or environment inside the pure evaluator.
- [ ] Write strict descriptor type tests for `exact_action`, `file_operation_scope`, `mcp_tool_scope`; reject extra keys, unsupported operation, non-normalized subtree and client/model-supplied hashes.
- [ ] Implement server-only descriptor factories. `execute` always produces `exact_action`; a MCP/file scope is issued only when a fixed policy function explicitly marks that exact action grantable.
- [ ] Test grant match against every binding dimension independently: Thread, Project, binding version, sandbox generation, profile revision, policy schema, descriptor and revoked state.
- [ ] Test command prefix, glob, regex, substring, whitespace-equivalent and natural-language-similar attempts all fail to match.
- [ ] Treat archive/delete as non-runnable at auth and policy boundaries; the historical grant may remain in a checkpoint but is never active for a run.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent/test_approval_policy.py tests/agent/test_approval_grants.py tests/agent/test_approval_action_normalizer.py
  ```

- [ ] Expected GREEN: P4.4 policy/grant portion passes; full-access unit cases skip ordinary review but cannot bypass any hard deny.
- [ ] Proposed commit checkpoint: `feat(agent): add profile policy and exact Thread grants`. Do not commit unless separately authorized.

### Task 11: Replace the Reviewer with Explicit Non-Fallback Outcomes

**Files:**

- Rewrite: `apps/backend/agent-server/app/agent/params/middleware/approval/reviewer.py`
- Retain after audit: `apps/backend/agent-server/app/agent/params/middleware/approval/redaction.py`
- Rewrite: `apps/backend/agent-server/tests/agent/test_approval_reviewer.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_redaction.py`
- Create: `apps/backend/agent-server/tests/live/test_permission_reviewer.py`
- Modify: `apps/backend/agent-server/pyproject.toml`

**Outcome contract:**

```python
ReviewStatus = Literal[
    "reviewing", "approved", "denied", "timed_out", "failed", "aborted"
]

@dataclass(frozen=True, slots=True)
class ReviewOutcome:
    attempt_id: UUID
    action_identity: ActionIdentity
    status: ReviewStatus
    risk_codes: tuple[str, ...]
    safe_reason: str
```

- [ ] Write RED tests for approved, denied, timeout, transport error, malformed structured output, cancellation and late result after abort. Every non-approved outcome has zero tool calls.
- [ ] Remove reviewer decision `ask` and `REVIEW_FAILURE -> human`. A failure/timeout is a terminal non-execution outcome for that attempt; only an explicit new retry method can create a new attempt id.
- [ ] Replace the RFEM-specific prompt with a concise OpenDesign action reviewer prompt. It receives retained user intent, safe Project display, normalized safe action, risk annotations and original attempt id for explicit retry.
- [ ] Keep credentials, raw environment, canonical host path, E2B id/key, model key, Provider token, hidden reasoning and unrelated file content out of reviewer input. Hash full write/edit bodies; include raw command only in the ephemeral reviewer request after redaction, never in persisted audit.
- [ ] Enforce bounded concurrency 4 and an application deadline with `asyncio.timeout`; do not rely only on provider timeout/retry settings. Cancellation wins over a late approved result.
- [ ] Keep reviewer as a structured model call with no tools, E2B, MCP or api-server client.
- [ ] Add marker `live_permission_reviewer` guarded by `RUN_PERMISSION_REVIEWER_LIVE_TESTS=1` and the existing model credential. The live test sends one fixed synthetic action, requires a schema-valid terminal approved/denied result, logs no prompt/credential and performs no tool call.
- [ ] Run deterministic tests:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent/test_approval_reviewer.py tests/agent/test_approval_redaction.py
  ```

- [ ] Expected GREEN: P4.4 reviewer portion passes; denied/failure/timeout never create a human interrupt.
- [ ] Proposed commit checkpoint: `feat(agent): make automatic review fail closed`. Do not commit unless separately authorized.

### Task 12: Claim Side-Effect Attempts and Gate the Real Handler

**Files:**

- Create: `apps/backend/agent-server/app/agent/params/middleware/approval/audit.py`
- Create: `apps/backend/agent-server/app/agent/params/middleware/approval/gate.py`
- Create: `apps/backend/agent-server/tests/agent/test_approval_gate.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_redaction.py`

**Execution attempt contract:**

```text
ExecutionAttempt
  schema_version: 1
  attempt_key: sha256(ActionIdentity canonical JSON)
  identity: hash/UUID fields only
  permit_id: UUID
  state: claimed | completed | unknown
  claimed_at: UTC datetime
  completed_at: UTC datetime | null
  result_status: succeeded | tool_error | null
```

- [ ] Write RED tests for missing/stale/tampered permit, changed normalized action, changed registry annotation, duplicate permit, Store claim failure, handler success, known ToolMessage error, handler exception, completion-write failure and restart with a prior claim.
- [ ] Implement a Store-backed attempt repository under `("approval", "execution-attempts", thread_id)`, keyed by the action identity hash. Use a process-local per-key lock around read/put and state clearly that this is the accepted single-worker boundary.
- [ ] Write `claimed` before invoking any file write/edit, execute or MCP handler. If that write is not confirmed, call count remains zero.
- [ ] Treat an existing `claimed`/`unknown` as `EXECUTION_RESULT_UNKNOWN`; never invoke the handler again. A crash after claim but before handler may conservatively report unknown even if no external effect occurred.
- [ ] For a returned `ToolMessage`, record completed with `succeeded` or `tool_error`; do not reinterpret tool error as permission denial. If completion persistence fails after dispatch, raise/return `EXECUTION_RESULT_UNKNOWN` and let Project session cleanup prevent local apply.
- [ ] Read-only actions may execute without a durable attempt claim, but still require exact identity and permit. Any automatic retry stays inside the gate and is limited to the explicit read-only tool set in Task 14.
- [ ] Implement an injectable `AuditRecorder` that emits only UUIDs, hashes, profile/policy revisions, route/outcome/status and sanitized reason code. Tests scan for raw command, file content, path outside `/workspace`, token and secret sentinels.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent/test_approval_gate.py tests/agent/test_approval_redaction.py tests/agent/test_approval_action_normalizer.py
  ```

- [ ] Expected GREEN: P4.4 gate portion passes; every failure before claim/permit confirmation has handler count zero, and ambiguous post-claim paths never retry.
- [ ] Proposed commit checkpoint: `feat(agent): gate handlers with durable action claims`. Do not commit unless separately authorized.

### Task 13: Rebuild Approval Middleware Around Durable Checkpoint Barriers

**Files:**

- Rewrite: `apps/backend/agent-server/app/agent/params/middleware/approval/state.py`
- Rewrite: `apps/backend/agent-server/app/agent/params/middleware/approval/hitl.py`
- Rewrite: `apps/backend/agent-server/app/agent/params/middleware/approval/middleware.py`
- Rewrite: `apps/backend/agent-server/app/agent/params/middleware/approval/factory.py`
- Rewrite: `apps/backend/agent-server/tests/agent/test_approval_middleware.py`
- Rewrite: `apps/backend/agent-server/tests/agent/test_approval_hitl.py`
- Rewrite: `apps/backend/agent-server/tests/agent/test_approval_hitl_integration.py`
- Modify: `apps/backend/agent-server/tests/agent/test_official_approval_compatibility.py`

**Checkpoint state:**

```python
class ApprovalMiddlewareState(AgentState):
    effective_run_context: NotRequired[dict[str, object]]
    pending_permission_actions: NotRequired[list[dict[str, object]]]
    permission_evaluations: NotRequired[list[dict[str, object]]]
    execution_permits: NotRequired[list[dict[str, object]]]
    thread_approval_grants: NotRequired[list[dict[str, object]]]
    review_attempts: NotRequired[list[dict[str, object]]]
```

- [ ] Write RED full-loop tests with a fake model and real `create_deep_agent` middleware ordering for baseline allow, hard deny, Ask interrupt, Auto approved/denied/failed/timed-out and full-access pure-policy construction.
- [ ] Build all evaluations after the model returns tool calls. Normalize every call; if any call lacks a unique id/name or normalization fails, create a hard-deny evaluation rather than ignoring it.
- [ ] For baseline/reviewer approvals, return an `ExtendedModelResponse(Command(update=...))` containing exact permits. The next LangGraph tool step must observe the checkpointed permits before calling the gate.
- [ ] For human routes, use an application `AgentMiddleware` plus official `langgraph.types.interrupt` with the Frozen payload. Keep a characterization test against `HumanInTheLoopMiddleware`/official approve-reject ordering; do not subclass or import its private helpers.
- [ ] Validate returned `deny | once | thread` against the server-held pending actions. Convert to internal official approve/reject semantics; never accept `edit`, `respond`, descriptor, hash, state update or `goto` from the client.
- [ ] For `thread`, idempotently append the server-held `ThreadApprovalGrant` using `source_interrupt_id + descriptor_hash`, then issue the current action's once permit in the same returned state update. The actual handler remains a separate graph step.
- [ ] Preserve `thread_approval_grants` across later user tasks and restarts; replace only current-batch pending/evaluation/permit state. Re-read current global revision before matching a grant.
- [ ] In `awrap_tool_call`, normalize again from the actual request and refreshed MCP registry, find exactly one matching permit, then call `ExecutionGate`. Unknown tools never fall through.
- [ ] Add sync and async failing-checkpointer tests. When the grant/permit checkpoint write fails, side-effect call count must remain zero.
- [ ] Add ordered multi-action tests: responses align one-to-one, a denied action never runs, permits cannot swap order/tool ids, and parallel tool calls cannot consume each other's permit.
- [ ] Add duplicate/stale resume tests and restart-pending tests using the real Agent Server fixture and persistent checkpointer. External side-effect count remains at most one.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent/test_approval_middleware.py tests/agent/test_approval_hitl.py tests/agent/test_approval_hitl_integration.py tests/agent/test_official_approval_compatibility.py
  ```

- [ ] Expected GREEN: P4.5 unit portion passes; no legacy mode/grant field participates in any decision.
- [ ] Proposed commit checkpoint: `feat(agent): persist approval decisions before tool execution`. Do not commit unless separately authorized.

### Task 14: Cut the Production Graph Over and Resume the Exact Interrupted E2B Session

**Files:**

- Modify: `apps/backend/agent-server/app/agent/agent.py`
- Modify: `apps/backend/agent-server/app/agent/composition.py`
- Modify: `apps/backend/agent-server/app/agent/params/assembly.py`
- Modify: `apps/backend/agent-server/app/agent/params/coverage.py`
- Modify: `apps/backend/agent-server/app/agent/params/README.md`
- Modify: `apps/backend/agent-server/app/agent/params/context_schema/schema.py`
- Modify: `apps/backend/agent-server/app/agent/params/context_schema/types.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/factory.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/retry.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/runtime/mcp.py`
- Modify: `apps/backend/agent-server/app/project_runtime/thread_client.py`
- Modify: `apps/backend/agent-server/app/project_runtime/session.py`
- Modify: `apps/backend/agent-server/app/security/auth.py`
- Delete after cutover: `apps/backend/agent-server/app/agent/params/middleware/approval/store_repository.py`
- Create: `apps/backend/agent-server/scripts/migrate_permission_profile.py`
- Create: `apps/backend/agent-server/tests/integration/test_approval_execution_flow.py`
- Modify: all existing `apps/backend/agent-server/tests/agent/test_approval_*.py` whose assertions encode legacy behavior
- Modify: `apps/backend/agent-server/tests/agent/test_params.py`
- Modify: `apps/backend/agent-server/tests/agent/test_params_package_boundaries.py`

- [ ] Write RED production-composition tests proving `ApprovalPolicyMiddleware` exists for Project execution even when runtime MCP is disabled, and every exposed tool name reaches its wrapper/gate exactly once.
- [ ] Make Project and non-execution graph factory calls return the same topology/state schema. Introspection uses no runtime MCP, lease, E2B or profile resource; production Project execution also keeps MCP disabled in Phase 4.
- [ ] Remove `approval_mode` from `AgentRuntimeContext`, its type alias and every factory/test input. Preserve model, reasoning, web-search and time-zone fields only.
- [ ] Reorder middleware so runtime MCP identity override, when enabled in isolated tests/future composition, is outside the approval gate; the approval gate is outside tool retry. Configure automatic tool retry only for `ls`, `read_file`, `glob`, `grep`; never retry write/edit/execute/MCP after an ambiguous transport error.
- [ ] Extend the internal Thread client with a bounded state read used only to classify a pending OpenDesign approval interrupt. Do not expose general state update/fork/replay.
- [ ] On a valid approval resume:
  1. read the persisted `EffectiveRunContext` and pending interrupt;
  2. verify HTTP-boundary-claimed interrupt id and exact action batch;
  3. locate the one interrupted API lease/snapshot and exact Store sandbox record;
  4. call `ProjectExecutionSession.reconnect` for that generation;
  5. retain the original logical run id/profile/revision/network mode;
  6. run the checkpoint resume; and
  7. finish/apply or abort/kill through the existing Phase 3 owner.
- [ ] A normal message while approval is pending, a resume without one pending approval, multiple pending candidates, changed binding/profile network posture, expired/killed generation or mismatched lease/snapshot returns a safe error and creates no generation.
- [ ] Add the production ASGI resume guard based on the Phase 0B proof. It validates both current `/commands input.respond` and supported legacy run resume shapes, serializes duplicate responses per Thread, and rejects stale ids before graph execution. Keep a bounded lock/claim cache and rely on persisted pending state across restart.
- [ ] Add integration tests with persistent Agent Server state and fake Project/E2B/provider ports for Ask deny/once/thread, Auto all outcomes, grant reuse, every invalidation dimension, duplicate response, server restart pending/completed and `EXECUTION_RESULT_UNKNOWN`.
- [ ] Add isolated MCP registry integration tests proving read-only allow and mutating review/deny paths call Provider validation/handler only after the same gate. Keep the actual Project graph's MCP tool count at zero and document that this is policy readiness, not production MCP execution.
- [ ] Implement `migrate_permission_profile.py` with dry-run default and explicit `--apply`. It reads old settings through official SDK, records a redacted backup/report, initializes the new profile to `ask_user` for every old `manual | auto | skip | invalid | missing` value, migrates no tool-wide policy/grant and deletes no historical Thread/message/checkpoint.
- [ ] Cut runtime imports to the new modules once tests are green, then delete the old Store repository. Historical Store namespaces may remain inert; runtime code cannot read them.
- [ ] Run static retirement checks. Outside the migration script and historical docs/tests, production `app/**` must have zero matches:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  rg -n "approval_mode|task_approval_mode|active_run_approval_mode|task_approval_grants|auto_degraded|ApprovalStoreRepository" app
  rg -n 'Literal\["manual", "auto", "skip"\]|default_mode|always_allow' app
  rg -n "LocalShellBackend|langgraph_api|langgraph\.config\.get_store" app
  ```

- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent/test_params.py tests/agent/test_params_package_boundaries.py tests/agent/test_graph_factory_access_context.py tests/integration/test_permission_profile_restart.py tests/integration/test_approval_execution_flow.py tests/integration/test_project_bound_run.py
  ```

- [ ] Expected GREEN: P4.3/P4.5/P4.6 deterministic integration passes; built-in write/edit/execute cannot bypass the new gate.
- [ ] Proposed commit checkpoint: `refactor(agent): cut over to action-bound permission engine`. Do not commit unless separately authorized.

### Task 15: Run Live/Product Gates and Record Only Proven Current Status

**Files:**

- Create: `apps/desktop/tests/e2e/permission-profile-phase4-tauri-checklist.md`
- Modify after every gate passes: `docs/status.md`
- Modify after every gate passes: `docs/architecture/overview.md`
- Modify after every gate passes: `apps/backend/agent-server/docs/architecture.md`
- Modify after every gate passes: `apps/desktop/docs/architecture.md`
- Modify after every gate passes: `apps/desktop/docs/frontend-engineering.md`
- Modify after every gate passes: `docs/development/testing.md`
- Modify after every gate passes: `docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md`
- Modify: this plan's Planning Status / execution outcome section

- [ ] Run all deterministic Agent tests before any billable provider call:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
  uv run python -m pytest -q
  ```

- [ ] Run api-server regression only against a disposable PostgreSQL database/container explicitly rejected if it equals the operator's production database:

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

- [ ] Run all Desktop checks:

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
  ```

- [ ] Inspect `apps/desktop/out` and built Rust artifacts for forbidden fixture URLs/tokens, control token names in serialized payloads, profile localStorage keys, `approval_mode`, `manual` and `skip`. Environment variable names may exist only in trusted Tauri/Agent source; values must never appear.
- [ ] Run the opt-in real reviewer gate with the already configured credential without echoing it:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  $env:RUN_PERMISSION_REVIEWER_LIVE_TESTS = "1"
  uv run python -m pytest -q -m live_permission_reviewer tests/live/test_permission_reviewer.py
  Remove-Item Env:RUN_PERMISSION_REVIEWER_LIVE_TESTS
  ```

- [ ] Run the opt-in real offline E2B permission gate. Use only marked fixture content, keep `allow_internet_access=False`, inject no model/API/MCP/Provider secret, and clean every owned sandbox in `finally`:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  $env:RUN_E2B_LIVE_TESTS = "1"
  uv run python -m pytest -q -m live_e2b tests/live/test_e2b_permission_gate.py tests/live/test_e2b_project_execution.py
  Remove-Item Env:RUN_E2B_LIVE_TESTS
  ```

- [ ] The real E2B cases must prove: baseline file write runs once; Ask risky execute has zero effects before response and one effect after `once`; duplicate response has no second effect; Auto fake-approved action runs once; denied/failed/timeout runs zero; every generation remains offline and is killed/verified absent at exit.
- [ ] Start normal `pnpm run tauri dev` with test-owned Agent/API processes, a separately named disposable PostgreSQL database, app-local private data dir, real model credential and real offline E2B. Do not point any test command at the user's production database.
- [ ] Use Tauri MCP for the WebView except a native picker step if required. Record:
  1. no Ask flash before the first authoritative profile read;
  2. Ask is revision 1 on first initialization;
  3. every new/active Thread shows the same record;
  4. switch to Auto increments revision once and survives complete app restart;
  5. stale parallel selector update refreshes instead of overwriting;
  6. Full Access is visible, disabled and cannot be forged through IPC/HTTP;
  7. a bounded ordinary `/workspace` edit succeeds through offline E2B;
  8. an Auto review produces a valid terminal outcome and obeys zero/one handler cardinality;
  9. reset returns Ask at the next revision;
  10. no approval card is displayed or claimed; and
  11. shutdown leaves zero test-owned E2B/process/private-blob residue.
- [ ] If a real Ask risky action is exercised, verify the backend pending interrupt and retained exact generation through safe test inspection, then cancel/cleanup it. Do not claim an in-product approval action until Phase 6.
- [ ] Record date/time, branch/HEAD/dirty baseline, exact commands/results, locked versions, anonymous test IDs/hashes, profile revisions, reviewer terminal status, Tauri accessibility observations and cleanup. Never record credentials, canonical production paths, sandbox ids, raw commands containing user data or hidden reasoning.
- [ ] Only after P4.8-P4.10 pass, update current docs with deliberately narrow status:
  - application-global profile persistence, Ask/Auto selector and server policy/gate are connected;
  - backend human interrupt and Thread grant are verified but Approval Card/user resume remains missing until Phase 6;
  - Full Access transition/online generation remains missing until Phase 5;
  - MCP policy normalization is deterministic but MCP/RFEM production execution remains missing;
  - api-server and Phase 3 offline execution ownership did not change.
- [ ] Append the actual Phase 4 execution record to the accepted Spec and this plan. Do not rewrite planned checkboxes as evidence; list actual command outputs and limitations.
- [ ] Run graph and documentation maintenance:

  ```powershell
  cd D:\AI\Opendesign
  graphify update .
  pwsh -NoProfile -File scripts/tests/check-docs.ps1
  pwsh -NoProfile -File scripts/check-docs.ps1
  git diff --check
  git status --short
  ```

- [ ] Report every command with actual exit/result. A skipped live test, unavailable real reviewer, missing Tauri MCP evidence, incomplete cleanup or known regression remains an open gate and prevents a connected/completed claim.
- [ ] Proposed commit checkpoint: `docs(status): record verified Phase 4 permission gate`. Do not commit unless separately authorized.

---

## Phase 4 Completion Criteria

Phase 4 is complete only when all statements below have fresh evidence:

- [ ] The authoritative profile is one strict Agent Server Store record, initializes/resets to Ask, uses revision compare and survives restart.
- [ ] UI, Thread metadata, run input/config/context, checkpoint update and model/tool content cannot override the global profile or forge a grant/permit.
- [ ] Graph admission freezes profile/revision before any lease or E2B resource and always releases its ticket.
- [ ] Production transitions support Ask/Auto only; Full Access is visible but disabled and forged transitions create no Store/lease/sandbox change.
- [ ] Every tool exposed by the Project graph is normalized and passes hard deny, policy, a checkpointed permit and the immediate execution gate.
- [ ] Ordinary workspace read/write/edit remain within offline E2B and current Project snapshot/changeset boundaries.
- [ ] Only the exact six-command read-only allowlist bypasses review; every other execute action follows Ask/Auto policy without shell-prefix or similarity grants.
- [ ] Automatic review has explicit approved/denied/failed/timed-out/aborted behavior; every non-approved outcome executes zero times and never silently becomes human approval.
- [ ] Ask produces a durable backend interrupt; deny/once/thread mapping, ordered batch response and restart behavior pass even though the product Approval Card is still absent.
- [ ] `thread` persists the server-issued descriptor before execution; a failed checkpoint performs zero handler calls.
- [ ] Thread grants match only the exact Thread/Project/binding/generation/profile/policy/descriptor context and every invalidation dimension is tested.
- [ ] Every side-effect attempt is durably claimed before handler; claim failure is zero execution and ambiguous replay is `EXECUTION_RESULT_UNKNOWN`, not an automatic retry.
- [ ] Tool retry is restricted to the fixed read-only built-ins and cannot wrap side-effecting write/edit/execute/MCP dispatch.
- [ ] Tauri owns no profile state, keeps a distinct control token private, and exposes only the three typed commands.
- [ ] All Composer selectors consume one application-global mirror; browser mode is unavailable, runConfig excludes profile, and there remains one assistant-ui runtime owner.
- [ ] Runtime MCP policy identity/annotation tests pass while the Project production graph continues to expose zero MCP tools.
- [ ] Old manual/auto/skip mode, task override, tool-wide grants, reviewer fallback and ApprovalStoreRepository are absent from production imports; migration initializes Ask and preserves historical Threads/messages/checkpoints.
- [ ] Deterministic owner suites, opt-in real reviewer, opt-in real offline E2B and real Tauri WebView gates all pass with zero owned residue.
- [ ] Current docs distinguish connected Phase 4 backend/Ask-Auto behavior from missing Phase 5 Full Access networking and Phase 6 approval presentation.

## Phase 4 execution outcome（2026-09-11）

Execution completed on branch `005-desktop-agent-product` without a worktree,
subagent, staging, commit, or deployment. The original dirty worktree was
preserved. This section is an execution record; the planned checkboxes above
remain the original plan rather than retrospective evidence.

- The deterministic Agent suite passed with `393 passed, 29 skipped`.
- The disposable PostgreSQL api-server suite passed with `111 passed, 2 skipped`;
  Ruff format/check, mypy (42 source files), and lock check also passed. All
  test-owned databases and roles were subsequently verified absent.
- Tauri fmt, Clippy, test (`33 passed, 1 ignored`) and check passed. Desktop
  typecheck, Jest (`48 suites / 199 tests`), lint, format, static build,
  standard Playwright (`15 passed`), browser-mode Playwright (`4 passed`), and
  approval compatibility (`6 passed`) passed.
- The billable structured reviewer live gate passed once (`1 passed in 7.41s`).
  The offline E2B permission and Project execution live gates passed together
  (`2 passed in 74.07s`) with fixture-owned sandbox cleanup.
- A real Tauri debug app used a disposable database and private test data dir.
  Its WebView/MCP path verified initial Ask, Ask→Auto, persistence across a
  complete desktop restart, Auto→Ask, safe stale conflict, and disabled Full
  Access. Tauri now launches the local Agent with `--no-reload` and allows five
  seconds for graceful persistence shutdown so local runtime persistence cannot
  self-trigger its source watcher. The test database, role, and temp data dir
  were verified removed. See the [Phase 4 checklist](../../../apps/desktop/tests/e2e/permission-profile-phase4-tauri-checklist.md).

The result is deliberately narrow: Ask/Auto policy/gate and selector control
are connected. Phase 5 online generation/Full Access transition and Phase 6
Approval Card/user resume remain excluded; MCP/RFEM production execution is
still not enabled.

## Phase 4 Exit / Phase 5 Entry

After every completion criterion is checked, Phase 5 may start from these locked facts:

- one global profile record and revision are authoritative;
- new-run admission and active/pending ticket accounting already exist;
- action policy, grants, permits, execution claims and safe audit are independent of E2B network mode;
- Ask/Auto runs are fixed offline and existing approval interrupts preserve their original generation;
- Full Access remains impossible to select or run in production.

Phase 5 must replace only the fail-closed Full Access transition port and disabled selector state after it implements quiesce, online generation creation, mismatch rejection, exit kill-confirm, crash recovery and live evidence. It must not weaken the execution gate, add host execution, mutate a running sandbox network in place or make an old interrupted action replay automatically.
