# Desktop Host assistant-ui LangChain Task Foundation Implementation Plan

> **For agentic workers:** Execute this plan inline, task-by-task, with checkbox tracking. The user explicitly forbids subagents; do not dispatch any. The current worktree is dirty, so never stage, reset, or commit unrelated changes.

**Goal:** Build the first runnable Desktop Host frontend slice: a manually configured React/shadcn/ui application that displays and manages all local Agent Server threads without Assistant Cloud, and connects the selected task to `useStreamRuntime()`.

**Architecture:** `TaskRuntimeProvider` creates exactly one `useStreamRuntime()` and passes it a stable `RemoteThreadListAdapter`. The adapter owns only Agent Server thread metadata and CRUD through one `@langchain/langgraph-sdk` Client; `@langchain/react` remains responsible for the selected thread's graph state, stream, run, checkpoint, and resume. The UI calls the product concept “任务”, while its canonical identifier remains the Agent Server `thread_id`.

**Tech Stack:** React 19.2.7, TypeScript 6.0.3 strict mode, Vite 8.0.16, Tailwind CSS 4.3.1, shadcn/ui Base UI, assistant-ui 0.14.23, `@assistant-ui/react-langchain` 0.0.17, `@langchain/react` 1.0.26, `@langchain/langgraph-sdk` 1.9.25, Streamdown 2.5.0, Vitest 4.1.9, Testing Library, MSW, and Playwright.

## Global Constraints

- Work only in `apps/desktop-host/src/` and the explicitly listed Desktop Host configuration/test/documentation files. `apps/desktop-host/Legacy-src/` is not an import source, implementation reference, or compatibility target.
- Do not import, instantiate, configure, or pass `AssistantCloud`; do not add a front-end message database, `ThreadHistoryAdapter`, `ExternalStoreThreadListAdapter`, custom agent runtime, or a second `useStreamRuntime()`.
- Use direct `useStreamRuntime({ unstable_threadListAdapter })`. Do not add an outer `useRemoteThreadListRuntime()` for this project.
- `remoteId === externalId === Agent Server thread_id`; transient assistant-ui local IDs never cross the Agent Server or Tauri boundary.
- `client.threads.search()` lists all local Agent Server threads. Do not pass `graphId`: the installed SDK search method has no `graphId` parameter.
- Archive patches task metadata and preserves checkpoints. Permanent delete needs explicit UI confirmation and calls `client.threads.delete()`.
- Tauri owns only MCP process lifecycle. Desktop React code must not execute tools, start MCP processes, manage Agent state machines, or synthesize tool schemas.
- Use `import.meta.env.VITE_*` only through `src/config/env.ts`; no `process.env` in browser code.
- Keep TypeScript strict; no `any`, unchecked type assertions, `dangerouslySetInnerHTML`, react-markdown, CSS-in-JS, or global store for assistant-ui/server state.
- Unit and integration tests live only in the nearest co-located `__tests__/` directory; `src/testing/` contains reusable setup, fixtures, mocks, and render helpers, while E2E remains in `tests/e2e/`.
- New production behavior follows red → green → refactor. A test must be observed failing for the intended missing behavior before production code is written.
- At every task boundary, inspect only the files listed by that task with `git diff -- <paths>`; do not stage or commit in this already-dirty worktree.

---

## Locked File Structure

```text
apps/desktop-host/
├── .env.example
├── .prettierignore
├── .storybook/
│   ├── main.ts
│   └── preview.ts
├── eslint.config.js
├── playwright.config.ts
├── prettier.config.json
├── components.json
├── package.json
├── tsconfig.json
├── vite.config.ts
├── src/
│   ├── app/
│   │   ├── app.tsx
│   │   ├── providers/app-providers.tsx
│   │   └── __tests__/app.test.tsx
│   ├── components/
│   │   ├── assistant-ui/
│   │   │   ├── streamdown-text.tsx
│   │   │   ├── thread-list.tsx
│   │   │   ├── thread-list.stories.tsx
│   │   │   ├── thread.tsx
│   │   │   ├── thread.stories.tsx
│   │   │   └── __tests__/
│   │   │       ├── thread-list.test.tsx
│   │   │       └── thread.test.tsx
│   │   └── ui/                         # shadcn-managed source files actually used
│   ├── config/
│   │   ├── env.ts
│   │   └── __tests__/env.test.ts
│   ├── features/tasks/
│   │   ├── api/
│   │   │   ├── agent-server-client.ts
│   │   │   ├── agent-server-thread-list-adapter.ts
│   │   │   └── task-thread-metadata.ts
│   │   ├── components/
│   │   │   ├── task-runtime-provider.tsx
│   │   │   ├── task-sidebar.tsx
│   │   │   └── task-workspace.tsx
│   │   ├── __tests__/
│   │   │   ├── agent-server-thread-list-adapter.test.ts
│   │   │   ├── task-runtime-provider.test.tsx
│   │   │   ├── task-thread-metadata.test.ts
│   │   │   └── task-workspace.test.tsx
│   │   └── types/task-thread.ts
│   ├── lib/utils.ts
│   ├── testing/
│   │   ├── render-with-runtime.tsx
│   │   └── setup.ts
│   ├── index.css
│   └── main.tsx
└── tests/e2e/task-catalog.spec.ts
```

