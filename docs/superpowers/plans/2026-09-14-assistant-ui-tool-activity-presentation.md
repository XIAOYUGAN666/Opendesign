# OpenDesign Assistant UI Tool Activity Presentation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在现有 `@assistant-ui/react-langchain`、LangGraph interrupt/resume 与独立 Approval Card 线路上，实现 Codex 风格的 turn 用时折叠、Tool Timeline、单次 Tool Call disclosure 和消息内当前操作状态行；历史与 reload 后的完成用时来自 Agent Server checkpoint，待审批时只有现有 Approval Card 能提交决定，并完整保留消息内 `AssistantLoadingState` 与 viewport `TypingIndicator` 的现有视觉职责。

**Architecture:** Agent Server 新增只负责 presentation projection 的 `TurnActivityMiddleware`，用公开 middleware hooks 记录本轮起点、工具活动和 terminal boundary，并通过官方 `push_ui_message`/`ui_message_reducer` 把稳定 marker 关联到最后一个 tool-calling AIMessage。Desktop 继续由 `MyAssistant.tsx` 中唯一的 `useStreamRuntime`/`AssistantRuntimeProvider` 接收标准 LangGraph state、interrupt 和 UI message；一个严格 parser 与项目级 `ProjectAssistantMessage` 使用 `MessagePrimitive.PartByIndex` 把 boundary 前的活动放进经窄扩展的官方 `ToolTimeline`，boundary 后的最终回答留在折叠区外。通用工具 fallback 改为只读项目 renderer，审批提交仍只归 `ApprovalPresentation`。`ThinkingIndicator` 位于最后一条运行中 assistant message 的 content 后、footer 前，处于正常文档流并随消息滚动。

**Tech Stack:** Python 3.11+；Deep Agents 0.6.12、LangChain 1.4.0、langchain-core 1.6.2、LangGraph 1.2.11、LangGraph SDK 0.4.4；Next.js 16.3.3、React 19.2.8、TypeScript 6.0.3、assistant-ui React 0.15.17、assistant-ui React LangChain 0.0.28、`@langchain/react` 1.0.32、`@langchain/langgraph-sdk` 1.9.31、shadcn 4.19.1；pytest、Jest、Testing Library、Playwright、Tauri 2。

**Spec:** [OpenDesign：assistant-ui turn 用时、当前活动、工具调用、工具时间线与单一审批入口 Spec](../specs/2026-09-07-assistant-ui-tool-call-design.md)

## Inputs And Current Evidence

