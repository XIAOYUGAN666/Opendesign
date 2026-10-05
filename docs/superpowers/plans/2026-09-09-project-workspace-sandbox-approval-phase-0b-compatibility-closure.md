# Project Workspace Sandbox Approval Phase 0B Compatibility Closure Implementation Plan

**Execution status (2026-09-09): GO.** Task 2 的 raw protocol case 在原后端锁上通过，证伪了 Task 3 的后端升级假设，因此 `uv.lock` 没有切到候选 `langgraph-api 0.13.4` / `langgraph-runtime-inmem 0.33.4`。后续官方源码与版本矩阵调查定位到 JS SDK 1.9.25 的 fast interrupt replay 竞态；经用户确认的窄幅执行修订只把 Desktop 锁定到 `@langchain/react 1.0.32` / `@langchain/langgraph-sdk 1.9.31`，最终 Gate 10 为 6 passed。完整结果见文末 Execution Outcome。

> **For Codex:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to execute this plan task-by-task in the current session and current branch. The user explicitly requires no subagents; do not invoke `subagent-driven-development`, create a worktree, stage, commit, merge, or push unless separately authorized.

**Goal:** 收口已完成 Phase 0 留下的两个阻塞项：验证 E2B 账户级限制（Gate 8），并用当前官方 LangGraph v2 thread protocol 恢复 assistant-ui 单项/并行 interrupt resume（Gate 10）。随后在同一精确依赖锁上重跑十个门槛，形成可审计的 GO 或继续 NO-GO 结论。

**Architecture:** 本阶段是第二个执行阶段，但仍属于兼容性证明，因此命名为 Phase 0B，而不是 Phase 1。先在独立 test fixture 中把失败拆成“Agent Server 是否提供 public v2 protocol”与“assistant-ui hooks 是否正确消费 protocol”两层，再只调整 Spec 已选定的传递依赖锁；E2B 继续使用 opt-in hosted live tests 与账户 dashboard 证据。整个阶段不创建 api-server，不接入生产 E2B，不修改生产审批 UI，也不创建第二个生产 assistant-ui runtime。只有十个 Gate 全绿时，才接受 ADR 并授权另写 Phase 1 计划。

**Final verified stack:** Python 3.12.10、uv、LangGraph CLI 0.4.31、LangGraph API 0.10.0、LangGraph Runtime In-Memory 0.30.0、LangGraph SDK Python 0.4.4、E2B 2.46.4、langchain-e2b 0.0.6、pytest、Next.js 16、React 19、`@langchain/langgraph-sdk` 1.9.31、`@langchain/react` 1.0.32、`@assistant-ui/react-langchain` 0.0.28、Playwright、PowerShell。计划中的 0.13.4/0.33.4 仅是已被 raw protocol 结果证伪的候选变量。

**Inputs:**

- [Original Spec](../specs/2026-09-07-project-workspace-sandbox-approval-design.md)
- [Completed Phase 0 Plan](2026-09-08-project-workspace-sandbox-approval-phase-0-compatibility.md)
- [Current implementation evidence](../../status.md)
- [Testing contract](../../development/testing.md)

**Authoritative contracts checked for this plan:**