`components/ui/` is generated only for the shadcn primitives actually rendered by the task UI: `button`, `dialog`, `dropdown-menu`, `input`, `scroll-area`, `separator`, `sheet`, `tooltip`, and `textarea`. No empty shared folders are created. Future MCP, settings, model, and plugin features stay outside this plan.

## Shared Interfaces Established by This Plan

```ts
// src/config/env.ts
export type AppConfig = {
  readonly langGraphApiUrl: string;
  readonly langGraphAssistantId: string;
};
export class AppConfigError extends Error {}
export function readAppConfig(env: Record<string, string | undefined>): AppConfig;

// src/features/tasks/types/task-thread.ts
export type OpenDesignTaskMetadata = {
  readonly opendesign_title?: string;
  readonly opendesign_archived?: boolean;
};

// src/features/tasks/api/agent-server-thread-list-adapter.ts
export function createAgentServerThreadListAdapter(
  threads: AgentServerThreads,
  options?: { readonly pageSize?: number },
): RemoteThreadListAdapter;

// src/features/tasks/api/agent-server-client.ts
export type AgentServerThreads = Pick<
  Client["threads"],
  "create" | "delete" | "get" | "search" | "update"
>;
export function createAgentServerClient(apiUrl: string): Client;
```

### Task 1: Establish the manual React, shadcn, and quality baseline

**Files:**

- Create: `apps/desktop-host/.env.example`
- Create: `apps/desktop-host/.prettierignore`
- Create: `apps/desktop-host/.storybook/main.ts`
- Create: `apps/desktop-host/.storybook/preview.ts`
- Create: `apps/desktop-host/eslint.config.js`
- Create: `apps/desktop-host/prettier.config.json`
- Create: `apps/desktop-host/src/app/__tests__/app.test.tsx`
- Create: `apps/desktop-host/src/app/app.tsx`
- Create: `apps/desktop-host/src/app/providers/app-providers.tsx`
- Create: `apps/desktop-host/src/index.css`
- Create: `apps/desktop-host/src/lib/utils.ts`
- Create: `apps/desktop-host/src/main.tsx`
- Create: `apps/desktop-host/src/testing/setup.ts`
- Modify: `apps/desktop-host/package.json`
- Modify: `apps/desktop-host/package-lock.json`
- Modify: `apps/desktop-host/components.json`
- Modify: `apps/desktop-host/tsconfig.json`
- Modify: `apps/desktop-host/vite.config.ts`
- Modify: `apps/desktop-host/index.html`

**Consumes:** The fixed stack and no-Cloud constraints above.

**Produces:** A strict, format-checked Vite shell; `cn()`; Tailwind design tokens; the assistant-ui registry; a stable test setup; and commands used by all remaining tasks.

- [ ] **Step 1: Add the intentionally failing application smoke test.**

  Create `src/app/__tests__/app.test.tsx` before `app.tsx`. It must assert an observable shell, not implementation details:

  ```tsx
  import { render, screen } from "@testing-library/react";
  import { App } from "@/app/app";

  test("renders the task workspace landmark", () => {
    render(<App />);
    expect(screen.getByRole("main", { name: "工程任务" })).toBeInTheDocument();
  });
  ```

- [ ] **Step 2: Run the smoke test and observe the expected missing-module failure.**

  Run: `npm test -- src/app/__tests__/app.test.tsx`  
  Expected: FAIL because `@/app/app` does not exist. Do not create production code before this failure is observed.

- [ ] **Step 3: Install the quality and test dependencies, then pin integration surfaces.**

  Run:

  ```powershell
  npm install -D eslint @eslint/js typescript-eslint eslint-plugin-import eslint-plugin-react-hooks eslint-plugin-react-refresh eslint-config-prettier prettier msw @playwright/test storybook @storybook/react-vite
  ```

  Replace the `latest` ranges for `react`, `react-dom`, `@types/react`, `@types/react-dom`, `vite`, `vitest`, `typescript`, `@vitejs/plugin-react`, `@tauri-apps/api`, and `@tauri-apps/cli` with the versions actually resolved into `package-lock.json`. Keep these already-tested integration versions exact: `@assistant-ui/react@0.14.23`, `@assistant-ui/react-langchain@0.0.17`, `@assistant-ui/react-streamdown@0.3.5`, `@langchain/react@1.0.26`, and `@langchain/langgraph-sdk@1.9.25`.

  Add these scripts:

  ```json
  {
    "lint": "eslint .",
    "format": "prettier --write .",
    "format:check": "prettier --check .",
    "typecheck": "tsc --noEmit",
    "test": "vitest run",
    "test:watch": "vitest",
    "test:e2e": "playwright test",
    "storybook": "storybook dev -p 6006",
    "build-storybook": "storybook build",
    "build": "npm run typecheck && vite build"
  }
  ```