- [Current status](../../status.md)
- [Current architecture](../../architecture/overview.md)
- [Desktop architecture](../../../apps/desktop/docs/architecture.md)
- [Frontend engineering contract](../../../apps/desktop/docs/frontend-engineering.md)
- [Agent Server architecture](../../../apps/backend/agent-server/docs/architecture.md)
- [Testing contract](../../development/testing.md)
- [Tool Call Element](https://www.assistant-ui.com/elements/tool-call)
- [Tool Timeline Element](https://www.assistant-ui.com/elements/tool-timeline)
- [Thinking Indicator Element](https://www.assistant-ui.com/elements/thinking-indicator)
- [assistant-ui tools](https://www.assistant-ui.com/docs/copilots/tools)
- [LangChain custom middleware](https://docs.langchain.com/oss/python/langchain/middleware/custom)
- [LangGraph Generative UI](https://langchain-ai.github.io/langgraph/cloud/how-tos/generative_ui_react/)

Official pages and the live assistant-ui registry were checked on 2026-09-14. The registry currently declares these destinations:

```text
components/assistant-ui/elements/tool-call.tsx
components/assistant-ui/elements/tool-timeline.tsx
components/assistant-ui/elements/thinking-indicator.tsx
```

The current locked APIs also establish:

- `ToolCallMessagePartProps.status` is an object with `running | complete | incomplete | requires-action`; `isError` is independent and must win over a success-looking `complete` status.
- `ToolTimeline` derives a turn summary from `s.message.parts`, and official guidance requires suppressing duplicate per-part rendering when the timeline owns those parts.
- `ThinkingIndicator` is props-driven; assistant-ui does not provide a semantic phrase for the current task, so OpenDesign may derive only a bounded label from current public message status and tool parts.
- `MessagePrimitive.PartByIndex` is public in the locked package and accepts `{ index, components }`; its tool renderer registry still gives a named `part.toolUI` precedence over the fallback.
- `useStreamRuntime` defaults `uiStateKey` to `ui`, merges live UI events with persisted `values.ui`, groups them by parent message, and converts each UI message into `{ type: "data", name, data: props }`.
- current LangChain node-style hooks receive `(state, runtime)`; `Runtime.execution_info.run_id` is the public run identity populated from `RunnableConfig`, and node-style state updates pass through graph reducers.
- `push_ui_message` accepts the explicit `name`, `props`, `id`, `message`, and `state_key` inputs used by this plan, and `ui_message_reducer` is present in the locked LangGraph version.

## Planning Status

This is a forward-looking TDD implementation plan. No checkbox or expected result is evidence that the capability exists. At plan creation time no runtime source, test, dependency, configuration, lockfile, or long-term architecture/status document was changed by this task.

Baseline captured on 2026-09-14:

```text
branch: 005-desktop-agent-product
HEAD:   64a650cf55bdb896d3436bdd5cb3672c90da9a2d
```

The worktree is intentionally dirty. The implementation must treat every pre-existing tracked and untracked path as user-owned. Overlapping paths currently include `thread.aui.tsx`, its tests, `loading-state*`, `reasoning-panel*`, Desktop frontend documentation, `docs/status.md`, `docs/development/testing.md`, the accepted Spec, and earlier plans. Before every overlapping edit, read the current file and its current diff again; merge with it instead of restoring a baseline copy.

## Global Constraints

1. Work in the current session and current branch. Do not create a worktree or delegate this plan unless the user later changes that instruction.
2. Do not stage, commit, push, reset, clean, checkout, restore, rebase, or overwrite user-owned changes. Every task ends at a review checkpoint with a proposed commit title only.
3. Keep `apps/desktop/src/components/MyAssistant.tsx` as the sole `useStreamRuntime` and `AssistantRuntimeProvider` owner. Do not add a runtime, transport client, Zustand/Redux store, direct Thread-state fetch, or Tauri approval IPC.
4. Keep approval authority in Agent Server and the only user action surface in `apps/desktop/src/components/chat/approval-presentation.tsx`. Tool presentation may disclose a pending state but may not receive, retain, or call `addResult`, `resume`, or `respondToApproval`.
5. Do not modify `apps/backend/agent-server/app/agent/params/middleware/approval/**`, `apps/backend/agent-server/app/agent/plugin_runtime/**`, `apps/backend/api-server/**`, `apps/desktop/src-tauri/**`, or `apps/backend/plugins/**`. If implementation appears to require one of those changes, stop that task and reconcile the Spec first.
6. Do not modify `tool-fallback.aui.tsx` or `tool-group.aui.tsx`. The stock fallback remains available for other consumers; OpenDesign selects a new read-only fallback through `Thread.components`.
7. Install the three accepted assistant-ui Elements from the official registry source. The only accepted behavioral divergence is `ToolTimeline`'s optional `TimelineStep.id` and `renderStep` seam; preserve the stock path byte-for-behavior in tests.
8. Do not install or expose `MessageTiming` in this plan. The main `用时` value is server-owned graph wall-clock duration. Message stream telemetry remains a separately approved optional enhancement.
9. Preserve the visual `AssistantLoadingState` inside message content and the viewport `TypingIndicator` above the Composer. Add an `announce`/decorative switch only to prevent repeated live-region announcements while all three visuals coexist.
10. Never derive an activity phrase from hidden reasoning, arbitrary model prose, raw args/result, logs, localStorage, analytics, Provider internals, or filesystem inspection. Current activity labels come only from public message/thread status and the real bounded `toolName`.
11. Any missing, malformed, duplicate, unknown-version, mis-parented, or out-of-order boundary fails open to the existing complete message renderer. It must not hide final text, files, images, errors, specialized tool UI, or data UI.
12. Do not claim that browser E2E proves Tauri, that a deterministic fixture proves a production model/Provider call, or that a successful tool call proves RFEM. Record each evidence level literally.

## Frozen Contracts

The server-owned state shape is exactly:

```ts
export type TurnActivityStateV1 = Readonly<{
  schemaVersion: 1;
  activityId: string;
  initialRunId: string;
  userMessageId: string;
  assistantMessageId: string | null;
  boundaryParentMessageId: string | null;
  status: "running" | "completed";
  startedAt: string;
  hasToolActivity: boolean;
  completedAt?: string;
  elapsedMs?: number;
  elapsedKind: "graph_wall_clock";
  includesApprovalWait: true;
}>;
```

The Python middleware state contribution is exactly:

```python
class TurnActivityMiddlewareState(AgentState):
    turn_activity: NotRequired[dict[str, object]]
    ui: Annotated[list[AnyUIMessage], ui_message_reducer]
```

IDs are non-empty, contain no C0/DEL controls, and contain at most 512 Unicode code points. Times are RFC 3339 UTC strings ending in `Z`. `elapsedMs` is a non-negative JavaScript-safe integer. A running state has neither `completedAt` nor `elapsedMs`; a completed state has both. A persisted boundary is stricter: both assistant IDs are non-null, `hasToolActivity` is true, and its name is exactly `turn_activity_boundary`.

The middleware lifecycle is:

```text
before_agent
  -> create or safely reuse one running activity
after_model
  -> capture the first assistant tool message and latest tool-message parent
ApprovalPolicyMiddleware.aafter_model
  -> optionally interrupt after the capture is checkpointed
after_agent
  -> only on a real terminal path, finalize duration and push one stable boundary
```

The message DOM order is:

```text
MessagePrimitive.Root
  aui_assistant-message-content
    ToolTimeline and final answer parts
    AssistantLoadingState when no-text semantics require it
  AssistantThinkingStatus
  aui_assistant-message-footer
```

`AssistantThinkingStatus` is a sibling of the content/Timeline, not a child of `ToolTimeline.Content`, and it uses normal block flow. It must not use `fixed`, `sticky`, a portal, or a viewport-relative transform.

## Target File Map

New production files:

```text
apps/backend/agent-server/app/agent/params/middleware/turn_activity/__init__.py
apps/backend/agent-server/app/agent/params/middleware/turn_activity/contract.py
apps/backend/agent-server/app/agent/params/middleware/turn_activity/middleware.py
apps/desktop/src/components/assistant-ui/elements/tool-call.tsx
apps/desktop/src/components/assistant-ui/elements/tool-timeline.tsx
apps/desktop/src/components/assistant-ui/elements/thinking-indicator.tsx
apps/desktop/src/components/assistant-ui/elements/assistant-thinking-status.tsx
apps/desktop/src/lib/agent-server/turn-activity-contract.ts
apps/desktop/src/components/chat/tool-call-presentation.tsx
apps/desktop/src/components/chat/turn-activity-presentation.tsx
```

New tests:

```text
apps/backend/agent-server/tests/agent/test_turn_activity_middleware.py
apps/desktop/src/lib/agent-server/__tests__/turn-activity-contract.test.ts
apps/desktop/src/components/assistant-ui/elements/__tests__/tool-timeline.test.tsx
apps/desktop/src/components/assistant-ui/elements/__tests__/assistant-thinking-status.test.tsx
apps/desktop/src/components/chat/__tests__/tool-call-presentation.test.tsx
apps/desktop/src/components/chat/__tests__/turn-activity-presentation.test.tsx
apps/desktop/src/components/__tests__/thread-thinking-indicator.test.tsx
apps/desktop/tests/e2e/tool-activity.spec.ts
```

Existing files intentionally modified:

```text
apps/backend/agent-server/app/agent/params/middleware/factory.py
apps/backend/agent-server/tests/agent/test_params.py
apps/backend/agent-server/tests/fixtures/project_preflight_agent.py
apps/desktop/src/components/MyAssistant.tsx
apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx
apps/desktop/src/components/assistant-ui/elements/loading-state.aui.tsx
apps/desktop/src/components/assistant-ui/elements/typing-indicator.tsx
apps/desktop/src/components/assistant-ui/elements/__tests__/thread-assistant-indicator.test.tsx
apps/desktop/src/components/__tests__/thread-typing-indicator.test.tsx
apps/desktop/playwright.browser.config.ts
apps/desktop/docs/architecture.md
apps/desktop/docs/frontend-engineering.md
apps/backend/agent-server/docs/architecture.md
docs/status.md
docs/development/testing.md
```

`apps/desktop/playwright.browser.config.ts` is included because its current `testMatch` is an explicit allowlist; without adding `tool-activity.spec.ts`, the documented browser gate would silently omit the new test.

---

## Task 1: Protect The Dirty Baseline And Reconfirm Official Source

**Files:**

- Read: all paths in Target File Map
- Read: `apps/desktop/components.json`
- Read: `apps/desktop/package.json`
- Read: `apps/backend/agent-server/pyproject.toml`
- Do not modify a runtime file in this task

- [ ] Run the repository and overlap inventory before editing anything:

```powershell
cd D:\AI\Opendesign
git status --short
git diff --name-only
git diff -- apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx
git diff -- apps/desktop/src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx
git diff -- apps/desktop/docs/frontend-engineering.md
git diff -- docs/status.md docs/development/testing.md
```

Expected: preserve every existing diff; do not format unrelated paths.

- [ ] Confirm the currently resolved framework and registry paths:

```powershell
cd D:\AI\Opendesign\apps\desktop
pnpm exec shadcn info --json
pnpm exec shadcn view "@assistant-ui/elements-tool-call"
pnpm exec shadcn view "@assistant-ui/elements-tool-timeline"
pnpm exec shadcn view "@assistant-ui/elements-thinking-indicator"
```

Expected: `srcDirectory=true`, alias `@`, and the three registry paths listed in Target File Map.

- [ ] Preview each official install without writing:

```powershell
pnpm dlx shadcn@latest add "@assistant-ui/elements-tool-call" --dry-run
pnpm dlx shadcn@latest add "@assistant-ui/elements-tool-timeline" --dry-run
pnpm dlx shadcn@latest add "@assistant-ui/elements-thinking-indicator" --dry-run
```

Expected: only the three element files and already-owned registry dependencies are proposed. If the preview proposes overwriting an existing dirty file or adding an unexpected dependency, stop before installation and compare the registry item explicitly.

- [ ] Record versions from `package.json`, `pnpm-lock.yaml`, `pyproject.toml`, and `uv.lock`; do not upgrade them as part of this feature.

- [ ] Record review checkpoint `chore: freeze tool activity integration baseline`. Do not stage or commit.

## Task 2: Define The Agent Server Turn Activity Contract

**Files:**

- Create: `apps/backend/agent-server/app/agent/params/middleware/turn_activity/__init__.py`
- Create: `apps/backend/agent-server/app/agent/params/middleware/turn_activity/contract.py`
- Create: `apps/backend/agent-server/tests/agent/test_turn_activity_middleware.py`

- [ ] Write failing contract tests first. Cover all of these cases in `test_turn_activity_middleware.py`:

  - a valid running value serializes with the exact camel-case keys and no completion keys;
  - a valid completed no-tool value has completion fields but produces no boundary;
  - a valid completed tool value produces a boundary with non-null assistant IDs;
  - empty, control-containing, and 513-code-point IDs fail;
  - timestamps without `Z`, invalid calendar timestamps, negative elapsed values, floats, booleans, and values above `Number.MAX_SAFE_INTEGER` fail;
  - running values containing completion fields fail;
  - completed values missing either completion field fail;
  - extra keys fail;
  - elapsed calculation clamps a backward clock to zero.

- [ ] Run the RED test:

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q tests/agent/test_turn_activity_middleware.py
```

Expected: collection fails because `app.agent.params.middleware.turn_activity` does not exist.

- [ ] Implement `contract.py` with Pydantic models and pure helpers. Keep Python field names snake_case and public aliases camelCase:

```python
MAX_SAFE_INTEGER = 9_007_199_254_740_991

class TurnActivityStateV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    schema_version: Literal[1] = Field(default=1, alias="schemaVersion")
    activity_id: str = Field(alias="activityId")
    initial_run_id: str = Field(alias="initialRunId")
    user_message_id: str = Field(alias="userMessageId")
    assistant_message_id: str | None = Field(default=None, alias="assistantMessageId")
    boundary_parent_message_id: str | None = Field(
        default=None, alias="boundaryParentMessageId"
    )
    status: Literal["running", "completed"]
    started_at: str = Field(alias="startedAt")
    has_tool_activity: bool = Field(default=False, alias="hasToolActivity")
    completed_at: str | None = Field(default=None, alias="completedAt")
    elapsed_ms: int | None = Field(default=None, alias="elapsedMs")
    elapsed_kind: Literal["graph_wall_clock"] = Field(
        default="graph_wall_clock", alias="elapsedKind"
    )
    includes_approval_wait: Literal[True] = Field(
        default=True, alias="includesApprovalWait"
    )

    def storage_value(self) -> dict[str, object]:
        return self.model_dump(by_alias=True, mode="json", exclude_none=True)
```

- [ ] Add concrete helpers with these exact public signatures and deterministic injection points:

  - `new_running_activity(*, activity_id: str, initial_run_id: str, user_message_id: str, now: datetime) -> TurnActivityStateV1`
  - `record_tool_activity(activity: TurnActivityStateV1, *, assistant_message_id: str, boundary_parent_message_id: str) -> TurnActivityStateV1`
  - `complete_activity(activity: TurnActivityStateV1, *, now: datetime) -> TurnActivityStateV1`
  - `boundary_from_activity(activity: TurnActivityStateV1) -> TurnActivityBoundaryV1 | None`

  `new_running_activity` and `complete_activity` must normalize UTC with millisecond precision and a terminal `Z`. `record_tool_activity` returns a validated copy instead of mutating the input. `boundary_from_activity` returns `None` unless the activity is completed, has tools, and both assistant IDs are valid; otherwise it returns the exact v1 boundary payload declared above.

- [ ] Export only the contract models, helper functions, and `TurnActivityMiddleware` factory from the package `__init__.py`; do not re-export approval types.

- [ ] Run the focused contract tests again and require all to pass.

- [ ] Record review checkpoint `feat(agent): define turn activity v1 contract`. Do not stage or commit.

## Task 3: Implement Start And Resume Identity In `before_agent`

**Files:**

- Create: `apps/backend/agent-server/app/agent/params/middleware/turn_activity/middleware.py`
- Modify: `apps/backend/agent-server/tests/agent/test_turn_activity_middleware.py`

- [ ] Add failing tests for `before_agent` before writing the hook:

  - `Runtime.execution_info.run_id` becomes `initialRunId` and is never accepted from state or Frontend input;
  - the last valid `HumanMessage.id` becomes `userMessageId`;
  - a missing run ID or HumanMessage ID yields no activity update;
  - same `initialRunId` plus same last HumanMessage reuses a running activity;
  - a new HumanMessage or terminal activity creates a new `activityId` and `startedAt`;
  - a different physical run ID reuses the original activity only when `pending_permission_actions` is non-empty, the stored boundary parent is the last tool-calling AIMessage, and pending tool-call IDs match that message;
  - a different run without that exact pending relationship creates a new activity;
  - resume reuse keeps the original `startedAt`, so approval wait remains included.

- [ ] Construct deterministic middleware instances in tests with injected factories:

```python
middleware = TurnActivityMiddleware(
    now=lambda: datetime(2026, 9, 14, 4, 0, 0, tzinfo=timezone.utc),
    new_id=lambda: "activity-1",
)
runtime = Runtime(
    execution_info=ExecutionInfo(
        checkpoint_id="checkpoint-1",
        checkpoint_ns="",
        task_id="task-1",
        thread_id="thread-1",
        run_id="run-1",
    )
)
```

- [ ] Run the new `before_agent` tests and confirm RED failures for missing behavior, not fixture/import errors.

- [ ] Implement `TurnActivityMiddlewareState` and the middleware constructor:

```python
class TurnActivityMiddlewareState(AgentState):
    turn_activity: NotRequired[dict[str, object]]
    ui: Annotated[list[AnyUIMessage], ui_message_reducer]

class TurnActivityMiddleware(
    AgentMiddleware[TurnActivityMiddlewareState, object]
):
    state_schema = TurnActivityMiddlewareState

    def __init__(
        self,
        *,
        now: Callable[[], datetime] | None = None,
        new_id: Callable[[], str] | None = None,
    ) -> None:
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._new_id = new_id or (lambda: str(uuid4()))
```

- [ ] Implement `before_agent(state, runtime)` as a pure decision over checkpointed state plus `runtime.execution_info.run_id`. Validate an existing dict with `TurnActivityStateV1.model_validate`; an invalid existing value is ignored rather than repaired. Extract pending IDs only from `pending_permission_actions[*].publicAction.tool_call_id`, require a unique non-empty set, and compare it to the last tool-calling AIMessage's tool IDs. Do not read `effective_run_context` or mutate approval state.

- [ ] Run the focused file and require the `before_agent` tests to pass.

- [ ] Record review checkpoint `feat(agent): start and resume turn activity`. Do not stage or commit.

## Task 4: Capture Tool Activity Before Approval Interrupts

**Files:**

- Modify: `apps/backend/agent-server/app/agent/params/middleware/turn_activity/middleware.py`
- Modify: `apps/backend/agent-server/tests/agent/test_turn_activity_middleware.py`

- [ ] Add failing `after_model` tests for:

  - the first valid tool-calling `AIMessage.id` fixes `assistantMessageId`;
  - each later tool-calling AIMessage updates only `boundaryParentMessageId`;
  - no-tool model output leaves the activity unchanged;
  - missing/invalid AIMessage IDs, empty/duplicate tool-call IDs, stale HumanMessage slices, invalid activity state, and already-completed activity produce no update;
  - multiple tools in one AIMessage remain one activity and retain their original order;
  - the update contains no args, results, approval option, Provider metadata, or secret-bearing payload.

- [ ] Run the selected tests and confirm RED.

- [ ] Implement `after_model(state, runtime)` using the last AIMessage in the current HumanMessage slice. It must return only:

```python
{"turn_activity": updated.storage_value()}
```

It must not call a model/tool, wrap a request, emit an interrupt, or update `pending_permission_actions`.

- [ ] Add a composition characterization test showing LangChain's reverse `after_model` ordering. Use two probe middlewares in list order `[approval_probe, turn_probe]`, invoke one fake model response, and require the trace to equal:

```python
["turn_activity.after_model", "approval.after_model"]
```

- [ ] Run that test against the locked packages. If the ordering differs, stop and revise the placement contract rather than moving the approval implementation.

- [ ] Run the complete `test_turn_activity_middleware.py` file.

- [ ] Record review checkpoint `feat(agent): checkpoint tool activity before approval`. Do not stage or commit.

## Task 5: Finalize Terminal Duration And Persist One Boundary

**Files:**

- Modify: `apps/backend/agent-server/app/agent/params/middleware/turn_activity/middleware.py`
- Modify: `apps/backend/agent-server/tests/agent/test_turn_activity_middleware.py`

- [ ] Add failing `after_agent` tests for the full terminal matrix:

| State                                                                     | Expected update | Boundary              |
| ------------------------------------------------------------------------- | --------------- | --------------------- |
| running, no tools, final AI without tool calls                            | completed state | none                  |
| running, tools captured, final AI without tool calls, no pending approval | completed state | one                   |
| pending approval exists                                                   | none            | none                  |
| last AI still has tool calls                                              | none            | none                  |
| assistant/boundary IDs do not form one unique slice after `userMessageId` | none            | none                  |
| invalid or completed activity                                             | none            | none                  |
| exception/cancel before `after_agent`                                     | hook not called | none                  |
| repeated terminal hook with the same activity                             | no duplicate ID | stable reducer update |

- [ ] Monkeypatch the module-local `push_ui_message` in unit tests and assert the exact call:

```python
push_ui_message(
    "turn_activity_boundary",
    boundary.storage_value(),
    id=f"turn-activity:{boundary.activity_id}",
    message=boundary_parent_message,
    state_key="ui",
)
```

- [ ] Assert the parent object is the exact last tool-calling `AIMessage`, not the final answer, first tool call, HumanMessage, or a reconstructed message.

- [ ] Implement `after_agent`. Complete the state for no-tool turns without emitting UI. For tool turns, first prove this ordered slice:

```text
matching HumanMessage
  -> first tool-calling AIMessage == assistantMessageId
  -> zero or more model/tool messages
  -> last tool-calling AIMessage == boundaryParentMessageId
  -> final AIMessage with no tool_calls
```

Any ambiguity returns no terminal update and no marker. Do not invent a completion marker in an exception handler.

- [ ] Use the stable UI ID `turn-activity:<activityId>` and the `ui` reducer. Do not return a second copy of the UI message in the hook update after `push_ui_message` has written it.

- [ ] Run the focused file twice to expose accidental process-global or ordering dependence.

- [ ] Record review checkpoint `feat(agent): persist terminal turn boundary`. Do not stage or commit.

## Task 6: Wire Middleware Without Moving Existing Owners

**Files:**

- Modify: `apps/backend/agent-server/app/agent/params/middleware/factory.py`
- Modify: `apps/backend/agent-server/tests/agent/test_params.py`
- Modify: `apps/backend/agent-server/tests/agent/test_turn_activity_middleware.py`

- [ ] Change the expected middleware list in `test_params.py` first:

```python
assert middleware_type_names == [
    "runtime_tool_selector",
    "ToolCallLimitMiddleware",
    "ToolRetryMiddleware",
    "ApprovalPolicyMiddleware",
    "TurnActivityMiddleware",
    "dynamic_model_switcher",
    "ModelRetryMiddleware",
    "ModelCallLimitMiddleware",
    "current_user_time",
]
```

Update the index-based assertions for model retry and model limit to their new positions. Run the focused test and confirm it fails because the new middleware is absent.

- [ ] Add `create_turn_activity_middleware()` immediately after the existing `approval` instance in `factory.py`. Do not reorder any other middleware:

```python
middleware = [
    create_runtime_tool_selection_middleware(),
    ToolCallLimitMiddleware(
        tool_name="task",
        run_limit=_MAX_SUBAGENT_DELEGATIONS_PER_RUN,
        exit_behavior="continue",
    ),
    create_tool_retry_middleware(),
    approval,
    create_turn_activity_middleware(),
    create_runtime_model_middleware(model_environment, logger),
    create_model_retry_middleware(),
    ModelCallLimitMiddleware(
        run_limit=_MAX_MODEL_CALLS_PER_RUN,
        exit_behavior="end",
    ),
    create_current_user_time_middleware(),
]
```

- [ ] Add an integration test with a checkpointer that pauses in approval, reloads the state, resumes with a different physical run ID, and proves `activityId`, `initialRunId`, and `startedAt` remain stable while `elapsedMs` includes the paused interval.

- [ ] Add a branch/retry test proving a terminal activity followed by a new user message receives a new stable UI ID and cannot reuse the old boundary.

- [ ] Run focused and full deterministic Agent Server gates:

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q tests/agent/test_turn_activity_middleware.py tests/agent/test_params.py
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

Expected: all deterministic tests pass; existing opt-in live tests may remain skipped and must be recorded as skipped.

- [ ] Record review checkpoint `feat(agent): attach turn activity middleware`. Do not stage or commit.

## Task 7: Install The Three Official assistant-ui Elements

**Files:**

- Create from registry: `apps/desktop/src/components/assistant-ui/elements/tool-call.tsx`
- Create from registry: `apps/desktop/src/components/assistant-ui/elements/tool-timeline.tsx`
- Create from registry: `apps/desktop/src/components/assistant-ui/elements/thinking-indicator.tsx`
- Inspect only if changed: `apps/desktop/pnpm-lock.yaml`
- Inspect only if changed: `apps/desktop/src/components/assistant-ui/elements/surfaces.tsx`
- Inspect only if changed: `apps/desktop/src/components/assistant-ui/utils/range.ts`

- [ ] Capture `git status --short` immediately before installation.

- [ ] Install one item at a time from `apps/desktop`, without `--overwrite`:

```powershell
cd D:\AI\Opendesign\apps\desktop
pnpm dlx shadcn@latest add "@assistant-ui/elements-tool-call"
git status --short
pnpm dlx shadcn@latest add "@assistant-ui/elements-tool-timeline"
git status --short
pnpm dlx shadcn@latest add "@assistant-ui/elements-thinking-indicator"
git status --short
```

- [ ] After each command, compare the created file to `pnpm exec shadcn view`. If Windows flattens a registry path, move only the just-created confirmed file into `src/components/assistant-ui/elements/` and remove only that confirmed erroneous copy. Do not move or delete any path discovered by a wildcard.

- [ ] Require that `surfaces.tsx`, `utils/range.ts`, `components.json`, `package.json`, and `pnpm-lock.yaml` remain unchanged unless the live registry demonstrates a real new dependency. Stop for review rather than accepting a broad dependency update.

- [ ] Run the registry source through current formatting and type checking before local extension:

```powershell
pnpm exec prettier --check src/components/assistant-ui/elements/tool-call.tsx src/components/assistant-ui/elements/tool-timeline.tsx src/components/assistant-ui/elements/thinking-indicator.tsx
pnpm run typecheck
```

- [ ] Record review checkpoint `feat(desktop): add official assistant ui activity elements`. Do not stage or commit.

## Task 8: Add The Narrow `ToolTimeline` Render Seam

**Files:**

- Modify: `apps/desktop/src/components/assistant-ui/elements/tool-timeline.tsx`
- Create: `apps/desktop/src/components/assistant-ui/elements/__tests__/tool-timeline.test.tsx`

- [ ] Write RED tests that render the installed stock component and require:

  - without `renderStep`, the same icon, verb, chip, shimmer, visible-step clamp, stats row, and `step.chip` key fallback remain;
  - `id` is optional and duplicate chips remain distinct when unique IDs are provided;
  - `renderStep` receives `{ step, index, active }` for every visible step in order;
  - a `null` return produces no default row;
  - hidden steps do not invoke `renderStep`;
  - only the last visible step receives `active=true` while streaming;
  - reduced-motion classes and the controlled `open/onOpenChange` contract remain.

- [ ] Run the test and confirm it fails only because `id/renderStep` are absent.

- [ ] Add exactly these public types:

```ts
export interface TimelineStep {
  id?: string;
  verb: string;
  chip: string;
  icon: LucideIcon;
}

export interface ToolTimelineStepContext {
  step: TimelineStep;
  index: number;
  active: boolean;
}

export interface ToolTimelineProps {
  steps: readonly TimelineStep[];
  visibleSteps: number;
  streaming: boolean;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  restingLabel: string;
  activeLabel: string;
  stats: TimelineStat[];
  renderStep?: (context: ToolTimelineStepContext) => ReactNode;
  className?: string;
}
```

- [ ] Refactor only the visible-step body into a stock default row and select it like this:

```tsx
const body = renderStep ? (
  renderStep({ step, index, active })
) : (
  <DefaultTimelineStep step={step} active={active} />
);

return <Fragment key={step.id ?? step.chip}>{body}</Fragment>;
```

Add a file-top comment naming the local `id/renderStep` seam. Do not import assistant runtime, LangGraph, approval, MCP, product state, or project components into the registry file.

- [ ] Run the focused test, typecheck, and a live registry diff review. Require the default-path snapshots/DOM assertions to remain unchanged.

- [ ] Record review checkpoint `feat(desktop): allow timeline step body rendering`. Do not stage or commit.

## Task 9: Implement The Strict Frontend Contract And Duration Formatter

**Files:**

- Create: `apps/desktop/src/lib/agent-server/turn-activity-contract.ts`
- Create: `apps/desktop/src/lib/agent-server/__tests__/turn-activity-contract.test.ts`

- [ ] Write RED tests for the same valid/invalid matrix as the Python contract. Add cross-language JSON fixtures inline in the test so a Python-produced camel-case value parses without key translation.

- [ ] Add tests for boundary data parts:

```ts
{
  type: "data",
  name: "turn_activity_boundary",
  data: completedToolActivity,
}
```

Require an exact name, a completed tool activity, non-null assistant IDs, and no extra keys. A similarly shaped `data` part with another name is ordinary content, not a boundary.

- [ ] Add duration tests for `0s`, `32s`, `5m 32s`, `1h 05m 32s`, flooring milliseconds, an accessible Chinese label, and rejection of invalid/overflowing input.

- [ ] Run the RED test and confirm the missing module is the only collection failure.

- [ ] Implement and export this closed surface:

```ts
export type TurnActivityStateV1 = Readonly<{
  schemaVersion: 1;
  activityId: string;
  initialRunId: string;
  userMessageId: string;
  assistantMessageId: string | null;
  boundaryParentMessageId: string | null;
  status: "running" | "completed";
  startedAt: string;
  hasToolActivity: boolean;
  completedAt?: string;
  elapsedMs?: number;
  elapsedKind: "graph_wall_clock";
  includesApprovalWait: true;
}>;

export type TurnActivityParseResult =
  | Readonly<{ status: "valid"; value: TurnActivityStateV1 }>
  | Readonly<{ status: "invalid" }>;

export function parseTurnActivity(value: unknown): TurnActivityParseResult;
export function parseTurnActivityBoundary(
  part: ThreadAssistantMessagePart,
): TurnActivityParseResult;
export function formatTurnDuration(
  elapsedMs: number,
): Readonly<{ compact: string; accessible: string }> | undefined;
```

- [ ] Implement exact-key checking with `Object.keys` sets, Unicode code-point length with `[...value].length`, C0/DEL rejection, an RFC 3339 UTC `Z` pattern plus `Date.parse`, and `Number.isSafeInteger`. Never coerce strings to numbers or dates.

- [ ] Run the focused test, typecheck, and Prettier.

- [ ] Record review checkpoint `feat(desktop): parse turn activity contract`. Do not stage or commit.

## Task 10: Replace The Project Tool Fallback With A Read-Only Presentation

**Files:**

- Create: `apps/desktop/src/components/chat/tool-call-presentation.tsx`
- Create: `apps/desktop/src/components/chat/__tests__/tool-call-presentation.test.tsx`
- Read only: `apps/desktop/src/components/assistant-ui/elements/tool-fallback.aui.tsx`

- [ ] Write RED tests before the component exists. Cover:

  - running and `complete + !isError` use official `ToolCall` with controlled open state;
  - `isError` wins over every status and never displays a success check;
  - `requires-action`, cancelled, other incomplete, and unknown combinations use a neutral/error read-only disclosure;
  - a pending disclosure starts open; other exceptional disclosures start closed;
  - `false`, `0`, `""`, `null`, objects, arrays, `undefined` while running, `undefined` after completion, and a circular value all produce the specified text;
  - request uses `argsText` exactly and does not reconstruct from `args`;
  - long `toolName`, request, and result wrap/scroll without writing to storage or logs;
  - provided `addResult`, `resume`, and `respondToApproval` spies are never called after every rendered button is activated;
  - the DOM contains no `Allow`, `Deny`, `允许`, `拒绝`, `ToolFallbackApproval`, confirmation, or retry action.

- [ ] Run RED and confirm the missing project renderer is the expected failure.

- [ ] Implement the renderer with an explicit destructuring boundary and no rest props:

```tsx
export const ProjectToolCallPresentation: ToolCallMessagePartComponent = ({
  toolCallId,
  toolName,
  args,
  argsText,
  result,
  status,
  isError,
  timing,
}) => {
  void toolCallId;
  void args;
  void timing;
  return selectToolPresentation({
    toolName,
    argsText,
    result,
    status,
    isError,
  });
};
```

The three action callbacks are deliberately absent from the destructuring list and must not appear elsewhere in this file.

- [ ] Export `toDisplayText(value, phase)` as a pure helper. Use `JSON.stringify(value, null, 2)` inside `try/catch`; distinguish `undefined` while running from completed-without-displayable-result; preserve `false`, `0`, empty string, and `null` exactly.

- [ ] For normal states, pass only strings and controlled state into `ToolCall`:

```tsx
<ToolCall
  label="已调用工具"
  activeLabel="正在调用工具"
  query={toolName}
  request={argsText}
  result={toDisplayText(result, status.type)}
  running={status.type === "running"}
  open={open}
  onOpenChange={setOpen}
  className="max-w-none"
/>
```

- [ ] Implement `ProjectToolStateDisclosure` from `ToolFallbackRoot`, `ToolFallbackContent`, `ToolFallbackArgs`, and `ToolFallbackResult` plus a local status-aware trigger. Do not render or import `ToolFallbackApproval`. Use fixed labels `工具调用失败`, `工具等待审批`, `工具调用已取消`, `工具调用未完成`, and `工具状态不可用`; include the static pending text `正在等待审批，请在审批卡中作出决定。`.

- [ ] Run the focused tests, then prove the action boundary statically:

```powershell
rg -n "addResult|resume|respondToApproval|ToolFallbackApproval" src/components/chat/tool-call-presentation.tsx
```

Expected: zero matches.

- [ ] Record review checkpoint `feat(desktop): render tool calls without approval actions`. Do not stage or commit.

## Task 11: Add The Message-Local Thinking Projection And Decorative Modes

**Files:**

- Create: `apps/desktop/src/components/assistant-ui/elements/assistant-thinking-status.tsx`
- Create: `apps/desktop/src/components/assistant-ui/elements/__tests__/assistant-thinking-status.test.tsx`
- Modify: `apps/desktop/src/components/assistant-ui/elements/loading-state.aui.tsx`
- Modify: `apps/desktop/src/components/assistant-ui/elements/typing-indicator.tsx`
- Modify: `apps/desktop/src/components/assistant-ui/elements/__tests__/loading-state.aui.test.tsx`

- [ ] Write pure RED tests for this exact label decision:

```ts
export function deriveThinkingLabel(input: ThinkingInput): string | undefined {
  if (
    !input.messageIsLast ||
    !input.messageRunning ||
    !input.threadRunning ||
    input.paused
  ) {
    return undefined;
  }

  const runningTools = input.parts.filter(
    (part) => part.type === "tool-call" && part.status.type === "running",
  );
  if (runningTools.length === 1) {
    return `正在运行工具 · ${runningTools[0]!.toolName}`;
  }
  if (runningTools.length > 1) {
    return `正在运行 ${runningTools.length} 个工具`;
  }
  if (input.parts.length === 0) return "正在思考";

  const last = input.parts.at(-1);
  if (last?.type === "text" || last?.type === "reasoning") return undefined;
  return "正在继续处理";
}
```

Add cases proving `requires-action` and completed tool parts do not count as running tools, and `result === undefined` is not used as the running test.

- [ ] Add component tests requiring `ThinkingIndicator` to receive `elapsed={undefined}`, `data-slot="aui_assistant-thinking-status"`, `role="status"`, `aria-live="polite"`, a bounded/title-preserving tool label, and no `setInterval` call.

- [ ] Run RED, then implement `useAssistantThinkingLabel(paused)` with one `useAuiState` selector over `s.message.isLast`, `s.message.status`, `s.message.parts`, and `s.thread.isRunning`. The selector must not read persistent `turn_activity.status` to infer liveness.

- [ ] Add `announce?: boolean` to `AssistantLoadingState` and `TypingIndicator`. When false, preserve all visual markup/animation but expose `aria-hidden="true"` and no `role=status`/`aria-live`/status label. When true, preserve their current accessible names.

- [ ] Keep reduced-motion behavior on all three visuals. Do not alter the loader's 120 ms visual tick, dot count, viewport variant, or theme surface.

- [ ] Run the focused tests and verify fake timers return to zero after unmount.

- [ ] Record review checkpoint `feat(desktop): project current assistant activity`. Do not stage or commit.

## Task 12: Extract One Shared Assistant Message Shell

**Files:**

- Modify: `apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx`
- Modify: `apps/desktop/src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx`
- Modify: `apps/desktop/src/components/assistant-ui/elements/__tests__/thread-assistant-indicator.test.tsx`
- Modify: `apps/desktop/src/components/__tests__/thread-typing-indicator.test.tsx`
- Create: `apps/desktop/src/components/__tests__/thread-thinking-indicator.test.tsx`

- [ ] Re-read the current dirty diff for all four existing files before editing. Preserve the current `AssistantLoadingState`, `StaticReasoningGroup`, `StreamingTextPart`, TodoList, Composer, footer, branch picker, action bar, error, class names, and `content-visibility` behavior.

- [ ] Add RED DOM-order tests for:

```text
aui_assistant-message-content
  precedes aui_assistant-thinking-status
aui_assistant-thinking-status
  precedes aui_assistant-message-footer
aui_assistant-thinking-status
  is inside aui_assistant-message-root
aui_assistant-thinking-status
  is outside tool-timeline and aui_thread-viewport-footer
```

Use `compareDocumentPosition` and ancestor selectors; do not rely on screenshot pixel coordinates.

- [ ] Add RED behavior tests proving:

  - empty live assistant content displays `AssistantLoadingState`, message-local `正在思考`, and viewport dots simultaneously;
  - the three visuals expose exactly one live `role=status`, owned by `AssistantThinkingStatus`;
  - a running tool changes the message-local label and naturally removes viewport dots after the first real part;
  - a final text/reasoning part hides the message-local status and content loader;
  - pending approval, completed, failed, cancelled, non-last message, and non-running Thread show no message-local status;
  - collapsing a sibling Timeline does not hide the status;
  - the status root has no `fixed`, `sticky`, portal, or viewport-transform behavior and therefore scrolls with the message.

- [ ] Extract and export this internal composition boundary from `thread.aui.tsx`:

```tsx
export function AssistantMessageShell({
  children,
  afterContent,
}: PropsWithChildren<{ afterContent?: ReactNode }>) {
  return (
    <MessagePrimitive.Root
      data-slot="aui_assistant-message-root"
      data-role="assistant"
    >
      <div data-slot="aui_assistant-message-content">
        {children}
        <MessageError />
      </div>
      {afterContent}
      <div data-slot="aui_assistant-message-footer">
        <BranchPicker />
        <AssistantActionBar />
      </div>
    </MessagePrimitive.Root>
  );
}
```

The actual implementation must retain every current class string on the corresponding node. The snippet fixes ownership and order, not abbreviated styling.

- [ ] Rename the existing message body to exported `DefaultAssistantMessage`. Keep the exact `GroupedParts` grouping and `indicator="no-text"` behavior. Its `case "indicator"` renders `AssistantLoadingState` in decorative mode because the shared message-local Thinking Indicator owns the live announcement.

- [ ] Render viewport `TypingIndicator` in decorative mode when `isWaitingForAssistantContent` is true. Keep it in `ThreadViewportControl`, above the Composer, and retain ScrollToBottom/TodoList switching.

- [ ] Run the five focused Thread/indicator tests and typecheck. Compare the default path DOM with the pre-task test expectations except for the intentional new sibling status and accessibility attributes.

- [ ] Record review checkpoint `refactor(desktop): share assistant message shell`. Do not stage or commit.

## Task 13: Partition Activity And Compose The Project Message

**Files:**

- Create: `apps/desktop/src/components/chat/turn-activity-presentation.tsx`
- Create: `apps/desktop/src/components/chat/__tests__/turn-activity-presentation.test.tsx`
- Read: `apps/desktop/src/lib/agent-server/approval-contract.ts`

- [ ] Write pure RED tests for `partitionTurnActivityMessage` before adding the component. Require:

  - one valid completed boundary partitions activity indices before the marker, absorbs only the immediately following reasoning prefix, omits the marker, and leaves the first answer-capable part plus all later parts outside;
  - a tool-call after the boundary fails open;
  - multiple markers, unknown versions, mismatched assistant IDs, invalid parent IDs, a marker before its tool, and no answer-capable part with malformed ordering fail open;
  - a matching running state with tools but no marker treats current parts as activity;
  - a running state for another message does nothing;
  - legacy/no-tool messages do nothing;
  - every real part index appears exactly once across activity/final output except the one trusted marker;
  - empty/duplicate `toolCallId` or index loss fails the entire message open.

- [ ] Write segment RED tests. `ActivitySegment` is exact:

```ts
export type ActivitySegment = TimelineStep &
  Readonly<{
    partIndices: readonly number[];
  }>;
```

Each tool call ends one segment; the first segment starts at the activity start, later segments start after the preceding call, and the last segment absorbs the remaining process parts. Each segment uses `id=toolCallId`, `chip=toolName`, a generic tool icon, and the fixed state verb from the Spec.

- [ ] Write component RED tests for:

  - one outer Timeline per assistant turn and one rendered copy of every tool part;
  - `MessagePrimitive.PartByIndex` receives absolute indices and a stable components map;
  - named `part.toolUI` remains ahead of `ProjectToolCallPresentation`;
  - data/file/image/text/reasoning order is preserved;
  - final answer is visible while Timeline is collapsed;
  - completed history initially collapses; active/waiting initially expands;
  - active to completed auto-collapses once only when the user has not toggled;
  - one user toggle latches local preference through subsequent stream updates;
  - reload/remount may reset local open preference;
  - active time ticks once per second from `startedAt`; final time uses only server `elapsedMs` and never ticks;
  - invalid/negative/overflow clock differences omit the number but retain `正在处理` or `等待审批`;
  - a matching valid approval interrupt selects `等待审批`, hides dynamic indicators, and leaves the Approval Card outside this component;
  - malformed activity data returns the complete `DefaultAssistantMessage` and loses no content.

- [ ] Run RED and confirm missing implementation behavior.

- [ ] Implement pure exports before the React component:

```ts
export type ActivityPartition = Readonly<{
  markerIndex: number | null;
  activityPartIndices: readonly number[];
  finalPartIndices: readonly number[];
  segments: readonly ActivitySegment[];
  activity: TurnActivityStateV1;
}>;

export type ActivityPartitionResult =
  | Readonly<{ status: "timeline"; value: ActivityPartition }>
  | Readonly<{ status: "fallback" }>;

export function partitionTurnActivityMessage(input: {
  messageId: string;
  parts: readonly ThreadAssistantMessagePart[];
  state: unknown;
}): ActivityPartitionResult;
```

- [ ] Build one stable `PROJECT_MESSAGE_PART_COMPONENTS` map using current Text, Reasoning, File, and Image renderers plus:

```ts
tools: {
  Fallback: ProjectToolCallPresentation;
}
```

Do not set a `data` fallback that would swallow registered Data UI. The trusted boundary is omitted by its index; other data parts continue through the runtime registry.

- [ ] Parse current interrupts with the existing `parseApprovalInterrupt`. `hasMatchingApproval` is true only when a valid action's `tool_call_id` is present in this message. Do not copy the approval schema or accept model text as an interrupt.

- [ ] Implement a controlled `useTurnActivityOpen` with `userHasToggled` in a ref. The running trigger uses `正在处理`; a matching approval uses `等待审批`; a completed trigger uses `用时 <server duration>`. Pass `stats={[]}` in v1.

- [ ] Render each segment through `ToolTimeline.renderStep` and `MessagePrimitive.PartByIndex`. Render final indices after the Timeline but inside `AssistantMessageShell` content. Put `AssistantLoadingState` at the content tail using the same no-text predicate as the default path.

- [ ] Pass the derived status as `AssistantMessageShell.afterContent`. Do not put it inside `renderStep`, `ToolTimeline`, the viewport footer, or Composer.

- [ ] Run the focused component/contract/Timeline/Thinking suites and typecheck.

- [ ] Record review checkpoint `feat(desktop): compose checkpointed tool activity turns`. Do not stage or commit.

## Task 14: Wire The Project Renderer And Prove One Approval Entry

**Files:**

- Modify: `apps/desktop/src/components/MyAssistant.tsx`
- Modify: `apps/desktop/src/components/chat/__tests__/tool-call-presentation.test.tsx`
- Modify: `apps/desktop/src/components/chat/__tests__/turn-activity-presentation.test.tsx`
- Read only: `apps/desktop/src/components/chat/approval-presentation.tsx`
- Read only: `apps/desktop/src/components/assistant-ui/elements/tool-fallback.aui.tsx`

- [ ] Re-read `MyAssistant.tsx` and confirm the one existing `useStreamRuntime` still owns `apiUrl`, `assistantId`, `defaultHeaders`, and the Remote Thread adapter.

- [ ] Add the two project presentation entries to the existing stable module-level map:

```tsx
const PROJECT_THREAD_COMPONENTS: ThreadComponents = {
  AssistantMessage: ProjectAssistantMessage,
  ToolFallback: ProjectToolCallPresentation,
  ViewportFooterInteraction: ApprovalPresentation,
  ComposerActionBarLeading: PermissionProfileComposerAction,
  ComposerFooter: ProjectComposerFooter,
};
```

Do not add `ToolGroup`; it remains the legacy/fail-open grouping path.

- [ ] Add an integration test with one matching `requires-action` tool part and one valid LangGraph approval interrupt. Require:

  - exactly one Approval Card region;
  - only the Approval Card owns `拒绝`, `允许一次`, and optional Thread grant buttons;
  - the tool area contains the static wait disclosure and no approval buttons;
  - clicking the card produces exactly one existing `useLangChainRespond` call;
  - clicking the tool disclosure only toggles details and produces zero decision calls;
  - pending approval hides `AssistantThinkingStatus`, `AssistantLoadingState`, and viewport `TypingIndicator`;
  - clearing the authoritative interrupt restores the Composer through existing `ApprovalPresentation` behavior.

- [ ] Add a source boundary assertion:

```powershell
rg -n "useStreamRuntime|AssistantRuntimeProvider" src/components
```

Expected: runtime ownership remains in `MyAssistant.tsx`; no new occurrence exists in project presentation files.

- [ ] Run focused UI tests and typecheck:

```powershell
cd D:\AI\Opendesign\apps\desktop
pnpm exec jest --runInBand src/components/chat/__tests__/approval-presentation.test.tsx src/components/chat/__tests__/tool-call-presentation.test.tsx src/components/chat/__tests__/turn-activity-presentation.test.tsx src/components/assistant-ui/elements/__tests__/tool-timeline.test.tsx src/components/assistant-ui/elements/__tests__/assistant-thinking-status.test.tsx src/components/assistant-ui/elements/__tests__/thread-assistant-indicator.test.tsx src/components/__tests__/thread-typing-indicator.test.tsx src/components/__tests__/thread-thinking-indicator.test.tsx
pnpm run typecheck
```

- [ ] Record review checkpoint `feat(desktop): wire tool activity and single approval presentation`. Do not stage or commit.

## Task 15: Extend The Deterministic LangGraph Fixture And Browser E2E

**Files:**

- Modify: `apps/backend/agent-server/tests/fixtures/project_preflight_agent.py`
- Create: `apps/desktop/tests/e2e/tool-activity.spec.ts`
- Modify: `apps/desktop/playwright.browser.config.ts`

- [ ] Extend `ChatState` with the same `turn_activity` and official `ui` reducer fields used by production. Keep every existing prompt and Phase 6 approval behavior unchanged.

- [ ] Add isolated prompt branches:

```text
验证工具活动
验证工具活动 取消
phase6 工具审批
```

The normal branch emits two stable tool calls, waits long enough for Playwright to observe running state, emits one result per tool, pushes one completed boundary attached to the last tool-calling AIMessage, then emits the existing deterministic final answer. The approval branch emits one stable tool call whose ID equals the approval action's `tool_call_id`, pauses through the existing root interrupt, and emits a deterministic denied or allowed ToolMessage after resume. The cancel branch must not call the terminal-boundary helper after cancellation.

- [ ] Use IDs that remain stable through checkpoint replay:

```text
user message: runtime-provided ID
first tool AI: fixture-tool-activity-ai
tool calls: fixture-tool-1, fixture-tool-2
boundary UI: turn-activity:fixture-activity
final AI: workbench-answer-final
```

Do not use process-global timestamps or random IDs in expected browser assertions.

- [ ] Write Playwright tests for the complete normal flow:

  - select the deterministic browser Project and send `验证工具活动`;
  - observe one open Timeline with `正在处理`;
  - observe `正在运行工具 · <name>` or the multi-tool count only while the message is live;
  - observe request/result disclosure for both tools after expanding their rows;
  - require each tool ID/name/result to appear once;
  - wait for `用时`, require the Timeline to auto-collapse, and require final answer text outside `[data-slot="tool-timeline"]`;
  - reload, reopen the Thread, and require the same completed duration with no running status or timer changes.

- [ ] Add the approval uniqueness flow:

  - send `phase6 工具审批`;
  - require `等待审批` plus the static tool wait text;
  - require exactly one Approval Card and one set of localized decisions;
  - require zero `Allow`/`Deny` buttons in the tool disclosure;
  - capture `/commands` and prove one click submits one `input.respond` request;
  - require every dynamic indicator to be absent during pause;
  - after deny, require no successful-tool check, a visible denied/error result, and a final response outside the Timeline.

- [ ] Add cancellation and Thread-switch flows:

  - cancel the running fixture and require no `用时` completed label or boundary after reload;
  - start a completed activity in Thread A, switch to Thread B, and prove B cannot display A's active state or open preference;
  - switch back and require A's persisted marker to render once.

- [ ] Add `tool-activity.spec.ts` to the explicit `testMatch` array in `playwright.browser.config.ts`. The standard `playwright.config.ts` discovers it automatically and should not be edited.

- [ ] Run focused browser gates:

```powershell
cd D:\AI\Opendesign\apps\desktop
pnpm exec playwright test tests/e2e/tool-activity.spec.ts
pnpm exec playwright test --config playwright.browser.config.ts tests/e2e/tool-activity.spec.ts
pnpm run test:compatibility:approval
```

Expected: deterministic Agent/adapter/DOM/approval behavior passes. This is not real Tauri or real Provider evidence.

- [ ] Record review checkpoint `test: verify deterministic tool activity presentation`. Do not stage or commit.

## Task 16: Run Full Desktop Regression And Real Tauri Acceptance

**Files:**

- No new production file by default
- Record evidence later in the plan execution record and long-term docs only after it exists

- [ ] Run the complete deterministic Desktop gates:

```powershell
cd D:\AI\Opendesign\apps\desktop
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:browser
pnpm run test:compatibility:approval
```

- [ ] Start the real Desktop shell from `apps/desktop` with the repository's documented command:

```powershell
pnpm tauri dev
```

- [ ] In the real Tauri WebView, verify a bounded safe tool turn and record literal evidence for:

  - Timeline starts open and remains one outer disclosure;
  - tool request/result appears once and the final answer remains outside the collapsed region;
  - completed duration stops changing and survives Thread navigation/reload when persistence is available;
  - the message-local Thinking Indicator is below the last message content, above its action bar, scrolls with that message, and remains visible when the Timeline alone is collapsed;
  - the message loader, message-local status, and viewport dots may coexist before first content without more than one live status announcement;
  - a real pending approval shows only the standalone Approval Card actions and no tool-local approval action;
  - deny/once resumes the same Thread through the existing path and produces no duplicate submission.

- [ ] Inspect the WebView/DOM or use the current Tauri MCP only as UI evidence. Separately inspect Agent Server state/checkpoint evidence for the boundary. Do not treat `127.0.0.1:9223` connection alone as Agent/Provider success.

- [ ] If a real production-like persistent backend is unavailable, report reload/hard-kill persistence as unverified. Do not substitute the in-memory deterministic fixture and do not synthesize a terminal duration after a hard kill.

- [ ] Do not require RFEM or another external Provider for this UI acceptance. If a real Provider tool is additionally exercised, report it as a separate optional evidence line.

- [ ] Record review checkpoint `test: verify real tauri tool activity flow`. Do not stage or commit.

## Task 17: Update Long-Term Documentation And Close Verification

**Files:**

- Modify after verified behavior exists: `apps/desktop/docs/architecture.md`
- Modify after verified behavior exists: `apps/desktop/docs/frontend-engineering.md`
- Modify after verified behavior exists: `apps/backend/agent-server/docs/architecture.md`
- Modify after verified behavior exists: `docs/status.md`
- Modify after verified behavior exists: `docs/development/testing.md`
- Update generated graph: `graphify-out/**`

- [ ] Re-read every current dirty doc diff before editing. Preserve unrelated Phase 4/5/6, RFEM, design-system, and testing evidence.

- [ ] Document ownership and the exact runtime chain:

```text
Agent Server middleware state/checkpoint
  -> official ui reducer and stable boundary UI message
  -> LangGraph SDK/useStreamRuntime
  -> assistant-ui data part + state hook
  -> ProjectAssistantMessage partition
  -> ToolTimeline + ToolCall + ThinkingIndicator
  -> existing ApprovalPresentation for decisions
```

- [ ] In `frontend-engineering.md`, record the one accepted registry seam, strict fail-open parser, `PartByIndex` ordering, specialized tool UI precedence, read-only fallback, status-line placement, and the single live-region rule.

- [ ] In `docs/status.md`, claim only the evidence that actually passed. Separate `implemented`, `connected`, deterministic browser verification, real Tauri verification, persistence limitations, and any skipped Provider/live gates.

- [ ] In `docs/development/testing.md`, add the focused Jest/pytest/Playwright commands and explain that browser fixture, Tauri WebView, Agent checkpoint, and external Provider evidence are different gates.

- [ ] Update the knowledge graph after code and docs are final:

```powershell
cd D:\AI\Opendesign
graphify update .
```

- [ ] Run the repository documentation gates:

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
```

- [ ] Run final formatting, whitespace, and unexpected-file checks:

```powershell
cd D:\AI\Opendesign\apps\desktop
pnpm exec prettier --check ../../docs/superpowers/plans/2026-09-14-assistant-ui-tool-activity-presentation.md ../../docs/superpowers/specs/2026-09-07-assistant-ui-tool-call-design.md
cd D:\AI\Opendesign
git diff --check
git status --short
rg -n "addResult|resume|respondToApproval|ToolFallbackApproval" apps/desktop/src/components/chat/tool-call-presentation.tsx
rg -n "position:(fixed|sticky)|position: (fixed|sticky)" apps/desktop/src/components/assistant-ui/elements/assistant-thinking-status.tsx apps/desktop/src/components/chat/turn-activity-presentation.tsx
```

Expected: docs gates and whitespace checks pass; action/static-position searches return zero matches; `git status` contains only pre-existing user changes plus intentional files from this plan and generated graph updates.

- [ ] Review the final diff by owner:

```powershell
git diff -- apps/backend/agent-server/app/agent/params/middleware/turn_activity apps/backend/agent-server/app/agent/params/middleware/factory.py apps/backend/agent-server/tests/agent/test_turn_activity_middleware.py apps/backend/agent-server/tests/agent/test_params.py
git diff -- apps/desktop/src/components/assistant-ui/elements apps/desktop/src/components/chat apps/desktop/src/lib/agent-server apps/desktop/src/components/MyAssistant.tsx apps/desktop/tests/e2e/tool-activity.spec.ts apps/desktop/playwright.browser.config.ts
git diff -- apps/desktop/docs/architecture.md apps/desktop/docs/frontend-engineering.md apps/backend/agent-server/docs/architecture.md docs/status.md docs/development/testing.md
```

- [ ] Record exact pass counts, skipped/live gates, Tauri evidence, and material limitations in an execution record. Do not use expected results as evidence.

- [ ] Record proposed final review boundary `feat: add checkpointed assistant tool activity presentation`. Do not stage or commit.

## Completion Criteria

The implementation is complete only when every applicable item below has direct evidence:

- Agent Server creates one v1 activity per user turn, preserves it across a matching approval resume, and never accepts its identity/timing from Frontend.
- Tool activity is checkpointed before the approval interrupt and a terminal boundary is attached to the exact last tool-calling AIMessage with one stable UI ID.
- Exceptions, cancellation, hard kill, stale state, and ambiguous slices do not produce fabricated completed time.
- Official Tool Call, Tool Timeline, and Thinking Indicator source files exist at their registry paths; only the documented Timeline seam differs behaviorally.
- Every activity part renders once, in original order; final answer parts remain outside the collapsed Timeline.
- Running/complete-success calls use ToolCall; error, cancellation, incomplete, unknown, and approval states never display a false success check.
- The project fallback contains no approval callback or approval button. Approval Card is the only decision surface and retains the existing ordered interrupt/resume contract.
- `AssistantThinkingStatus` exists only for the last live assistant message, sits after content and before footer, scrolls with the message, remains outside Timeline collapse, and uses no second timer.
- Existing `AssistantLoadingState` and viewport `TypingIndicator` remain visually present in their original locations. When visuals coexist, exactly one live status is exposed.
- Completed duration comes from server `elapsedMs`; the browser only interpolates active display time from `startedAt` and never writes it back.
- Unknown/malformed activity data fails open without hiding text, reasoning, tools, files, images, data UI, errors, or registered specialized tool UIs.
- Focused and full Agent Server/Desktop tests pass; deterministic browser and real Tauri results are reported separately; skipped persistent/live/Provider gates remain explicit.
- Current architecture, frontend engineering, status, and testing docs describe only behavior actually verified after implementation.

## Execution Outcome (2026-09-14)

2026-09-15 deterministic follow-up: a historical-turn partition test was observed RED (`1 failed, 5 passed`) before the fix, then GREEN (`6 passed`); after concurrent Knowledge additions to the same test file, latest focused run was `7 passed`. Desktop full Jest was `82 suites / 335 tests`; static build passed; standard Playwright `30/30`, browser-mode Playwright `18/18`, approval compatibility `6/6`, docs fixture checks `28/28`, documentation checks, plan/spec Prettier, and `git diff --check` passed. Typecheck passed before concurrent Knowledge edits, but the latest run failed with two TS2556 errors in `tool-call-presentation.test.tsx`; full lint failed on a restricted import in `knowledge-subagent-compatibility.test.tsx`; full format check listed eight files including concurrent Knowledge work and an unrelated lifecycle test. These are not counted as passing current full-quality gates, and overlapping user-owned files were not reformatted or repaired for this task. `graphify update .` completed. The Tauri development process was stopped after acceptance, while the explicitly restarted PostgreSQL container was left running.

2026-09-15 continuation after operator confirmation: started only the stopped `postgres_opendesign` container; loopback port 5432 became reachable. `pnpm tauri dev` then reached a ready real WebView and Agent/API runtime. In a newly created empty managed test Project, one bounded `write_todos` turn completed with one tool call/result, one terminal `turn_activity_boundary`, server `elapsedMs`, and final answer outside the collapsed Timeline. A second bounded `execute` request for `printf 'approval-ui-check'` paused on a single standalone Approval Card; the Timeline tool fallback had no decision action. The first Allow Once submission returned HTTP 422 and visible retry error; after reopening the Thread, one instrumented retry returned HTTP 200, removed the card, executed once in offline E2B, and checkpointed a second completed boundary. The first completed message initially fell back to default grouping after the second turn because Frontend read only the latest activity state. A RED regression test reproduced this; a minimal fix reads the older message's own validated boundary when current state belongs to a later turn. GREEN focused Jest, typecheck, and real WebView rehydration showed two separate Timelines with fixed `5s` and `13m 04s` labels. The long second duration includes the actual approval/retry pause. The first 422 remains an intermittent approval transport limitation, not a clean acceptance pass. Deny, all pre-first-content/live-region placement combinations, hard-kill durability, and Provider activity are still unverified; Task 16 remains partial. The test Project and its Thread remain in application data; no user-owned worktree changes were discarded.

2026-09-15 continuation: Windows was unlocked and the real OpenDesign Tauri WebView was readable through Computer Use. `pnpm tauri dev` launched the binary, Next frontend, and Agent Server, but API Server startup ended in `ReadinessTimeout`; Agent project reconcile then returned `503` and runtime startup ended in `RuntimeReconciliationFailed`. Read-only checks found no listener on `127.0.0.1:5432` and the operator-managed `postgres_opendesign` container in `Exited (0)` state. No tool turn, Approval Card interaction, checkpoint boundary, or duration behavior was exercised in the real WebView. The stopped operator-managed database was not restarted; this continuation therefore does not close Task 16. The Tauri dev process was stopped, and unrelated untracked work was left untouched.

Implemented directly on the current branch without subagents, worktrees, staging, or commits. Agent Server focused tests passed `36 passed`; scoped deterministic tests passed `439 passed, 1 warning`; full pytest passed `514 passed, 41 skipped, 1 warning`. Desktop focused Jest passed `8 suites / 35 tests`; full Jest passed `81 suites / 332 tests`; typecheck, lint, targeted Prettier, static build, approval compatibility `6 passed`, focused Playwright `3/3` in both standard and browser configs, full standard Playwright `30/30`, and full browser-mode Playwright `18/18` passed.

The first full standard Playwright run was `26 passed, 4 failed`: three new failures were an ambiguous test locator that matched both “浏览器项目” and “新建浏览器项目” and were fixed by exact accessible-name matching; the remaining typography failure occurred while Google Fonts fetches failed and Next.js used fallback fonts. A fresh complete rerun passed `30/30`, so the final result is not inferred from focused tests.

`pnpm tauri dev` launched the real OpenDesign binary, Next frontend, API/Agent lifecycle, and debug bridge. The uniquely selected OpenDesign window could not be safely exercised because Windows was locked; therefore no real WebView tool turn, production-like persistence, hard-kill durability, or external Provider evidence is claimed. The deterministic fixture is not used as a substitute for those gates.

Both documentation check scripts passed; `graphify update .` rebuilt `8239 nodes / 22043 edges / 505 communities`. Full `pnpm run format:check` remains non-green only because the unrelated, unmodified `src/hooks/__tests__/use-api-server-lifecycle.test.tsx` is not Prettier-clean; all files changed by this plan pass targeted Prettier. Proposed review boundary: `feat: add checkpointed assistant tool activity presentation` (not staged or committed).

## Rollback Order

1. Remove `AssistantMessage` and project `ToolFallback` entries from `PROJECT_THREAD_COMPONENTS`; this immediately restores the current default Thread renderer and stock ToolFallback behavior while keeping the runtime intact.
2. Remove the frontend project presentation/parser files and the three registry Elements. Do not remove the existing loading-state or typing-indicator files.
3. Remove `TurnActivityMiddleware` from `factory.py`; old Frontend safely ignores persisted unknown data parts, so server-first deployment and frontend-first rollback remain compatible.
4. Remove the middleware package only after no graph factory references it. Historical `ui` markers remain inert unknown data and must not be rewritten or migrated destructively.
5. Restore long-term documentation claims to the last verified state. Preserve all unrelated dirty work and generated graph changes belonging to other features.

Rollback must never re-enable two approval action owners as the intended product state. If the project read-only fallback is removed while the standalone Approval Card remains, explicitly record that stock ToolFallback may again display its own approval buttons until the old UI is fully restored.
