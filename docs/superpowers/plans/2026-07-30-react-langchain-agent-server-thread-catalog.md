# React LangChain Agent Server Thread Catalog Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task in this session. Do not dispatch subagents; the user explicitly requested inline execution.

**Goal:** Use the public react-langchain unstable_threadListAdapter option directly so the Desktop Host lists, restores, updates, archives, and permanently deletes LangGraph Agent Server threads while the first real send creates exactly one canonical server thread.

**Architecture:** RuntimeProvider remains the only runtime composition point. It passes one inline object literal to useStreamRuntime({ unstable_threadListAdapter }) and that object calls the official LangGraph SDK Client Threads API. assistant-ui ThreadList primitives continue to own selection and UI state; the Agent Server remains the sole persistence and run owner.

**Tech Stack:** React, TypeScript, Vite, Vitest, @assistant-ui/react 0.15.1, @assistant-ui/react-langchain 0.0.22, @assistant-ui/react-streamdown 0.3.8, @langchain/react, @langchain/langgraph-sdk, LangGraph Agent Server.

## Execution status — blocked by the direct public contract (2026-07-30)

Task 1's required black-box gate was run. `unstable_threadListAdapter.initialize()` created and returned `server-thread-1`, but the public `@langchain/react` transport submitted the first `run.start` using a different generated UUID. The exact direct contract required by this plan therefore fails.

The aligned 0.15.1 / 0.0.22 / 0.3.8 package trial also removed `useAssistantRuntime`, which the current product uses, so `npm run build` failed. The dependency trial was fully reverted; the repository retains its previous user-pinned package snapshot. Do not execute later tasks or add a bridge while the stated constraints remain in force.

## Global Constraints

- Upgrade the aligned assistant-ui package set to the exact versions @assistant-ui/react 0.15.1, @assistant-ui/react-langchain 0.0.22, and @assistant-ui/react-streamdown 0.3.8. package-lock.json must resolve one shared @assistant-ui/core / @assistant-ui/store 0.3.x tree and satisfy all peer dependencies.
- The sole production integration entry point is RuntimeProvider.tsx calling useStreamRuntime with an inline unstable_threadListAdapter object. Do not add an adapter file, adapter factory, wrapper runtime, identity bridge, front-end UUID, local thread store, or node_modules patch.
- initialize() is the only thread-creation path. It calls client.threads.create() only on the first real send and returns the resulting thread_id as both remoteId and externalId. Clicking New Task must not create a server thread.
- The first run, useLangChainStream().threadId, remoteId, and externalId must be the same Agent Server thread_id. Do not use sleeps, fixed timeouts, retries that guess an ID, or a fallback creation route.
- RuntimeProvider must keep one useStreamRuntime call. Do not change to react-langgraph, AssistantCloud, ExternalStoreThreadListAdapter, or a second frontend/backend service.
- Use assistant-ui ThreadList and ThreadListItem primitives for selection, rename, archive, unarchive, delete, and pagination. Do not create a frontend message/checkpoint/run-state mirror.
- Catalog queries only include metadata.graph_id === "agent"; legacy matching threads remain visible even when OpenDesign-specific metadata is absent.
- Preserve unknown Agent Server metadata on every update. Do not write Tauri process, port, cwd, environment, or MCP lifecycle fields into a thread.
- Delete means Agent Server permanent deletion. A 404 delete is idempotent success; a non-404 error remains visible and leaves the UI item available.
- All behavior changes follow red-green-refactor: record the failing test before production implementation, observe the intended failure, implement the smallest code, then run the focused test again.
- The test suite must not depend on a model response, MCP server, external API latency, or a hard elapsed-time threshold.

---

## Scope and file map

