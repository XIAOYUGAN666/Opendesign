# React LangChain + Agent Server Thread Catalog Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task in the current session. The user has explicitly prohibited subagents. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep react-langchain responsible for one selected Agent Server thread while adding persistent multi-thread catalog management through `useStreamRuntime({ unstable_threadListAdapter })` and the Agent Server Threads API.

**Architecture:** `useStreamRuntime()` remains the only Desktop Host runtime entry. Its internal `RemoteThreadListRuntime` calls one thin `RemoteThreadListAdapter` backed by `@langchain/langgraph-sdk` `Client.threads`; the selected item’s `externalId` is the same ID used by `useStream` for graph state and runs. A local composer gate initializes a new catalog item before the first send because the pinned react-langchain version does not automatically await that initialization for its ExternalStoreRuntime.

**Tech Stack:** React, TypeScript, assistant-ui `0.14.23`, `@assistant-ui/react-langchain` `0.0.17`, `@langchain/react` `1.0.26`, `@langchain/langgraph-sdk` `1.9.25`, `assistant-stream` `0.3.24`, Vitest, Testing Library.

## Global Constraints

- Implement the approved design in `docs/superpowers/specs/2026-07-30-react-langchain-agent-server-thread-catalog-design.md`.
- Do not use subagents, react-langgraph, Assistant Cloud, an outer `useRemoteThreadListRuntime()`, `ThreadHistoryAdapter`, `unstable_Provider`, a custom runtime, a frontend thread store, a frontend UUID, an identity bridge, polling, `setTimeout`, or a `node_modules` patch.
- Add only one production adapter module: `apps/desktop-host/src/assistant/agentServerThreadListAdapter.ts`.
- Keep current messages, checkpoint, run, interrupt and resume ownership in react-langchain and Agent Server.
- Treat `__LOCALID_*` as assistant-ui internal state only. Direct Agent Server requests must use `useLangChainStream().threadId`.
- Follow red-green-refactor. Do not use a real model, MCP server, network API, sleep, or hard elapsed-time assertion in tests.
- Preserve unrelated working-tree changes. Each commit step stages only the files named by that task.

---

## Task 1: Define and test the catalog metadata contract

**Files:**

- Modify: `apps/desktop-host/src/assistant/threadCatalogMetadata.ts`
- Modify: `apps/desktop-host/src/test/threadCatalogMetadata.test.ts`

**Interfaces:**

- Consumes: Agent Server `metadata: Record<string, unknown>` and assistant-ui `ThreadMessage[]`.
- Produces: metadata key constants, safe metadata readers, unread helpers, and deterministic `deriveThreadTitle()`.

- [ ] **Step 1: Add failing metadata and title tests**

Add cases for namespaced keys, invalid custom data, archived status, whitespace folding, non-text parts, the 64-character boundary, and the empty fallback:

```ts
import type { ThreadMessage } from "@assistant-ui/react";
import {
  THREAD_ARCHIVED_METADATA_KEY,
  THREAD_CUSTOM_METADATA_KEY,
  THREAD_TITLE_METADATA_KEY,
  deriveThreadTitle,
  readThreadCatalogCustom,
  readThreadCatalogTitle,
  readThreadIsArchived,
} from "@/assistant/threadCatalogMetadata";

it("reads only valid OpenDesign catalog metadata", () => {
  const metadata = {
    [THREAD_TITLE_METADATA_KEY]: "桥梁验算",
    [THREAD_ARCHIVED_METADATA_KEY]: true,
    [THREAD_CUSTOM_METADATA_KEY]: { is_unread: true },
    foreign_key: "preserve-on-server",
  };

  expect(readThreadCatalogTitle(metadata)).toBe("桥梁验算");
  expect(readThreadIsArchived(metadata)).toBe(true);
  expect(readThreadCatalogCustom(metadata)).toEqual({ is_unread: true });
  expect(
    readThreadCatalogCustom({ [THREAD_CUSTOM_METADATA_KEY]: ["invalid"] }),
  ).toBeUndefined();
});

it("derives a deterministic title from the first visible user text", () => {
  const messages = [
    {
      id: "user-1",
      role: "user",
      createdAt: new Date("2026-07-31T00:00:00Z"),
      status: { type: "complete", reason: "stop" },
      content: [{ type: "text", text: "  检查\n\n五个   构件名称  " }],
      metadata: { custom: {} },
    },
  ] as ThreadMessage[];

  expect(deriveThreadTitle(messages)).toBe("检查 五个 构件名称");
});
```

