# Desktop Thread Stream Lifecycle Repair Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prevent historical-task switching from exhausting the Desktop Host's Agent Server stream connections, and remove the two development HMR boundaries that can leave the Tauri WebView blank.

**Architecture:** Keep `useStreamRuntime({ unstable_threadListAdapter })` as the single assistant-ui/LangChain runtime. A small child of `AssistantRuntimeProvider` observes the active assistant-ui thread and calls the public `detach()` operation only for a previously active, initialized remote task. That unmounts its `useStream` hook and disconnects its client event stream without cancelling the server-side run. Move non-component exports out of component modules so Vite can retain valid refresh boundaries.

**Tech Stack:** React 19, TypeScript, Vite, Vitest, Testing Library, assistant-ui 0.14.x, @langchain/react, LangGraph Agent Server SDK, Playwright CLI.

## Global Constraints

- Preserve the Desktop Host / Tauri control plane / Agent Server / MCP server boundaries in `AGENTS.md`.
- Use only the official assistant-ui AUI client/state APIs and `ThreadListItemRuntime.detach()`; do not patch `node_modules` or introduce a second runtime/store.
- `detach()` must never cancel a server run, delete a thread, or operate on an assistant-ui `new` task.
- Keep Agent Server thread ID ownership and the existing first-send gate unchanged.
- Preserve unrelated dirty worktree changes; stage only files created or modified for this repair.
- Run `npm test`, `npm run build`, focused Playwright checks, and `graphify update .` before completion.

---

### Task 1: Release the inactive remote thread runtime

**Files:**

- Create: `apps/desktop-host/src/assistant/ActiveThreadRuntimeLifecycle.tsx`
- Create: `apps/desktop-host/src/test/ActiveThreadRuntimeLifecycle.test.tsx`
- Modify: `apps/desktop-host/src/assistant/RuntimeProvider.tsx:1-38`
- Modify: `apps/desktop-host/src/test/RuntimeProvider.test.tsx:1-90`

**Interfaces:**

- Consumes: `useAui()`, `useAuiState((s) => s.threads.mainThreadId)`, `aui.threads().getState()`, and `aui.threads().item({ id }).getState()/detach()`.
- Produces: `ActiveThreadRuntimeLifecycle`, a renderless component that keeps only the active initialized remote task runtime mounted.

- [x] **Step 1: Write the failing lifecycle policy tests**

Create `ActiveThreadRuntimeLifecycle.test.tsx` with mocked AUI APIs. Render with `mainThreadId: "thread-a"`, rerender with `"thread-b"`, and assert that `threads.item({ id: "thread-a" }).detach()` is called exactly once. Add tests that a prior `new` item and an item that became the main thread again are not detached.

```tsx
expect(detach).toHaveBeenCalledTimes(1);
expect(detach).toHaveBeenCalledWith();
expect(threads.item).toHaveBeenCalledWith({ id: "thread-a" });
```

- [x] **Step 2: Run the focused test and verify it fails**

Run: `npm test -- --run src/test/ActiveThreadRuntimeLifecycle.test.tsx`

Expected: FAIL because `@/assistant/ActiveThreadRuntimeLifecycle` does not exist.

- [x] **Step 3: Implement the renderless lifecycle component**

In `ActiveThreadRuntimeLifecycle.tsx`, record the last `mainThreadId` in a ref. In an effect that runs on ID change, update the ref first, then return for first mount, equal IDs, `new` status, or a candidate that is again the current `mainThreadId`. For a prior `regular` or `archived` item, invoke its official `detach()` method.

```tsx
const previousThreadId = useRef<string | undefined>();
const mainThreadId = useAuiState((s) => s.threads.mainThreadId);

useEffect(() => {
  const previousId = previousThreadId.current;
  previousThreadId.current = mainThreadId;
  if (!previousId || previousId === mainThreadId) return;

  const threads = aui.threads();
  if (threads.getState().mainThreadId === previousId) return;
  const item = threads.item({ id: previousId });
  if (item.getState().status === "regular" || item.getState().status === "archived") {
    item.detach();
  }
}, [aui, mainThreadId]);
```