| File | Change | Responsibility |
| --- | --- | --- |
| apps/desktop-host/package.json | Modify | Pin the aligned official React/runtime/streamdown set to 0.15.1, 0.0.22, and 0.3.8. |
| apps/desktop-host/package-lock.json | Modify | Lock the exact npm resolution created by npm install. |
| apps/desktop-host/src/assistant/RuntimeProvider.tsx | Modify | Create one SDK Client and pass the inline official thread-list option to the sole runtime. |
| apps/desktop-host/src/test/reactLangChainThreadCatalogLifecycle.test.tsx | Create | Black-box compatibility gate for real useStreamRuntime plus network-only stream test transport. |
| apps/desktop-host/src/test/RuntimeProvider.test.tsx | Modify | Assert the production inline callbacks call the Threads API and preserve the runtime composition boundary. |
| apps/desktop-host/src/test/threadActionDialogs.test.tsx | Modify | Assert permanent-delete copy, confirmation, and error behavior. |
| apps/desktop-host/src/test/useThreadActions.test.tsx | Modify | Assert UI delegates deletion to the official thread item and does not create/switch a thread itself. |
| apps/desktop-host/src/test/agentServerThreadCatalog.smoke.test.ts | Create | Opt-in, model-free local Agent Server CRUD smoke test using a uniquely tagged temporary thread. |
| apps/desktop-host/src/components/assistant-ui/thread-action-dialogs.tsx | Modify | Change only user-visible delete wording; continue to call item.delete(). |
| docs/adr/0002-react-langchain-agent-server-thread-catalog.md | Create | Record the approved frontend/backend thread ownership decision. |
| docs/architecture/desktop-host-frontend-architecture.md | Modify | Document the direct public experimental option and metadata boundaries. |
| docs/architecture/windows-desktop-agent-core-loop.md | Modify | Record the Agent Server thread catalog path in the desktop core loop. |
| docs/current-architecture.md | Modify | Mark catalog/recovery/delete as completed only after the tests and smoke pass. |
| docs/DEVELOPMENT_TESTING.md | Modify | Add exact focused, full, build, and opt-in smoke commands with their results. |
| apps/desktop-host/CONTEXT.md | Modify | Update Desktop Host context facts and explicitly exclude custom runtime/identity ownership. |

No production adapter, handoff, factory, or wrapper file is created. The existing file apps/desktop-host/src/test/reactLangChainDefaultLifecycle.test.tsx is replaced by the catalog lifecycle test named in this table so its filename and assertions no longer claim the obsolete default first-submit behavior.

### Task 1: Pin the aligned official packages and prove the direct first-send contract

**Files:**

- Modify: apps/desktop-host/package.json:11-40
- Modify: apps/desktop-host/package-lock.json
- Delete: apps/desktop-host/src/test/reactLangChainDefaultLifecycle.test.tsx
- Create: apps/desktop-host/src/test/reactLangChainThreadCatalogLifecycle.test.tsx

**Interfaces:**

- Consumes: useStreamRuntime({ assistantId, transport, unstable_threadListAdapter }) and useLangChainStream() from @assistant-ui/react-langchain.
- Produces: A passing black-box compatibility gate proving initialize() runs exactly once after the first appended user message, not when switching to a blank new task, and that the submitted run uses initialize()'s externalId.
- Stop condition: If this test demonstrates a different first run ID, a second server ID, an initialize call before a send, or no supported way to observe the correct ID, stop after recording the failing assertion and report the upstream incompatibility. Do not start Task 2 and do not add any ID bridge.

- [ ] **Step 1: Pin the aligned direct dependencies**

Run:

~~~powershell
cd D:\AI\Opendesign\apps\desktop-host
npm install --save-exact @assistant-ui/react@0.15.1 @assistant-ui/react-langchain@0.0.22 @assistant-ui/react-streamdown@0.3.8
npm ls @assistant-ui/react-langchain @assistant-ui/react @assistant-ui/core @assistant-ui/store @langchain/react @langchain/langgraph-sdk
~~~

Expected: package.json contains exactly "0.15.1" for @assistant-ui/react, "0.0.22" for @assistant-ui/react-langchain, and "0.3.8" for @assistant-ui/react-streamdown. npm ls shows only one resolved @assistant-ui/core / @assistant-ui/store 0.3.x tree and exits successfully.

- [ ] **Step 2: Write the compatibility-gate test before production code**

Create apps/desktop-host/src/test/reactLangChainThreadCatalogLifecycle.test.tsx by retaining the existing asynchronous stream queue and recording transport, then make the harness pass a complete test-only inline object to the public option:

~~~tsx
const createdThreadId = "server-thread-1";
const createThread = vi.fn(async () => ({
  thread_id: createdThreadId,
}));

const runtime = useStreamRuntime({
  assistantId: "agent",
  transport,
  unstable_threadListAdapter: {
    list: async () => ({ threads: [] }),
    initialize: async () => {
      const thread = await createThread();
      return { remoteId: thread.thread_id, externalId: thread.thread_id };
    },
    fetch: async (threadId) => ({
      status: "regular",
      remoteId: threadId,
      externalId: threadId,
    }),
    rename: async () => undefined,
    archive: async () => undefined,
    unarchive: async () => undefined,
    updateCustom: async () => undefined,
    delete: async () => undefined,
    generateTitle: async () => createAssistantStream(() => undefined),
  },
});
~~~

The test must first call snapshot.aui.threads().switchToNewThread() and assert createThread has not been called. It must then append the user message, assert createThread has been called exactly once, and assert all four values below equal createdThreadId:

~~~tsx
expect(snapshot?.stream.threadId).toBe(createdThreadId);
expect(runStart?.params.config).toMatchObject({
  configurable: { thread_id: createdThreadId },
});
expect(returnedRemoteId).toBe(createdThreadId);
expect(returnedExternalId).toBe(createdThreadId);
~~~

Continue asserting that the real runtime renders the streamed assistant text. The test double replaces only Agent Server transport I/O; it must not imitate assistant-ui thread-list state.

- [ ] **Step 3: Run the compatibility gate and decide from evidence**

Run:

~~~powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- reactLangChainThreadCatalogLifecycle.test.tsx
~~~

Expected success: one createThread call after append, one run.start, one canonical ID, and projected assistant output.

Expected incompatible result: any assertion above fails because the direct public option submits with a different ID or ordering. Preserve the test output, stop the implementation, and report that the approved no-workaround design is not supported by the pinned official version.

- [ ] **Step 4: Refactor only test duplication after a green compatibility result**

Keep the test-only AsyncQueue and RecordingAgentServerAdapter in the new test file. Do not export a test utility, add application code, or duplicate a production identity mechanism. Give the test the exact title:

~~~tsx
it("creates one Agent Server thread on first send and submits that same ID", async () => {
  // assertions from Step 2
});
~~~

Run the focused command from Step 3 again. Expected: PASS without warnings.

- [ ] **Step 5: Commit the dependency pin and compatibility gate**

Run:

~~~powershell
cd D:\AI\Opendesign
git add apps/desktop-host/package.json apps/desktop-host/package-lock.json apps/desktop-host/src/test/reactLangChainDefaultLifecycle.test.tsx apps/desktop-host/src/test/reactLangChainThreadCatalogLifecycle.test.tsx
git commit -m "test: gate react-langchain thread catalog contract"
~~~

Expected: the commit contains only the aligned package pins/lock update and catalog lifecycle test replacement.

### Task 2: Add the direct inline Agent Server Threads API mapping

**Files:**

- Modify: apps/desktop-host/src/assistant/RuntimeProvider.tsx:1-26
- Modify: apps/desktop-host/src/test/RuntimeProvider.test.tsx:1-55

**Interfaces:**

- Consumes: new Client({ apiUrl: DEFAULT_AGENT_API_URL }) from @langchain/langgraph-sdk and the passing contract from Task 1.
- Produces: one inline unstable_threadListAdapter whose list, initialize, fetch, rename, archive, unarchive, updateCustom, delete, and generateTitle methods call the Agent Server Threads API.
- Does not produce: an exported adapter, a second runtime, local thread persistence, a frontend-created server UUID, or a fallback create call.

- [ ] **Step 1: Write failing production-wiring tests**

Extend the hoisted mocks in RuntimeProvider.test.tsx with a mock Client constructor that exposes threads.search, threads.create, threads.get, threads.update, and threads.delete. Render RuntimeProvider, capture the sole argument passed to mocks.useStreamRuntime, and assert its required direct property exists:

~~~tsx
const options = mocks.useStreamRuntime.mock.calls[0]?.[0] as {
  unstable_threadListAdapter: {
    initialize(localId: string): Promise<{ remoteId: string; externalId?: string }>;
    list(params?: { after?: string }): Promise<{
      threads: Array<{ remoteId: string; externalId?: string; title?: string }>;
      nextCursor?: string;
    }>;
    fetch(threadId: string): Promise<{ remoteId: string; externalId?: string }>;
    rename(remoteId: string, title: string): Promise<void>;
    archive(remoteId: string): Promise<void>;
    unarchive(remoteId: string): Promise<void>;
    updateCustom(remoteId: string, custom: Record<string, unknown> | undefined): Promise<void>;
    delete(remoteId: string): Promise<void>;
  };
};

expect(options.unstable_threadListAdapter).toBeDefined();
~~~

Set the client mock to return a legacy thread without title/custom metadata and an OpenDesign thread with title, archived, and is_unread metadata. Add focused assertions for:

~~~tsx
await expect(options.unstable_threadListAdapter.initialize("local-only")).resolves.toEqual({
  remoteId: "server-1",
  externalId: "server-1",
});
expect(mocks.threads.create).toHaveBeenCalledWith({
  graphId: "agent",
  metadata: { graph_id: "agent", opendesign_thread_list: true },
});

await options.unstable_threadListAdapter.list({ after: "50" });
expect(mocks.threads.search).toHaveBeenCalledWith({
  metadata: { graph_id: "agent" },
  limit: 50,
  offset: 50,
  sortBy: "state_updated_at",
  sortOrder: "desc",
});
~~~

Add tests that fetch does not call create on a rejected 404, delete accepts a rejected 404 but propagates a 500, and every metadata update passes the existing unknown metadata keys through unchanged. Run the test now; it must fail because the option and Client do not yet exist in RuntimeProvider.

- [ ] **Step 2: Implement the minimum direct mapping in RuntimeProvider**

Import only the official SDK Client and assistant-stream title helper in RuntimeProvider.tsx. Keep the constants and client in this file:

~~~tsx
import { createAssistantStream } from "assistant-stream";
import { Client } from "@langchain/langgraph-sdk";

const DEFAULT_AGENT_API_URL = "http://127.0.0.1:2024";
const DEFAULT_ASSISTANT_ID = "agent";
const THREAD_CATALOG_PAGE_SIZE = 50;
const agentServerClient = new Client({ apiUrl: DEFAULT_AGENT_API_URL });
~~~

Pass one inline object to the existing useStreamRuntime call. The object uses the SDK as follows:

~~~tsx
unstable_threadListAdapter: {
  async initialize() {
    const thread = await agentServerClient.threads.create({
      graphId: DEFAULT_ASSISTANT_ID,
      metadata: {
        graph_id: DEFAULT_ASSISTANT_ID,
        opendesign_thread_list: true,
      },
    });
    return { remoteId: thread.thread_id, externalId: thread.thread_id };
  },
  async list({ after } = {}) {
    const offset = after === undefined ? 0 : Number.parseInt(after, 10);
    if (!Number.isSafeInteger(offset) || offset < 0) {
      throw new Error("Invalid Agent Server thread page cursor");
    }
    const threads = await agentServerClient.threads.search({
      metadata: { graph_id: DEFAULT_ASSISTANT_ID },
      limit: THREAD_CATALOG_PAGE_SIZE,
      offset,
      sortBy: "state_updated_at",
      sortOrder: "desc",
    });
    return {
      threads: threads.map((thread) => ({
        status: thread.metadata.archived === true ? "archived" : "regular",
        remoteId: thread.thread_id,
        externalId: thread.thread_id,
        title: typeof thread.metadata.title === "string"
          ? thread.metadata.title
          : "新任务",
        lastMessageAt: new Date(thread.state_updated_at),
        custom: isRecord(thread.metadata.custom)
          ? thread.metadata.custom
          : undefined,
      })),
      nextCursor: threads.length === THREAD_CATALOG_PAGE_SIZE
        ? String(offset + threads.length)
        : undefined,
    };
  },
}
~~~

Add a local, non-exported isRecord(value) type guard only to reject arrays/null before placing metadata.custom in assistant-ui state. It is a data-shape check, not an adapter or runtime abstraction.