- [ ] **Step 4: Configure formatting, linting, aliases, and test setup.**

  Use a flat ESLint config with `@eslint/js`, `typescript-eslint`, React Hooks, React Refresh, `eslint-plugin-import`, and `eslint-config-prettier`. Enforce `@typescript-eslint/no-explicit-any`, `import/no-cycle`, `import/no-restricted-paths`, and `import/no-relative-parent-imports`. Define restricted zones so `src/app` cannot be imported by `src/features`, shared directories cannot import `src/app` or `src/features`, and a feature cannot import a different feature.

  Configure Prettier for semicolons, double quotes, 80-character prose wrapping only, and ignored paths `node_modules`, `dist`, `src-tauri/target`, `.playwright-cli`, and `graphify-out`.

  Change Vitest setup from the deleted `src/test/setup.ts` to `src/testing/setup.ts`; configure `@testing-library/jest-dom/vitest` there. Keep the `@/*` alias identical in Vite, TypeScript, and tests. Remove the old `src/test` exclusion from `tsconfig.json` so tests are typechecked.

  Configure Storybook with the `@storybook/react-vite` framework, `../src/**/*.stories.@(ts|tsx)` as stories, the same `@` alias, and the Tailwind CSS import through `preview.ts`. Task 4 adds each story's local-runtime decorator. Storybook is for isolated inspection of project-maintained shared assistant-ui components, not a second application runtime.

- [ ] **Step 5: Write the minimal shell and styling implementation.**

  Add `cn()` in `src/lib/utils.ts`:

  ```ts
  import { clsx, type ClassValue } from "clsx";
  import { twMerge } from "tailwind-merge";

  export function cn(...inputs: ClassValue[]) {
    return twMerge(clsx(inputs));
  }
  ```

  `App` must render a semantic main shell and no direct environment access:

  ```tsx
  export function App() {
    return <main aria-label="工程任务" className="h-dvh bg-background text-foreground" />;
  }
  ```

  `main.tsx` imports font faces, `streamdown/styles.css`, `index.css`, and renders `<App />` under `<StrictMode>`. `index.css` imports Tailwind, defines shadcn Base UI color/radius tokens, and includes:

  ```css
  @source "../node_modules/streamdown/dist/*.js";
  @source "../node_modules/@streamdown/code/dist/*.js";
  @source "../node_modules/@streamdown/math/dist/*.js";
  @source "../node_modules/@streamdown/mermaid/dist/*.js";
  @source "../node_modules/@streamdown/cjk/dist/*.js";
  ```

  In `components.json`, retain `style: "base-nova"` and add:

  ```json
  "registries": {
    "@assistant-ui": "https://r.assistant-ui.com/styles/{style}/{name}.json"
  }
  ```

  `.env.example` contains exactly:

  ```dotenv
  VITE_LANGGRAPH_API_URL=http://127.0.0.1:2024
  VITE_LANGGRAPH_ASSISTANT_ID=agent
  ```

- [ ] **Step 6: Install the local shadcn source primitives.**

  Run from `apps/desktop-host`:

  ```powershell
  npx shadcn@latest add button dialog dropdown-menu input scroll-area separator sheet tooltip textarea
  ```

  Accept only files written under `src/components/ui/`; inspect every generated file before retaining it. Do not run `assistant-ui init`, do not install `@assistant-ui/styles`, and do not install `@assistant-ui/react-ui`.

- [ ] **Step 7: Verify the green baseline.**

  Run:

  ```powershell
  npm run format:check
  npm run lint
  npm run typecheck
  npm test -- src/app/__tests__/app.test.tsx
  npm run build
  ```

  Expected: all commands pass. Inspect `git diff --` only for the files listed in this task.

### Task 2: Validate and centralize Agent Server configuration

**Files:**

- Create: `apps/desktop-host/src/config/__tests__/env.test.ts`
- Create: `apps/desktop-host/src/config/env.ts`
- Modify: `apps/desktop-host/src/app/app.tsx`

**Consumes:** Task 1 aliases and testing setup.

**Produces:** `readAppConfig()` and an observable configuration-error state. Later tasks consume the returned `AppConfig`, never raw browser environment variables.