Render `<ActiveThreadRuntimeLifecycle />` inside `AssistantRuntimeProvider`, before `ApprovalRuntimeProvider`, so it receives the configured AUI client and the real thread runtime.

- [x] **Step 4: Run focused lifecycle and provider tests**

Run: `npm test -- --run src/test/ActiveThreadRuntimeLifecycle.test.tsx src/test/RuntimeProvider.test.tsx`

Expected: PASS. The provider test must still prove there is one `useStreamRuntime` call and no outer `useRemoteThreadListRuntime`.

- [x] **Step 5: Commit the lifecycle policy**

```bash
git add apps/desktop-host/src/assistant/ActiveThreadRuntimeLifecycle.tsx apps/desktop-host/src/assistant/RuntimeProvider.tsx apps/desktop-host/src/test/ActiveThreadRuntimeLifecycle.test.tsx apps/desktop-host/src/test/RuntimeProvider.test.tsx
git commit -m "fix: release inactive desktop thread streams"
```

### Task 2: Lock the connection-release behavior with a real remote-runtime test

**Files:**

- Modify: `apps/desktop-host/src/test/ThreadList.test.tsx:1-112`

**Interfaces:**

- Consumes: `ActiveThreadRuntimeLifecycle` from Task 1 and the existing `useStreamRuntime` test harness.
- Produces: a regression test proving repeated history selection closes prior `AgentServerAdapter.openEventStream()` handles rather than accumulating live streams.

- [x] **Step 1: Write the failing stream-handle regression test**

Replace the inert catalog transport in a dedicated test with a `TrackingCatalogTransport` that records each `openEventStream()` call and exposes a `close()` spy per thread. Render the official thread list with the lifecycle component, select at least seven catalog items, and assert all but the final active stream were closed.

```tsx
expect(transport.openedThreadIds).toHaveLength(7);
expect(transport.closedThreadIds).toEqual(
  expect.arrayContaining(transport.openedThreadIds.slice(0, -1)),
);
```

- [x] **Step 2: Run the focused regression test and verify it fails before its harness is wired**

Run: `npm test -- --run src/test/ThreadList.test.tsx`

Expected: FAIL because the test harness initially has no lifecycle component and therefore no close calls for prior streams.

- [x] **Step 3: Wire the production lifecycle component into the test harness and make the transport deterministic**

Render `<ActiveThreadRuntimeLifecycle />` inside the test `AssistantRuntimeProvider`. Ensure the fake adapter's event stream remains open until `close()` is called and its command responses satisfy state hydration without calling a real Agent Server or model.

- [x] **Step 4: Run the focused regression test**

Run: `npm test -- --run src/test/ThreadList.test.tsx`

Expected: PASS, with only the final task's stream handles live after seven selections and no time-based sleep assertions.

- [x] **Step 5: Commit the regression coverage**

```bash
git add apps/desktop-host/src/test/ThreadList.test.tsx
git commit -m "test: cover desktop historical thread stream cleanup"
```

### Task 3: Restore safe Vite refresh boundaries and document the behavior

**Files:**