- [assistant-ui LangChain runtime](https://www.assistant-ui.com/docs/runtimes/langchain)
- [LangGraph JS SDK advanced streaming](https://github.com/langchain-ai/langgraphjs/blob/main/libs/sdk/docs/streaming-advanced.md)
- [LangGraph API 0.13.4 package metadata](https://pypi.org/project/langgraph-api/0.13.4/)
- [LangGraph CLI 0.4.31 package metadata](https://pypi.org/project/langgraph-cli/0.4.31/)
- [E2B pricing and account limits](https://e2b.dev/pricing)
- [E2B sandbox persistence](https://docs.e2b.dev/sandbox/persistence)

## Why This Is Phase 0B, Not Phase 1

The completed Phase 0 plan states that any failed or unverified required gate blocks Phase 1–6. The observed outcome is:

| Gate | Current evidence | Phase 0B action                                                                                                  |
| ---- | ---------------- | ---------------------------------------------------------------------------------------------------------------- |
| 1–7  | PASS             | Re-run unchanged after the lock correction                                                                       |
| 8    | UNVERIFIED       | Record dated account limits and prove a bounded two-sandbox live workflow                                        |
| 9    | PASS             | Re-run unchanged after the lock correction                                                                       |
| 10   | FAIL             | Characterize raw v2 protocol, correct the selected transitive lock, then re-run raw and hook-level browser tests |

The Gate 10 browser fixture currently saves the expected server checkpoints—one interrupt for `single`, two for `parallel`—but `useLangChainInterrupts()` exposes zero pending interrupts and all four browser cases fail. The installed backend versions are also different from the row selected by the Spec:

| Package                   | Installed after Phase 0 | Spec-selected closure row |
| ------------------------- | ----------------------- | ------------------------- |
| `langgraph-cli`           | 0.4.31                  | 0.4.31                    |
| `langgraph-api`           | 0.10.0                  | 0.13.4                    |
| `langgraph-runtime-inmem` | 0.30.0                  | 0.33.4                    |

`langgraph-cli==0.4.31` allows a broad compatible API range, so the original plain `uv lock` retained stale but resolver-valid transitive versions. This is the primary hypothesis, not yet a proven root cause. Phase 0B must first add a raw public-protocol test that fails on the current lock; it may update the lock only if that test locates the failure below assistant-ui.

LangGraph API 0.14.0 was released after the original compatibility row was selected. It is intentionally excluded from this closure: changing both the selected row and the failure investigation at once would erase the causal evidence. If 0.13.4/0.33.4 does not close Gate 10, the outcome remains NO-GO and the Spec must be revised before evaluating a new matrix.

## Global Constraints

- Read the root, Agent Server, Desktop, Desktop Frontend, and fixture-local `AGENTS.md` files again immediately before execution. Current source, configuration, and freshly run tests remain authoritative.
- Before every task, run `git status --short` and `git diff --cached --name-only`. Treat all pre-existing tracked and untracked changes as user-owned; edit only files named by the active task.
- Do not create `apps/backend/api-server/**`, production Project/Workspace code, production E2B composition, a local execution fallback, a custom sandbox adapter, or a private LangGraph protocol implementation.
- Do not modify `apps/desktop/src/components/chat/MyAssistant.tsx`, its runtime provider, Thread composition, Composer, or production approval presentation. The existing `MyAssistant.tsx` remains the sole production `useStreamRuntime` owner.
- Use only public APIs: `Client.threads.stream`, `ThreadStream.run.start`, `ThreadStream.onEvent`, `ThreadStream.input.respond`, public Thread state, official assistant-ui hooks, `e2b.AsyncSandbox`, and `langchain_e2b.AsyncE2BSandbox`. Never import `langgraph_api`, query its private database, or poll private endpoints.
- Keep the direct dependency versions in `pyproject.toml` unchanged. `langgraph-api` and `langgraph-runtime-inmem` remain transitively owned by the CLI extra; the generated `uv.lock` and executable version assertions freeze the selected row.
- Generate `uv.lock` only with uv. Apply all hand-authored edits with `apply_patch`; run formatters only on explicitly named task files and review their diffs afterward.
- E2B tests remain explicit opt-in and may consume hosted resources. Load `apps/backend/agent-server/.env` only inside the test subprocess, never print `E2B_API_KEY`, never send it to Desktop/Tauri/E2B sandbox environment, and kill every test-owned running or paused sandbox in `finally`.
- E2B beta pause is an optimization, not a correctness dependency. If the account does not support it, record `kill/recreate from local snapshot` as the selected v1 lifecycle. Do not weaken create/connect/is_running/kill, timeout, concurrency, offline creation, or generation-rotation requirements.
- Any failed or unverified gate keeps Phase 1–6 blocked. Do not create accepted ADRs, claim production capability, install an Approval Card, or compensate with a second runtime/custom adapter.

## Phase 0B Output Map

```text
apps/backend/agent-server/
├── tests/
│   ├── agent/test_dependency_baseline.py                # modify: executable transitive-version contract
│   └── live/test_e2b_sandbox.py                         # modify: bounded concurrency/timeout and strict pause evidence
└── uv.lock                                              # regenerate: selected 0.13.4/0.33.4 transitive row

apps/desktop/
└── tests/e2e/compatibility/
    └── langgraph-protocol.spec.ts                       # create: raw public v2 protocol characterization

apps/backend/agent-server/tests/support/
└── run_compatibility_browser.py                         # modify: forward focused Playwright file/grep arguments

docs/
├── status.md                                            # modify in either terminal branch
├── development/testing.md                               # modify: exact closure commands and E2B evidence rules
├── superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md
│                                                         # modify: dated Phase 0 outcome and next authorized phase
└── architecture/                                        # modify only in all-green branch
    ├── adr/README.md
    ├── adr/0003-project-workspace-api-ownership.md
    ├── adr/0004-use-project-scoped-e2b-sandboxes.md
    ├── adr/0005-use-workspace-snapshots-and-changesets.md
    ├── adr/0006-use-an-application-global-permission-profile.md
    ├── target-architecture.md
    └── target-api-server.md
```

No production source path is part of this output map. `graphify-out/**` may change only as the generated result of the required final `graphify update .`.

## Gate-to-Task Matrix

| Spec §25 gate                                       | Closure evidence                                        | Task |
| --------------------------------------------------- | ------------------------------------------------------- | ---- |
| 1. Exact lock/import/signature/regression           | installed-version assertions, lock check, full pytest   | 3, 6 |
| 2. Graph factory access context/thread id           | existing real-server integration                        | 6    |
| 3. `http.app`, protected Store, single writer       | existing authenticated integration/race tests           | 6    |
| 4. Public Thread metadata                           | existing real-server integration                        | 6    |
| 5. Async E2B transfer/error/cancel/timeout          | existing mock/live tests plus selected timeout evidence | 5, 6 |
| 6. E2B lifecycle/id recovery/pause                  | existing live lifecycle plus dated pause decision       | 5    |
| 7. Offline/online/generation/kill                   | existing live generation and network tests              | 5    |
| 8. Account timeout/pause/concurrency/network limits | dashboard record plus concurrent live probe             | 5    |
| 9. Middleware/HITL/checkpoint grant                 | existing deterministic/restart tests                    | 6    |
| 10. assistant-ui single/parallel resume             | raw v2 protocol plus existing four hook E2E cases       | 2, 4 |

---

### Task 1: Freeze the NO-GO Baseline and State the Falsifiable Hypothesis

**Files:** none.

**Purpose:** Preserve the exact starting evidence before changing tests or the lock. The hypothesis is: “The 0.10.0/0.30.0 transitive server row does not expose the public v2 interrupt stream required by the installed JS SDK; 0.13.4/0.33.4 does.” A raw protocol result must be able to falsify it.

- [ ] **Step 1: Confirm repository and staging boundaries.**

Run from the repository root:

```powershell
git status --short
git diff --cached --name-only
git diff -- apps/backend/agent-server/uv.lock apps/desktop/tests/e2e/compatibility docs/status.md
```

Expected: the known Phase 0 work remains present; the cached diff is empty. If unrelated staged files exist, stop without unstaging them and report the boundary.

- [ ] **Step 2: Capture the installed backend and frontend row without changing a lockfile.**

Run:

```powershell
Set-Location apps/backend/agent-server
uv run --frozen python -c "from importlib.metadata import version; print('langgraph-cli', version('langgraph-cli')); print('langgraph-api', version('langgraph-api')); print('langgraph-runtime-inmem', version('langgraph-runtime-inmem'))"
Set-Location ../../desktop
pnpm list --depth 0 @assistant-ui/react @assistant-ui/react-langchain @langchain/react @langchain/langgraph-sdk
Set-Location ../..
```

Expected backend output: CLI 0.4.31, API 0.10.0, runtime-inmem 0.30.0. Expected frontend row: assistant-ui React 0.15.17, react-langchain 0.0.28, LangChain React 1.0.26, JS SDK 1.9.25. If the row has already changed, record the actual row and re-run the dry-run matrix in Task 3 before proceeding.

- [ ] **Step 3: Reproduce Gate 10 and retain its diagnostic boundary.**

Run from `apps/desktop`:

```powershell
pnpm run test:compatibility:approval
```

Expected starting result: four failures; the diagnostic summary reports one saved interrupt for each single case and two for the parallel case, while the hook UI reports zero. Save the command, date, exact versions, exit code, and redacted interrupt counts; do not copy control tokens or raw environment values.

---

### Task 2: Add a Raw Public v2 Protocol Characterization Test (RED)

**Files:**

- Create: `apps/desktop/tests/e2e/compatibility/langgraph-protocol.spec.ts`
- Modify: `apps/backend/agent-server/tests/support/run_compatibility_browser.py`

**Purpose:** Separate an Agent Server protocol failure from an assistant-ui adapter failure. This test must use the installed public JS SDK and the real isolated Agent Server fixture, not the React UI and not private endpoints.

- [ ] **Step 1: Let the existing test owner forward focused Playwright arguments.**

In `run_compatibility_browser.py`, retain the current server ownership, token redaction, process cleanup, and failure diagnostics. Change only the Playwright argv construction so arguments after the Python script are inserted before `--config`:

```python
playwright_args = sys.argv[1:]
exit_code = run_owned_test_command(
    [
        pnpm,
        "exec",
        "playwright",
        "test",
        *playwright_args,
        "--config",
        "playwright.compatibility.config.ts",
    ],
    cwd=DESKTOP_ROOT,
    env=environment,
    timeout=300,
    inherit_environment=False,
)
```

Do not add token values or environment dumps to the version banner. Existing diagnostics must continue redacting all three generated tokens.

- [ ] **Step 2: Create two raw protocol tests before changing `uv.lock`.**

`langgraph-protocol.spec.ts` must contain exactly two Playwright cases: one `single` case that iterates `deny`、`once`、`thread` with a fresh owned thread for each option, and one `parallel` case. It must:

1. Construct `new Client({ apiUrl, defaultHeaders })` from the existing test-only environment.
2. Construct each fresh thread with `client.threads.stream({ assistantId: "approval_compatibility" })`.
3. Register `thread.onEvent` before `thread.run.start` and collect only `event.method === "input.requested"`.
4. Start with `{ input: { messages: [{ role: "user", content: "phase0 raw" }], mode } }`.
5. Assert the event contains `params.namespace`, `params.data.interrupt_id`, and the fixture payload's `allowed_options`.
6. For `deny`, `once`, and `thread`, respond with one public `thread.input.respond({ namespace, interrupt_id, response })` call and poll public `client.threads.getState(thread.threadId)` until `received_responses` contains the exact object.
7. For parallel mode, wait for two distinct interrupt IDs and send one `thread.input.respond({ responses: [...] })` command containing both entries; assert both responses arrive in state.
8. Close the stream and delete only its own thread in `finally`.

Use this request shape for a single response:

```ts
await thread.input.respond({
  namespace: requested.params.namespace,
  interrupt_id: requested.params.data.interrupt_id,
  response: {
    interrupt_id: requested.params.data.interrupt_id,
    option_id: "once",
  },
});
```

Use this shape for the parallel checkpoint:

```ts
await thread.input.respond({
  responses: requested.map((event, index) => ({
    namespace: event.params.namespace,
    interrupt_id: event.params.data.interrupt_id,
    response: {
      interrupt_id: event.params.data.interrupt_id,
      option_id: index === 0 ? "once" : "thread",
    },
  })),
});
```

Use Playwright's bounded `expect.poll` rather than sleep or an application polling loop. Assertions must cover the public `/threads/:id/commands` + `/stream/events` behavior indirectly through the SDK; the test must not encode a replacement wire client.

- [ ] **Step 3: Run only the new raw test against the current lock and observe RED.**

Run from `apps/desktop`:

```powershell
pnpm run test:compatibility:approval -- tests/e2e/compatibility/langgraph-protocol.spec.ts
```

Expected: at least one raw test fails because no `input.requested` event is delivered or the v2 endpoint/command is unsupported on API 0.10.0. Record the exact public status/error and the existing backend checkpoint interrupt count.

Decision:

- If the raw test fails while public checkpoint state contains the interrupts, proceed to Task 3; the backend protocol hypothesis remains viable.
- If both raw tests pass on 0.10.0, the hypothesis is falsified. Do not change `uv.lock`; keep Gate 10 NO-GO and revise the next investigation to the assistant-ui adapter boundary.
- If the graph never creates checkpoint interrupts, this is a fixture/graph regression rather than a protocol issue. Repair only the fixture test first and repeat this task.

---

### Task 3: Make the Selected Transitive Row Executable and Regenerate the Lock (GREEN at the Dependency Boundary)

**Files:**

- Modify: `apps/backend/agent-server/tests/agent/test_dependency_baseline.py`
- Modify with uv only: `apps/backend/agent-server/uv.lock`

**Purpose:** Prevent another plain resolver run from silently retaining an older compatible server row and change only the variable implicated by Task 2.

- [ ] **Step 1: Add failing installed-version assertions.**

Add `importlib.metadata.version` assertions without importing implementation packages:

```python
from importlib.metadata import version


EXPECTED_RESOLVED_AGENT_SERVER = {
    "langgraph-api": "0.13.4",
    "langgraph-runtime-inmem": "0.33.4",
}


def test_resolved_agent_server_row_matches_phase0_selection() -> None:
    assert {
        distribution: version(distribution)
        for distribution in EXPECTED_RESOLVED_AGENT_SERVER
    } == EXPECTED_RESOLVED_AGENT_SERVER
```

Run from `apps/backend/agent-server`:

```powershell
uv run --frozen pytest tests/agent/test_dependency_baseline.py -q
```

Expected: only the new assertion fails, showing 0.10.0 and 0.30.0. Existing exact direct-dependency assertions remain green.

- [ ] **Step 2: Preview the exact resolver change.**

Run:

```powershell
uv lock --dry-run --upgrade-package 'langgraph-api==0.13.4' --upgrade-package 'langgraph-runtime-inmem==0.33.4'
```

Expected material delta:

- `langgraph-api` 0.10.0 → 0.13.4
- `langgraph-runtime-inmem` 0.30.0 → 0.33.4
- `cryptography` 49.0.0 → 50.0.1
- `grpcio`, `grpcio-health-checking`, and `grpcio-tools` 1.80.0 → 1.81.1
- add `opentelemetry-exporter-prometheus` 0.63b1 and `prometheus-client` 0.26.0

If uv selects a different API/runtime row, removes unrelated application dependencies, or requires direct dependency changes, stop and keep NO-GO. Do not force an override or hand-edit the lock.

- [ ] **Step 3: Generate and sync the selected lock.**

Run only after the preview matches:

```powershell
uv lock --upgrade-package 'langgraph-api==0.13.4' --upgrade-package 'langgraph-runtime-inmem==0.33.4'
uv sync --locked
uv lock --check
uv tree --locked | Select-String -Pattern 'langgraph-(cli|api|runtime-inmem)'
```

Expected: the lock and installed environment resolve CLI 0.4.31, API 0.13.4, and runtime-inmem 0.33.4. `pyproject.toml` has no new direct dependency.

- [ ] **Step 4: Run the dependency contract and public import/signature tests.**

```powershell
uv run --frozen pytest tests/agent/test_dependency_baseline.py tests/agent/test_official_api_compatibility.py -q
```

Expected: PASS. Any import/signature or startup regression leaves Gate 1 failed and ends the GO path.

---

### Task 4: Close Gate 10 Across Both Protocol and Hook Boundaries

**Files:**

- Verify: `apps/desktop/tests/e2e/compatibility/langgraph-protocol.spec.ts`
- Verify unchanged: `apps/desktop/tests/e2e/compatibility/langchain-interrupts.spec.ts`
- Verify unchanged: `apps/desktop/tests/fixtures/phase0-interrupt-ui/app/page.tsx`
- Verify unchanged: `apps/desktop/src/components/chat/MyAssistant.tsx`

- [ ] **Step 1: Re-run the raw v2 test after the lock correction.**

From `apps/desktop`:

```powershell
pnpm run test:compatibility:approval -- tests/e2e/compatibility/langgraph-protocol.spec.ts
```

Expected: two raw tests pass. Single responses preserve the exact `deny`/`once`/`thread` value; parallel resume uses one batch command and persists two responses.

- [ ] **Step 2: Re-run the existing assistant-ui tests without changing the fixture runtime.**

```powershell
pnpm run test:compatibility:approval -- tests/e2e/compatibility/langchain-interrupts.spec.ts
```

Expected: four tests pass—three single option round trips and one parallel `respondAll` round trip. The request observer sees one `input.respond` command for each single case and exactly one batched command for the parallel case; pending count clears to zero.

- [ ] **Step 3: Run the combined compatibility suite.**

```powershell
pnpm run test:compatibility:approval
```

Expected: six tests pass with no leaked listener on 3001 and no test-owned Agent Server process after exit.

- [ ] **Step 4: Apply the Gate 10 decision rule.**

- Raw + hooks pass: Gate 10 is green for the selected compatibility row.
- Raw passes but hooks fail: leave production source untouched, keep Gate 10 NO-GO, and write a new assistant-ui adapter compatibility investigation. Do not implement a custom adapter or second runtime in Phase 0B.
- Raw fails: keep Gate 10 NO-GO and revise the backend version matrix in the Spec before testing any post-Spec release.
- Checkpoint state fails: repair the fixture graph/test boundary before drawing a protocol conclusion.

---

### Task 5: Close Gate 8 with Dated Account Evidence and a Bounded Live Probe

**Files:**

- Modify: `apps/backend/agent-server/tests/live/test_e2b_sandbox.py`
- Later document in: `docs/development/testing.md`
- Later record outcome in: `docs/status.md`

**Purpose:** Distinguish public pricing from the actual account that will run the tests. Never record an account identifier, API key, raw balance, billing method, or sandbox contents.

- [ ] **Step 1: Record the non-secret dashboard checklist.**

Using an already authenticated E2B dashboard session, record only:

| Field                    | Allowed evidence                                          |
| ------------------------ | --------------------------------------------------------- |
| Checked date             | UTC date                                                  |
| Account tier             | tier name                                                 |
| Usable hosted compute    | yes/no; never exact balance or billing details            |
| Maximum running duration | displayed duration                                        |
| Maximum concurrency      | displayed sandbox count                                   |
| Pause availability       | available/unavailable/beta                                |
| Network creation mode    | confirm the SDK/account accepts explicit offline creation |

If no authenticated dashboard is available, do not request credentials or infer account limits from public pricing. Mark Gate 8 UNVERIFIED and take the NO-GO documentation branch in Task 7B.

- [ ] **Step 2: Add a concurrent owned-sandbox test.**

Refactor only the test helper needed to safely own multiple resources. The new live test must:

1. Call two `AsyncSandbox.create` operations concurrently with `asyncio.gather(..., return_exceptions=True)`.
2. Give every sandbox `owner=phase0-compatibility`, one shared random `run_id`, and a distinct `slot` metadata value.
3. Pass `timeout=300`, `secure=True`, `allow_internet_access=False`, and `envs={}` explicitly.
4. Retain every successfully created instance even if its peer fails, then kill all retained instances in `finally`.
5. Assert two unique IDs, both running, both offline in `get_info()`, matching metadata, and an `end_at - started_at` window of at least 295 seconds.
6. Never treat this minimum-two test as proof of the advertised account maximum; the dashboard record owns that claim.

Name the test `test_live_two_concurrent_sandboxes_accept_selected_timeout`. It remains covered by the existing `live_e2b` marker and opt-in guard.

- [ ] **Step 3: Make pause evidence strict when the dashboard says it is available.**

Add a `REQUIRE_E2B_BETA_PAUSE=1` guard. In `test_live_beta_pause_is_optional`, re-raise the pause error when this guard is set; retain a typed skip with only the exception class when pause is not required. Never include vendor response bodies if they may contain account data.

Expected policy:

- Dashboard says pause available: run with both pause flags and require PASS.
- Dashboard says pause unavailable: do not require the beta probe; record `kill/recreate` as the selected lifecycle and require the core lifecycle/generation tests to pass.

- [ ] **Step 4: Run the core E2B live suite from `.env` without echoing the key.**

From `apps/backend/agent-server`:

```powershell
try {
  $env:RUN_E2B_LIVE_TESTS = "1"
  uv run --frozen python -c "from dotenv import load_dotenv; load_dotenv(); import pytest; raise SystemExit(pytest.main(['tests/live/test_e2b_sandbox.py','-m','live_e2b and not live_e2b_network_update and not live_e2b_beta_pause','-q']))"
} finally {
  Remove-Item Env:RUN_E2B_LIVE_TESTS -ErrorAction SilentlyContinue
}
```

Expected: lifecycle/file-plane, generation rotation, and two-sandbox timeout/concurrency tests pass; the two diagnostic tests are deselected. Test cleanup leaves no owned running sandbox.

- [ ] **Step 5: Re-run the network diagnostic.**

```powershell
try {
  $env:RUN_E2B_LIVE_TESTS = "1"
  $env:RUN_E2B_NETWORK_UPDATE_TESTS = "1"
  uv run --frozen python -c "from dotenv import load_dotenv; load_dotenv(); import pytest; raise SystemExit(pytest.main(['tests/live/test_e2b_sandbox.py::test_live_dynamic_network_update_is_diagnostic_only','-q']))"
} finally {
  Remove-Item Env:RUN_E2B_LIVE_TESTS -ErrorAction SilentlyContinue
  Remove-Item Env:RUN_E2B_NETWORK_UPDATE_TESTS -ErrorAction SilentlyContinue
}
```

Expected: PASS. This remains diagnostic only; v1 still changes network posture by killing the old sandbox and creating a new generation.

- [ ] **Step 6: Run pause according to the dashboard decision.**

When pause is available:

```powershell
try {
  $env:RUN_E2B_LIVE_TESTS = "1"
  $env:RUN_E2B_BETA_PAUSE_TESTS = "1"
  $env:REQUIRE_E2B_BETA_PAUSE = "1"
  uv run --frozen python -c "from dotenv import load_dotenv; load_dotenv(); import pytest; raise SystemExit(pytest.main(['tests/live/test_e2b_sandbox.py::test_live_beta_pause_is_optional','-q']))"
} finally {
  Remove-Item Env:RUN_E2B_LIVE_TESTS -ErrorAction SilentlyContinue
  Remove-Item Env:RUN_E2B_BETA_PAUSE_TESTS -ErrorAction SilentlyContinue
  Remove-Item Env:REQUIRE_E2B_BETA_PAUSE -ErrorAction SilentlyContinue
}
```

Expected: PASS, not SKIP. When pause is unavailable, omit this command and explicitly record the kill/recreate fallback; that branch can still satisfy Gate 8 because pause is not a correctness dependency.

- [ ] **Step 7: Audit E2B cleanup by metadata.**

Use the official SDK/dashboard to list running and paused sandboxes. Kill only resources whose metadata has `owner=phase0-compatibility`; do not touch unrelated sandboxes. Gate 8 is green only if the dated limits support at least the bounded workflow, all required live tests pass, and cleanup is confirmed. Insufficient capacity, missing dashboard evidence, or a leaked resource keeps the gate unverified/failed.

---

### Task 6: Re-run Gates 1–9 and Repository Regressions on the Same Lock

**Files:** verification only unless a failure reveals an in-scope test defect. Any new production-code requirement ends Phase 0B and requires a revised plan.

- [ ] **Step 1: Run focused Agent Server compatibility tests.**

From `apps/backend/agent-server`:

```powershell
uv lock --check
uv run --frozen pytest tests/agent/test_dependency_baseline.py tests/agent/test_official_api_compatibility.py tests/agent/test_admission_transition_contract.py tests/agent/test_agent_server_process.py tests/agent/test_e2b_backend_contract.py tests/agent/test_e2b_live_lifecycle.py tests/agent/test_official_approval_compatibility.py tests/integration/test_agent_server_persistence.py tests/integration/test_phase0_grant_restart.py tests/integration/test_phase0_security.py tests/integration/test_phase0_server_contracts.py -q
```

Expected: PASS with only the explicitly opt-in external cases skipped where applicable.

- [ ] **Step 2: Run the full non-live Agent Server suite.**

```powershell
uv run --frozen pytest -q
```

Expected: no failures. Record the new exact pass/skip count; do not copy the previous 289/8 count as if freshly verified.

- [ ] **Step 3: Run Desktop focused and build checks.**

From `apps/desktop`:

```powershell
pnpm run typecheck
pnpm test
pnpm exec eslint eslint.config.js playwright.compatibility.config.ts tests/e2e/compatibility/langchain-interrupts.spec.ts tests/e2e/compatibility/langgraph-protocol.spec.ts tests/fixtures/phase0-interrupt-ui/app/layout.tsx tests/fixtures/phase0-interrupt-ui/app/page.tsx tests/fixtures/phase0-interrupt-ui/next.config.ts
pnpm exec prettier --check playwright.compatibility.config.ts tests/e2e/compatibility/langchain-interrupts.spec.ts tests/e2e/compatibility/langgraph-protocol.spec.ts tests/fixtures/phase0-interrupt-ui/app/layout.tsx tests/fixtures/phase0-interrupt-ui/app/page.tsx tests/fixtures/phase0-interrupt-ui/next.config.ts tests/fixtures/phase0-interrupt-ui/tsconfig.json
pnpm run build
pnpm run test:compatibility:approval
```

Expected: all focused commands pass. Restore any generated-only `next-env.d.ts` diff if and only if this invocation changed it and the exact prior content is known; never discard another user's edit.

- [ ] **Step 4: Re-run broad Desktop diagnostics and classify pre-existing failures honestly.**

```powershell
pnpm run lint
pnpm run test:e2e
```

Expected baseline may still include the unrelated `MyAssistant.tsx:192` hook lint finding, model-selector duplicate-text E2E finding, and missing public-resource E2E finding. Compare exact failures with the pre-Phase 0B baseline. A new or changed failure caused by the lock/test work blocks completion; unchanged scoped findings remain documented limitations and must not be called passes.

- [ ] **Step 5: Re-check forbidden architecture drift.**

From the repository root:

```powershell
rg -n "langgraph_api|LocalShellBackend|FilesystemBackend|SandboxBackendProtocol" apps/backend/agent-server/app apps/desktop/src
rg -n "useStreamRuntime|AssistantRuntimeProvider" apps/desktop/src
Test-Path -LiteralPath 'apps/backend/api-server'
```

Expected: no new private/local fallback imports; the production runtime/provider ownership remains unchanged; `apps/backend/api-server` remains absent.

- [ ] **Step 6: Update the repository graph after test-code and dependency changes.**

```powershell
graphify update .
```

Review generated graph changes separately. They are evidence/navigation updates, not production capability.

---

### Task 7A: All Ten Gates Green — Accept the Decisions and Authorize a Separate Phase 1 Plan

**Precondition:** Every Gate 1–10 has fresh PASS evidence from Tasks 4–6, including dated account evidence and clean E2B teardown. If any row is failed or unverified, skip this task and execute Task 7B.

**Files:**

- Create: `docs/architecture/adr/0003-project-workspace-api-ownership.md`
- Create: `docs/architecture/adr/0004-use-project-scoped-e2b-sandboxes.md`
- Create: `docs/architecture/adr/0005-use-workspace-snapshots-and-changesets.md`
- Create: `docs/architecture/adr/0006-use-an-application-global-permission-profile.md`
- Modify: `docs/architecture/adr/README.md`
- Modify: `docs/architecture/target-architecture.md`
- Modify: `docs/architecture/target-api-server.md`
- Modify: `docs/development/testing.md`
- Modify: `docs/status.md`
- Modify: `docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md`

- [ ] **Step 1: Create and register the four accepted ADRs.**

Record only decisions proven/authorized by the Spec and gates:

- 0003: a future independent Business API owns Project/Workspace catalog, leases, snapshots, changesets, and commit coordination; Desktop uses typed IPC to Tauri and supported HTTP/SDK boundaries, not cross-project imports.
- 0004: E2B is the v1 file/shell execution provider, scoped to one current sandbox generation per Project; Agent Server owns lifecycle and fails closed without a local execution fallback.
- 0005: the local Workspace remains authoritative; each run seeds a snapshot into E2B and applies an explicit reviewed changeset with conflict detection.
- 0006: the permission profile is application-global while `once` and `thread` grants remain bounded runtime facts; every grant is constrained by path, network, sandbox generation, MCP/provider validation, and hard-deny rules.

Each ADR must include status `Accepted`, date, context, decision, consequences, rejected alternatives, and direct Phase 0B evidence links. Do not claim the decided production components are already implemented.

- [ ] **Step 2: Update long-lived architecture and testing docs.**

Update target documents only to reflect the accepted target boundaries. In `testing.md`, document the raw protocol suite, exact transitive row assertion, safe `.env` live command, account-evidence fields, beta-pause branch, and cleanup rule. Do not copy volatile pricing into a permanent product promise.

- [ ] **Step 3: Update current status and the source Spec.**

`docs/status.md` must say Phase 0 compatibility is complete, list the fresh ten-row evidence table, and continue to label Project/Workspace/E2B production wiring/global permission UI as not implemented. Update the Spec status paragraph and Phase 0/Phase 1 transition so the next authorized artifact is a separate Phase 1 business-vertical-slice plan—not Phase 1 implementation inside this plan.

---

### Task 7B: Any Gate Failed or Unverified — Preserve NO-GO Without Accepting ADRs

**Precondition:** At least one required gate is failed or unverified. This branch is mutually exclusive with Task 7A.

**Files:**

- Modify: `docs/development/testing.md`
- Modify: `docs/status.md`
- Modify: `docs/superpowers/specs/2026-09-07-project-workspace-sandbox-approval-design.md`
- Do not create or accept ADR 0003–0006

- [ ] **Step 1: Record the exact terminal evidence.**

Include the version row, command, date, exit code, public error category, gate number, and whether cleanup succeeded. For Gate 10, state separately whether the failure is raw server protocol, assistant-ui hook adaptation, or checkpoint creation. For Gate 8, state separately whether the missing evidence is account visibility, capacity, timeout, concurrency, network mode, pause decision, or cleanup.

- [ ] **Step 2: Keep downstream work blocked.**

Update the Spec/status to say Phase 0B remains NO-GO and Phase 1–6 production work is blocked. Do not weaken an invariant, label an unverified dashboard value as PASS, accept the ADRs, or convert a compatibility fixture into production code.

---

### Task 8: Final Documentation, Cleanup, and Diff Verification

**Files:** all files selected by the terminal branch above.

- [ ] **Step 1: Confirm owned external/process cleanup.**

Verify no `owner=phase0-compatibility` E2B sandbox remains running or paused. Verify test-owned listeners on 3001 and the dynamically allocated Agent Server port are gone. Do not stop a user-owned service on port 3000.

- [ ] **Step 2: Run documentation tests from the repository root.**

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
```

Expected: both pass.

- [ ] **Step 3: Check whitespace and inspect only the planned diff.**

```powershell
git diff --check -- apps/backend/agent-server/tests/agent/test_dependency_baseline.py apps/backend/agent-server/tests/live/test_e2b_sandbox.py apps/backend/agent-server/tests/support/run_compatibility_browser.py apps/backend/agent-server/uv.lock apps/desktop/tests/e2e/compatibility/langgraph-protocol.spec.ts docs
git diff --no-index --check -- NUL apps/desktop/tests/e2e/compatibility/langgraph-protocol.spec.ts
# In the all-green branch, repeat the NUL check for each newly created ADR.
git status --short
git diff --cached --name-only
```

Expected: no whitespace diagnostics; `git diff --no-index` returns 1 because a new file differs from `NUL`, which is expected and is not a whitespace failure. No files are staged, and unrelated user changes remain untouched.

- [ ] **Step 4: Publish the final gate table.**

The execution handoff must contain exactly one row for each Gate 1–10 with `PASS`, `FAIL`, or `UNVERIFIED`, the fresh command/evidence, and cleanup/validation limitations. State one of only two conclusions:

- **GO for writing a separate Phase 1 plan** — all ten gates pass, ADR 0003–0006 are accepted, but no Phase 1 product capability has been implemented; or
- **NO-GO** — at least one gate failed/unverified, ADRs remain unaccepted, and Phase 1–6 remain blocked.

## Completion Criteria

Phase 0B is complete only when all of the following are true:

- The raw public v2 protocol test establishes the actual Gate 10 failure boundary before any lock change.
- The selected backend lock is either exactly CLI 0.4.31 / API 0.13.4 / runtime-inmem 0.33.4, or fresh raw-protocol evidence falsifies the backend-upgrade hypothesis and records why the retained lock is sufficient; without either result, the terminal outcome is NO-GO.
- Gate 10 has separate raw-protocol and assistant-ui-hook evidence for single and parallel resume.
- Gate 8 has dated, non-secret account evidence, a passing bounded concurrency/timeout probe, explicit pause/fallback semantics, and clean external-resource teardown.
- Gates 1–9 have been re-run on the same selected lock; broad regressions are classified without converting known failures into passes.
- Production runtime ownership and execution boundaries remain unchanged.
- Exactly one terminal documentation branch (7A or 7B) is applied.
- Documentation checks and `git diff --check` pass, and nothing is staged or committed without separate authorization.

This plan does not implement Phase 1. A green result authorizes writing the Phase 1 plan defined by the original Spec; a red or unverified result authorizes only another narrowly scoped compatibility investigation.

## Execution Outcome（2026-09-09）

| Item                        | Fresh result                                                                     |
| --------------------------- | -------------------------------------------------------------------------------- |
| E2B account/live/cleanup    | Gate 8 PASS；两个并发、`timeout=300`、offline/network、严格 pause probe 与零残留 |
| Backend dependency/protocol | 保持 0.10.0/0.30.0；raw v2 protocol 2 passed                                     |
| Gate 10 RED                 | SDK 1.9.25 / React 1.0.26：2 raw passed、4 hook failed；Server interrupt 仍存在  |
| Gate 10 GREEN               | SDK 1.9.31 / React 1.0.32：6 passed                                              |
| Agent Server regressions    | focused 52 passed；full 289 passed, 9 skipped                                    |
| Desktop regressions         | typecheck、102 Jest、focused ESLint、Prettier、build、browser E2E passed         |
| Broad known findings        | full lint 仍为既有 `MyAssistant.tsx:192`；standard E2E 11 passed / 2 个既有失败  |
| Architecture drift          | production runtime owner unchanged；no api-server；no custom adapter/private API |

最终十个 Gate 均为 PASS。执行了 Task 7A：接受 ADR 0003–0006 并更新长期文档；没有创建 Phase 1 source、生产 E2B wiring、全局权限 UI 或 Approval Card。