- [ ] **Step 1: Write failing configuration tests.**

  ```ts
  import { AppConfigError, readAppConfig } from "@/config/env";

  test("accepts a local Agent Server URL and agent id", () => {
    expect(
      readAppConfig({
        VITE_LANGGRAPH_API_URL: "http://127.0.0.1:2024/",
        VITE_LANGGRAPH_ASSISTANT_ID: "agent",
      }),
    ).toEqual({
      langGraphApiUrl: "http://127.0.0.1:2024",
      langGraphAssistantId: "agent",
    });
  });

  test("rejects a missing Agent Server URL", () => {
    expect(() =>
      readAppConfig({ VITE_LANGGRAPH_ASSISTANT_ID: "agent" }),
    ).toThrow(AppConfigError);
  });

  test("rejects a non-http Agent Server URL", () => {
    expect(() =>
      readAppConfig({
        VITE_LANGGRAPH_API_URL: "file:///C:/agent-server",
        VITE_LANGGRAPH_ASSISTANT_ID: "agent",
      }),
    ).toThrow("http or https");
  });
  ```

- [ ] **Step 2: Run the tests and observe the expected missing-module failure.**

  Run: `npm test -- src/config/__tests__/env.test.ts`  
  Expected: FAIL because `@/config/env` does not exist.

- [ ] **Step 3: Implement the minimal validator.**

  Implement `AppConfigError`, `readAppConfig`, and one internal `readRequiredString`. `readAppConfig` must trim both values, parse the URL with `new URL`, accept only `http:` or `https:`, remove its trailing slash, and throw messages naming the missing or invalid `VITE_*` key. Its input is `Record<string, string | undefined>` so all tests stay browser-independent.

  `App` calls `readAppConfig(import.meta.env)` once inside a try/catch. On success it renders the task workspace placeholder passed an `AppConfig`; on failure it renders an accessible alert containing only the configuration key and remediation text, never an environment dump or secret.

- [ ] **Step 4: Verify green and mutation resistance.**

  Run: `npm test -- src/config/__tests__/env.test.ts src/app/__tests__/app.test.tsx`  
  Expected: PASS. Temporarily change the validator to accept `file:` and confirm the third test fails; restore the correct code and rerun green.

### Task 3: Build the typed Agent Server thread catalog adapter by TDD

**Files:**

- Create: `apps/desktop-host/src/features/tasks/types/task-thread.ts`
- Create: `apps/desktop-host/src/features/tasks/api/agent-server-client.ts`
- Create: `apps/desktop-host/src/features/tasks/__tests__/task-thread-metadata.test.ts`
- Create: `apps/desktop-host/src/features/tasks/api/task-thread-metadata.ts`
- Create: `apps/desktop-host/src/features/tasks/__tests__/agent-server-thread-list-adapter.test.ts`
- Create: `apps/desktop-host/src/features/tasks/api/agent-server-thread-list-adapter.ts`

**Consumes:** `AppConfig.langGraphApiUrl`, `Client` from the pinned LangGraph SDK, `RemoteThreadListAdapter`, `ThreadMessage`, and `createAssistantStream`.

**Produces:** A stable adapter factory and the sole Agent Server client boundary. `TaskRuntimeProvider` consumes `createAgentServerClient()` and `createAgentServerThreadListAdapter()` in Task 5.

- [ ] **Step 1: Write metadata mapping tests first.**

  Use literal SDK-shaped fixtures, including every real `Thread` field used by production. The tests must prove that a legacy thread without OpenDesign metadata is regular, that an archived metadata flag becomes `archived`, and that invalid timestamps become `undefined` rather than an invalid `Date`:

  ```ts
  const legacyThread = {
    thread_id: "thread-1",
    created_at: "2026-08-04T00:00:00Z",
    updated_at: "2026-08-04T01:02:03Z",
    state_updated_at: "2026-08-04T01:02:03Z",
    metadata: { owner: "local" },
    status: "idle",
    values: {},
    interrupts: {},
  };

  expect(toRemoteTaskThread(legacyThread)).toMatchObject({
    status: "regular",
    remoteId: "thread-1",
    externalId: "thread-1",
    title: undefined,
  });
  ```

- [ ] **Step 2: Observe the metadata test fail, then implement the mapping.**

  Run: `npm test -- src/features/tasks/__tests__/task-thread-metadata.test.ts`  
  Expected: FAIL because `task-thread-metadata.ts` does not exist.

  Implement `OpenDesignTaskMetadata`, `readOpenDesignTaskMetadata`, `toRemoteTaskThread`, `toTaskMetadataPatch`, and `titleFromMessages`. `toRemoteTaskThread` maps `thread_id` to both IDs; maps only `metadata.opendesign_archived === true` to `archived`; reads only a string `opendesign_title`; and uses a valid `state_updated_at` then `updated_at` for `lastMessageAt`.

  `titleFromMessages(messages)` extracts the first non-empty `text` content part from a user message, collapses whitespace, caps at 80 Unicode code points, and falls back to `"新任务"`. It never starts a model run.