- [ ] **Step 2: Run the focused test and confirm RED**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- threadCatalogMetadata.test.ts
```

Expected: FAIL because the new constants and readers are not exported.

- [ ] **Step 3: Implement the minimal metadata functions**

Add this public surface while preserving `isThreadUnread()` and `withThreadUnread()`:

```ts
import type { ThreadMessage } from "@assistant-ui/react";

export const THREAD_TITLE_MAX_LENGTH = 64;
export const THREAD_UNREAD_KEY = "is_unread";
export const THREAD_TITLE_METADATA_KEY = "opendesign_title";
export const THREAD_ARCHIVED_METADATA_KEY = "opendesign_archived";
export const THREAD_CUSTOM_METADATA_KEY = "opendesign_custom";

export function readThreadCatalogTitle(
  metadata: Record<string, unknown>,
): string | undefined {
  const value = metadata[THREAD_TITLE_METADATA_KEY];
  return typeof value === "string" && value.trim() ? value : undefined;
}

export function readThreadIsArchived(
  metadata: Record<string, unknown>,
): boolean {
  return metadata[THREAD_ARCHIVED_METADATA_KEY] === true;
}

export function readThreadCatalogCustom(
  metadata: Record<string, unknown>,
): Record<string, unknown> | undefined {
  const value = metadata[THREAD_CUSTOM_METADATA_KEY];
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : undefined;
}

export function deriveThreadTitle(messages: readonly ThreadMessage[]): string {
  for (const message of messages) {
    if (message.role !== "user") continue;
    const text = message.content
      .flatMap((part) => (part.type === "text" ? [part.text] : []))
      .join(" ")
      .replace(/\s+/g, " ")
      .trim();
    if (text) return text.slice(0, THREAD_TITLE_MAX_LENGTH);
  }
  return "New Chat";
}
```

- [ ] **Step 4: Run the focused test and confirm GREEN**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- threadCatalogMetadata.test.ts
```

Expected: PASS.

- [ ] **Step 5: Commit the metadata contract**

```powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/assistant/threadCatalogMetadata.ts apps/desktop-host/src/test/threadCatalogMetadata.test.ts
git commit -m "test: define Agent Server thread metadata contract"
```

## Task 2: Implement the complete official adapter happy path

**Files:**

- Create: `apps/desktop-host/src/assistant/agentServerThreadListAdapter.ts`
- Create: `apps/desktop-host/src/test/agentServerThreadListAdapter.test.ts`
- Modify: `apps/desktop-host/package.json`
- Modify: `apps/desktop-host/package-lock.json`

**Interfaces:**

- Consumes: the official `Client["threads"]` methods `search`, `get`, `create`, `update`, and `delete`.
- Produces: a type-complete `createAgentServerThreadListAdapter(threads, options): RemoteThreadListAdapter` and a direct `assistant-stream` dependency.

- [ ] **Step 1: Add failing list/fetch/initialize contract tests**

Build a structural SDK stub with `vi.fn()` methods and assert:

```ts
const threads = makeThreadsClient({
  searchResult: [
    makeServerThread({
      thread_id: "thread-1",
      state_updated_at: "2026-07-31T08:00:00Z",
      updated_at: "2026-07-31T07:00:00Z",
      metadata: {
        graph_id: "agent",
        opendesign_title: "现有任务",
        opendesign_custom: { is_unread: true },
      },
    }),
  ],
  createResult: makeServerThread({ thread_id: "thread-created" }),
});
const adapter = createAgentServerThreadListAdapter(threads, {
  graphId: "agent",
  pageSize: 20,
});

await expect(adapter.list()).resolves.toMatchObject({
  threads: [
    {
      remoteId: "thread-1",
      externalId: "thread-1",
      status: "regular",
      title: "现有任务",
      custom: { is_unread: true },
    },
  ],
});
expect(threads.search).toHaveBeenCalledWith({
  limit: 21,
  metadata: { graph_id: "agent" },
  offset: 0,
  sortBy: "updated_at",
  sortOrder: "desc",
});
await expect(adapter.initialize("__LOCALID_1")).resolves.toEqual({
  remoteId: "thread-created",
  externalId: "thread-created",
});
expect(threads.create).toHaveBeenCalledWith({
  graphId: "agent",
  metadata: { opendesign_archived: false },
});
```

Also test `pageSize + 1`, the second-page cursor, archived mapping, a legacy thread with no OpenDesign keys, `state_updated_at` fallback, invalid cursor rejection, and `fetch()` without create fallback.

