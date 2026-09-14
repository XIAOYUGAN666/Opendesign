# Project Approval Presentation and Durable Resume Phase 6 Implementation Plan

> **For Codex:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to execute this plan task-by-task in the current session and current branch. The user explicitly requires no subagents and no worktree. Do not stage, commit, merge, push, reset, clean, or discard work unless separately authorized; every task retains a proposed commit checkpoint only as a review boundary.

**Goal:** 在 Phase 4 的 Agent-owned action policy/interrupt/permit/grant 与 Phase 5 的 profile-bound E2B generation lifecycle 之上，接通可供用户实际操作的 Approval Card 和 durable resume：只有当前 Thread 的服务端 `approval_required` interrupt 可以替换 Composer；Frontend 只提交 `deny | once | thread` option，Agent Server 重新核对真实 interrupt、冻结的 action/run/Project/generation 身份并精确重连原离线 E2B session，随后在 checkpointed decision/grant/permit 写入成功后才进入既有 ExecutionGate。Phase 6 完成后，拒绝保持零工具执行，允许一次最多执行当前 action 一次，“在本对话中允许”只保存服务端签发的精确 Thread grant；重复、迟到、乱序或伪造 response 均不能生成新 generation、扩大授权或重复副作用。

**Architecture:** Agent Server 继续是 pending interrupt、safe presentation、response validation、EffectiveRunContext、ThreadApprovalGrant、permit、execution-attempt claim 和 Project session reconnect 的唯一 owner。一个严格的内部 Thread-state reader 同时服务于 auth-first HTTP resume boundary 与 graph factory：边界在 graph 收到 response 前核对当前 pending interrupt 并线性化同进程重复提交；factory 在任何 snapshot/create/seed 之前判断这是 approval resume，并只在 Thread binding、frozen context、interrupted lease、sandbox mapping、generation、network mode 与 profile posture 全部匹配时调用现有 `ProjectExecutionSession.reconnect`。Desktop Frontend 继续只使用现有 `useStreamRuntime`，以 assistant-ui LangChain interrupt hooks 读取当前 Thread 状态，使用官方 registry Approval Card 的 props adapter 替换 Viewport Footer 的交互区；不引入第二 runtime、approval store、直接 fetch、Tauri IPC 或 AI SDK approval runtime。

**Tech Stack:** Python 3.12.10；deepagents 0.6.12、LangChain 1.4.0、langchain-core 1.6.2、LangGraph 1.2.11、LangGraph CLI 0.4.31、LangGraph API 0.14.0、LangGraph SDK 0.4.4、langchain-e2b 0.0.6、e2b 2.46.4；Next.js 16、React 19、TypeScript 6、assistant-ui React 0.15.17、assistant-ui React LangChain 0.0.28、`@langchain/react` 1.0.32、`@langchain/langgraph-sdk` 1.9.31；Jest、Testing Library、Playwright、pytest、real Tauri WebView/Tauri MCP/Computer。

**Spec:** [Project / Workspace / Sandbox / Approval Spec](../specs/2026-09-07-project-workspace-sandbox-approval-design.md)

**Inputs:**

- [Phase 0B compatibility closure](2026-09-09-project-workspace-sandbox-approval-phase-0b-compatibility-closure.md)
- [Phase 3 offline execution plan and execution record](2026-09-10-project-workspace-e2b-offline-execution-phase-3.md)
- [Phase 4 permission/approval gate plan and execution record](2026-09-11-project-permission-profile-approval-execution-gate-phase-4.md)
- [Phase 5 Full Access/online generation plan and execution record](2026-09-12-project-full-access-e2b-online-generation-phase-5.md)
- [Current implementation status](../../status.md)
- [Current architecture](../../architecture/overview.md)
- [Target architecture](../../architecture/target-architecture.md)
- [ADR 0010: bounded Workspace sync and offline E2B](../../architecture/adr/0010-use-bounded-workspace-sync-and-offline-e2b-runs.md)
- [ADR 0012: action-bound permits](../../architecture/adr/0012-gate-model-tools-with-action-bound-permits.md)
- [Agent Server architecture](../../../apps/backend/agent-server/docs/architecture.md)
- [Desktop architecture](../../../apps/desktop/docs/architecture.md)
- [Frontend engineering contract](../../../apps/desktop/docs/frontend-engineering.md)
- [Testing contract](../../development/testing.md)

**Official implementation references checked on 2026-09-12:**

- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangChain human-in-the-loop middleware](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)
- [assistant-ui LangChain runtime interrupts](https://www.assistant-ui.com/docs/runtimes/langchain#interrupts)
- [assistant-ui Approval Card registry element](https://www.assistant-ui.com/elements/approval-card)

## Planning Status

**Execution started on 2026-09-12.** This document remains a forward-looking
TDD checklist. Checkboxes and expected results are not evidence; only the
execution outcome section records commands actually run.

Phase 5 is the accepted entry baseline. Its current execution record reports:

- Agent Server full suite `422 passed, 30 skipped` plus real reviewer and offline/online E2B gates;
- disposable PostgreSQL api-server regression `111 passed, 2 skipped, 2 warnings` plus Ruff/mypy/lock checks;
- Tauri fmt/Clippy/test/check, Desktop typecheck/Jest/lint/build/standard/browser/approval compatibility gates;
- a real Tauri WebView path for Full warning/Cancel, online E2B Workspace+HTTPS, generation rotation, eager-kill, restart persistence and Full → Ask; and
- zero residue for the resources explicitly owned by that acceptance.

Those results establish the entry condition but do not prove Phase 6. At the planning baseline, source had these deliberate gaps (see the execution outcome for subsequent changes):

- `ApprovalPolicyMiddleware.aafter_model` publishes only `schemaVersion/toolCallId/toolName/reasonCode`, not the accepted safe display/action/option contract.
- `_human_response` accepts an unordered set of `toolCallId/decision`, does not carry the real LangGraph interrupt id, and clears pending state on invalid input.
- `thread` derives a synthetic hash as `source_interrupt_id` instead of binding the grant to the real pending interrupt.
- `PermissionPolicy` returns no server-held grant descriptor for a human decision, so the product cannot safely decide whether to expose `thread`.
- a denied action currently falls through to the generic missing-permit error rather than a checkpointed explicit user rejection result.
- `app/security/auth.py` revalidates Thread/Project/E2B ownership but production has no response-shape, stale-interrupt or concurrent-duplicate resume boundary.
- `open_project_execution` always admits a new transport run and calls `ProjectExecutionSession.open`, which would try to acquire/create instead of reconnecting the original interrupted offline lease/generation.
- `ProjectExecutionSession.reconnect` exists and validates important fields, but no production graph-factory path resolves its inputs from pending checkpoint state.
- Desktop has no `approval-card.tsx`, strict approval contract parser or `approval-presentation.tsx`; `thread.aui.tsx` always renders Composer controls.
- Phase 0B compatibility fixtures prove the locked public interrupt hooks and `respondAll`, but they are not production response validation, Project session reconnect or business/UI evidence.

Current planning baseline:

```text
branch: 005-desktop-agent-product
HEAD:   905dca38194f9343a8cb648034c4d61f3ff5bd6a
```

The worktree is intentionally dirty with Phase 5 and user-owned changes, including `apps/desktop/next-env.d.ts`. Phase 6 implementation must preserve every pre-existing tracked/untracked file and may edit an overlapping document only after reviewing its current diff. This plan grants no authority to stage, commit or clean anything. The ignored `apps/backend/agent-server/.env` may be passed directly to explicit live child processes later; it must not be opened, printed, copied into evidence, added to source, or used by default deterministic tests.

## Phase Boundary

### Included in Phase 6

- Strict schema-v1 `approval_required` interrupt projection with bounded safe display, action hash, reason, allowed options and optional safe grant descriptor digest/display.
- An exact response schema containing the real pending interrupt id and one `tool_call_id + option_id` decision per action in original order.
- Server-owned `deny | once | thread` mapping to reject/approve semantics without inventing new LangChain decision types.
- Checkpointed explicit denials, one-use permits and idempotent Thread grants before the tool step.
- Auth-first UI resume validation against current Thread state, including request bounds, stale/duplicate/late rejection and single-call multi-interrupt response.
- Exact reconnect of the checkpoint-owned offline Project lease/snapshot/E2B generation before graph resume.
- Safe continuation across Agent restart and Ask ↔ Auto same-offline revision changes without rewriting the frozen run context.
- The official assistant-ui Approval Card registry source, adapted through an OpenDesign `approval-presentation.tsx` product component.
- Full replacement of the Viewport Footer interaction area while a verified human interrupt is pending; transcript/scroll/thread navigation remain available.
- Single-action immediate choice, ordered multi-action selection, one `respondAll` for parallel interrupts, duplicate-submit lock and retryable transport failure state.
- Strict current-Thread hydration/switch behavior and fail-closed handling of malformed or unsupported interrupts.
- Deterministic unit/integration/browser tests, opt-in real offline E2B approval resume, and real Tauri WebView acceptance.
- Current status/architecture/testing documentation only after its corresponding gates actually pass.

### Explicitly excluded

- MCP/RFEM production tool enablement, Provider process lifecycle, Provider credentials, real engineering-software execution or MCP tool-specific Approval UI.
- Windows host shell/filesystem execution, LocalShellBackend, administrator/UAC, arbitrary process/HTTP/filesystem IPC or E2B fallback.
- New online approval retention. Full Access remains no-human-review and online generations remain eager-kill; a valid Phase 6 pending approval is `ask_user + offline` only.
- Recreating, reseeding, snapshotting or rotating an E2B generation in response to approval. Missing/mismatched retained state fails closed.
- Automatic replay after networking failure, result-unknown recovery or any retry inferred from command output.
- `edit`/argument mutation, free-form user response, apply-time Workspace approval, approval of ChangeSet conflicts or auto-review override.
- Permanent/global/session-wide “always allow”, shell prefix/glob/regex grants, model-created scopes or client-submitted grant rules.
- A second assistant runtime, custom wire client, private LangGraph API, AI SDK approval runtime, Redux/browser approval store or decision persistence in localStorage.
- Tauri approval commands, tokens, state caches or generic HTTP proxy. Resume continues over the authenticated LangGraph SDK/HTTP channel already owned by Frontend.
- api-server schema/migration/public API changes. Phase 6 consumes its existing internal unresolved-lease and snapshot contracts unchanged.
- Dependency upgrades. If the official registry source requires a dependency absent from the current lock, stop and review instead of broad upgrading.
- Multi-worker/distributed resume CAS. The accepted local product still has one Agent Server writer process; durable graph/gate state remains the crash boundary.
- Using the operator's normal database, unmarked E2B resources, user Workspace contents or secrets in automated/live validation.

## Required Architectural Decisions

1. **The interrupt is authority; the card is a projection.** UI renders only a strict `kind=approval_required, schema_version=1` value from the current Thread hooks. It cannot turn model text, a ToolMessage, auto-review status or malformed data into an approval opportunity.
2. **Response carries choice, not policy.** Frontend sends the real interrupt id plus ordered `tool_call_id/option_id`; it never sends action hash, descriptor, Project/profile/generation identity, permit, grant, state update, `goto` or executable rule.
3. **Every response is revalidated twice.** The auth-first HTTP boundary checks the current pending state before run creation; the resumed graph checks the same strict response against checkpointed pending actions before producing any state update.
4. **Invalid input preserves the barrier.** Malformed, stale, reordered, partial, duplicate or unsupported responses fail with a safe category and leave the original pending interrupt/zero permits intact. They are never converted into “empty pending”.
5. **One ordered batch is one decision barrier.** All actions in an interrupt must receive one decision in original order. Mixed deny/once/thread is allowed. Parallel interrupts must be submitted in one `respondAll` map covering every current approval interrupt exactly once.
6. **A denial is explicit durable state.** `deny` checkpoints a user-rejected evaluation; the corresponding tool wrapper returns a stable no-execution ToolMessage. Missing authorization remains a different `PERMISSION_REVIEW_REQUIRED` category.
7. **Thread scope is server-created.** `thread` appears only when policy stored a validated descriptor and the public payload carries its digest plus safe display. The server retrieves the real descriptor from checkpoint state and deduplicates by `(source_interrupt_id, descriptor_hash)` before issuing the current permit.
8. **Grant precedes side effect.** Decision, optional grant and current one-use permit are one server-owned graph update. With sync durability they checkpoint before the existing tool node; ExecutionGate still performs its durable action-identity claim before the handler.
9. **Crash semantics remain honest.** A crash before the decision checkpoint leaves the interrupt retryable. A crash after the gate claim never blindly dispatches again; the existing `EXECUTION_RESULT_UNKNOWN` path remains authoritative.
10. **Resume reconnects, never opens.** If pending approval exists, graph setup may call only exact state/binding/lease/mapping reads, E2B connect/is_running and `ProjectExecutionSession.reconnect`; it must make zero acquire/snapshot/create/seed calls.
11. **The frozen context wins for execution.** The new transport run id and current profile revision cannot replace `logical_run_id`, Project, snapshot, lease, generation, offline mode or original Ask revision stored in `EffectiveRunContext`.
12. **Current posture still gates admission.** The process obtains a current admission ticket to linearize against profile transitions. Resume is allowed after Ask ↔ Auto because both are offline, but execution continues with the old Ask context. Full/online, transition/recovery-closed admission or any posture ambiguity fails closed.
13. **Only exact retained offline state can resume.** Thread binding, Project, binding version, lease, snapshot, generation, sandbox record, offline mode, original profile revision and interrupted states must all match. A ChangeSet, online record, duplicate lease/mapping or missing remote returns a safe recovery/review category without cleanup or replacement.
14. **HTTP duplicate control is process-local; execution control is durable.** A bounded per-Thread lock/claim registry rejects simultaneous clicks while state is still pending. After process restart, current Thread state decides whether retry is legal; the durable permit/grant/ExecutionGate state prevents repeated effects.
15. **The generic Element stays generic.** `approval-card.tsx` contains reusable visual props only. `approval-presentation.tsx` owns OpenDesign option labels, strict payload mapping and LangChain hooks; `thread.aui.tsx` knows only a generic footer-interaction wrapper slot.
16. **Pending approval removes every send control.** Composer, follow-ups, attachment/dictation, Send/Stop, model selector and permission-profile selector are unmounted and absent from tab order. Transcript scrolling, viewport control and Thread/sidebar navigation stay usable.
17. **Submission is not execution success.** After a click the cards remain visible but locked with neutral “正在提交决定…” status until runtime state clears/replaces them. No local `running/done` state may imply the tool executed successfully.
18. **Thread hydration is the only UI source of truth.** Switching Threads immediately renders only the target Thread's interrupts. Local selection state is keyed by the current interrupt/action signature and discarded when that signature changes; it is never persisted.
19. **Unknown UI state fails closed.** Any malformed action, unsupported schema, missing interrupt id, partially hydrating parallel set or unknown interrupt kind hides Composer and renders a non-authorizing recovery message. It never silently falls back to sending.
20. **No owner moves.** api-server remains Workspace/lease/ChangeSet owner; Tauri remains lifecycle and narrow control IPC owner; Frontend remains presentation/submission owner; Agent Server remains the only authorization and graph-resume owner.

## Frozen Contracts

### Public approval interrupt

One interrupt contains an ordered batch. The transport uses snake_case exactly:

```json
{
  "kind": "approval_required",
  "schema_version": 1,
  "actions": [
    {
      "tool_call_id": "call_01",
      "action_hash": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
      "display": {
        "title": "执行命令",
        "summary": "将在当前 Project 的离线 E2B 工作区中运行",
        "detail": "printf 'result' > /workspace/result.txt"
      },
      "reason": "该命令需要你的明确决定。",
      "allowed_options": ["deny", "once", "thread"],
      "grant_descriptor": {
        "descriptor_hash": "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
        "display": "仅在本对话的当前离线 generation 中允许这一精确操作"
      }
    }
  ]
}
```

Rules:

- `actions` has 1–16 entries; `tool_call_id` is non-empty, unique in the batch and at most 256 characters.
- `action_hash` and optional `descriptor_hash` are lowercase SHA-256 hex. They are display/correlation evidence only and never accepted back as authority.
- `display.title` is 1–80 characters, `summary` 1–240, optional `detail` 1–512, `reason` 1–240 and descriptor display 1–240 after control-character removal.
- `allowed_options` is ordered, unique and contains `deny`; `once` appears only for an approvable action; `thread` additionally requires the safe descriptor projection.
- `grant_descriptor` is absent unless `thread` is allowed. It contains no executable rule, raw descriptor JSON, path scope, command prefix or connector arguments.
- No public action contains Project/thread/run/snapshot/lease/generation/profile ids, sandbox id, canonical host path, raw file contents, raw MCP arguments, credential, environment value or model reasoning.
- Execute detail is a bounded redacted preview. If a safe preview cannot be produced, omit it and expose only `deny`; never trade secrecy for a usable button.
- File display uses only normalized `/workspace` relative paths and content size/hash; MCP display uses registered connector/tool identity and argument digest, not raw arguments. MCP remains production-disabled in Phase 6.
- Every string goes through the existing recursive redaction policy plus explicit length/control-character validation. Test sentinels must prove secret-like tokens and Windows canonical paths are absent from serialized JSON and logs.

### External response

Each response value is exactly:

```json
{
  "interrupt_id": "real-langgraph-interrupt-id",
  "decisions": [
    {
      "tool_call_id": "call_01",
      "option_id": "once"
    }
  ]
}
```

Rules:

- Only `interrupt_id` and `decisions` are accepted at the top level; each decision has only `tool_call_id` and `option_id`.
- `interrupt_id` is 1–512 characters with no controls. It must equal the enclosing current pending interrupt id verified by the HTTP boundary.
- `decisions` length equals `actions` length. Entry `n` must name action `n`; reordered, repeated, missing or extra ids are invalid even if the set matches.
- `option_id` is exactly `deny | once | thread` and must be listed in that action's `allowed_options`.
- A single interrupt uses `useLangChainRespond(response)`; parallel interrupts use one `useLangChainRespondAll({[interruptId]: response})` whose key set exactly equals the current approval interrupt set.
- Frontend never calls sequential `respond` when more than one interrupt is pending.

### Option mapping and server update

| Product option | Presentation kind | Server decision semantics | Checkpoint update before tool step                                     |
| -------------- | ----------------- | ------------------------- | ---------------------------------------------------------------------- |
| `deny`         | `reject-once`     | reject                    | explicit user-denied evaluation; no grant and no permit                |
| `once`         | `allow-once`      | approve                   | one action-bound permit                                                |
| `thread`       | `allow-always`    | approve                   | idempotent server-held ThreadApprovalGrant plus current one-use permit |

`allow-always` is an assistant-ui presentation kind only. In OpenDesign v1 its host-owned scope is “this exact server descriptor in this Thread/Project/binding/generation/profile revision”; it is neither permanent nor global.

### Server-held pending data

Checkpoint state keeps the full normalized action, `ActionIdentity`, reason code and optional strict `GrantDescriptor`. The public interrupt is a projection of that data. On resume the graph:

1. parses the strict response without mutating state;
2. checks the real interrupt id already validated by the boundary;
3. zips decisions with checkpointed actions in order and rechecks each option;
4. writes resolved evaluations, optional deduplicated grants and one-use permits in one `Command(update=...)` result;
5. clears only the matching pending batch; and
6. enters the existing tool step, where permit matching and `ExecutionAttemptRepository` still control dispatch.

No `interrupt()` call is wrapped in a broad exception handler. The node may restart from its beginning on resume, so every operation before `interrupt()` is pure or idempotent and performs no external side effect.

### Pending Thread snapshot

The internal state reader returns a strict server-only value equivalent to:

```text
PendingApprovalSnapshot
  thread_id: UUID
  effective_run_context: EffectiveRunContext
  interrupts: non-empty ordered tuple[PendingApprovalInterrupt]

PendingApprovalInterrupt
  interrupt_id: non-empty opaque string
  payload: ApprovalInterruptPayload
```

It reads only the canonical configured Agent loopback URL with the runtime token, rejects redirects/Host-derived destinations, caps response bytes and time, and validates `tasks[].interrupts[]` plus `values.effective_run_context`. It does not expose a new route or return this state to Tauri/Frontend.

### Approval resume resolution

A pending snapshot is reconnectable only when all statements are true:

```text
snapshot.thread_id == requested thread_id
effective.thread_id == requested thread_id
effective.permission_profile == ask_user
effective.reviewer_route == human
effective.sandbox_network_mode == offline
current application profile maps to offline
current admission phase == open
current Thread Project binding == effective Project/binding version
exactly one unresolved lease matches effective lease/thread/Project/binding/snapshot/generation
lease state == interrupted
lease has no ChangeSet or apply/recovery state
exactly one sandbox mapping matches effective Project/lease/thread/binding/generation/original profile revision
mapping state == interrupted
mapping network mode == offline
E2B connect + is_running confirm the same retained generation
```

The current admission ticket uses the frozen `logical_run_id` for identity but the current profile record only for admission/posture linearization. Ask ↔ Auto revision changes therefore do not rewrite the old context. Any mismatch returns one of the stable safe categories below and performs zero `acquire_workspace_run_lease`, snapshot capture, sandbox create, seed, grant, permit or handler calls.

### Safe response errors

| Category                         | HTTP/status owner | Meaning                                                         |
| -------------------------------- | ----------------- | --------------------------------------------------------------- |
| `APPROVAL_RESPONSE_INVALID`      | 422 boundary      | shape, order, option, size or unsupported interrupt is invalid  |
| `APPROVAL_INTERRUPT_STALE`       | 409 boundary      | supplied id is not the current pending interrupt                |
| `APPROVAL_RESPONSE_CONFLICT`     | 409 boundary      | same process already accepted the current interrupt response    |
| `APPROVAL_STATE_UNAVAILABLE`     | 503 boundary      | current Thread state cannot be read/validated safely            |
| `PERMISSION_REVIEW_REQUIRED`     | graph/tool        | no valid completed decision/permit exists                       |
| `PERMISSION_ACTION_DENIED`       | graph/tool        | user explicitly rejected this exact action; handler did not run |
| `SANDBOX_SESSION_LOST`           | Project runtime   | exact retained generation cannot be proven/reconnected          |
| `WORKSPACE_BINDING_CHANGED`      | Project runtime   | current Project binding no longer matches the frozen context    |
| `PERMISSION_PROFILE_UNAVAILABLE` | admission         | current posture/admission cannot safely accept the resume       |

Responses and logs contain only the category and safe request correlation metadata already permitted by the owner; never request bodies, raw command, descriptor, local path, tokens, ids of remote sandboxes or hidden model content.

### Frontend presentation state

```text
no current approval interrupt
  -> render existing follow-ups + Composer unchanged

one valid interrupt / one action
  -> render one Approval Card; a button submits immediately once

one valid interrupt / multiple actions
  -> render ordered cards; buttons select; submit appears only when all selected

multiple valid parallel interrupts
  -> render every ordered action; submit once through respondAll after all selected

pending request
  -> keep cards visible; disable all decisions; announce neutral submission text

same pending set + request failure
  -> keep decisions/card; re-enable explicit retry; show safe aria-live error

interrupt set clears or changes
  -> discard local selections/submission state; render the new authoritative state

malformed/unknown/partial interrupt set
  -> hide Composer and all approval buttons; show non-authorizing unavailable state
```

The visual “done/running” states from the generic registry element are not product execution evidence. Phase 6 keeps a pending card in request presentation until the runtime removes/replaces it.

## Target File Map

```text
apps/backend/agent-server/
├── app/
│   ├── agent/
│   │   ├── agent.py                                      # modify: open vs exact approval reconnect
│   │   ├── approval_state.py                             # create: strict internal Thread state reader
│   │   └── params/middleware/approval/
│   │       ├── interrupts.py                             # create: public payload/response contracts
│   │       ├── presentation.py                           # create: bounded safe display projection
│   │       ├── policy.py                                 # modify: server-held human grant descriptor
│   │       ├── grants.py                                 # modify: issue/dedupe from validated descriptor
│   │       ├── state.py                                  # modify: resolved human decision state
│   │       └── middleware.py                             # modify: strict interrupt/resume mapping
│   ├── project_runtime/
│   │   └── approval_resume.py                            # create: exact retained-session resolver
│   ├── security/
│   │   ├── auth.py                                      # modify only for exact auth classification if needed
│   │   └── approval_resume.py                            # create: auth-first request middleware/coordinator
│   └── control_api/app.py                               # modify: install boundary middleware
├── tests/agent/
│   ├── test_phase6_interface_characterization.py        # create
│   ├── test_approval_interrupt_contract.py              # create
│   ├── test_approval_presentation.py                    # create
│   ├── test_approval_resume_boundary.py                 # create
│   ├── test_project_approval_resume.py                  # create
│   └── existing approval/session/admission tests        # modify narrowly
├── tests/integration/
│   └── test_approval_execution_flow.py                  # create: restart/race/full flow
├── tests/fixtures/
│   └── project_preflight_agent.py                       # modify: product presentation fixture only
└── tests/live/
    └── test_e2b_approval_resume.py                      # create: explicit opt-in offline gate

apps/desktop/
├── src/
│   ├── components/
│   │   ├── MyAssistant.tsx                              # modify: register product footer wrapper
│   │   ├── __tests__/MyAssistant.test.tsx               # modify
│   │   ├── assistant-ui/elements/
│   │   │   ├── approval-card.tsx                       # create from official registry
│   │   │   ├── thread.aui.tsx                          # modify: generic interaction wrapper slot
│   │   │   └── __tests__/thread.aui.test.tsx            # modify
│   │   └── chat/
│   │       ├── approval-presentation.tsx                # create: hooks + product adapter
│   │       └── __tests__/approval-presentation.test.tsx # create
│   └── lib/agent-server/
│       ├── approval-contract.ts                         # create: strict public parser/types
│       └── __tests__/approval-contract.test.ts          # create
├── tests/fixtures/
│   └── phase0-interrupt-ui/app/page.tsx                 # modify: canonical response fixture
├── tests/e2e/
│   ├── compatibility/langchain-interrupts.spec.ts       # modify: retain six public-hook gates
│   ├── approval-presentation.spec.ts                    # create
│   └── approval-phase6-tauri-checklist.md               # create after real acceptance
└── package.json / pnpm-lock.yaml                        # unchanged unless registry proves required

docs/
├── architecture/adr/0012-gate-model-tools-with-action-bound-permits.md
├── architecture/{overview,target-architecture}.md
├── development/testing.md
├── status.md
└── superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md
```

`apps/backend/api-server/**` and `apps/desktop/src-tauri/**` have no Phase 6 feature files. Their suites are regression gates only. Do not add an API migration or Tauri command to make implementation easier.

## Implementation Order

```text
locked public API/request characterization
  -> strict interrupt/response and safe-display contracts
  -> checkpoint decision/grant/permit semantics
  -> auth-first pending-state response boundary
  -> exact offline session reconnect
  -> production backend restart/race proof
  -> official generic Approval Card
  -> strict Frontend parser/presentation
  -> generic Thread footer slot + sole runtime integration
  -> compatibility + deterministic product browser proof
  -> real offline E2B resume
  -> real Tauri WebView acceptance
  -> full owner regressions and current docs
```

Do not render an actionable Approval Card before Tasks 3–7 are green. Do not enable `thread` in UI before the server descriptor/grant persistence tests pass. Do not update `docs/status.md` to “implemented and connected” before deterministic, live offline E2B and real WebView gates are all recorded.

### Task 1: Characterize the Locked Phase 5 and Public Resume Interfaces

**Files:**

- Create: `apps/backend/agent-server/tests/agent/test_phase6_interface_characterization.py`
- Modify only to add observations, not product behavior: `apps/desktop/tests/fixtures/phase0-interrupt-ui/app/page.tsx`
- Modify only to preserve/extend public-hook assertions: `apps/desktop/tests/e2e/compatibility/langchain-interrupts.spec.ts`
- Do not modify: dependency manifests/lock files

- [ ] Capture `git status --short`, branch and HEAD. Record the existing dirty baseline and never stage/format/clean unrelated paths.
- [ ] Assert the exact Python/JS versions listed in this plan without upgrading them.
- [ ] Characterize public LangGraph behavior used by Phase 6:
  - interrupt values are JSON-serializable and pending ids persist across server restart;
  - resume happens in the same Thread and restarts the interrupted node from its beginning;
  - sync durability checkpoints the server update before the next tool step;
  - `Command(resume=...)` is input while server `Command(update=...)` is graph output; and
  - parallel interrupt responses are keyed by real interrupt id in one command.
- [ ] Characterize the locked assistant-ui hooks and exact current `/threads/{id}/commands` bodies for normal `run.start`, one `input.respond`, multiple `input.respond` responses, cancel and hydration. Use the public browser/network surface; do not import private adapter modules.
- [ ] Preserve all six existing compatibility cases: `deny`, `once`, `thread`, one parallel `respondAll`, plus the raw protocol cases run by the compatibility harness.
- [ ] Assert the current production graph setup always calls `ProjectExecutionSession.open` even when a pending approval exists, while the public `reconnect` signature already accepts exact lease/snapshot/record/network/revision inputs.
- [ ] Assert the configured custom ASGI middleware wraps default Thread command/run routes under `middleware_order=auth_first`, using the existing Phase 0 fixture as characterization rather than importing it into production.
- [ ] Inspect the current official registry item read-only:

  ```powershell
  cd D:\AI\Opendesign\apps\desktop
  pnpm exec shadcn view "@assistant-ui/elements-approval-card"
  ```

- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent/test_phase6_interface_characterization.py tests/agent/test_official_approval_compatibility.py tests/integration/test_phase0_grant_restart.py

  cd D:\AI\Opendesign\apps\desktop
  pnpm run test:compatibility:approval
  ```

- [ ] Stop if a public hook cannot preserve opaque response objects or if the custom app middleware does not observe the locked command route. Do not replace it with a private LangGraph endpoint or custom runtime.
- [ ] Proposed commit checkpoint: `test(approval): freeze Phase 6 resume interfaces`. Do not commit unless separately authorized.

### Task 2: Freeze the Phase 6 Public Contract Without Changing Current Status

**Files:**

- Modify: `docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md`
- Modify: `docs/architecture/adr/0012-gate-model-tools-with-action-bound-permits.md`
- Modify: this plan's Planning Status/execution outcome only as implementation progresses
- Do not modify yet: `docs/status.md`

- [ ] Record the exact snake_case interrupt and response JSON above, all size/order rules and the safe error categories.
- [ ] Clarify that the interrupt id is transport authority, action hash is never accepted back, and `thread` carries only a display/digest projection while the executable descriptor stays in checkpoint state.
- [ ] Record the duplicate/restart boundary: process-local request claim plus durable graph/grant/permit/execution claim, without claiming distributed CAS.
- [ ] Record that Ask ↔ Auto can leave an old Ask/offline interrupt resumable, but Full/online never retains or resumes one.
- [ ] Record Composer replacement, neutral submission state, malformed fail-closed state and current-Thread-only hydration.
- [ ] Preserve the existing Phase 4/5 owner boundaries and explicitly state no api-server schema or Tauri IPC change.
- [ ] Do not change current implementation wording or mark any gate complete.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign
  pwsh -NoProfile -File scripts/tests/check-docs.ps1
  pwsh -NoProfile -File scripts/check-docs.ps1
  git diff --check -- docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md docs/architecture/adr/0012-gate-model-tools-with-action-bound-permits.md docs/superpowers/plans/2026-09-12-project-approval-presentation-durable-resume-phase-6.md
  ```

- [ ] Proposed commit checkpoint: `docs(spec): freeze Phase 6 approval resume contract`. Do not commit unless separately authorized.

### Task 3: Build Strict Interrupt/Response Models and Safe Presentation

**Files:**

- Create: `apps/backend/agent-server/app/agent/params/middleware/approval/interrupts.py`
- Create: `apps/backend/agent-server/app/agent/params/middleware/approval/presentation.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/redaction.py` only for reusable bounded/control-safe primitives
- Create: `apps/backend/agent-server/tests/agent/test_approval_interrupt_contract.py`
- Create: `apps/backend/agent-server/tests/agent/test_approval_presentation.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_redaction.py`

**Interfaces:**

```python
ApprovalOptionId = Literal["deny", "once", "thread"]

class ApprovalDisplay(BaseModel): ...
class ApprovalGrantDisplay(BaseModel): ...
class ApprovalActionRequest(BaseModel): ...
class ApprovalInterruptPayload(BaseModel): ...
class ApprovalActionDecision(BaseModel): ...
class ApprovalInterruptResponse(BaseModel): ...

def build_approval_action(
    *,
    tool_call: Mapping[str, object],
    action: NormalizedAction,
    reason_code: str,
    grant_descriptor: GrantDescriptor | None,
    effective: EffectiveRunContext,
) -> ApprovalActionRequest: ...
```

- [ ] Write RED strict-model tests for exact keys/casing, extra-field rejection, strict integers, hash format, unique ordered actions/options, string/action/count limits and JSON round trips.
- [ ] Write RED response tests for exact top-level/item keys, opaque id bounds, decision length/order, duplicate/missing/tool-call mismatch and action-specific option validation.
- [ ] Write table-driven safe-display tests for `execute`, file operations, application tools and registered MCP actions. The display must remain useful without revealing authority fields.
- [ ] Test commands containing bearer tokens, `sk-...`, API-key assignments, URLs with credentials, newlines/control characters, oversized Unicode and canonical `C:\...` / `D:\...` paths. Serialized payload and captured logs must contain none of the sentinels.
- [ ] For file writes show normalized `/workspace` path, size/hash only; never content. For MCP show registered names plus argument digest only. Unknown/unsafe presentation permits only `deny`.
- [ ] Map server reason codes through a closed safe string table. Unknown reason codes produce a generic non-authorizing message, never raw exception text.
- [ ] Keep Pydantic models frozen/extra-forbid and keep storage models separate from public projection models.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent/test_approval_interrupt_contract.py tests/agent/test_approval_presentation.py tests/agent/test_approval_redaction.py tests/agent/test_approval_action_normalizer.py
  ```

- [ ] Expected GREEN: every actionable public button is derived from one validated server-held action/descriptor, and no public payload is needed to reconstruct a grant.
- [ ] Proposed commit checkpoint: `feat(agent): define safe approval interrupt contracts`. Do not commit unless separately authorized.

### Task 4: Make Human Decisions a Durable Graph Barrier

**Files:**

- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/policy.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/grants.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/state.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/middleware.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_policy_phase4.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_grants.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_middleware.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_hitl.py`
- Modify: `apps/backend/agent-server/tests/agent/test_approval_hitl_integration.py`

- [ ] Write RED policy tests proving every eligible Ask human action gets an exact server-held descriptor, while hard deny/read-only/Auto/Full and unsafe presentation do not expose `thread`.
- [ ] Store the descriptor with the pending server action; publish only `descriptor_hash/display` and derive `allowed_options` from the validated policy result.
- [ ] Replace the minimal camelCase interrupt with the frozen schema-v1 snake_case projection. Preserve internal checkpoint casing where already stable; do not conflate the two models.
- [ ] Move `interrupt(payload)` outside broad `try/except`. A malformed resumed value raises the safe validation category and preserves the previous checkpoint; it never clears pending or emits permits.
- [ ] Require response interrupt id and ordered `tool_call_id` equality. Recheck each option against the same pending action and descriptor.
- [ ] Checkpoint resolved human evaluations. `deny` yields `PERMISSION_ACTION_DENIED`; `once` creates one current permit; `thread` deduplicates a grant by the real interrupt id/descriptor hash and also creates the current permit.
- [ ] Extend grant issuance to accept only the server-held validated descriptor; verify its hash/action/context before storage. Do not accept a descriptor from the resumed response.
- [ ] Prove one mixed batch creates exactly the selected permits/grants/denials in action order and the tool wrappers dispatch only permitted calls.
- [ ] Inject checkpoint/update failure before the tool node and assert zero handlers. Inject duplicate/replay after decision and assert the durable execution-attempt identity allows at most one handler and otherwise returns known/unknown-safe state.
- [ ] Preserve Phase 4/5 hard-deny, normalization, auto-review and Full Access behavior. Full/online must never enter this human interrupt path.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent/test_approval_policy_phase4.py tests/agent/test_approval_grants.py tests/agent/test_approval_middleware.py tests/agent/test_approval_hitl.py tests/agent/test_approval_hitl_integration.py tests/agent/test_approval_gate.py
  ```

- [ ] Expected GREEN: user choice becomes durable server state before the existing gate, and a denied/malformed choice can never reach a real handler.
- [ ] Proposed commit checkpoint: `feat(agent): checkpoint human approval decisions`. Do not commit unless separately authorized.

### Task 5: Add the Auth-First Pending-Interrupt Response Boundary

**Files:**

- Create: `apps/backend/agent-server/app/agent/approval_state.py`
- Create: `apps/backend/agent-server/app/security/approval_resume.py`
- Modify: `apps/backend/agent-server/app/control_api/app.py`
- Modify: `apps/backend/agent-server/app/security/auth.py` only if the characterized auth value needs exact classification
- Create: `apps/backend/agent-server/tests/agent/test_approval_resume_boundary.py`
- Modify: `apps/backend/agent-server/tests/integration/test_phase0_security.py`
- Modify: `apps/backend/agent-server/tests/test_langgraph_config.py`

**Interfaces:**

```python
@dataclass(frozen=True, slots=True)
class PendingApprovalInterrupt:
    interrupt_id: str
    payload: ApprovalInterruptPayload

@dataclass(frozen=True, slots=True)
class PendingApprovalSnapshot:
    thread_id: UUID
    effective_run_context: EffectiveRunContext
    interrupts: tuple[PendingApprovalInterrupt, ...]

class ApprovalStateClient:
    async def read_pending(self, thread_id: UUID) -> PendingApprovalSnapshot | None: ...

class ApprovalResumeCoordinator:
    async def validate_and_claim(
        self, thread_id: UUID, responses: Mapping[str, ApprovalInterruptResponse]
    ) -> ApprovalResumeClaim: ...
```

- [ ] Write RED client tests for canonical loopback URL, runtime bearer use, no redirects/proxy env, timeout/body cap/status mapping, strict Thread id/effective context/task/interrupt parsing and multiple/unknown/malformed interrupts.
- [ ] Characterize and parse only the locked assistant-ui `input.respond` shape plus the exact standard legacy `command.resume` shape if current product/runtime tests still require it. Reject private/unknown transport variants.
- [ ] Add an auth-first ASGI middleware that leaves non-run routes alone, bounds relevant request bodies, and never logs or reflects the body.
- [ ] For an approval response, re-read current pending state under a per-Thread lock and require exact interrupt key coverage, ids, action ordering and options before `call_next`.
- [ ] While approval is pending, reject a normal new message/run, partial single response to a parallel set, `Command(update=...)`, `goto`, checkpoint override, effective/profile/project/sandbox injection and any unrecognized resume field.
- [ ] Maintain a bounded process-local accepted-claim registry. Reject a second concurrent response with 409; retain an accepted claim until a later state read proves the interrupt gone. Release it only when downstream rejects before accepting the run.
- [ ] On restart, rebuild no claim from memory: the durable pending/cleared state is authoritative. If pending remains because the process died before checkpoint, one retry is allowed; ExecutionGate still protects post-claim crash ambiguity.
- [ ] Preserve `middleware_order=auth_first`, existing UI Thread binding authorization, CORS and runtime/control principal restrictions. Runtime state reads remain internal; UI gains no default Store/state write permission.
- [ ] Run 20 deterministic concurrent-submit races without arbitrary sleeps; each race must yield exactly one accepted response and one 409, with zero duplicate permits/handlers.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent/test_approval_resume_boundary.py tests/integration/test_phase0_security.py tests/integration/test_phase0_grant_restart.py tests/test_langgraph_config.py
  ```

- [ ] Expected GREEN: an authenticated UI token alone cannot resume a stale or expanded action; only the current checkpoint-owned interrupt can cross the HTTP boundary.
- [ ] Proposed commit checkpoint: `feat(agent): validate current approval responses`. Do not commit unless separately authorized.

### Task 6: Reconnect the Exact Frozen Offline Project Session

**Files:**

- Create: `apps/backend/agent-server/app/project_runtime/approval_resume.py`
- Modify: `apps/backend/agent-server/app/agent/agent.py`
- Modify: `apps/backend/agent-server/app/project_runtime/session.py` only if a missing exact invariant belongs in the existing reconnect method
- Modify: `apps/backend/agent-server/app/project_runtime/recovery.py` only to share pure exact-mapping validation, never to auto-recover the graph
- Create: `apps/backend/agent-server/tests/agent/test_project_approval_resume.py`
- Modify: `apps/backend/agent-server/tests/agent/test_project_runtime_session.py`
- Modify: `apps/backend/agent-server/tests/agent/test_application_admission.py`

**Interfaces:**

```python
@dataclass(frozen=True, slots=True)
class ApprovalResumeResolution:
    effective_run_context: EffectiveRunContext
    lease: WorkspaceLease
    snapshot: WorkspaceSnapshot
    record: SandboxGenerationRecord

class ApprovalResumeResolver:
    async def resolve(
        self,
        *,
        thread_id: UUID,
        pending: PendingApprovalSnapshot,
        current_profile: ApplicationPermissionProfile,
    ) -> ApprovalResumeResolution: ...
```

- [ ] Write RED exact-match tests for every field in the Frozen Contract: Thread, Project, binding, snapshot, lease, generation, original Ask revision, reviewer route, offline mode, interrupted lease/mapping, no ChangeSet and one mapping/lease only.
- [ ] For each dimension inject missing/mismatched/duplicate/active/staged/recovery/online state and assert zero acquire/snapshot/create/seed/connect or handler as appropriate.
- [ ] Resolve current Project binding independently through the existing `ProjectRuntimeResolver`; never trust checkpoint metadata without comparing it to api-server ownership.
- [ ] Refactor only the pure mapping checks shared with explicit recovery. Do not call `ProjectRuntimeRecoveryService.recover`, because that service collects/finishes rather than resumes the graph.
- [ ] Change `open_project_execution` to read pending approval state before resource creation:
  - no pending approval → retain the Phase 5 new-run path exactly;
  - valid pending approval → admit the frozen logical run against current offline posture, resolve exact retained state and call `ProjectExecutionSession.reconnect`;
  - ambiguous/invalid pending state → fail closed without falling back to open.
- [ ] Keep current profile record only for current admission/posture. Pass the persisted effective context's Project/snapshot/lease/generation/profile revision/reviewer route into the resumed graph unchanged.
- [ ] Prove Ask revision N can resume after application profile becomes Auto revision N+1, while Full/online or transition/recovery-closed admission is rejected. The resulting grant remains bound to revision N and cannot authorize a later generation.
- [ ] Prove a second human interrupt in the same logical run can re-interrupt the same retained offline generation without opening a new one.
- [ ] Preserve online eager-kill: any impossible pending online context is rejected and cleaned only by the existing explicit recovery/transition owner, not silently by resume.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent/test_project_approval_resume.py tests/agent/test_project_runtime_session.py tests/agent/test_application_admission.py tests/agent/test_project_runtime_recovery_service.py tests/agent/test_graph_factory_access_context.py
  ```

- [ ] Expected GREEN: resume performs only exact retained-session reads/connect and cannot rotate authority or create billable resources.
- [ ] Proposed commit checkpoint: `feat(agent): reconnect approval-bound offline sessions`. Do not commit unless separately authorized.

### Task 7: Prove the Production Backend Flow Across Restart and Races

**Files:**

- Create: `apps/backend/agent-server/tests/integration/test_approval_execution_flow.py`
- Modify: `apps/backend/agent-server/tests/support/project_runtime_stack.py` only for a test-owned Phase 6 composition
- Modify/create test-only fixture files under `apps/backend/agent-server/tests/fixtures/` as needed
- Modify: `apps/backend/agent-server/tests/integration/test_project_bound_run.py` only for regressions shared with resume

- [ ] Stage a test-owned LangGraph/API stack that imports the production approval middleware, boundary, graph factory, session, lifecycle and gate; replace only model output and E2B SDK factory at their existing public seams.
- [ ] Use a separately named disposable PostgreSQL database for real api-server lease/snapshot/ChangeSet ownership. Reject the operator's normal database name/URL before migrations.
- [ ] Prove one risky action reaches a real pending `approval_required` state and that the public payload is strict/safe while the lease/mapping become interrupted.
- [ ] `deny`: resume once, create no grant/permit dispatch, emit explicit denied ToolMessage, leave fixture Workspace bytes unchanged and finish/cleanup exactly once.
- [ ] `once`: reconnect the same lease/generation, checkpoint one permit, execute the exact handler once, apply expected fixture bytes and reject stale/duplicate replays.
- [ ] `thread`: persist one grant keyed by real interrupt/descriptor, execute current action once, automatically permit an exact subsequent action only within matching frozen context, and invalidate on Thread/Project/binding/revision/generation/policy mismatch.
- [ ] Mixed multi-action: preserve order, deny selected actions and execute only selected actions once. Partial/reordered/duplicate decisions execute zero actions.
- [ ] Stop and restart Agent Server while pending; verify identical interrupt id/value rehydrates, exact offline sandbox reconnects, and response succeeds without create/snapshot/seed.
- [ ] Crash at boundary acceptance, decision checkpoint, gate claim and handler result. Assert only the characterized retry/unknown outcome and never a blind second side effect.
- [ ] Race duplicate responses and normal-send-vs-pending at least 20 times using events/barriers, not sleeps. Exactly one response may advance; no new generation appears.
- [ ] Prove startup reconcile retains a valid offline pending mapping, while missing remote/mismatched mapping returns safe recovery state and never manufactures a replacement.
- [ ] Scan normal logs/responses/build fixture output for secret/path/sandbox-id sentinels.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/integration/test_approval_execution_flow.py tests/integration/test_project_bound_run.py tests/integration/test_phase0_grant_restart.py tests/integration/test_permission_profile_restart.py
  ```

- [ ] Expected GREEN: real HTTP/checkpoint/lease/generation composition preserves one authority chain across interruption, restart, response and side effect.
- [ ] Proposed commit checkpoint: `test(agent): prove durable approval execution flow`. Do not commit unless separately authorized.

### Task 8: Install and Preserve the Generic Official Approval Card

**Files:**

- Create from registry: `apps/desktop/src/components/assistant-ui/elements/approval-card.tsx`
- Create: `apps/desktop/src/components/assistant-ui/elements/__tests__/approval-card.test.tsx`
- Modify only if registry proves necessary: `apps/desktop/package.json`, `apps/desktop/pnpm-lock.yaml`

- [ ] Re-run the read-only registry view and save no generated output outside the intended component.
- [ ] Install through the official command:

  ```powershell
  cd D:\AI\Opendesign\apps\desktop
  pnpm dlx shadcn@latest add "@assistant-ui/elements-approval-card"
  ```

- [ ] Immediately inspect `git status --short` and the exact diff. On Windows, if the CLI creates a duplicated nested path, move only the generated component to the existing configured alias path and remove only the exact empty/test-owned duplicate directories after resolving their absolute locations.
- [ ] Do not overwrite existing UI components, reinitialize shadcn, mass-format, or accept unrelated config/theme changes.
- [ ] Keep the registry structure/styles and make only generic prop extensions required by the frozen product adapter: `disabled`, optional selected option, localized labels and accessible busy/selection state. It must not import LangChain hooks, OpenDesign policy/contracts or clients.
- [ ] Keep all three callbacks optional so unavailable options are absent, not disabled false promises. A dynamic “在本对话中允许…” label is a prop, never inferred by the Element.
- [ ] Test request rendering, each callback exactly once, absent callback → absent button, disabled tab/click behavior, selected styling, long Chinese text, keyboard order and accessible names.
- [ ] Do not use the registry `running/done` visual as proof that a tool executed; product usage remains request-state until interrupt replacement.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\desktop
  pnpm test -- --runInBand src/components/assistant-ui/elements/__tests__/approval-card.test.tsx
  pnpm exec eslint src/components/assistant-ui/elements/approval-card.tsx src/components/assistant-ui/elements/__tests__/approval-card.test.tsx
  pnpm exec prettier --check src/components/assistant-ui/elements/approval-card.tsx src/components/assistant-ui/elements/__tests__/approval-card.test.tsx
  ```

- [ ] Proposed commit checkpoint: `feat(desktop): add generic approval card element`. Do not commit unless separately authorized.

### Task 9: Add the Strict Frontend Contract and Approval Presentation

**Files:**

- Create: `apps/desktop/src/lib/agent-server/approval-contract.ts`
- Create: `apps/desktop/src/lib/agent-server/__tests__/approval-contract.test.ts`
- Create: `apps/desktop/src/components/chat/approval-presentation.tsx`
- Create: `apps/desktop/src/components/chat/__tests__/approval-presentation.test.tsx`

**Interfaces:**

```ts
export type ApprovalOptionId = "deny" | "once" | "thread";
export type ApprovalInterrupt = Readonly<{
  interruptId: string;
  payload: ApprovalInterruptPayload;
}>;

export function parseApprovalInterrupt(interrupt: {
  readonly id?: string;
  readonly value?: unknown;
}): ApprovalInterruptParseResult;

export function buildApprovalResponse(
  interrupt: ApprovalInterrupt,
  selections: ReadonlyMap<string, ApprovalOptionId>,
): ApprovalInterruptResponse;

export function ApprovalPresentation({
  children,
}: PropsWithChildren): ReactNode;
```

- [ ] Write RED parser tests mirroring every backend contract rule: exact keys/casing, strict integer/hash/string bounds, unique action ids/options, thread/descriptor coupling, unknown schema/kind and extra fields.
- [ ] Build response only from a successfully parsed current interrupt and local option selections. Preserve action order and emit no action hash/descriptor/profile/project/generation/state fields.
- [ ] Mock the public hooks at the module boundary and test no interrupt → children unchanged; valid pending → children absent and ordered card(s) visible.
- [ ] One action submits immediately through `useLangChainRespond`. Multiple actions select locally and show one explicit submit control only after all choices exist.
- [ ] Multiple interrupts must use exactly one `useLangChainRespondAll` map. Assert `useLangChainRespond` is never called sequentially in that branch and map keys/responses match every current id.
- [ ] Use interrupt/action signature as the local selection scope. Switching Thread, replacing an interrupt or changing action hash/id resets selections and stale error without persisting anything.
- [ ] Guard submission with a synchronous ref plus React disabled state. Rapid double click/Enter produces one hook call before rerender.
- [ ] Keep cards visible and locked with neutral aria-live text while the promise is pending. Resolve does not locally claim success; only hook state clearing/replacement removes the card.
- [ ] On rejected promise/409/503, keep the same pending cards, show a safe localized error and permit explicit retry. Do not display server body, ids or request JSON.
- [ ] For malformed/unknown/mixed partial interrupts, hide children and every decision button, render a safe non-authorizing message, and make zero response calls.
- [ ] Show `thread` only when both the allowed option and strict safe descriptor projection exist; label it with the server display. Never infer it from title/command text.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\desktop
  pnpm test -- --runInBand src/lib/agent-server/__tests__/approval-contract.test.ts src/components/chat/__tests__/approval-presentation.test.tsx
  pnpm run typecheck
  ```

- [ ] Expected GREEN: Frontend is a strict current-state adapter and cannot construct a broader authorization than the server displayed.
- [ ] Proposed commit checkpoint: `feat(desktop): present current approval interrupts`. Do not commit unless separately authorized.

### Task 10: Replace the Thread Interaction Footer Without Adding a Runtime

**Files:**

- Modify: `apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx`
- Modify: `apps/desktop/src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx`
- Modify: `apps/desktop/src/components/MyAssistant.tsx`
- Modify: `apps/desktop/src/components/__tests__/MyAssistant.test.tsx`

**Generic slot:**

```ts
export type ThreadComponents = {
  // existing slots unchanged
  ViewportFooterInteraction?: ComponentType<PropsWithChildren>;
};
```

- [ ] Add one generic wrapper slot around the interaction content only:
  - empty Thread: existing Composer inside Empty State;
  - non-empty Thread: follow-up suggestions plus Composer;
  - keep `ThreadViewportControl` outside the wrapper so scroll/Todo controls remain usable.
- [ ] Default wrapper is a fragment, preserving all existing consumers and geometry exactly when no override is supplied.
- [ ] Register `ApprovalPresentation` in `PROJECT_THREAD_COMPONENTS`; do not import LangChain or approval contracts into `thread.aui.tsx`.
- [ ] Keep `MyAssistant.tsx` as the sole `useStreamRuntime` and `AssistantRuntimeProvider` owner. No second provider/runtime/client and no approval state context/store may be added.
- [ ] Verify pending approval unmounts follow-ups, Composer textarea, attachment/dictation, Send/Stop, model selector, permission profile selector and Project preflight footer from DOM/tab order.
- [ ] Verify transcript, message content, viewport scrolling, Todo control, sidebar/New/Thread switch and card keyboard access remain available.
- [ ] Verify auto-review `reviewing/denied/failed/timed_out`, ordinary ToolMessages and assistant text never activate the wrapper without a real approval interrupt.
- [ ] Preserve empty/non-empty footer layout, artifact panel behavior, mobile widths and existing default focus when the card clears.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\desktop
  pnpm test -- --runInBand src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx src/components/__tests__/MyAssistant.test.tsx src/components/chat/__tests__/approval-presentation.test.tsx
  pnpm run typecheck
  pnpm exec eslint src/components/assistant-ui/elements/thread.aui.tsx src/components/MyAssistant.tsx src/components/chat/approval-presentation.tsx
  ```

- [ ] Expected GREEN: current pending human approval is mutually exclusive with every sending control while the single runtime remains unchanged.
- [ ] Proposed commit checkpoint: `feat(desktop): replace composer during approval`. Do not commit unless separately authorized.

### Task 11: Prove Public Hook Compatibility and Deterministic Product UX

**Files:**

- Modify: `apps/desktop/tests/fixtures/phase0-interrupt-ui/app/page.tsx`
- Modify: `apps/desktop/tests/e2e/compatibility/langchain-interrupts.spec.ts`
- Modify as a deterministic fixture only: `apps/backend/agent-server/tests/fixtures/project_preflight_agent.py`
- Create: `apps/desktop/tests/e2e/approval-presentation.spec.ts`
- Modify only if test discovery requires it: `apps/desktop/playwright.config.ts`, `apps/desktop/playwright.browser.config.ts`

- [ ] Upgrade the compatibility fixture payload to the frozen response shape while preserving the existing single/parallel public-hook cases and exact locked package line.
- [ ] Retain network assertions that one choice produces one `input.respond` and parallel choices produce one response map; add ordered multi-action coverage without inspecting private hook state.
- [ ] Extend only the test-owned deterministic chat graph to emit valid single/multi, no-thread, malformed and replacement approval interrupts based on fixture prompts. Do not add test routes/bypasses to production source.
- [ ] Product browser E2E verifies:
  - transcript remains visible and every Composer/follow-up/profile/model/send control is absent while pending;
  - single deny/once/thread labels and safe details, with thread absent when descriptor absent;
  - multi-action choices remain ordered and submit once only after all decisions;
  - rapid double click and keyboard activation send one request;
  - request failure leaves a retryable card without false success;
  - stale/replaced interrupt discards old selection;
  - New/Thread switching shows only target Thread state and returning rehydrates pending card; and
  - malformed/auto-review states never show authorization buttons.
- [ ] Capture outgoing response JSON and assert it contains only the frozen fields. Search page text, request capture and fixture logs for secret/path/sandbox identity sentinels.
- [ ] Keep deterministic fixture evidence labelled UI/transport only; it does not prove production policy, E2B or Tauri.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\desktop
  pnpm run test:compatibility:approval
  pnpm exec playwright test tests/e2e/approval-presentation.spec.ts
  pnpm exec playwright test --config playwright.browser.config.ts tests/e2e/approval-presentation.spec.ts
  ```

- [ ] Expected GREEN: locked public hooks preserve every response exactly and the product UI enforces the frozen interaction model in a real browser.
- [ ] Proposed commit checkpoint: `test(desktop): cover approval presentation and responses`. Do not commit unless separately authorized.

### Task 12: Run the Opt-In Real Offline E2B Approval Resume Gate

**Files:**

- Create: `apps/backend/agent-server/tests/live/test_e2b_approval_resume.py`
- Modify: `apps/backend/agent-server/pyproject.toml` only to register `live_e2b_approval` if required
- Modify only for a shared safe fixture: `apps/backend/agent-server/tests/live/test_e2b_permission_gate.py`
- Modify after success: `docs/development/testing.md`

- [ ] Require all three conditions: `RUN_E2B_LIVE_TESTS=1`, `RUN_E2B_APPROVAL_LIVE_TESTS=1`, and `E2B_API_KEY`. Default collection must skip and create zero hosted resources.
- [ ] Pass the ignored local `.env` directly to the `uv` child process; do not read/echo/copy its contents or place credentials in command history/evidence.
- [ ] Use a unique owner/correlation marker, synthetic fixture bytes and harmless `/workspace` commands only. Inject no model/provider/application secret into E2B.
- [ ] Through production middleware/session/gate with a deterministic model boundary, create one explicit offline generation, reach a real pending approval and confirm the lease/generation remains available but interrupted.
- [ ] Deny one action and prove the target file is absent. Approve one action once and prove exact bytes plus exactly one durable handler claim.
- [ ] Restart/recreate only the local Agent harness while leaving the owned offline E2B generation retained; resume must `connect/is_running` the same mapping and perform zero E2B create.
- [ ] Submit duplicate/stale response and verify no second bytes/effect. Verify a mismatched generation/revision fails closed rather than creating/reusing another resource.
- [ ] Kill-confirm only the exact owned generation in `finally`, then query its unique marker and assert zero running/paused owned resources. Never sweep account-wide resources.
- [ ] Run:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  $env:RUN_E2B_LIVE_TESTS = "1"
  $env:RUN_E2B_APPROVAL_LIVE_TESTS = "1"
  uv run --env-file .env --frozen python -m pytest -q -m live_e2b_approval tests/live/test_e2b_approval_resume.py
  Remove-Item Env:RUN_E2B_APPROVAL_LIVE_TESTS
  Remove-Item Env:RUN_E2B_LIVE_TESTS
  ```

- [ ] If test or cleanup fails, run exact marker-based cleanup before continuing and leave Phase 6 open. A skip is not a pass.
- [ ] Record only date, locked versions, anonymous hashes/counts, offline mode and cleanup result; never key/account/sandbox id, raw command/path or Workspace content.
- [ ] Proposed commit checkpoint: `test(e2b): verify offline approval resume`. Do not commit unless separately authorized.

### Task 13: Run Real Tauri WebView Approval Acceptance

**Files:**

- Create after executing it: `apps/desktop/tests/e2e/approval-phase6-tauri-checklist.md`
- Modify only if a real defect is found: its exact source/test owner
- Do not add: Tauri approval IPC or production test bypass

- [x] Create a separately named disposable PostgreSQL container/database/role, test-only Tauri app-local data directory and owner-marked OS temporary Workspace. Verify resolved targets before any cleanup and reject the operator's normal database/data/Workspace.
- [x] Start normal `pnpm run tauri dev` with real API/Agent children, real model and the existing ignored `.env`. Do not print, screenshot or record secrets/account data.
- [x] Use Tauri MCP/Computer for visible WebView operations and the native picker only where required; record which interactions are automated versus manually confirmed. The native picker was automated with PowerShell UIAutomation; no Computer Use control was available.
- [x] In Ask, request one bounded harmless offline `execute` action. Verify a real server interrupt replaces the entire interaction footer, transcript/sidebar remain usable, safe action/reason text is visible and no raw path/secret/id appears.
- [x] Switch to another Thread/New and back; only the target Thread shows the card and the pending card rehydrates within the same process without another model/tool call or generation.
- [x] Deny: click once, observe neutral submission state, then explicit no-execution result; verify local fixture bytes remain absent and stale repeat cannot resume.
- [x] Once: create a fresh bounded action, approve once, verify exact Workspace result applied once and the original offline generation—not a new one—was used through the response boundary.
- [x] Thread: the 2026-09-13 follow-up submitted the safe exact-scope option through
      the public protocol-v2 hook. The Agent boundary translated the validated response
      to an official `POST /threads/{thread_id}/runs` request with
      `durability="sync"`; one server-held grant then permitted the second identical
      action in the same frozen context. The completed Thread had one grant, zero
      pending actions and two exact output lines.
- [ ] Exercise multi-action if the real model produces it deterministically without a production hook; this run recorded the deterministic browser/backend coverage and the real limitation.
- [x] Leave a fresh approval pending, exit the app normally, restart and verify the
      same pending card resumes the retained offline generation. The 2026-09-13
      follow-up closed the actual window, observed the Agent persistence shutdown/flush,
      restarted with the identical isolated state directories, reopened the existing
      Thread, hydrated its transcript/card and resumed generation 1 without creating a
      replacement.
- [x] Rapid duplicate activation in the real WebView produced one accepted response.
      Two same-tick DOM activations of `允许一次`, followed by denying the separately
      presented second business action, produced exactly three successful runs total
      (initial, once, deny) and one new output line. No production delay hook or private
      runtime API was added.
- [ ] Confirm auto-review states do not render approval buttons and Full Access continues its online/no-pending/eager-kill behavior as a regression; prior Phase 4/5 evidence remains separate from this run.
- [x] Shut down through normal lifecycle and verify zero test-owned E2B, database/role/container, temp Workspace, app-private data, Tauri/Agent/Next child process and port-listener residue. Exact marked disposable database/container and temporary directories were removed after post-check; unrelated concurrent API pytest processes were not touched. The pnpm wrapper exit-code limitation remains recorded.
- [x] Record timestamps, branch/HEAD, exact commands/results, anonymous Project/Thread/revision/generation counts/hashes, visible UI observations and cleanup boundaries. Hidden reasoning, token, account data, sandbox id, raw database URL/password and canonical Workspace path were not recorded.
- [ ] Proposed commit checkpoint: `test(desktop): record real Phase 6 approval acceptance`. Do not commit unless separately authorized.

### Task 14: Run Full Owner Regressions and Update Only Proven Documentation

**Files:**

- Modify after applicable gates pass: `docs/status.md`
- Modify after applicable gates pass: `docs/architecture/overview.md`
- Modify after applicable gates pass: `docs/architecture/target-architecture.md` only if its future wording is now stale
- Modify after applicable gates pass: `docs/architecture/adr/0012-gate-model-tools-with-action-bound-permits.md`
- Modify after applicable gates pass: `apps/backend/agent-server/docs/architecture.md`
- Modify after applicable gates pass: `apps/desktop/docs/architecture.md`
- Modify after applicable gates pass: `apps/desktop/docs/frontend-engineering.md`
- Modify after applicable gates pass: `docs/development/testing.md`
- Modify after applicable gates pass: the accepted Spec and this plan's execution outcome

- [x] Run complete Agent Server deterministic checks and lock validation:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  uv run --frozen python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
  uv run --frozen python -m pytest -q
  uv lock --check
  ```

- [x] Re-run the opt-in real reviewer regression because middleware/policy presentation changed. Credentials were loaded without printing them and only test switches were removed afterward:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  $env:RUN_PERMISSION_REVIEWER_LIVE_TESTS = "1"
  uv run --env-file .env --frozen python -m pytest -q -m live_permission_reviewer tests/live/test_permission_reviewer.py
  Remove-Item Env:RUN_PERMISSION_REVIEWER_LIVE_TESTS
  ```

- [x] Re-run Phase 3/4/5 E2B regression plus the new approval gate with explicit opt-in and exact cleanup; online resources were Phase 5 regression only and were never retained for approval:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\agent-server
  $env:RUN_E2B_LIVE_TESTS = "1"
  $env:RUN_E2B_ONLINE_LIVE_TESTS = "1"
  $env:RUN_E2B_APPROVAL_LIVE_TESTS = "1"
  uv run --env-file .env --frozen python -m pytest -q -m "live_e2b or live_e2b_online or live_e2b_approval" tests/live/test_e2b_project_execution.py tests/live/test_e2b_permission_gate.py tests/live/test_e2b_online_generation.py tests/live/test_e2b_approval_resume.py
  Remove-Item Env:RUN_E2B_APPROVAL_LIVE_TESTS
  Remove-Item Env:RUN_E2B_ONLINE_LIVE_TESTS
  Remove-Item Env:RUN_E2B_LIVE_TESTS
  ```

- [x] Run api-server against a separately named disposable PostgreSQL database/container only:

  ```powershell
  cd D:\AI\Opendesign\apps\backend\api-server
  uv run --frozen pytest -q
  uv run --frozen ruff format --check src tests
  uv run --frozen ruff check src tests
  uv run --frozen mypy src
  uv lock --check
  ```

- [x] Run Tauri regressions even though Phase 6 adds no Rust feature surface:

  ```powershell
  cd D:\AI\Opendesign\apps\desktop\src-tauri
  cargo fmt --check
  cargo clippy --all-targets -- -D warnings
  cargo test
  cargo check
  ```

- [x] Run complete Desktop checks, both browser suites, approval compatibility and native no-bundle build:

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

- [x] The known untouched `apps/desktop/AGENTS.md` formatting baseline still makes full `format:check` fail; it was not rewritten under this plan. The exact failure was recorded and targeted Prettier passed on every Phase 6 file; no other formatting failure remained.
- [x] Scan production source/build output for fixture markers, approval bypasses, second runtime, `Command(update` in Frontend, Tauri approval commands, credential names/values, sandbox ids and canonical-path sentinel strings.
- [x] Run Graphify and documentation gates:

  ```powershell
  cd D:\AI\Opendesign
  graphify update .
  pwsh -NoProfile -File scripts/tests/check-docs.ps1
  pwsh -NoProfile -File scripts/check-docs.ps1
  git diff --check
  git status --short
  ```

- [x] Update current docs with exact evidence levels only:
  - backend strict/durable tests are not Desktop UI evidence;
  - browser fixture is not real E2B/Tauri evidence;
  - live E2B is not model/WebView evidence;
  - Tauri MCP bridge alone is not a business approval flow;
  - only the completed real checklist supports “implemented and connected”.
- [x] Preserve explicit remaining gaps: MCP/RFEM production execution, Windows host execution, installer/packaging and any skipped/failed external gate.
- [x] Review `git diff --check`, all new files and current `git status --short`. Do not stage or commit.
- [ ] Proposed commit checkpoint: `feat(approval): connect durable Phase 6 user resume`. Do not commit unless separately authorized.

---

## Phase 6 Completion Criteria

Phase 6 is complete only when every statement below has fresh evidence:

### Agent Server

- [x] Public interrupt/response models are strict, bounded, safe and match the accepted snake_case contract.
- [x] Invalid/stale/partial/reordered/duplicate responses preserve pending state and execute zero handlers.
- [x] Deny is a durable explicit no-execution result; once permits one exact action; thread persists one server-held exact grant before the current permit.
- [x] The real interrupt id—not a synthetic action hash—owns resume and grant idempotency.
- [x] The production auth-first boundary linearizes concurrent UI responses and rejects client state/grant/goto injection.
- [x] Resume reconnects the exact old Ask/offline lease/snapshot/generation and never acquires/snapshots/creates/seeds a replacement in the HTTP/live-E2B gates.
- [x] Ask ↔ Auto same-posture changes preserve the frozen old interrupt; online/Full and every identity mismatch fail closed.
- [x] Controlled lifecycle stop/restart and duplicate-response race tests prove pending-card hydration, exact same-generation reconnect and the existing ExecutionGate at-most-once/result-unknown semantics across the supported Phase 6 process boundary.

### Desktop Frontend

- [x] Official registry Approval Card exists as a generic element; OpenDesign policy remains in a separate product adapter.
- [x] Only a strict current-Thread human interrupt replaces Composer; malformed/auto-review states never expose approval buttons.
- [x] Composer/follow-up/attachment/dictation/send/model/profile controls are absent from DOM/tab order while pending, but transcript/scroll/sidebar remain usable.
- [x] Single, ordered multi-action and parallel response flows use the correct public hooks and submit once in deterministic browser/backend coverage.
- [x] Thread option requires safe descriptor display; Frontend sends no descriptor/hash/authority state and persists no decision.
- [x] Duplicate click is locally locked, pending state is neutral, failure is retryable and only runtime state clearing restores Composer in deterministic/browser coverage.
- [x] `MyAssistant.tsx` remains the only production runtime/provider owner.

### End-to-end and operations

- [x] Locked compatibility suite remains green after the compatible LangGraph API
      lock upgrade; no private API or custom Frontend wire client is used.
- [x] Deterministic product browser tests prove UI/transport behavior and are labelled accordingly.
- [x] Explicit opt-in real offline E2B proves same-generation retained resume, once-only effect and exact cleanup.
- [x] Real Tauri WebView proves a visible Ask approval path, deny/once/thread
      submission, Thread/restart hydration, rapid duplicate suppression and zero owned
      residue. The 2026-09-13 restart/grant gate used the production UI, middleware,
      lifecycle and Workspace contracts with a deterministic test model/provider; the
      separate opt-in live E2B gate remains the hosted-provider evidence.
- [x] api-server/Tauri/Phase 3–5 regressions pass or any exact limitation remains explicitly open.
- [x] Current docs claim no more than the actual test layer proves.

Any missing real interrupt identity, reconnect match, stale/duplicate protection, decision checkpoint barrier, E2B cleanup, WebView evidence or owner regression keeps Phase 6 open. A rendered card, a 200 response, a fixture pass or a manually issued permit alone is not completion. Arbitrary hard-kill, power-loss and host-crash recovery are not Phase 6 completion criteria; they require a production-like PostgreSQL-backed Agent Server persistence/lifecycle scope and separate acceptance evidence.

## Phase 6 Exit Boundary

After completion, the product may claim that `ask_user` has a connected, durable user-facing Approval Card/resume path for the currently exposed Project tools in offline E2B. It still may not claim:

- MCP/RFEM Provider production execution or Provider-owned tool approval has been connected;
- Windows host commands/filesystem are available;
- `thread` is permanent/global or survives any binding/revision/generation mismatch;
- result-unknown side effects can be automatically retried;
- online Full Access actions create pending approvals; or
- arbitrary hard-kill, power-loss or host-crash recovery preserves the newest checkpoint; or
- production installer/packaging, PostgreSQL-backed Agent persistence and multi-worker/distributed approval CAS are complete.

Those capabilities require separate scope, evidence and, where ownership changes, a new accepted plan/ADR. Phase 6 must not pre-build them through generic process, IPC, network or grant escape hatches.

## Phase 6 Execution Outcome

### 2026-09-12 execution record with 2026-09-14 controlled-lifecycle closure

- Baseline observed before Phase 6 edits: branch
  `005-desktop-agent-product`, HEAD `d13ea47eead76ba996b4f28fdef2f0f04793f06a`,
  no pre-existing worktree entries in `git status --short`; Node `v24.21.0`,
  pnpm `11.25.0`, Python `3.12.10`.
- Read-only `pnpm exec shadcn view "@assistant-ui/elements-approval-card"`
  reported only existing `lucide-react` plus registry `elements-surfaces`; no
  dependency or lockfile change was made.
- `uv run --frozen python -m pytest -q
tests/agent/test_phase6_interface_characterization.py
tests/agent/test_official_approval_compatibility.py
tests/integration/test_phase0_grant_restart.py` completed successfully
  (19 tests). It records public interrupt identity/restart and parallel map
  behavior without changing product behavior.
- `pnpm run test:compatibility:approval` completed successfully: 6 passed.
  The initial 30-second tool capture showed an incomplete run; its focused
  `thread` case and subsequent full 60-second run passed, so it was not a
  compatibility failure.
- Task 1–6 and 8–10 implementation is present: strict public schema/safe
  projection; ordered checkpointed decisions, exact grants and permits;
  auth-first HTTP validation; original offline session resolution/reconnect;
  official registry Approval Card and current-Thread footer adapter. This is
  implementation progress, not a claim that every completion criterion passed.
- The registry source was installed with `pnpm dlx shadcn@latest add
'@assistant-ui/elements-approval-card' --yes`; the generated card was moved to
  the existing official elements directory. Its duplicate surfaces file matched
  the existing source and was removed. No Desktop dependency/lock upgrade.
- Regression-driven fixes preserve baseline permits in mixed batches, allow
  `once` without a Thread descriptor, reject omitted schema discriminators,
  validate auth before body consumption, and reject malformed legacy ids safely.
- Agent full `uv run --frozen python -m pytest -q`: **451 passed, 33 skipped**
  before the final fixture/test additions. Later focused owner command
  `uv run --frozen python -m pytest -q tests/agent tests/test_langgraph_config.py
tests/settings`: **396 passed**; `uv lock --check` passed. These counts are
  point-in-time results, not evidence that skipped external gates ran.
- Initial disposable HTTP `test_approval_execution_flow.py`: **3 passed** for
  deny/once/thread. The expanded restart/race run returned **5 passed, 2 failed**;
  the last two failed at API startup before approval execution. A sanitized
  diagnostic was added and focused restart/race re-verification is tracked below.
  The fake E2B SDK persists only owner-marked temporary provider data; async file
  access preserves LangGraph's blocking-I/O guard. No production SDK bypass.
- Real offline `live_e2b_approval`: **1 passed**. It used production
  middleware/session/gate and a deterministic model, retained exactly one hosted
  generation, recompiled the local harness, rejected a revision mismatch,
  reconnected the original mapping, denied one action and applied one exact byte
  result with one completed execution claim. API is a test port in this gate;
  this is not full HTTP process restart or WebView evidence.
- Explicit Phase 3–6 E2B regression command over
  `test_e2b_project_execution.py`, `test_e2b_permission_gate.py`,
  `test_e2b_online_generation.py`, `test_e2b_approval_resume.py`:
  **4 passed**. `live_permission_reviewer`: **1 passed**. Test-owned hosted
  resources were removed with exact correlation queries and zero remaining
  matches. No credentials or provider ids were copied into evidence.
- API full pytest through the isolated container runner `-ApiServer`:
  **154 passed, 6 skipped, 1 warning**. The worktree contains concurrent,
  unrelated API dependency/knowledge changes, which were preserved.
- Desktop typecheck passed; full Jest **53 suites / 231 tests passed** before
  two later hydration/stale-promise tests. Their focused parser/adapter run was
  **23 passed**. Standard Playwright full suite **21 passed**; approval tests in
  browser-mode **5 passed**; public hook/raw protocol compatibility **6 passed**.
- Desktop production build passed. Full lint initially found two restricted
  parent imports in new tests; both were changed to the required aliases and
  targeted lint passed. Full lint re-verification is tracked below.
- `pnpm run format:check` failed only on untouched `apps/desktop/AGENTS.md`.
  It was not reformatted. Targeted Phase 6 formatting and `git diff --check`
  passed at this checkpoint.
- Tauri `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`,
  `cargo test`, `cargo check` passed; the existing opt-in lifecycle smoke remains
  ignored. This does not prove visible approval interaction.
- `graphify update .` completed: 6,247 nodes, 14,142 edges, 452 communities;
  HTML was omitted by the normal large-graph bound. Documentation gates and
  final rebuild results are tracked below.
- One container left by a previously interrupted test command was identified by
  its exact `phase6.approval` label and removed. No operator database was touched.
- Follow-up exact-subsequent-grant and mixed-batch real HTTP tests: **2 passed**.
  One Thread grant permits a second identical action in the frozen context;
  mixed deny/once applies only the allowed bytes, and partial/reordered/duplicate
  responses return 422 before any fixture write. Grant mismatch unit coverage
  now changes exactly one context dimension at a time, including policy version.
- Full Desktop Jest re-verification: **53 suites / 233 passed**. Full lint,
  typecheck and a later targeted 4-suite / 30-test regression passed. Production
  static build and native `pnpm tauri build --no-bundle` passed; neither is
  visible WebView approval evidence or installer packaging.
- The SDK's automatic transport retry exhausted correctly, but its implicit
  interrupt selection then prevented retrying the same visible card. A RED/GREEN
  regression now passes the public `interruptId` option explicitly. Browser-mode
  full suite: **12 passed**; later focused Thread switching/keyboard/complete-wire
  assertions: **3 passed**. A subsequent complete approval browser run passed
  **14 tests** (standard suite **25 passed**); reload reopens the history item under existing UX;
  no run is submitted by hydration. No private runtime API or wire client added.
- Internal state reads include transcript/tool results, so their byte limit is
  now separate from the decision envelope: **8 MiB state / 64 KiB response**.
  Oversized state fails closed; a 100 KB transcript regression and focused
  approval/resolver/grant/middleware tests passed (**32 tests**).
- A fresh full Agent run encountered a collection error while concurrent
  plugin-runtime files were being added; no unrelated files were reverted.
  Full re-verification after the missing module appeared is tracked separately;
  the later full run is recorded below.
- One complete Agent Server run reached **485 passed, 40 skipped, 1 warning**
  in **5m29s** but had a transient failure in the pre-existing
  `test_server_generated_grant_survives_pending_and_completed_restart` process
  restart case; its immediate focused retry passed. A clean full rerun then
  reached **486 passed, 40 skipped, 1 warning** in **5m30s**.
- The isolated PostgreSQL/Agent HTTP matrix was re-run after the production
  `OpenProjectExecution` wrapper and ownership-metadata contract were reflected
  in their fixtures: **26 passed, 1 LangChain beta warning** in **11m57s**.
  It covers deny/once/thread, exact subsequent grants, ordered mixed batches,
  process restart, twenty duplicate-response races and Project execution.
- Final static/ownership checks passed: `graphify update .` rebuilt **6,626
  nodes, 14,993 edges and 479 communities** (HTML omitted by the large-graph
  bound); documentation fixture cases were **28/28**, repository documentation
  checks passed, `uv lock --check` and `git diff --check` passed. Production
  source/build scans found no fixture markers, raw approval bypass, Frontend
  `Command(update`, extra runtime owner, Tauri approval surface or test secret/path
  sentinels; `MyAssistant.tsx` is the only production runtime/provider owner.
- Desktop full `format:check` still fails only on the untouched
  `apps/desktop/AGENTS.md`; every affected Phase 6 file passes targeted
  Prettier. Tauri fmt/Clippy/test/check and native no-bundle build passed, but
  these compile/regression gates do not provide visible WebView approval evidence.
- **Deferred production-persistence scope:** arbitrary whole-process hard-kill,
  power-loss and host-crash acceptance are not part of the Phase 6 completion
  boundary accepted on 2026-09-14.
  The local development in-memory runtime flushes file persistence on a ten-second
  background loop and on graceful shutdown; a forced termination between those
  points can lose the newest checkpoint. Store-seam fault tests, sync run durability
  and controlled Tauri shutdown do not establish a stronger crash guarantee. That
  guarantee requires a separate production-like PostgreSQL-backed Agent Server
  persistence/lifecycle plan and acceptance matrix.
- The 2026-09-13 real Tauri follow-up closed the earlier Thread submission and
  cross-process hydration gaps. Official protocol-v2 `input.respond` does not
  carry durability, so the validated Agent-owned boundary now forwards approval
  resumes through the official runs contract with `durability="sync"`. Stable
  memoized runtime headers prevent Ready rerenders from replacing the hydrated
  StreamController. The existing Thread restored its transcript/card after a
  controlled process restart, resumed generation 1, stored one Thread grant and
  executed two exact actions. A same-tick duplicate activation created only one
  resume run and one effect.
- The Windows process-restart harness now launches the locked `langgraph`
  executable directly instead of treating `uv` as the service process. Its
  shutdown reaches the Agent lifespan and records persistence flush before the
  next process starts. The focused restart/persistence group passed **4 tests**;
  the final full Agent suite passed **488 tests, 40 skipped, 1 warning** in
  **6m40s**. This validates controlled restart, not arbitrary hard kill.
- Final Desktop verification passed: Jest **71 suites / 275 tests**, build,
  standard Playwright **27 tests**, browser-mode **15 tests**, public approval
  compatibility **6 tests**, typecheck and lint. Tauri fmt/Clippy/test/check also
  passed; the Rust library result was **42 passed, 1 ignored**.
- The Tauri follow-up used the same validated direct temporary Agent child plus
  in-directory config and isolated API/sandbox data. The repository
  `.langgraph_api` was not read, copied, cleared or overwritten. The pnpm wrapper
  still reports Windows exit code `4294967295` after the user closes the native
  window, but child logs and zero-listener checks now independently prove graceful
  Agent shutdown/flush and complete process-tree exit.
- **Phase 6 is complete as of 2026-09-14** for the accepted controlled lifecycle
  boundary: visible Ask approval, deny/once/thread, exact frozen offline resume,
  controlled stop/restart hydration and duplicate suppression. No subagents,
  worktree, stage, commit,
  merge or push were used. Concurrent plugin/knowledge/documentation edits are
  user-owned and outside this execution.
- Fresh closure verification on 2026-09-14 passed: Agent Server full pytest
  **490 passed, 41 skipped, 1 warning**; Desktop Jest **71 suites / 276 tests**,
  typecheck, lint and static build; standard Playwright **27/27**, browser-mode
  Playwright **15/15** and approval compatibility **6/6**; Tauri fmt, Clippy,
  test and check; documentation fixtures **28/28**, repository documentation,
  targeted Markdown formatting and `git diff --check`. Test listeners on
  `3000/8123/2024/9223` were zero after completion.