- [ ] **Step 3: Write the adapter contract tests before the adapter exists.**

  Build a narrow `AgentServerThreads` fake in the test file whose methods return complete SDK-shaped fixtures or reject with `{ status: 404 }`. Assert observable adapter results and payloads:

  ```ts
  test("lists all server threads in updated order with an opaque next cursor", async () => {
    const threads = createThreadsFake({
      searchResult: [thread("t-3"), thread("t-2"), thread("t-1")],
    });
    const adapter = createAgentServerThreadListAdapter(threads, { pageSize: 2 });

    await expect(adapter.list()).resolves.toMatchObject({
      threads: [{ remoteId: "t-3" }, { remoteId: "t-2" }],
      nextCursor: expect.any(String),
    });
  });
  ```

  Add distinct tests for `initialize`, `fetch`, `rename`, `archive`, `unarchive`, `delete` on 404, `delete` on 500, and `generateTitle`. The `delete` test must fail when a non-404 error is swallowed; the metadata mutation tests must fail when unknown metadata keys such as `{ owner: "local" }` are dropped.

- [ ] **Step 4: Run the adapter tests and observe the expected failure.**

  Run: `npm test -- src/features/tasks/__tests__/agent-server-thread-list-adapter.test.ts`  
  Expected: FAIL because `createAgentServerThreadListAdapter` does not exist.

- [ ] **Step 5: Implement the SDK client and thin adapter.**

  `createAgentServerClient(apiUrl)` returns `new Client({ apiUrl })`; it does not read env, Tauri state, or React state.

  `createAgentServerThreadListAdapter(threads, { pageSize = 25 })` implements the full current `RemoteThreadListAdapter` contract. Its exact server operations are:

  ```ts
  const rows = await threads.search({
    limit: pageSize + 1,
    offset,
    sortBy: "updated_at",
    sortOrder: "desc",
  });

  const created = await threads.create();
  const current = await threads.get(remoteId);
  await threads.update(remoteId, {
    metadata: { ...current.metadata, ...patch },
  });
  ```

  Encode a non-negative numeric `offset` with `encodeURIComponent(String(offset))`; decode `params.after` with `decodeURIComponent`, accepting only base-10 integers. The adapter requests `pageSize + 1`, returns at most `pageSize`, and returns the encoded next offset only when the extra row exists.

  `initialize()` creates exactly one server thread and returns its `thread_id` as both IDs. `fetch()` calls `get()` and maps the result. `rename()`, `archive()`, and `unarchive()` read the existing metadata then patch only `opendesign_title` or `opendesign_archived`, preserving unknown fields. `generateTitle()` calculates the deterministic title, persists it through the same patch helper, and returns `createAssistantStream((controller) => controller.appendText(title))`. `delete()` treats only an error whose object `status` is numeric `404` as success; all other errors are rethrown unchanged.

- [ ] **Step 6: Verify the adapter behavior and type boundary.**

  Run:

  ```powershell
  npm test -- src/features/tasks/__tests__/task-thread-metadata.test.ts src/features/tasks/__tests__/agent-server-thread-list-adapter.test.ts
  npm run typecheck
  ```

  Expected: PASS. Manually mutate `sortOrder` to `"asc"`, remove the metadata merge, and swallow a 500; confirm the corresponding tests fail before restoring green.

### Task 4: Add assistant-ui primitives and Streamdown-only message rendering

**Files:**

- Create: `apps/desktop-host/src/components/assistant-ui/streamdown-text.tsx`
- Create: `apps/desktop-host/src/components/assistant-ui/thread-list.tsx`
- Create: `apps/desktop-host/src/components/assistant-ui/thread-list.stories.tsx`
- Create: `apps/desktop-host/src/components/assistant-ui/thread.tsx`
- Create: `apps/desktop-host/src/components/assistant-ui/thread.stories.tsx`
- Create: `apps/desktop-host/src/components/assistant-ui/__tests__/thread.test.tsx`
- Create: `apps/desktop-host/src/components/assistant-ui/__tests__/thread-list.test.tsx`
- Modify: `apps/desktop-host/src/index.css`

**Consumes:** Task 1 shadcn primitives, `cn()`, Streamdown packages, and assistant-ui primitives.

**Produces:** Generic reusable chat/list components with no Agent Server business imports. Task 5 composes them into the tasks feature.

- [ ] **Step 1: Write component behavior tests against a real local test runtime.**

  In `src/testing/render-with-runtime.tsx`, create a test-only `AssistantRuntimeProvider` using `useLocalRuntime` and `InMemoryThreadListAdapter`. It must render its children synchronously and expose initial messages through a model adapter that never calls a network.

  Write tests that prove users can find the empty-thread composer by label, submit text with Enter, open the task list through a navigation landmark, and invoke the visible “新建任务” control. Assert roles, names, and rendered text; do not assert primitive internals or mock test IDs.

- [ ] **Step 2: Run the component tests and observe the missing-component failure.**

  Run:

  ```powershell
  npm test -- src/components/assistant-ui/__tests__/thread.test.tsx src/components/assistant-ui/__tests__/thread-list.test.tsx
  ```

  Expected: FAIL because the assistant-ui components do not exist.