- [ ] **Step 2: Run the adapter test and confirm RED**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- agentServerThreadListAdapter.test.ts
```

Expected: FAIL because the adapter module does not exist.

- [ ] **Step 3: Add the direct stream dependency**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm install assistant-stream@0.3.24 --save-exact
```

Expected: `package.json` and `package-lock.json` declare `assistant-stream` directly.

- [ ] **Step 4: Implement the typed factory, mapping, cursor and required methods**

Use the official type projection rather than a new protocol:

```ts
import type { RemoteThreadListAdapter, RemoteThreadMetadata } from "@assistant-ui/react";
import type { Client, Thread } from "@langchain/langgraph-sdk";
import { createAssistantStream } from "assistant-stream";
import {
  THREAD_ARCHIVED_METADATA_KEY,
  THREAD_CUSTOM_METADATA_KEY,
  THREAD_TITLE_METADATA_KEY,
  deriveThreadTitle,
  readThreadCatalogCustom,
  readThreadCatalogTitle,
  readThreadIsArchived,
} from "./threadCatalogMetadata";

type ThreadsClient = Pick<
  Client["threads"],
  "search" | "get" | "create" | "update" | "delete"
>;

type AdapterOptions = {
  graphId: string;
  pageSize?: number;
};

const encodeCursor = (offset: number) => `offset:${offset}`;

function decodeCursor(cursor: string | undefined): number {
  if (cursor === undefined) return 0;
  const match = /^offset:(\d+)$/.exec(cursor);
  if (!match) throw new Error("Invalid Agent Server thread cursor");
  return Number(match[1]);
}

function mapThread(thread: Thread): RemoteThreadMetadata {
  return {
    remoteId: thread.thread_id,
    externalId: thread.thread_id,
    status: readThreadIsArchived(thread.metadata) ? "archived" : "regular",
    title: readThreadCatalogTitle(thread.metadata),
    lastMessageAt: new Date(thread.state_updated_at || thread.updated_at),
    custom: readThreadCatalogCustom(thread.metadata),
  };
}
```

Return a type-complete `RemoteThreadListAdapter`:

```ts
export function createAgentServerThreadListAdapter(
  threads: ThreadsClient,
  { graphId, pageSize = 20 }: AdapterOptions,
): RemoteThreadListAdapter {
  const adapter: RemoteThreadListAdapter = {
    async list({ after } = {}) {
      const offset = decodeCursor(after);
      const rows = await threads.search({
        metadata: { graph_id: graphId },
        limit: pageSize + 1,
        offset,
        sortBy: "updated_at",
        sortOrder: "desc",
      });
      return {
        threads: rows.slice(0, pageSize).map(mapThread),
        ...(rows.length > pageSize
          ? { nextCursor: encodeCursor(offset + pageSize) }
          : {}),
      };
    },
    async initialize() {
      const thread = await threads.create({
        graphId,
        metadata: { [THREAD_ARCHIVED_METADATA_KEY]: false },
      });
      return {
        remoteId: thread.thread_id,
        externalId: thread.thread_id,
      };
    },
    async fetch(threadId) {
      return mapThread(await threads.get(threadId));
    },
    async rename(remoteId, newTitle) {
      await threads.update(remoteId, {
        metadata: { [THREAD_TITLE_METADATA_KEY]: newTitle },
      });
    },
    async updateCustom(remoteId, custom) {
      await threads.update(remoteId, {
        metadata: { [THREAD_CUSTOM_METADATA_KEY]: custom },
      });
    },
    async archive(remoteId) {
      await threads.update(remoteId, {
        metadata: { [THREAD_ARCHIVED_METADATA_KEY]: true },
      });
    },
    async unarchive(remoteId) {
      await threads.update(remoteId, {
        metadata: { [THREAD_ARCHIVED_METADATA_KEY]: false },
      });
    },
    async delete(remoteId) {
      await threads.delete(remoteId);
    },
    async generateTitle(remoteId, messages) {
      const title = deriveThreadTitle(messages);
      await threads.update(remoteId, {
        metadata: { [THREAD_TITLE_METADATA_KEY]: title },
      });
      return createAssistantStream((controller) => {
        controller.appendText(title);
      });
    },
  };

  return adapter;
}
```

Task 3 hardens two Agent Server edge semantics: clearing custom metadata and idempotent delete.