- Create: `apps/desktop-host/src/components/assistant-ui/use-thread-actions.tsx`
- Create: `apps/desktop-host/src/settings/archivedThreadDate.ts`
- Modify: `apps/desktop-host/src/components/assistant-ui/thread-action-dialogs.tsx`
- Modify: `apps/desktop-host/src/components/assistant-ui/thread-list.tsx`
- Modify: `apps/desktop-host/src/settings/ArchivedThreadsView.tsx`
- Modify: `apps/desktop-host/src/test/useThreadActions.test.tsx`
- Modify: `apps/desktop-host/src/test/ArchivedThreadsView.test.tsx`
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md`
- Modify: `docs/DEVELOPMENT_TESTING.md`

**Interfaces:**

- Consumes: existing `useThreadActions` behavior and `formatArchivedThreadDate(date?: Date): string` behavior.
- Produces: component-only Vite refresh modules, a dedicated actions hook module, and a dedicated archive-date formatter module.

- [x] **Step 1: Write/update failing import and behavior tests**

Change the action-hook and archived-date tests to import from the new focused modules before those modules exist. Keep assertions for deletion/error recovery and Chinese archived date formatting unchanged.

```tsx
import { useThreadActions } from "@/components/assistant-ui/use-thread-actions";
import { formatArchivedThreadDate } from "@/settings/archivedThreadDate";
```

- [x] **Step 2: Run the focused tests and verify they fail**

Run: `npm test -- --run src/test/useThreadActions.test.tsx src/test/ArchivedThreadsView.test.tsx`

Expected: FAIL with unresolved imports for the two new focused modules.

- [x] **Step 3: Move only the non-component exports and update consumers**

Move `useThreadActions` and its required imports/types to `use-thread-actions.tsx`; leave dialog components in `thread-action-dialogs.tsx`. Move `formatArchivedThreadDate` to `archivedThreadDate.ts`; leave `ArchivedThreadsView` as a component-only module. Update all production and test imports without changing user-visible labels or action semantics.

- [x] **Step 4: Run focused tests, the full frontend test suite, and build**

Run:

```bash
npm test -- --run src/test/useThreadActions.test.tsx src/test/ArchivedThreadsView.test.tsx
npm test
npm run build
```

Expected: all commands PASS.

- [x] **Step 5: Update architecture and testing documentation**

Add the precise lifecycle rule to the Desktop Host runtime documentation: historical task metadata remains server-backed, while only the active desktop task retains a live stream subscription; leaving a task disconnects the client but does not cancel its Agent Server run. Record the focused test, build, and Playwright commands actually executed in `docs/DEVELOPMENT_TESTING.md`.

- [x] **Step 6: Commit the refresh-boundary and documentation changes**

```bash
git add apps/desktop-host/src/components/assistant-ui/use-thread-actions.tsx apps/desktop-host/src/components/assistant-ui/thread-action-dialogs.tsx apps/desktop-host/src/components/assistant-ui/thread-list.tsx apps/desktop-host/src/settings/archivedThreadDate.ts apps/desktop-host/src/settings/ArchivedThreadsView.tsx apps/desktop-host/src/test/useThreadActions.test.tsx apps/desktop-host/src/test/ArchivedThreadsView.test.tsx docs/architecture/windows-desktop-agent-core-loop.md docs/DEVELOPMENT_TESTING.md
git commit -m "fix: stabilize desktop thread refresh boundaries"
```

### Task 4: Verify the real desktop-host behavior

**Files:**

- Modify: `graphify-out/` generated graph artifacts via `graphify update .`

**Interfaces:**

- Consumes: completed Desktop Host implementation and running `npm run tauri dev` stack.
- Produces: evidence that history switching and sending work together, plus an up-to-date codebase graph.

- [x] **Step 1: Run the direct browser regression**

With `npm run tauri dev` running, open `http://localhost:1420/` in Playwright, select at least seven history items, fill the composer, and send a short probe. Assert that the probe leaves “助手正在处理” and that no `/commands` request remains pending after the Agent Server completes.

- [x] **Step 2: Trigger the two development refresh paths**

Touch a harmless source-level edit in each focused module through a reversible patch while the Vite server is running. Assert the page still renders its navigation and composer, then restore the exact source. Confirm the dev server no longer logs the previous two incompatible export names.

- [x] **Step 3: Run graph refresh and final status checks**

Run:

```bash
graphify update .
git diff --check
git status --short
```

Expected: graph artifacts reflect the code change, no whitespace errors exist in repair files, and unrelated user edits remain unstaged.

- [x] **Step 4: Commit generated graph artifacts only if they are project-tracked expectations**

Inspect the generated diff and stage only the graph files that changed because of this repair; do not stage pre-existing graph changes unrelated to the repair.

> Completed 2026-07-31: `graphify update .` rebuilt the graph. Its tracked outputs already had unrelated dirty changes before this repair, so no generated graph artifact was staged or committed.