For fetch, call threads.get(threadId), map it with the same fields, and allow its 404 rejection to propagate. For rename/archive/unarchive/updateCustom/generateTitle, first call threads.get(remoteId), spread its metadata, change only title/archived/custom, preserve graph_id and unknown keys, and call threads.update(remoteId, { metadata }). Do not place this behavior in another module or factory.

For generateTitle, choose the first non-empty user text, trim it to THREAD_TITLE_MAX_LENGTH, use "新任务" when no user text exists, update metadata.title once, and return createAssistantStream with controller.appendText(title). It must not call a model or create a run:

~~~tsx
return createAssistantStream(async (controller) => {
  await agentServerClient.threads.update(remoteId, {
    metadata: { ...thread.metadata, title },
  });
  controller.appendText(title);
});
~~~

For delete, call threads.delete(remoteId). Catch only an SDK/API error whose HTTP status is 404 and return normally; rethrow every other error.

- [ ] **Step 3: Run the direct-mapping tests and TypeScript build**

Run:

~~~powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- RuntimeProvider.test.tsx
npm run build
~~~

Expected: both commands pass. The build proves the inline object meets the package's public unstable_threadListAdapter contract without importing any private assistant-ui source.

- [ ] **Step 4: Refactor only within RuntimeProvider.tsx**

Remove repeated type assertions and make the metadata normalization total for missing/invalid title, archived, custom, and state_updated_at fields. Keep all public callbacks inside the one object literal passed to useStreamRuntime; do not extract a makeThreadListAdapter function or create a new file.

Run:

~~~powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- RuntimeProvider.test.tsx reactLangChainThreadCatalogLifecycle.test.tsx
npm run build
~~~

Expected: PASS.

- [ ] **Step 5: Commit the production boundary**

Run:

~~~powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/assistant/RuntimeProvider.tsx apps/desktop-host/src/test/RuntimeProvider.test.tsx
git commit -m "feat: persist thread catalog through Agent Server"
~~~

Expected: the diff only adds the direct SDK mapping in RuntimeProvider and its tests.

### Task 3: Verify recovery, pagination, first-run identity, and direct-option failure boundaries

**Files:**

- Modify: apps/desktop-host/src/test/reactLangChainThreadCatalogLifecycle.test.tsx
- Modify: apps/desktop-host/src/test/RuntimeProvider.test.tsx
- Modify: apps/desktop-host/src/test/threadListPagination.test.ts

**Interfaces:**

- Consumes: the direct runtime mapping from Task 2, assistant-ui list cursor semantics, and ApprovalRuntimeProvider's existing useLangChainStream().threadId source.
- Produces: evidence that new tasks create one server thread only on send, existing thread IDs hydrate without creation, 50-item server pages map to assistant-ui cursors, and approval/interrupt paths remain stream-thread-ID scoped.
- Stop condition: assistant-ui documents that list page rejections are swallowed. If the direct public property exposes no visible list-error state and therefore cannot satisfy the approved visible-error/retry acceptance criterion without a custom store/wrapper, record the minimal failing test and report the upstream limitation. Do not add a parallel error state system.

- [ ] **Step 1: Write failing recovery and boundary tests**

Add the following test cases before changing production behavior:

~~~tsx
it("hydrates an existing externalId without calling threads.create", async () => {
  await adapter.fetch("existing-server-thread");
  expect(mocks.threads.create).not.toHaveBeenCalled();
});

it("maps a full server page to the next offset cursor", async () => {
  mocks.threads.search.mockResolvedValue(makeThreads(50));
  const page = await adapter.list({ after: "50" });
  expect(page.nextCursor).toBe("100");
});

it("rejects an invalid page cursor without querying or creating", async () => {
  await expect(adapter.list({ after: "-1" })).rejects.toThrow(
    "Invalid Agent Server thread page cursor",
  );
  expect(mocks.threads.search).not.toHaveBeenCalled();
  expect(mocks.threads.create).not.toHaveBeenCalled();
});
~~~

In the real useStreamRuntime lifecycle test, assert no create call after initial mount or switchToNewThread, one after append, one run.start, and no second run or thread creation. Retain the assertion that stream.threadId equals the run's configurable.thread_id.