- [ ] **Step 5: Run the focused test and TypeScript build**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- agentServerThreadListAdapter.test.ts
npm run build
```

Expected: list/fetch/initialize tests PASS and build exits 0.

- [ ] **Step 6: Commit the type-complete adapter**

```powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/assistant/agentServerThreadListAdapter.ts apps/desktop-host/src/test/agentServerThreadListAdapter.test.ts apps/desktop-host/package.json apps/desktop-host/package-lock.json
git commit -m "feat: add Agent Server thread list adapter"
```

## Task 3: Harden metadata clearing and idempotent deletion

**Files:**

- Modify: `apps/desktop-host/src/assistant/agentServerThreadListAdapter.ts`
- Modify: `apps/desktop-host/src/test/agentServerThreadListAdapter.test.ts`

**Interfaces:**

- Consumes: the type-complete adapter from Task 2.
- Produces: Agent Server-safe clearing semantics, 404-idempotent delete, and full mutation/title contract coverage.

- [ ] **Step 1: Add failing mutation and title tests**

Assert exact metadata patches and deletion semantics:

```ts
await adapter.rename("thread-1", "新标题");
await adapter.archive("thread-1");
await adapter.unarchive("thread-1");
await adapter.updateCustom?.("thread-1", { is_unread: true });

expect(threads.update.mock.calls).toEqual([
  ["thread-1", { metadata: { opendesign_title: "新标题" } }],
  ["thread-1", { metadata: { opendesign_archived: true } }],
  ["thread-1", { metadata: { opendesign_archived: false } }],
  ["thread-1", { metadata: { opendesign_custom: { is_unread: true } } }],
]);
```

Add cases proving `updateCustom(undefined)` writes `null`, delete swallows only status 404, title generation patches exactly one key, returns consumable assistant text, and never calls a run/model transport. The new clearing and 404 cases are the RED edge cases; the happy-path mutation assertions should already pass.

- [ ] **Step 2: Run the focused test and confirm RED**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- agentServerThreadListAdapter.test.ts
```

Expected: FAIL because `updateCustom(undefined)` is omitted by JSON serialization and delete still propagates 404.

- [ ] **Step 3: Implement the two edge semantics**

Add the error guard and replace only the two affected methods:

```ts
function isNotFound(error: unknown): boolean {
  if (typeof error !== "object" || error === null) return false;
  const candidate = error as {
    status?: unknown;
    response?: { status?: unknown };
  };
  return candidate.status === 404 || candidate.response?.status === 404;
}

const edgeSafeMethods: Pick<RemoteThreadListAdapter, "updateCustom" | "delete"> = {
  async updateCustom(remoteId, custom) {
    await threads.update(remoteId, {
      metadata: { [THREAD_CUSTOM_METADATA_KEY]: custom ?? null },
    });
  },
  async delete(remoteId) {
    try {
      await threads.delete(remoteId);
    } catch (error) {
      if (!isNotFound(error)) throw error;
    }
  },
};
```

Use these method bodies directly in `adapter`; do not spread a second adapter object into production code.

- [ ] **Step 4: Run tests and build; confirm GREEN**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- threadCatalogMetadata.test.ts agentServerThreadListAdapter.test.ts
npm run build
```

Expected: PASS with no missing adapter methods or undeclared dependency error.

- [ ] **Step 5: Commit the hardened adapter**

```powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/assistant/agentServerThreadListAdapter.ts apps/desktop-host/src/test/agentServerThreadListAdapter.test.ts
git commit -m "fix: harden Agent Server thread catalog mutations"
```

## Task 4: Wire the adapter through the react-langchain runtime entry

**Files:**

- Modify: `apps/desktop-host/src/assistant/RuntimeProvider.tsx`
- Modify: `apps/desktop-host/src/test/RuntimeProvider.test.tsx`

**Interfaces:**

- Consumes: `createAgentServerThreadListAdapter()` and `Client`.
- Produces: one stable `unstable_threadListAdapter` supplied to the existing `useStreamRuntime()` call.

- [ ] **Step 1: Change the provider test to require the adapter**

Mock the adapter module with one stable object and assert identity:

```ts
expect(mocks.useStreamRuntime).toHaveBeenCalledWith({
  apiUrl: "http://127.0.0.1:2024",
  assistantId: "agent",
  unstable_threadListAdapter: mocks.threadListAdapter,
});
expect(mocks.useStreamRuntime).toHaveBeenCalledTimes(1);
```

Add a source contract assertion that `RuntimeProvider.tsx` does not import `useRemoteThreadListRuntime` or a history adapter.

- [ ] **Step 2: Run the provider test and confirm RED**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- RuntimeProvider.test.tsx
```

Expected: FAIL because `unstable_threadListAdapter` is missing.

- [ ] **Step 3: Create one module-stable SDK client and adapter**

In `RuntimeProvider.tsx`, create these outside the React component:

```ts
import { Client } from "@langchain/langgraph-sdk";
import { createAgentServerThreadListAdapter } from "./agentServerThreadListAdapter";

const DEFAULT_AGENT_API_URL = "http://127.0.0.1:2024";
const DEFAULT_ASSISTANT_ID = "agent";

const agentServerClient = new Client({ apiUrl: DEFAULT_AGENT_API_URL });
const agentServerThreadListAdapter = createAgentServerThreadListAdapter(
  agentServerClient.threads,
  { graphId: DEFAULT_ASSISTANT_ID },
);
```

Pass that exact object to the current runtime:

```ts
const runtime = useStreamRuntime({
  apiUrl: DEFAULT_AGENT_API_URL,
  assistantId: DEFAULT_ASSISTANT_ID,
  unstable_threadListAdapter: agentServerThreadListAdapter,
});
```

Do not change `AssistantRuntimeProvider`, `Tools`, or `ApprovalRuntimeProvider` composition.

- [ ] **Step 4: Run the provider test and build; confirm GREEN**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- RuntimeProvider.test.tsx agentServerThreadListAdapter.test.ts
npm run build
```

Expected: PASS.

- [ ] **Step 5: Commit runtime wiring**

```powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/assistant/RuntimeProvider.tsx apps/desktop-host/src/test/RuntimeProvider.test.tsx
git commit -m "feat: connect react-langchain to Agent Server thread catalog"
```

## Task 5: Gate the first composer submit on official thread initialization

**Files:**

- Modify: `apps/desktop-host/src/components/assistant-ui/thread.tsx`
- Modify: `apps/desktop-host/src/test/reactLangChainDefaultLifecycle.test.tsx`
- Modify: `apps/desktop-host/src/test/ThreadView.test.tsx`

**Interfaces:**

- Consumes: `aui.threadListItem().initialize()`, `useAuiState(s => s.threadListItem)`, `useLangChainStream().threadId`, and `aui.composer().send()`.
- Produces: one shared Enter/button first-send gate with retry and duplicate-submit protection.

- [ ] **Step 1: Replace the old implicit-create lifecycle test with failing catalog tests**

Extend the existing recording transport and add an injected `RemoteThreadListAdapter`. Use a controllable Promise for `initialize()` and render the real `Thread` composer.

The primary test must make these assertions in order:

```ts
expect(threadListAdapter.initialize).not.toHaveBeenCalled();
expect(runStartCommands(transport)).toHaveLength(0);

await user.type(screen.getByRole("textbox", { name: "消息输入" }), "查找五个名称");
await user.click(screen.getByRole("button", { name: "发送" }));

expect(threadListAdapter.initialize).toHaveBeenCalledTimes(1);
expect(runStartCommands(transport)).toHaveLength(0);

initializeDeferred.resolve({
  remoteId: "server-thread-1",
  externalId: "server-thread-1",
});

await waitFor(() => expect(runStartCommands(transport)).toHaveLength(1));
expect(snapshot.stream.threadId).toBe("server-thread-1");
expect(runStartCommands(transport)[0]?.params.config).toMatchObject({
  configurable: { thread_id: "server-thread-1" },
});
```

Add separate tests for Enter, rapid double click, initialize rejection/retry, initial mount plus `switchToNewThread()`, and selecting a listed historical `externalId`. Assert one create/one run for first submit and zero creates for historical continuation.

- [ ] **Step 2: Run the lifecycle and view tests; confirm RED**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- reactLangChainDefaultLifecycle.test.tsx ThreadView.test.tsx
```

Expected: FAIL because the current composer sends before explicit initialization.

- [ ] **Step 3: Add the local first-send hook in `thread.tsx`**

Import `useAui`, `useLangChainStream`, `useCallback`, `useEffect`, `useRef`, `useState`, and `SyntheticEvent`. Keep the hook private to this file:

```ts
type PendingFirstSend = {
  localId: string;
  serverId?: string;
};

function firstSendError(error: unknown): string {
  return error instanceof Error && error.message
    ? error.message
    : "无法创建任务，请重试。";
}

function useFirstSendGate() {
  const aui = useAui();
  const localId = useAuiState((state) => state.threadListItem.id);
  const status = useAuiState((state) => state.threadListItem.status);
  const streamThreadId = useLangChainStream()?.threadId;
  const inFlight = useRef<PendingFirstSend | undefined>(undefined);
  const [pending, setPending] = useState<PendingFirstSend>();
  const [error, setError] = useState<string>();

  const intercept = useCallback(
    (event: SyntheticEvent) => {
      if (status !== "new" && inFlight.current === undefined) return;
      event.preventDefault();
      if (inFlight.current !== undefined) return;

      const request = { localId };
      inFlight.current = request;
      setPending(request);
      setError(undefined);

      void aui
        .threadListItem()
        .initialize()
        .then(({ remoteId, externalId }) => {
          const serverId = externalId ?? remoteId;
          const ready = { localId, serverId };
          inFlight.current = ready;
          setPending(ready);
        })
        .catch((reason: unknown) => {
          inFlight.current = undefined;
          setPending(undefined);
          setError(firstSendError(reason));
        });
    },
    [aui, localId, status],
  );

  useEffect(() => {
    if (pending?.serverId === undefined) return;
    if (pending.localId !== localId) {
      inFlight.current = undefined;
      setPending(undefined);
      return;
    }
    if (streamThreadId !== pending.serverId) return;

    aui.composer().send();
    inFlight.current = undefined;
    setPending(undefined);
  }, [aui, localId, pending, streamThreadId]);

  useEffect(() => {
    setError(undefined);
  }, [localId]);

  return { error, intercept };
}
```

The hook holds only an in-flight coordination record. The canonical ID remains the runtime’s `externalId` and `useLangChainStream().threadId`.

- [ ] **Step 4: Attach one callback to both official primitives**

Pass the gate from `Composer` to `ComposerAction`:

```tsx
const Composer: FC<{
  modelSelector?: ReactNode;
  toolbar?: ReactNode;
}> = ({ modelSelector, toolbar }) => {
  const { error, intercept } = useFirstSendGate();

  return (
    <ComposerPrimitive.Root
      onSubmit={intercept}
      className="aui-composer-root relative flex w-full flex-col"
    >
      <ComposerPrimitive.AttachmentDropzone>
        <ComposerAttachments />
        <ComposerPrimitive.Input aria-label="消息输入" />
        <ComposerAction
          modelSelector={modelSelector}
          toolbar={toolbar}
          onSend={intercept}
        />
      </ComposerPrimitive.AttachmentDropzone>
      {error ? (
        <p role="alert" className="mt-2 px-2 text-sm text-destructive">
          {error}
        </p>
      ) : null}
    </ComposerPrimitive.Root>
  );
};
```

Keep all existing composer markup and styles; the excerpt shows only the new props. Add `onClick={onSend}` to the existing `ComposerPrimitive.Send`. Because assistant-ui composes the caller handler before its default action, `preventDefault()` suppresses only the new-thread default send; regular threads keep official behavior.

- [ ] **Step 5: Run lifecycle, composer, approval and message tests**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- reactLangChainDefaultLifecycle.test.tsx ThreadView.test.tsx ApprovalRuntimeProvider.test.tsx threadMessageActions.test.tsx
```

Expected: PASS. The error test must prove composer text remains after initialize rejection.

- [ ] **Step 6: Commit the first-send ordering fix**

```powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/components/assistant-ui/thread.tsx apps/desktop-host/src/test/reactLangChainDefaultLifecycle.test.tsx apps/desktop-host/src/test/ThreadView.test.tsx
git commit -m "fix: initialize Agent Server thread before first send"
```

## Task 6: Use assistant-ui native catalog rendering and pagination

**Files:**

- Modify: `apps/desktop-host/src/components/assistant-ui/thread-list.tsx`
- Modify: `apps/desktop-host/src/settings/ArchivedThreadsView.tsx`
- Modify: `apps/desktop-host/src/components/assistant-ui/thread-action-dialogs.tsx`
- Modify: `apps/desktop-host/src/test/threadActionDialogs.test.tsx`
- Modify: `apps/desktop-host/src/test/ArchivedThreadsView.test.tsx`
- Create or modify: `apps/desktop-host/src/test/ThreadList.test.tsx`
- Delete: `apps/desktop-host/src/assistant/threadListPagination.ts`
- Delete: `apps/desktop-host/src/test/threadListPagination.test.ts`

**Interfaces:**

- Consumes: `ThreadListPrimitive.Items`, `ThreadListPrimitive.LoadMore`, and runtime `threads.hasMore/isLoadingMore`.
- Produces: catalog UI with server-backed cursor pagination and accurate permanent-delete copy.

- [ ] **Step 1: Add failing UI tests**

Require the official primitive behavior:

```ts
expect(screen.getAllByRole("button", { name: "加载更多" })).toHaveLength(1);
await user.click(screen.getByRole("button", { name: "加载更多" }));
expect(adapter.list).toHaveBeenNthCalledWith(2, { after: "offset:20" });
```

Update dialog assertions to:

```ts
expect(screen.getByText("永久删除此任务？")).toBeInTheDocument();
expect(
  screen.getByText(/Agent Server 中的任务、消息与持久化状态将被永久删除/),
).toBeInTheDocument();
expect(screen.getByRole("button", { name: "永久删除" })).toBeInTheDocument();
```

Add regular and archived list tests proving all currently loaded runtime items render without a second client-side visible-count limit.

- [ ] **Step 2: Run list/dialog tests and confirm RED**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- ThreadList.test.tsx ArchivedThreadsView.test.tsx threadActionDialogs.test.tsx
```