- [ ] **Step 3: Implement the Streamdown text part.**

  `StreamdownText` wraps only `StreamdownTextPrimitive`:

  ```tsx
  import { StreamdownTextPrimitive } from "@assistant-ui/react-streamdown";
  import { code } from "@streamdown/code";
  import { cjk } from "@streamdown/cjk";
  import { math } from "@streamdown/math";
  import { mermaid } from "@streamdown/mermaid";

  export function StreamdownText() {
    return (
      <StreamdownTextPrimitive
        caret="block"
        plugins={{ code, cjk, math, mermaid }}
        shikiTheme={["github-light", "github-dark"]}
        security={{
          allowedLinkPrefixes: ["https://"],
          allowedImagePrefixes: ["https://"],
          allowedProtocols: ["https", "mailto"],
          allowDataImages: false,
        }}
        linkSafety={{ enabled: true, onLinkCheck: (url) => url.startsWith("https://") }}
      />
    );
  }
  ```

  Import `katex/dist/katex.min.css` once from `main.tsx`. Do not pass `allowedTags`; the default remains the raw-HTML-safe path.

- [ ] **Step 4: Implement the generic Thread and ThreadList primitives.**

  `Thread` uses `ThreadPrimitive.Root`, `Viewport`, `Messages`, `Empty`, `ScrollToBottom`, `ComposerPrimitive.Input`, `Send`, and `Cancel`. Its text branch is exactly:

  ```tsx
  <MessagePrimitive.Parts>
    {({ part }) => (part.type === "text" ? <StreamdownText /> : null)}
  </MessagePrimitive.Parts>
  ```

  Other unregistered parts return `null`, allowing assistant-ui's registered tool/data UIs to render. The composer input has `aria-label="发送任务消息"`; send and cancel have visible Chinese labels. The root receives an external `className` through `cn()`.

  `ThreadList` uses `ThreadListPrimitive.Root`, `New`, `Items`, `ThreadListItemPrimitive.Root`, `Trigger`, `Title`, `Archive`, `Unarchive`, `Delete`, and `ThreadListPrimitive.LoadMore`. It exposes its root as `nav` with `aria-label="工程任务列表"`. Each destructive delete trigger opens the project dialog component instead of deleting immediately; the dialog requires an explicit “永久删除” confirmation. Its copy says that the server task and retained state cannot be recovered.

  Add two stories with a local test-runtime decorator exported from `src/testing/render-with-runtime.tsx`: `thread.stories.tsx` renders an empty composer and a completed Markdown-rich assistant response; `thread-list.stories.tsx` renders regular plus archived list items. Their story controls expose only visual class/layout variants and do not replace the runtime with a second store.

- [ ] **Step 5: Verify components, rendering security, and styles.**

  Extend `thread.test.tsx` with a real assistant message containing `<script>alert(1)</script>` and `javascript:alert(1)` link text. Assert neither executable HTML nor an unsafe href is rendered. Then run:

  ```powershell
  npm test -- src/components/assistant-ui/__tests__/thread.test.tsx src/components/assistant-ui/__tests__/thread-list.test.tsx
  npm run lint
  npm run typecheck
  ```

  Expected: PASS. Mutate the text branch to `<p>{part.text}</p>` and confirm the Markdown rendering test fails, then restore `StreamdownText`.

### Task 5: Compose the task feature with one no-Cloud LangChain runtime

**Files:**

- Create: `apps/desktop-host/src/features/tasks/components/task-runtime-provider.tsx`
- Create: `apps/desktop-host/src/features/tasks/components/task-sidebar.tsx`
- Create: `apps/desktop-host/src/features/tasks/__tests__/task-workspace.test.tsx`
- Create: `apps/desktop-host/src/features/tasks/components/task-workspace.tsx`
- Modify: `apps/desktop-host/src/app/app.tsx`
- Modify: `apps/desktop-host/src/app/providers/app-providers.tsx`

**Consumes:** `AppConfig`, the adapter factory, generic Thread/ThreadList components, and the validated assistant-ui package versions.

**Produces:** A visible two-pane task workspace. This is the only feature that constructs the LangGraph SDK Client and the only component that calls `useStreamRuntime()`.

- [ ] **Step 1: Write the failing workspace integration test.**

  Render `TaskWorkspace` under `renderWithRuntime` and assert the task navigation and main conversation region are present side-by-side. Add a second test that renders `TaskSidebar` and asserts the user-facing label is “工程任务”, not “Thread”.

- [ ] **Step 2: Run the tests and observe the expected missing-feature failure.**

  Run: `npm test -- src/features/tasks/__tests__/task-workspace.test.tsx`  
  Expected: FAIL because `TaskWorkspace` does not exist.