Add an approval/interrupt test that obtains the stream from useLangChainStream() and verifies the approval API receives the same server ID; it must never receive a local task identifier.

For list rejection, use a rejecting list callback and assert the currently supported direct public runtime behavior. If it does not provide an error state that a ThreadList primitive can render, leave this test failing with an assertion for the approved visible error/retry behavior and invoke the stop condition.

- [ ] **Step 2: Implement only behavior supported by the direct public option**

If every test except the known list-error boundary is green, make only these changes:

~~~tsx
const nextCursor =
  threads.length === THREAD_CATALOG_PAGE_SIZE
    ? String(offset + threads.length)
    : undefined;
~~~

Keep the existing useThreadListPagination hook and its official runtime calls:

~~~tsx
void runtime.threads.loadMore();
~~~

Do not add a custom list loader, error store, retry controller, or hidden create operation. Existing selection must continue through ThreadListItemPrimitive.Trigger so assistant-ui fetches the selected remote metadata and the stream receives externalId.

- [ ] **Step 3: Run focused recovery and identity tests**

Run:

~~~powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- reactLangChainThreadCatalogLifecycle.test.tsx RuntimeProvider.test.tsx threadListPagination.test.ts approvalInterrupts.test.ts ApprovalRuntimeProvider.test.tsx
~~~

Expected: every supported direct behavior passes; no test has a duration assertion or needs an external server.

- [ ] **Step 4: Refactor test fixtures without changing runtime ownership**

Keep stream protocol fixtures inside reactLangChainThreadCatalogLifecycle.test.tsx and SDK Client mocks inside RuntimeProvider.test.tsx. Remove only duplicated fixture literals by adding local test-only makeThread helpers. Do not move them into src/assistant and do not make production code depend on tests.

Run the command from Step 3 again. Expected: PASS with the same canonical-ID assertions.

- [ ] **Step 5: Commit recovery and boundary coverage**

Run:

~~~powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/test/reactLangChainThreadCatalogLifecycle.test.tsx apps/desktop-host/src/test/RuntimeProvider.test.tsx apps/desktop-host/src/test/threadListPagination.test.ts apps/desktop-host/src/test/approvalInterrupts.test.ts apps/desktop-host/src/test/ApprovalRuntimeProvider.test.tsx
git commit -m "test: cover Agent Server thread catalog recovery"
~~~

Expected: the commit contains tests and only the smallest direct-option behavior required by those tests.

### Task 4: Make permanent deletion accurately visible in the existing official UI

**Files:**

- Modify: apps/desktop-host/src/components/assistant-ui/thread-action-dialogs.tsx:158-255
- Modify: apps/desktop-host/src/test/threadActionDialogs.test.tsx:34-124
- Modify: apps/desktop-host/src/test/useThreadActions.test.tsx:5-74

**Interfaces:**

- Consumes: ThreadListItemRuntime.delete(), which calls the direct delete callback from Task 2.
- Produces: accurate permanent-delete wording, confirmation/cancellation/error UI, and no application-level thread switching or creation.

- [ ] **Step 1: Write the delete-copy tests first**

Replace the old copy assertions in threadActionDialogs.test.tsx with:

~~~tsx
expect(
  screen.getByRole("heading", { name: "永久删除此任务？" }),
).toBeInTheDocument();
expect(
  screen.getByText("此操作会永久删除 Agent Server 中保存的该任务及其历史，且无法恢复。"),
).toBeInTheDocument();

await user.click(screen.getByRole("button", { name: "永久删除" }));
await waitFor(() =>
  expect(onDelete).toHaveBeenCalledWith({
    id: "thread-1",
    title: "待删除任务",
  }),
);
~~~

Add a second test whose onDelete rejects with new Error("服务器拒绝删除") and asserts the dialog remains open and exposes that exact alert text. In useThreadActions.test.tsx, preserve the assertion that the action calls only item.delete() and does not call switchToNewThread(); assistant-ui owns its post-delete blank-task selection.

Run:

~~~powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- threadActionDialogs.test.tsx useThreadActions.test.tsx
~~~