Expected: FAIL because the UI still uses `useThreadListPagination()` and old delete copy.

- [ ] **Step 3: Replace manual item slicing with official primitives**

Use this shape in the regular list:

```tsx
<ThreadListPrimitive.Items>
  {() => (
    <ThreadListItem actions={actions} onSelectThread={onSelectThread} />
  )}
</ThreadListPrimitive.Items>
<AuiIf condition={(state) => state.threads.hasMore}>
  <ThreadListPrimitive.LoadMore
    aria-label="加载更多"
    className="mt-1 h-8 justify-start px-2.5 text-xs font-normal text-muted-foreground/70"
  >
    <AuiIf condition={(state) => state.threads.isLoadingMore}>
      加载中…
    </AuiIf>
    <AuiIf condition={(state) => !state.threads.isLoadingMore}>
      加载更多
    </AuiIf>
  </ThreadListPrimitive.LoadMore>
</AuiIf>
```

Use `ThreadListPrimitive.Items archived` for the archived view and the same `LoadMore` source. Keep the empty archived state hidden while `hasMore` is true because a later page can still contain archived items.

- [ ] **Step 4: Remove the old pagination module and fix delete copy**

Delete the two pagination files only after verifying no import remains. Change the dialog strings to the exact text asserted in Step 1. Do not change runtime delete behavior; `getItem(target.id).delete()` now reaches the Agent Server adapter.

- [ ] **Step 5: Run list, archived, action and metadata tests**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- ThreadList.test.tsx ArchivedThreadsView.test.tsx threadActionDialogs.test.tsx useThreadActions.test.tsx threadCatalogMetadata.test.ts
```

Expected: PASS with no import of `threadListPagination`.

- [ ] **Step 6: Commit catalog UI convergence**

```powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/components/assistant-ui/thread-list.tsx apps/desktop-host/src/settings/ArchivedThreadsView.tsx apps/desktop-host/src/components/assistant-ui/thread-action-dialogs.tsx apps/desktop-host/src/test/ThreadList.test.tsx apps/desktop-host/src/test/ArchivedThreadsView.test.tsx apps/desktop-host/src/test/threadActionDialogs.test.tsx apps/desktop-host/src/assistant/threadListPagination.ts apps/desktop-host/src/test/threadListPagination.test.ts
git commit -m "refactor: use assistant-ui thread catalog pagination"
```

## Task 7: Lock direct Agent Server operations to the stream thread ID

**Files:**

- Modify: `apps/desktop-host/src/test/ApprovalRuntimeProvider.test.tsx`
- Modify: the existing test for `apps/desktop-host/src/assistant/interrupts/useResolvedLangGraphInterrupts.ts`
- Inspect only unless a test fails: `apps/desktop-host/src/assistant/approval/ApprovalRuntimeProvider.tsx`
- Inspect only unless a test fails: `apps/desktop-host/src/assistant/interrupts/useResolvedLangGraphInterrupts.ts`
- Inspect only: `apps/desktop-host/src/assistant/interrupts/LangGraphRunConfigProvider.tsx`
- Inspect only: `apps/desktop-host/src/assistant/ThreadModelSelector.tsx`
- Inspect only: `apps/desktop-host/src/tools/ComposerToolBar.tsx`

**Interfaces:**

- Consumes: `useLangChainStream().threadId` for direct `threads.getState()` and `threads.updateState()` requests.
- Produces: regression tests proving no direct backend call receives an assistant-ui local ID.

- [ ] **Step 1: Add the backend-ID regression cases**

Test both providers with `threads.mainThreadId = "__LOCALID_1"` and `stream.threadId = undefined`; assert no Agent Server `getState` or `updateState` call occurs. Then set `stream.threadId = "server-thread-1"` and assert only that ID is used:

```ts
expect(client.threads.getState).not.toHaveBeenCalledWith("__LOCALID_1");
expect(client.threads.updateState).not.toHaveBeenCalledWith(
  "__LOCALID_1",
  expect.anything(),
);
expect(client.threads.getState).toHaveBeenCalledWith("server-thread-1");
```

- [ ] **Step 2: Run the focused tests**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- ApprovalRuntimeProvider.test.tsx useResolvedLangGraphInterrupts.test.tsx
```