- [ ] **Step 3: Implement workspace composition without server logic in UI components.**

  `TaskSidebar` renders the generic `ThreadList` in a fixed-width `aside`. `TaskWorkspace` renders:

  ```tsx
  <div className="grid h-dvh min-w-0 grid-cols-[18rem_minmax(0,1fr)]">
    <TaskSidebar />
    <section aria-label="当前工程任务" className="min-w-0">
      <Thread className="h-full" />
    </section>
  </div>
  ```

  `TaskRuntimeProvider` receives `config: AppConfig`, creates `Client` and adapter with `useMemo` keyed only by `config.langGraphApiUrl`, and directly uses:

  ```tsx
  const runtime = useStreamRuntime({
    apiUrl: config.langGraphApiUrl,
    assistantId: config.langGraphAssistantId,
    unstable_threadListAdapter: adapter,
  });
  ```

  It wraps children in one `AssistantRuntimeProvider`. It does not import `AssistantCloud`, does not pass `cloud`, and does not call `useRemoteThreadListRuntime`.

  `AppProviders` receives the validated config and wraps only `TaskRuntimeProvider`; `App` renders `TaskWorkspace` through `AppProviders` when configuration is valid.

- [ ] **Step 4: Write a narrow no-Cloud composition characterization test.**

  Use MSW only at the external HTTP boundary; keep `TaskRuntimeProvider`, adapter factory, `useStreamRuntime`, and assistant-ui runtime real. The test must mount the provider, wait for `threads.search`, and assert that the request is `POST /threads/search` and that no request targets an Assistant Cloud base URL. It must not assert calls to a mocked `useStreamRuntime` function.

- [ ] **Step 5: Verify the full workspace slice.**

  Run:

  ```powershell
  npm test -- src/features/tasks/__tests__/task-workspace.test.tsx src/app/__tests__/app.test.tsx
  npm run lint
  npm run typecheck
  npm run build
  ```

  Expected: PASS. Inspect the browser network panel in `npm run dev`: list traffic must target only `VITE_LANGGRAPH_API_URL`.

### Task 6: Verify task lifecycle and the first-send single-ID invariant

**Files:**

- Create: `apps/desktop-host/src/features/tasks/__tests__/task-runtime-provider.test.tsx`
- Modify: `apps/desktop-host/src/features/tasks/components/task-runtime-provider.tsx`
- Modify: `apps/desktop-host/src/components/assistant-ui/thread.tsx`
- Modify: `apps/desktop-host/src/components/assistant-ui/__tests__/thread.test.tsx`

**Consumes:** The working adapter, direct runtime provider, and generic composer.

**Produces:** Evidence that a new task is lazy, its first send has one canonical server ID, and a historical task continues on its existing ID. A local submit coordinator is added only if the characterization test proves the installed upstream versions require it.

- [ ] **Step 1: Build an MSW Agent Server fixture and write the red lifecycle tests.**

  The fixture stores complete `Thread` records in memory and handles `/threads/search`, `/threads`, `/threads/:id`, `GET /threads/:id/state`, `POST /threads/:id/commands`, and `POST /threads/:id/stream/events`, which are the installed v2 transport's thread-scoped hydration, command, and SSE endpoints. It records `createdThreadIds` and `runThreadIds` without asserting on mock call counts alone; assertions observe the visible message and the fixture's persisted records.

  Write these independent tests:

  1. Mounting and pressing “新建任务” leave `createdThreadIds` empty.
  2. First composer submission produces one persisted thread and one run whose ID equals the selected task's `externalId`.
  3. Pressing Enter and clicking send concurrently produce one thread and one run.
  4. Opening a pre-existing thread and sending a message adds a run for that existing ID and never creates another thread.
  5. A failed create leaves the composer text visible and creates no run; retry creates one thread and one run.

- [ ] **Step 2: Run the lifecycle suite and observe its first intended failure.**

  Run: `npm test -- src/features/tasks/__tests__/task-runtime-provider.test.tsx`  
  Expected: FAIL because the fixture route or the first-send ordering behavior is not yet implemented. Do not introduce a submit coordinator until the failure demonstrates a real ordering problem.

- [ ] **Step 3: Characterize the installed direct runtime before changing production behavior.**

  Run the first-send test with the direct `useStreamRuntime({ unstable_threadListAdapter })` provider unchanged. Record whether it passes with exactly one created thread and one run. If it passes, retain no coordinator and mark this behavior as the package-version characterization.

- [ ] **Step 4: Implement a local coordinator only when Step 3 fails.**

  Put the coordinator inside the composer submit boundary in `thread.tsx`. It must:

  ```ts
  const initialized = await aui.threadListItem().initialize();
  // Wait only for the reactive externalId === initialized.externalId condition.
  // Then invoke the original submit once.
  ```

  Store one in-flight `Promise` in a ref so Enter and button submission share it. On rejection, preserve input and expose an `role="alert"` retry message. It must not generate a UUID, poll, sleep, persist the ID, call Threads/Run endpoints itself, or replace `useStreamRuntime`.