Expected before the production edit: the permanent-copy test fails because the current dialog says removal from the list rather than permanent deletion.

- [ ] **Step 2: Change only dialog copy and retain the official delete call**

In ThreadDeleteDialog, replace the title, description, and destructive-action label:

~~~tsx
<AlertDialogTitle>永久删除此任务？</AlertDialogTitle>
<AlertDialogDescription>
  此操作会永久删除 Agent Server 中保存的“{target?.title ?? "此任务"}”及其历史，且无法恢复。
</AlertDialogDescription>
...
永久删除
~~~

Keep submit(), errorMessage(), and deleteThread() unchanged:

~~~tsx
const deleteThread = async (target: ThreadActionTarget) => {
  await getItem(target.id).delete();
};
~~~

This preserves assistant-ui primitive ownership and makes server 404 idempotency a property of Task 2's direct callback.

- [ ] **Step 3: Run the focused UI tests**

Run:

~~~powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- threadActionDialogs.test.tsx useThreadActions.test.tsx ArchivedThreadsView.test.tsx
~~~

Expected: PASS. The archived view continues to delegate delete through the same official item runtime.

- [ ] **Step 4: Refactor for accessibility only**

Ensure the title remains the dialog's accessible name, cancellation does not call onDelete, and server failure leaves the destructive action re-enabled after the promise settles. Do not add a custom delete confirmation workflow outside ThreadDeleteDialog.

Run the command from Step 3 again. Expected: PASS.

- [ ] **Step 5: Commit the permanent-delete UI**

Run:

~~~powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/components/assistant-ui/thread-action-dialogs.tsx apps/desktop-host/src/test/threadActionDialogs.test.tsx apps/desktop-host/src/test/useThreadActions.test.tsx
git commit -m "feat: confirm permanent Agent Server thread deletion"
~~~

Expected: no runtime or server-process behavior changes appear in this UI-only commit.

### Task 5: Add opt-in local smoke coverage, document facts, and verify the finished slice

**Files:**

- Create: apps/desktop-host/src/test/agentServerThreadCatalog.smoke.test.ts
- Create: docs/adr/0002-react-langchain-agent-server-thread-catalog.md
- Modify: docs/architecture/desktop-host-frontend-architecture.md
- Modify: docs/architecture/windows-desktop-agent-core-loop.md
- Modify: docs/current-architecture.md
- Modify: docs/DEVELOPMENT_TESTING.md
- Modify: apps/desktop-host/CONTEXT.md

**Interfaces:**

- Consumes: the Agent Server Threads API and a local Agent Server at http://127.0.0.1:2024 when OPENDESIGN_AGENT_SERVER_SMOKE=1.
- Produces: a safe CRUD smoke that owns only its uniquely marked temporary thread, plus architecture and verification records that distinguish completed behavior from reservation.

- [ ] **Step 1: Write the opt-in smoke test before running it**

Create agentServerThreadCatalog.smoke.test.ts with a default skip and an explicit local-only opt-in:

~~~ts
const runSmoke = process.env.OPENDESIGN_AGENT_SERVER_SMOKE === "1";
const smoke = runSmoke ? it : it.skip;

smoke("creates, lists, updates, and permanently deletes its tagged server thread", async () => {
  const tag = "opendesign-thread-catalog-smoke-" + crypto.randomUUID();
  const client = new Client({ apiUrl: "http://127.0.0.1:2024" });
  let threadId: string | undefined;
  try {
    const created = await client.threads.create({
      graphId: "agent",
      metadata: {
        graph_id: "agent",
        opendesign_thread_catalog_smoke: tag,
      },
    });
    threadId = created.thread_id;
    await client.threads.update(threadId, {
      metadata: {
        ...created.metadata,
        graph_id: "agent",
        opendesign_thread_catalog_smoke: tag,
        title: "Smoke title",
      },
    });
    const rows = await client.threads.search({
      metadata: { opendesign_thread_catalog_smoke: tag },
    });
    expect(rows.map((row) => row.thread_id)).toContain(threadId);
    await client.threads.delete(threadId);
    threadId = undefined;
    expect(
      await client.threads.search({
        metadata: { opendesign_thread_catalog_smoke: tag },
      }),
    ).toEqual([]);
  } finally {
    if (threadId) await client.threads.delete(threadId).catch(() => undefined);
  }
});
~~~