Expected: PASS with current code. If a test fails, make the smallest change so the direct request reads `useLangChainStream().threadId` and returns early when it is absent.

- [ ] **Step 3: Preserve legitimate local UI item IDs**

Do not replace every `state.threads.mainThreadId`. `ThreadModelSelector`, `ComposerToolBar`, and `LangGraphRunConfigProvider` use assistant-ui item/runtime keys locally and do not send them to Agent Server. The audit boundary is direct SDK/API requests, not all frontend indexing.

- [ ] **Step 4: Commit the backend identity contract tests**

```powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/test/ApprovalRuntimeProvider.test.tsx apps/desktop-host/src/test/useResolvedLangGraphInterrupts.test.tsx
git commit -m "test: lock Agent Server calls to stream thread identity"
```

## Task 8: Run full verification and update authoritative docs

**Files:**

- Modify after verification: `docs/adr/0001-official-assistant-ui-langchain-agent-server-stack.md`
- Modify after verification: `docs/architecture/windows-desktop-agent-core-loop.md`
- Modify after verification: `docs/DEVELOPMENT_TESTING.md`
- Update generated graph: `graphify-out/`

**Interfaces:**

- Consumes: the completed implementation and actual command results.
- Produces: truthful architecture/development docs and an up-to-date code graph.

- [ ] **Step 1: Run focused identity and catalog verification**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- threadCatalogMetadata.test.ts agentServerThreadListAdapter.test.ts RuntimeProvider.test.tsx reactLangChainDefaultLifecycle.test.tsx ThreadList.test.tsx ArchivedThreadsView.test.tsx threadActionDialogs.test.tsx ApprovalRuntimeProvider.test.tsx useResolvedLangGraphInterrupts.test.tsx
```

Expected: PASS.

- [ ] **Step 2: Run the complete Desktop Host suite and build**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
```

Expected: both commands exit 0.

- [ ] **Step 3: Optionally run a model-free local Agent Server CRUD smoke**

Only run this if the local Agent Server is available. Create a thread with a unique test metadata marker, then search/get/update/delete it in `finally`. Do not start a run and do not touch user threads. If the service is unavailable, record the exact blocker instead of claiming success.

- [ ] **Step 4: Update formal docs with observed status**

Record:

- `useStreamRuntime({ unstable_threadListAdapter })` as the implemented composition.
- Agent Server as the directory/message/checkpoint fact source.
- react-langchain as single selected-thread runtime.
- first-send initialize/bind/send order.
- `ThreadHistoryAdapter` and time travel as not implemented.
- the exact commands actually run and their results.

- [ ] **Step 5: Update graph and run repository checks**

```powershell
cd D:\AI\Opendesign
graphify update .
git diff --check
git status --short
```

Expected: graph update succeeds, `git diff --check` prints no errors, and status contains only intended files plus preserved pre-existing user changes.

- [ ] **Step 6: Commit documentation and graph updates**

```powershell
cd D:\AI\Opendesign
git add docs/adr/0001-official-assistant-ui-langchain-agent-server-stack.md docs/architecture/windows-desktop-agent-core-loop.md docs/DEVELOPMENT_TESTING.md graphify-out
git commit -m "docs: record Agent Server thread catalog lifecycle"
```

## Completion Checklist

- [ ] `useStreamRuntime()` receives exactly one stable `unstable_threadListAdapter`.
- [ ] No production code creates an outer `useRemoteThreadListRuntime()` or History Adapter.
- [ ] Startup and New do not create Agent Server threads.
- [ ] First Enter/button creates one thread and starts one run on the same ID.
- [ ] Initialize failure preserves composer content and can be retried.
- [ ] Historical selection restores Agent Server messages and continuation does not create a thread.
- [ ] list/fetch/rename/custom/archive/unarchive/delete/generateTitle follow the adapter contract.
- [ ] Permanent-delete copy matches actual Agent Server deletion.
- [ ] Pagination uses `nextCursor` and `ThreadListPrimitive.LoadMore` with no second visible-count store.
- [ ] Direct Agent Server operations never receive `__LOCALID_*`.
- [ ] Focused tests, full `npm test`, `npm run build`, `graphify update .`, and `git diff --check` pass or have an explicitly recorded external blocker.
