# Composer Single-Row Controls Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Place attachment, RFEM, model selection, and send/cancel controls on one Composer action row in the order `[+] [RFEM] ... [model] [send/cancel]`.

**Architecture:** Keep model state ownership in `ThreadModelSelector`, but pass its rendered node into the assistant-ui `Thread` as a Composer slot instead of rendering it in a separate page header. Extend the existing Composer action row with explicit start and end groups so the RFEM toolbar remains next to attachment while the model selector remains next to send/cancel.

**Tech Stack:** React, TypeScript, assistant-ui 0.14, Tailwind CSS 4, Vitest, Testing Library.

---

### Task 1: Move the model selector from the header into the Composer slot

**Files:**
- Modify: `apps/desktop-host/src/test/ThreadView.test.tsx`
- Modify: `apps/desktop-host/src/assistant/ThreadView.tsx`
- Modify: `apps/desktop-host/src/components/assistant-ui/thread.tsx`

- [x] **Step 1: Write the failing ThreadView test**

Change the mocked `Thread` to render `composerModelSelector`, then assert the model selector is inside the assistant-ui thread and no `header` remains:

```tsx
vi.mock("@/components/assistant-ui/thread", () => ({
  Thread: ({ composerModelSelector }: { composerModelSelector?: React.ReactNode }) => (
    <div aria-label="assistant-ui thread">{composerModelSelector}</div>
  ),
}));

expect(within(screen.getByLabelText("assistant-ui thread")).getByLabelText("模型选择"))
  .toBeInTheDocument();
expect(document.querySelector("header")).not.toBeInTheDocument();
```

- [x] **Step 2: Run the test and verify RED**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- ThreadView
```

Expected: FAIL because `ThreadView` still renders `ThreadModelSelector` in a header and does not pass `composerModelSelector` to `Thread`.

- [x] **Step 3: Add and forward the Composer model-selector slot**

Add `composerModelSelector?: ReactNode` to `ThreadProps`, forward it through `ThreadRoot`, and pass it to `Composer`. Change `ThreadView` to:

```tsx
<div className="flex h-full min-h-0 flex-col">
  <DeepAgentApprovalPanel />
  <div className="min-h-0 flex-1">
    <Thread
      composerToolbar={composerToolbar}
      composerModelSelector={<ThreadModelSelector />}
    />
  </div>
</div>
```

- [x] **Step 4: Run the test and verify GREEN**

Run `npm test -- ThreadView` and expect all ThreadView tests to pass.

### Task 2: Put both slots into the existing action row in the required order

**Files:**
- Create: `apps/desktop-host/src/test/ComposerActionRow.test.tsx`
- Modify: `apps/desktop-host/src/components/assistant-ui/thread.tsx`

- [x] **Step 1: Write the failing action-row layout test**

Export a wished-for `ComposerActionRow` API and test that start and end controls share one row while preserving order:

```tsx
render(
  <ComposerActionRow
    start={<><button>附件</button><button>RFEM</button></>}
    end={<><button>模型</button><button>发送</button></>}
  />,
);

const row = document.querySelector('[data-slot="aui_composer-action-row"]');
expect(within(row).getAllByRole("button").map((button) => button.textContent))
  .toEqual(["附件", "RFEM", "模型", "发送"]);
expect(screen.getByText("RFEM").closest('[data-slot="aui_composer-action-start"]'))
  .toBeInTheDocument();
expect(screen.getByText("模型").closest('[data-slot="aui_composer-action-end"]'))
  .toBeInTheDocument();
```

- [x] **Step 2: Run the test and verify RED**

Run `npm test -- ComposerActionRow` and expect failure because `ComposerActionRow` is not exported yet.

- [x] **Step 3: Implement the row and integrate existing controls**

Implement the presentational row:

```tsx
export const ComposerActionRow: FC<{
  start: ReactNode;
  end: ReactNode;
}> = ({ start, end }) => (
  <div data-slot="aui_composer-action-row" className="aui-composer-action-wrapper relative flex min-w-0 items-center justify-between gap-2">
    <div data-slot="aui_composer-action-start" className="flex min-w-0 items-center gap-1.5">
      {start}
    </div>
    <div data-slot="aui_composer-action-end" className="flex min-w-0 items-center gap-1.5">
      {end}
    </div>
  </div>
);
```

Update `ComposerAction` so `start` contains `<ComposerAddAttachment />` followed by `toolbar`, while `end` contains `modelSelector`, dictation, and send/cancel. Remove the old `{toolbar}` sibling after `<ComposerAction />`.

- [x] **Step 4: Run focused tests and verify GREEN**

Run:

```powershell
npm test -- ComposerActionRow ThreadView
```

Expected: all focused tests pass.

### Task 3: Adapt RFEM and model triggers to compact inline controls

**Files:**
- Modify: `apps/desktop-host/src/test/ComposerMcpToolbar.test.tsx`
- Modify: `apps/desktop-host/src/test/ThreadModelSelector.test.tsx`
- Modify: `apps/desktop-host/src/mcp/ComposerMcpToolbar.tsx`
- Modify: `apps/desktop-host/src/assistant/ThreadModelSelector.tsx`

- [x] **Step 1: Write failing compact-layout assertions**

Assert the RFEM root exposes `data-slot="composer-mcp-toolbar"` without `border-t`, and update the model-selector mock to capture `size`; expect `variant="ghost"` and `size="sm"`.

- [x] **Step 2: Run the focused tests and verify RED**

Run `npm test -- ComposerMcpToolbar ThreadModelSelector` and expect the new layout assertions to fail against the current lower-row/outlined styling.

- [x] **Step 3: Apply minimal inline styling**

Change the RFEM root classes from a full-width bordered lower row to `flex min-h-7 min-w-0 items-center gap-2`. Render `ThreadModelSelector` with `variant="ghost"`, `size="sm"`, and a bounded width class so its label truncates before displacing send/cancel.

- [x] **Step 4: Run focused tests and verify GREEN**

Run `npm test -- ComposerMcpToolbar ThreadModelSelector` and expect all tests to pass.

### Task 4: Verify the desktop frontend

**Files:**
- Modify only if verification exposes a defect in the scoped layout.

- [x] **Step 1: Run the full frontend test suite**

Run `npm test` from `apps/desktop-host` and expect all tests to pass without warnings or unhandled errors.

- [x] **Step 2: Run the production build**

Run `npm run build` from `apps/desktop-host` and expect TypeScript and Vite to complete successfully.

- [x] **Step 3: Inspect the final diff**

Run `git diff --check` and `git status --short`. Confirm only the plan, scoped React files, and scoped tests changed.