- [ ] **Step 5: Verify green and guard against the historical race.**

  Run:

  ```powershell
  npm test -- src/features/tasks/__tests__/task-runtime-provider.test.tsx src/components/assistant-ui/__tests__/thread.test.tsx
  npm run typecheck
  ```

  Expected: PASS. Temporarily alter the coordinator to call the original submit before initialization and confirm the single-ID test fails; restore the correct ordering.

### Task 7: Add browser-level coverage, documentation, and release verification

**Files:**

- Create: `apps/desktop-host/playwright.config.ts`
- Create: `apps/desktop-host/tests/e2e/task-catalog.spec.ts`
- Modify: `docs/current-architecture.md`
- Modify: `apps/desktop-host/CONTEXT.md`
- Modify: `docs/DEVELOPMENT_TESTING.md`

**Consumes:** The completed runnable task workspace and its verified Vitest/MSW behavior.

**Produces:** One critical browser flow, accurate architecture status, and a reproducible verification record.

- [ ] **Step 1: Write the browser test before its app-specific selectors exist.**

  Configure Playwright to start `npm run dev` on port 1420 and read `E2E_AGENT_SERVER_URL`. The test must skip with the explicit reason `E2E_AGENT_SERVER_URL is not configured` when the variable is absent; it must never silently target Assistant Cloud.

  With a configured local Agent Server fixture, assert this flow by role/name: load task list → select a known task → submit a message → archive it → open archived tasks → restore it → open delete dialog → cancel → reopen delete dialog → confirm permanent deletion. The final assertion observes that the task no longer appears after a reload.

- [ ] **Step 2: Run the browser test once without the variable and observe the explicit skip.**

  Run: `npm run test:e2e`  
  Expected: one skipped test naming the missing `E2E_AGENT_SERVER_URL`, no Cloud request, and no false success claim.

- [ ] **Step 3: Run it against the local Agent Server fixture and make it green.**

  Set `E2E_AGENT_SERVER_URL` to the fixture's local URL, then run `npm run test:e2e`. Expected: PASS; capture only the command and outcome in `docs/DEVELOPMENT_TESTING.md`.

- [ ] **Step 4: Update formal documentation only with verified facts.**

  In `docs/current-architecture.md` and `apps/desktop-host/CONTEXT.md`, state that Desktop Host uses no Assistant Cloud; all task directory records come from `Client.threads`; messages/runs/checkpoints stay in Agent Server; and archive/delete semantics follow `opendesign_archived`/`threads.delete`. Mark model selection, MCP management, plugins, settings, todos/subagents, and full HITL panels as not implemented by this task.

  In `docs/DEVELOPMENT_TESTING.md`, list the exact commands actually run from this plan and record an E2E skip as a skip, not a pass.

- [ ] **Step 5: Execute the final verification gate.**

  Run from `apps/desktop-host`:

  ```powershell
  npm run format:check
  npm run lint
  npm run typecheck
  npm test
  npm run build
  npm run test:e2e
  ```

  Run from `apps/desktop-host/src-tauri`:

  ```powershell
  cargo check
  ```

  Expected: formatting, lint, types, unit/integration tests, build, and Cargo check pass. E2E either passes against its explicitly configured local fixture or remains explicitly skipped for its documented missing prerequisite.

## Self-Review

### Spec coverage

| Spec requirement | Plan task |
| --- | --- |
| Fresh `src`, manual React/shadcn setup, strict tooling | Task 1 |
| Validated Vite Agent Server endpoint | Task 2 |
| All existing Agent Server threads, metadata CRUD, pagination | Task 3 |
| Streamdown-only streaming Markdown and accessible primitives | Task 4 |
| One direct no-Cloud `useStreamRuntime` | Task 5 |
| New-task single ID, history continuation, create failure retry | Task 6 |
| Archive/delete UI, E2E, formal docs, real verification | Task 7 |

No requirement is assigned to an unplanned feature. MCP lifecycle, model selection, plugins, settings, todos/subagents, and full HITL are explicitly excluded rather than silently deferred into this implementation.

### Placeholder scan

The plan has no unassigned placeholder work. The only conditional branch is Task 6's submit coordinator: it has a prewritten characterization test, a clear pass/no-change branch, and exact constraints for the failure branch. This prevents adding a historical workaround without evidence.

### Interface consistency

`AppConfig` flows from Task 2 to Task 5; `AgentServerThreads` flows from Task 3 into the adapter factory; and the adapter is consumed only by the Task 5 direct `useStreamRuntime` call. All task identity operations use `RemoteThreadListAdapter` IDs mapped from one Agent Server `thread_id`.

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-08-04-desktop-host-assistant-ui-langchain-task-foundation.md`.

The user has prohibited subagents. If execution is authorized, use inline execution in this session, apply Tasks 1–7 in order, and stop at each failing-test, external-service, or verification gate rather than bypassing it.