The test must neither call a run endpoint nor start a model/MCP action. It may only delete a thread carrying its unique tag.

- [ ] **Step 2: Run local smoke and the complete Desktop Host verification**

With the local Agent Server already started, run:

~~~powershell
cd D:\AI\Opendesign\apps\desktop-host
$env:OPENDESIGN_AGENT_SERVER_SMOKE = "1"
npm test -- agentServerThreadCatalog.smoke.test.ts
Remove-Item Env:\OPENDESIGN_AGENT_SERVER_SMOKE
npm test
npm run build
~~~

Expected: smoke passes without a model call; the full test suite and build pass. If the local server is unavailable, record the connection failure verbatim in DEVELOPMENT_TESTING.md and do not claim smoke passed.

- [ ] **Step 3: Write ADR 0002 and synchronize architecture documents from verified facts**

Write the ADR with this decision record:

~~~markdown
## Decision

The Desktop Host uses @assistant-ui/react-langchain useStreamRuntime with its
public unstable_threadListAdapter option. RuntimeProvider contains the sole
inline Agent Server Threads API mapping. initialize() calls threads.create()
on first send and returns thread_id as both remoteId and externalId.

## Consequences

Agent Server owns threads, messages, checkpoints, interrupts, and permanent
deletion. Desktop Host owns only assistant-ui primitive rendering and submits
no thread ID from navigation or a frontend store. The unstable API is pinned
and guarded by the first-send integration test.
~~~

Update the architecture documents to state only verified behavior: empty task on startup plus catalog listing, legacy agent threads visible, selection hydrates without running, metadata is server-side, delete is permanent, and runtime is react-langchain rather than react-langgraph. Mark AssistantCloud, automatic last-task restoration, cross-device sync, and recycle-bin behavior as not implemented.

Add all actual commands and their pass/skip/failure result to DEVELOPMENT_TESTING.md. Do not state that local smoke passed unless Step 2 observed a pass.

- [ ] **Step 4: Update the repository graph and re-run verification**

Run:

~~~powershell
cd D:\AI\Opendesign
graphify update .

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
~~~

Expected: graph update succeeds, test suite exits 0, and TypeScript/Vite build exits 0.

- [ ] **Step 5: Commit verification and documentation**

Run:

~~~powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/test/agentServerThreadCatalog.smoke.test.ts docs/adr/0002-react-langchain-agent-server-thread-catalog.md docs/architecture/desktop-host-frontend-architecture.md docs/architecture/windows-desktop-agent-core-loop.md docs/current-architecture.md docs/DEVELOPMENT_TESTING.md apps/desktop-host/CONTEXT.md graphify-out
git commit -m "docs: record Agent Server thread catalog"
~~~

Expected: the commit contains the opt-in smoke, ADR, documentation facts, and intentional graph update only.

## Plan self-review

### Spec coverage

- Direct public unstable_threadListAdapter in exactly one RuntimeProvider call: Tasks 1 and 2.
- First-send create and one canonical ID: Task 1 gate and Task 3 regression coverage.
- List, legacy entries, metadata, pagination, recovery, rename/archive/unread, and permanent delete: Tasks 2 through 4.
- No custom runtime, ID bridge, private source modification, frontend store, model/MCP tests, or react-langgraph migration: Global Constraints and every production task.
- Direct-public-API limitations are reported rather than bypassed: Task 1 and Task 3 stop conditions.
- Local non-model Agent Server CRUD smoke and repository documentation/graph maintenance: Task 5.

### Placeholder scan

The plan specifies every file, command, expected result, test behavior, direct SDK method, metadata key, and commit message. It contains no deferred implementation marker or unspecified test instruction.

### Type consistency

Every task uses the same canonical values: graphId "agent", metadata.graph_id "agent", page size 50, remoteId === externalId === thread_id, and the aligned package versions @assistant-ui/react 0.15.1, @assistant-ui/react-langchain 0.0.22, and @assistant-ui/react-streamdown 0.3.8. No task introduces an alternate thread ID or runtime.
