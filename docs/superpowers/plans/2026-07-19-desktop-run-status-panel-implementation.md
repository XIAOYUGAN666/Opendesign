# Desktop Run Status Panel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. This conversation explicitly forbids subagents, so do not use `superpowers:subagent-driven-development`, `spawn_agent`, or any other delegation path.

**Goal:** Add a Claude Cowork-style, push-layout right run-status panel whose first collapsible module renders the official Deep Agents `todos` state as Progress.

**Architecture:** `AssistantShell` owns renderer-only panel visibility, the `ResizeObserver` edge transition, and the chat main-page toggle; `RunStatusPanel` owns width animation, focus return, scroll, and hidden semantics; `RunStatusSection` owns the Base UI collapsible card; `DeepAgentProgressSection` directly projects `useLangChainState("todos", [])` plus assistant-ui thread/run state. `WindowTitleBar` remains responsible only for navigation, the left sidebar, and Windows controls. LangGraph remains the sole Todo fact source, and no Agent Server, Tauri, MCP, runtime protocol, or custom frontend Agent store is added.

**Tech Stack:** React 19, TypeScript, Tailwind CSS 4, assistant-ui `0.14.x`, `@assistant-ui/react-langchain`, Base UI Collapsible `1.6.x`, Lucide React, Vitest, Testing Library.

> **2026-07-19 implementation amendment (approved):** The status-panel toggle is rendered at the upper-right of the chat main page's Thread area, not in `WindowTitleBar`. It stays owned by `AssistantShell` and moves with the Thread's right edge as the push-layout panel opens and closes. This amendment overrides every provisional titlebar-toggle instruction below.

## Global Constraints

- Execute inline in this session with `superpowers:executing-plans`; do not use subagents.
- Treat [the approved design spec](../specs/2026-07-19-desktop-run-status-panel-design.md) as the behavior source of truth.
- Keep `LangGraph state.todos` as the only Todo fact source; read it with `useLangChainState<DeepAgentTodo[]>("todos", [])`.
- Do not reconstruct Todos from `write_todos` tool arguments and do not add polling, a second stream, a frontend Agent store, custom events, or persistence metadata.
- Do not change Agent Server, Tauri, MCP providers, Deep Agents middleware, LangGraph state schema, or dependencies.
- The full panel width is exactly `320px`; the compact boundary is exactly `chat workspace < 920px`.
- Full-panel transitions use `220ms cubic-bezier(0.22, 1, 0.36, 1)` and push `ThreadView`; never introduce an overlay, drawer, sheet, modal, or transform-based cover.
- The full panel starts closed and is retained only in the current renderer session; it is not written to local storage, thread metadata, runtime context, or backend state.
- Automatic closing occurs only on the edge into compact mode. Returning to wide mode does not reopen the panel, and a user may explicitly reopen it while compact.
- Progress is one complete status card. `pending`, `in_progress`, and `completed` are rows inside it, never separate outer cards.
- Reuse existing semantic theme tokens and the existing Base UI Collapsible wrapper; do not add Claude colors, assets, trademarks, or new packages.
- Preserve all user changes. Before every commit, run `git diff --cached --name-only` and ensure only the task's paths are staged.
- Use `apply_patch` for every source or documentation edit. Do not use shell redirection to write files.
- Run `graphify update .` after code and documentation changes, as required by the repository instructions.

## File Map

| Path | Action | Responsibility |
|---|---|---|
| `apps/desktop-host/src/index.css` | Modify | Define `--run-status-panel-width: 320px`. |
| `apps/desktop-host/src/assistant/runStatus/RunStatusPanel.tsx` | Create | Full right-rail width transition, scroll region, hidden semantics, and focus return. |
| `apps/desktop-host/src/assistant/runStatus/RunStatusSection.tsx` | Create | Reusable Cowork-style controlled collapsible card. |
| `apps/desktop-host/src/assistant/runStatus/DeepAgentProgressSection.tsx` | Create | Official Todo state projection, display states, Todo rows, and per-thread card state. |
| `apps/desktop-host/src/assistant/AssistantShell.tsx` | Modify | Own panel state, stable workspace measurement, responsive edge logic, and composition. |
| `apps/desktop-host/src/shell/WindowTitleBar.tsx` | Modify | Keep only navigation, left sidebar, and Windows controls; remove any provisional right-panel toggle props. |
| `apps/desktop-host/src/assistant/todoList/DeepAgentTodoList.tsx` | Delete | Remove the superseded fixed Todo sidebar. |
| `apps/desktop-host/src/test/RunStatusPanel.test.tsx` | Create | Panel shell, focus, DOM retention, and motion contract. |
| `apps/desktop-host/src/test/RunStatusSection.test.tsx` | Create | Collapsible card semantics and content transition contract. |
| `apps/desktop-host/src/test/DeepAgentProgressSection.test.tsx` | Create | Empty/loading/running/Todo statuses, order, animation, fallback, and thread reset. |
| `apps/desktop-host/src/test/AssistantShell.test.tsx` | Modify | Full-panel integration, surface retention, compact edge logic, and left/right interaction. |
| `apps/desktop-host/src/test/WindowTitleBar.test.tsx` | Modify | Confirm the titlebar remains independent of the chat-owned toggle. |
| `apps/desktop-host/src/test/DeepAgentTodoList.test.tsx` | Delete | Remove the superseded component test. |
| `docs/architecture/desktop-host-frontend-architecture.md` | Modify | Document the new renderer module boundary and file tree. |
| `docs/architecture/windows-desktop-agent-core-loop.md` | Modify | Document Run State Display behavior and UI-only state. |
| `docs/current-architecture.md` | Modify | Mark the panel complete only after verification succeeds. |
| `apps/desktop-host/CONTEXT.md` | Modify | Add the right run-status panel vocabulary and avoid rules. |
| `docs/DEVELOPMENT_TESTING.md` | Modify | Record the exact validation commands and completed visual checks. |

---

### Task 1: Build the Reusable Run-Status Panel and Section Shells

**Files:**
- Create: `apps/desktop-host/src/assistant/runStatus/RunStatusPanel.tsx`
- Create: `apps/desktop-host/src/assistant/runStatus/RunStatusSection.tsx`
- Create: `apps/desktop-host/src/test/RunStatusPanel.test.tsx`
- Create: `apps/desktop-host/src/test/RunStatusSection.test.tsx`
- Modify: `apps/desktop-host/src/index.css:46-50`

**Interfaces:**
- Produces: `RUN_STATUS_PANEL_ID = "run-status-panel"`.
- Produces: `RunStatusPanel({ open, returnFocusRef, children })`.
- Produces: `RunStatusSection({ title, open, onOpenChange, children })`.
- Consumes: existing `cn(...)` utility and Base UI wrappers from `components/ui/collapsible.tsx`.

- [ ] **Step 1: Write the failing panel-shell and section tests**

Create `apps/desktop-host/src/test/RunStatusPanel.test.tsx`:

```tsx
import { createRef, useEffect } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RunStatusPanel } from "@/assistant/runStatus/RunStatusPanel";

describe("RunStatusPanel", () => {
  it("animates width while preserving its mounted subtree", () => {
    const returnFocusRef = createRef<HTMLButtonElement>();
    const mounted = vi.fn();

    function Child() {
      useEffect(() => {
        mounted();
      }, []);
      return <button type="button">内部操作</button>;
    }

    const { rerender } = render(
      <>
        <button ref={returnFocusRef} type="button">状态栏开关</button>
        <RunStatusPanel open returnFocusRef={returnFocusRef}>
          <Child />
        </RunStatusPanel>
      </>,
    );

    const shell = document.querySelector('[data-slot="run-status-panel-shell"]');
    expect(shell).toHaveAttribute("data-state", "open");
    expect(shell).toHaveClass(
      "w-[var(--run-status-panel-width)]",
      "transition-[width]",
      "duration-[220ms]",
      "ease-[cubic-bezier(0.22,1,0.36,1)]",
      "motion-reduce:transition-none",
    );
    expect(screen.getByRole("complementary", { name: "任务状态" })).toHaveClass(
      "overflow-y-auto",
      "w-[var(--run-status-panel-width)]",
    );

    rerender(
      <>
        <button ref={returnFocusRef} type="button">状态栏开关</button>
        <RunStatusPanel open={false} returnFocusRef={returnFocusRef}>
          <Child />
        </RunStatusPanel>
      </>,
    );

    expect(shell).toHaveAttribute("data-state", "closed");
    expect(shell).toHaveAttribute("aria-hidden", "true");
    expect(shell).toHaveAttribute("inert");
    expect(shell).toHaveClass("w-0", "pointer-events-none", "overflow-hidden");
    expect(screen.getByRole("button", { name: "内部操作", hidden: true })).toBeInTheDocument();
    expect(mounted).toHaveBeenCalledOnce();
  });

  it("returns focus to the chat-workspace toggle when closing from inside", async () => {
    const returnFocusRef = createRef<HTMLButtonElement>();
    const { rerender } = render(
      <>
        <button ref={returnFocusRef} type="button">状态栏开关</button>
        <RunStatusPanel open returnFocusRef={returnFocusRef}>
          <button type="button">内部操作</button>
        </RunStatusPanel>
      </>,
    );

    screen.getByRole("button", { name: "内部操作" }).focus();
    rerender(
      <>
        <button ref={returnFocusRef} type="button">状态栏开关</button>
        <RunStatusPanel open={false} returnFocusRef={returnFocusRef}>
          <button type="button">内部操作</button>
        </RunStatusPanel>
      </>,
    );

    await waitFor(() => expect(returnFocusRef.current).toHaveFocus());
  });
});
```

Create `apps/desktop-host/src/test/RunStatusSection.test.tsx`:

```tsx
import { useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { RunStatusSection } from "@/assistant/runStatus/RunStatusSection";

describe("RunStatusSection", () => {
  it("uses a native controlled trigger and a height transition", async () => {
    const user = userEvent.setup();

    function Harness() {
      const [open, setOpen] = useState(true);
      return (
        <RunStatusSection title="任务进度" open={open} onOpenChange={setOpen}>
          <p>计划内容</p>
        </RunStatusSection>
      );
    }

    render(<Harness />);

    const trigger = screen.getByRole("button", { name: "任务进度" });
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    const content = document.querySelector('[data-slot="collapsible-content"]');
    expect(content).toHaveClass(
      "h-[var(--collapsible-panel-height)]",
      "transition-[height]",
      "data-[starting-style]:h-0",
      "data-[ending-style]:h-0",
      "motion-reduce:transition-none",
    );

    await user.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "false");
  });
});
```

- [ ] **Step 2: Run the two tests and verify the missing modules produce RED**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/RunStatusPanel.test.tsx src/test/RunStatusSection.test.tsx
```

Expected: FAIL because `RunStatusPanel.tsx` and `RunStatusSection.tsx` do not exist.

- [ ] **Step 3: Add the width token and minimal shell implementations**

Add this exact declaration beside the existing sidebar width variables in `apps/desktop-host/src/index.css`:

```css
--run-status-panel-width: 320px;
```

Create `apps/desktop-host/src/assistant/runStatus/RunStatusPanel.tsx`:

```tsx
import { useEffect, useRef, type ReactNode, type RefObject } from "react";
import { cn } from "@/lib/utils";

export const RUN_STATUS_PANEL_ID = "run-status-panel";

type RunStatusPanelProps = {
  open: boolean;
  returnFocusRef: RefObject<HTMLButtonElement | null>;
  children: ReactNode;
};

export function RunStatusPanel({
  open,
  returnFocusRef,
  children,
}: RunStatusPanelProps) {
  const shellRef = useRef<HTMLDivElement>(null);
  const previousOpenRef = useRef(open);

  useEffect(() => {
    if (
      previousOpenRef.current &&
      !open &&
      shellRef.current?.contains(document.activeElement)
    ) {
      returnFocusRef.current?.focus();
    }
    previousOpenRef.current = open;
  }, [open, returnFocusRef]);

  return (
    <div
      ref={shellRef}
      id={RUN_STATUS_PANEL_ID}
      data-slot="run-status-panel-shell"
      data-state={open ? "open" : "closed"}
      aria-hidden={!open}
      inert={!open}
      className={cn(
        "h-full min-h-0 shrink-0 overflow-hidden transition-[width] duration-[220ms] ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none",
        open
          ? "w-[var(--run-status-panel-width)]"
          : "pointer-events-none w-0",
      )}
    >
      <aside
        aria-label="任务状态"
        className="h-full min-h-0 w-[var(--run-status-panel-width)] overflow-y-auto bg-chrome p-3 text-chrome-foreground"
      >
        <div className="space-y-2">{children}</div>
      </aside>
    </div>
  );
}
```

Create `apps/desktop-host/src/assistant/runStatus/RunStatusSection.tsx`:

```tsx
import type { ReactNode } from "react";
import { ChevronRightIcon } from "lucide-react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";

type RunStatusSectionProps = {
  title: ReactNode;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  children: ReactNode;
};

export function RunStatusSection({
  title,
  open,
  onOpenChange,
  children,
}: RunStatusSectionProps) {
  return (
    <Collapsible open={open} onOpenChange={onOpenChange}>
      <section className="overflow-hidden rounded-xl border border-border bg-background text-foreground">
        <CollapsibleTrigger className="group flex min-h-11 w-full items-center gap-2 px-3 py-2 text-left text-sm font-medium outline-none transition-colors hover:bg-muted/60 focus-visible:ring-2 focus-visible:ring-ring/50 motion-reduce:transition-none">
          <span className="min-w-0 flex-1">{title}</span>
          <ChevronRightIcon
            aria-hidden="true"
            className="size-4 shrink-0 transition-transform duration-[220ms] group-data-[panel-open]:rotate-90 motion-reduce:transition-none"
          />
        </CollapsibleTrigger>
        <CollapsibleContent className="h-[var(--collapsible-panel-height)] overflow-hidden transition-[height] duration-[220ms] ease-[cubic-bezier(0.22,1,0.36,1)] data-[starting-style]:h-0 data-[ending-style]:h-0 motion-reduce:transition-none">
          <div className="border-t border-border/70 px-3 py-3">{children}</div>
        </CollapsibleContent>
      </section>
    </Collapsible>
  );
}
```

- [ ] **Step 4: Run the focused tests and verify GREEN**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/RunStatusPanel.test.tsx src/test/RunStatusSection.test.tsx
```

Expected: both files pass with zero failed tests.

- [ ] **Step 5: Commit only the reusable shell**

```powershell
cd D:\AI\Opendesign
git add -- apps/desktop-host/src/index.css apps/desktop-host/src/assistant/runStatus/RunStatusPanel.tsx apps/desktop-host/src/assistant/runStatus/RunStatusSection.tsx apps/desktop-host/src/test/RunStatusPanel.test.tsx apps/desktop-host/src/test/RunStatusSection.test.tsx
git diff --cached --name-only
git commit -m "feat(desktop): add run status panel shell"
```

Expected staged paths: exactly the five files listed above.

---

### Task 2: Build the Official Deep Agents Progress Projection

**Files:**
- Create: `apps/desktop-host/src/assistant/runStatus/DeepAgentProgressSection.tsx`
- Create: `apps/desktop-host/src/test/DeepAgentProgressSection.test.tsx`

**Interfaces:**
- Consumes: `RunStatusSection({ title, open, onOpenChange, children })` from Task 1.
- Consumes: `useLangChainState<DeepAgentTodo[]>("todos", [])` as the only Todo data source.
- Consumes: `useAuiState((state) => state.thread.isRunning)`, `state.thread.isLoading`, and `state.threads.mainThreadId`.
- Produces: `DeepAgentProgressSection()` with no mutation or runtime-submit API.

- [ ] **Step 1: Write failing tests for every Progress state and card-state transition**

Create `apps/desktop-host/src/test/DeepAgentProgressSection.test.tsx`:

```tsx
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { DeepAgentProgressSection } from "@/assistant/runStatus/DeepAgentProgressSection";

const mocks = vi.hoisted(() => ({
  todos: [] as Array<{ id?: string; content: string; status: string }>,
  assistantState: {
    thread: { isRunning: false, isLoading: false },
    threads: { mainThreadId: "thread-1" as string | undefined },
  },
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainState: () => mocks.todos,
}));

vi.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: typeof mocks.assistantState) => unknown) =>
    selector(mocks.assistantState),
}));

describe("DeepAgentProgressSection", () => {
  beforeEach(() => {
    mocks.todos = [];
    mocks.assistantState.thread.isRunning = false;
    mocks.assistantState.thread.isLoading = false;
    mocks.assistantState.threads.mainThreadId = "thread-1";
  });

  it("renders empty, plan-creation, and loading states without fabricated todos", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<DeepAgentProgressSection />);
    const trigger = screen.getByRole("button", { name: /任务进度/ });

    expect(trigger).toHaveAttribute("aria-expanded", "false");
    await user.click(trigger);
    expect(screen.getByText("较长任务的执行计划将在这里显示。")).toBeInTheDocument();

    mocks.assistantState.thread.isRunning = true;
    rerender(<DeepAgentProgressSection />);
    expect(screen.getByRole("status", { name: "正在创建计划" })).toBeInTheDocument();

    mocks.assistantState.thread.isLoading = true;
    rerender(<DeepAgentProgressSection />);
    expect(screen.getByRole("status", { name: "正在加载任务进度" })).toBeInTheDocument();
    expect(screen.queryByText("较长任务的执行计划将在这里显示。")).not.toBeInTheDocument();
  });

  it("keeps source order and expresses all statuses without color alone", () => {
    mocks.todos = [
      { id: "a", content: "读取上下文", status: "completed" },
      { id: "b", content: "生成计划", status: "in_progress" },
      { id: "c", content: "并行校验", status: "in_progress" },
      { id: "d", content: "等待审批", status: "pending" },
      { id: "e", content: "兼容未来状态", status: "blocked_by_future_version" },
    ];

    render(<DeepAgentProgressSection />);
    const list = screen.getByRole("list", { name: "任务步骤" });
    const rows = within(list).getAllByRole("listitem");
    expect(
      rows.map((row) => row.querySelector('[data-slot="todo-content"]')?.textContent),
    ).toEqual(["读取上下文", "生成计划", "并行校验", "等待审批", "兼容未来状态"]);
    expect(screen.getByText("读取上下文")).toHaveClass("line-through");
    expect(within(rows[0]).getByText("已完成")).toHaveClass("sr-only");
    expect(within(rows[1]).getByText("进行中")).toHaveClass("sr-only");
    expect(within(rows[3]).getByText("待处理")).toHaveClass("sr-only");
    expect(within(rows[4]).getByText("未知状态")).toHaveClass("sr-only");
    expect(document.querySelectorAll('[data-animated="true"]')).toHaveLength(1);
    expect(rows[1].querySelector(".lucide-loader-circle")).toHaveClass(
      "animate-spin",
      "motion-reduce:animate-none",
    );
    expect(rows[2].querySelector(".lucide-loader-circle")).not.toHaveClass(
      "animate-spin",
    );
    expect(screen.getByLabelText("已完成 1 项，共 5 项")).toHaveTextContent("1/5");
  });

  it("auto-opens on first todos, respects manual collapse, and resets by thread", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<DeepAgentProgressSection />);
    let trigger = screen.getByRole("button", { name: /任务进度/ });
    expect(trigger).toHaveAttribute("aria-expanded", "false");

    mocks.todos = [{ content: "第一步", status: "in_progress" }];
    rerender(<DeepAgentProgressSection />);
    await waitFor(() => expect(trigger).toHaveAttribute("aria-expanded", "true"));

    await user.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    mocks.todos = [{ content: "第一步", status: "completed" }];
    rerender(<DeepAgentProgressSection />);
    expect(trigger).toHaveAttribute("aria-expanded", "false");

    mocks.assistantState.threads.mainThreadId = "thread-2";
    mocks.todos = [{ content: "新任务第一步", status: "pending" }];
    rerender(<DeepAgentProgressSection />);
    trigger = screen.getByRole("button", { name: /任务进度/ });
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("新任务第一步")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run the test and verify the missing Progress module produces RED**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/DeepAgentProgressSection.test.tsx
```

Expected: FAIL because `DeepAgentProgressSection.tsx` does not exist.

- [ ] **Step 3: Implement the complete read-only Progress projection**

Create `apps/desktop-host/src/assistant/runStatus/DeepAgentProgressSection.tsx`:

```tsx
import { useEffect, useRef, useState } from "react";
import { useAuiState } from "@assistant-ui/react";
import { useLangChainState } from "@assistant-ui/react-langchain";
import {
  CheckIcon,
  CircleDashedIcon,
  CircleIcon,
  LoaderCircleIcon,
} from "lucide-react";
import { RunStatusSection } from "@/assistant/runStatus/RunStatusSection";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

type DeepAgentTodo = {
  id?: string;
  content: string;
  status: string;
};

export function DeepAgentProgressSection() {
  const threadId = useAuiState((state) => state.threads.mainThreadId);
  return <ThreadProgressSection key={threadId ?? "new-thread"} />;
}

function ThreadProgressSection() {
  const todos = useLangChainState<DeepAgentTodo[]>("todos", []);
  const isRunning = useAuiState((state) => state.thread.isRunning);
  const isLoading = useAuiState((state) => state.thread.isLoading);
  const [open, setOpen] = useState(todos.length > 0);
  const hasSeenTodosRef = useRef(todos.length > 0);
  const manuallyChangedRef = useRef(false);

  useEffect(() => {
    if (
      todos.length > 0 &&
      !hasSeenTodosRef.current &&
      !manuallyChangedRef.current
    ) {
      setOpen(true);
    }
    if (todos.length > 0) hasSeenTodosRef.current = true;
  }, [todos.length]);

  const completed = todos.filter((todo) => todo.status === "completed").length;
  const firstActiveIndex = todos.findIndex(
    (todo) => todo.status === "in_progress",
  );

  return (
    <RunStatusSection
      title={
        <span className="flex min-w-0 items-center gap-2">
          <span className="truncate">任务进度</span>
          {todos.length > 0 ? (
            <span
              aria-label={`已完成 ${completed} 项，共 ${todos.length} 项`}
              className="shrink-0 text-xs font-normal text-muted-foreground"
            >
              {completed}/{todos.length}
            </span>
          ) : null}
        </span>
      }
      open={open}
      onOpenChange={(nextOpen) => {
        manuallyChangedRef.current = true;
        setOpen(nextOpen);
      }}
    >
      {isLoading ? (
        <ProgressSkeleton />
      ) : todos.length > 0 ? (
        <ol aria-label="任务步骤" className="space-y-2">
          {todos.map((todo, index) => (
            <TodoRow
              key={todo.id ?? `${index}:${todo.content}`}
              todo={todo}
              animated={index === firstActiveIndex}
            />
          ))}
        </ol>
      ) : isRunning ? (
        <div
          role="status"
          aria-label="正在创建计划"
          className="flex items-center gap-2 text-sm text-muted-foreground"
        >
          <LoaderCircleIcon className="size-4 animate-spin motion-reduce:animate-none" />
          <span>正在创建计划…</span>
        </div>
      ) : (
        <ProgressEmptyState />
      )}
    </RunStatusSection>
  );
}

function ProgressSkeleton() {
  return (
    <div role="status" aria-label="正在加载任务进度" className="space-y-2">
      <Skeleton className="h-4 w-4/5 motion-reduce:animate-none" />
      <Skeleton className="h-4 w-3/5 motion-reduce:animate-none" />
      <Skeleton className="h-4 w-2/3 motion-reduce:animate-none" />
    </div>
  );
}

function ProgressEmptyState() {
  return (
    <div className="space-y-3 text-sm text-muted-foreground">
      <div aria-hidden="true" className="flex items-center px-1">
        <span className="size-6 rounded-full border border-border bg-background" />
        <span className="h-px flex-1 bg-border" />
        <span className="size-6 rounded-full border border-border bg-background" />
        <span className="h-px flex-1 bg-border" />
        <span className="size-6 rounded-full border border-border bg-muted" />
      </div>
      <p>较长任务的执行计划将在这里显示。</p>
    </div>
  );
}

function TodoRow({
  todo,
  animated,
}: {
  todo: DeepAgentTodo;
  animated: boolean;
}) {
  const knownStatus =
    todo.status === "pending" ||
    todo.status === "in_progress" ||
    todo.status === "completed"
      ? todo.status
      : "unknown";
  const statusLabel = {
    pending: "待处理",
    in_progress: "进行中",
    completed: "已完成",
    unknown: "未知状态",
  }[knownStatus];

  return (
    <li
      data-status={knownStatus}
      data-animated={animated ? "true" : "false"}
      className="flex min-w-0 items-start gap-2 text-sm"
    >
      <span
        aria-hidden="true"
        className={cn(
          "mt-0.5 shrink-0 text-muted-foreground",
          knownStatus === "in_progress" && "text-primary",
        )}
      >
        <TodoStatusIcon status={knownStatus} animated={animated} />
      </span>
      <span
        data-slot="todo-content"
        className={cn(
          "min-w-0 flex-1 break-words",
          knownStatus === "in_progress" && "font-medium",
          knownStatus === "completed" &&
            "text-muted-foreground line-through decoration-current/60",
          knownStatus === "unknown" && "text-muted-foreground",
        )}
      >
        {todo.content}
      </span>
      <span className="sr-only">{statusLabel}</span>
    </li>
  );
}

function TodoStatusIcon({
  status,
  animated,
}: {
  status: "pending" | "in_progress" | "completed" | "unknown";
  animated: boolean;
}) {
  if (status === "completed") return <CheckIcon className="size-4" />;
  if (status === "pending") return <CircleIcon className="size-4" />;
  if (status === "unknown") return <CircleDashedIcon className="size-4" />;
  return (
    <LoaderCircleIcon
      className={cn(
        "size-4",
        animated && "animate-spin motion-reduce:animate-none",
      )}
    />
  );
}
```

- [ ] **Step 4: Run the Progress test and verify GREEN**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/DeepAgentProgressSection.test.tsx
```

Expected: all three tests pass; React reports no state-update or key warnings.

- [ ] **Step 5: Commit only the Progress projection**

```powershell
cd D:\AI\Opendesign
git add -- apps/desktop-host/src/assistant/runStatus/DeepAgentProgressSection.tsx apps/desktop-host/src/test/DeepAgentProgressSection.test.tsx
git diff --cached --name-only
git commit -m "feat(desktop): render deep agent progress section"
```

Expected staged paths: exactly the two files listed above.

---

### Task 3: Superseded Titlebar Run-Status Toggle (historical)

> This provisional task was superseded by the approved chat-workspace placement amendment above. Its preserved draft steps are historical only; the implemented toggle belongs in `AssistantShell` at the Thread area's upper-right, and `WindowTitleBar` must not receive its props.

**Files:**
- Modify: `apps/desktop-host/src/shell/WindowTitleBar.tsx:1-68,94-107`
- Modify: `apps/desktop-host/src/test/WindowTitleBar.test.tsx:1-84`

**Interfaces:**
- Produces: `WindowTitleBarProps` with `statusPanelAvailable`, `statusPanelOpen`, `statusPanelId`, `onToggleStatusPanel`, and `statusPanelButtonRef`.
- Consumes later: `RUN_STATUS_PANEL_ID` and renderer-only panel state supplied by `AssistantShell` in Task 4.
- Keeps: existing navigation and Windows window-action behavior unchanged.

- [ ] **Historical draft only: update titlebar tests first**

Add `createRef` to the React imports and introduce this render helper in `WindowTitleBar.test.tsx`:

```tsx
import { createRef } from "react";

const toggleStatusPanel = vi.fn();

function renderTitleBar({
  available = true,
  open = false,
}: {
  available?: boolean;
  open?: boolean;
} = {}) {
  const buttonRef = createRef<HTMLButtonElement>();
  const view = render(
    <AppNavigationProvider>
      <WindowTitleBar
        statusPanelAvailable={available}
        statusPanelOpen={open}
        statusPanelId="run-status-panel"
        onToggleStatusPanel={toggleStatusPanel}
        statusPanelButtonRef={buttonRef}
      />
    </AppNavigationProvider>,
  );
  return { ...view, buttonRef };
}
```

Reset `toggleStatusPanel` in the existing `beforeEach`, replace all direct `<WindowTitleBar />` renders with `renderTitleBar()`, and update the first ordered-label assertion to:

```tsx
expect(
  screen.getAllByRole("button").map((button) => button.getAttribute("aria-label")),
).toEqual([
  "折叠侧栏",
  "后退",
  "前进",
  "展开任务状态栏",
  "最小化",
  "最大化或还原",
  "关闭",
]);
```

Append this test:

```tsx
it("exposes controlled status-panel semantics only when available", async () => {
  const user = userEvent.setup();
  const { rerender, buttonRef } = renderTitleBar();
  const expand = screen.getByRole("button", { name: "展开任务状态栏" });
  expect(expand).toHaveAttribute("aria-controls", "run-status-panel");
  expect(expand).toHaveAttribute("aria-expanded", "false");
  expect(buttonRef.current).toBe(expand);

  await user.click(expand);
  expect(toggleStatusPanel).toHaveBeenCalledOnce();

  rerender(
    <AppNavigationProvider>
      <WindowTitleBar
        statusPanelAvailable
        statusPanelOpen
        statusPanelId="run-status-panel"
        onToggleStatusPanel={toggleStatusPanel}
        statusPanelButtonRef={buttonRef}
      />
    </AppNavigationProvider>,
  );
  expect(screen.getByRole("button", { name: "折叠任务状态栏" })).toHaveAttribute(
    "aria-expanded",
    "true",
  );

  rerender(
    <AppNavigationProvider>
      <WindowTitleBar
        statusPanelAvailable={false}
        statusPanelOpen
        statusPanelId="run-status-panel"
        onToggleStatusPanel={toggleStatusPanel}
        statusPanelButtonRef={buttonRef}
      />
    </AppNavigationProvider>,
  );
  expect(screen.queryByRole("button", { name: /任务状态栏/ })).not.toBeInTheDocument();
});
```

- [ ] **Step 2: Run the titlebar test and verify the prop/API expectations produce RED**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/WindowTitleBar.test.tsx
```

Expected: FAIL because `WindowTitleBar` does not accept or render the new controlled toggle.

- [ ] **Step 3: Implement the controlled titlebar props and button**

Add the React types and prop contract at the top of `WindowTitleBar.tsx`:

```tsx
import type { ComponentPropsWithRef, Ref } from "react";

export type WindowTitleBarProps = {
  statusPanelAvailable: boolean;
  statusPanelOpen: boolean;
  statusPanelId: string;
  onToggleStatusPanel: () => void;
  statusPanelButtonRef: Ref<HTMLButtonElement>;
};
```

Replace the function signature and add the label:

```tsx
export function WindowTitleBar({
  statusPanelAvailable,
  statusPanelOpen,
  statusPanelId,
  onToggleStatusPanel,
  statusPanelButtonRef,
}: WindowTitleBarProps) {
  const navigation = useAppNavigation();
  const sidebarLabel = navigation.sidebarOpen ? "折叠侧栏" : "展开侧栏";
  const statusPanelLabel = statusPanelOpen
    ? "折叠任务状态栏"
    : "展开任务状态栏";
```

Insert this button immediately before the existing minimize button:

```tsx
{statusPanelAvailable ? (
  <TitleBarButton
    ref={statusPanelButtonRef}
    aria-label={statusPanelLabel}
    aria-controls={statusPanelId}
    aria-expanded={statusPanelOpen}
    onClick={onToggleStatusPanel}
  >
    <PanelRightIcon aria-hidden="true" className="size-4" />
  </TitleBarButton>
) : null}
```

Change the two local helper prop types so the ref is accepted without `forwardRef`:

```tsx
function TitleBarButton({
  className,
  ...props
}: ComponentPropsWithRef<typeof Button>) {
  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      className={cn("size-8 rounded-md text-muted-foreground", className)}
      {...props}
    />
  );
}

function WindowButton({
  className,
  ...props
}: ComponentPropsWithRef<"button">) {
  return (
    <button
      type="button"
      className={cn(
        buttonInteractionClasses,
        "flex h-10 w-12 items-center justify-center text-muted-foreground hover:bg-muted hover:text-foreground disabled:pointer-events-none disabled:opacity-40",
        className,
      )}
      {...props}
    />
  );
}
```

- [ ] **Step 4: Run the titlebar test and verify GREEN**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/WindowTitleBar.test.tsx
```

Expected: all titlebar tests pass, including existing Tauri failure handling and left-panel icon behavior.

- [ ] **Step 5: Commit only the titlebar contract**

```powershell
cd D:\AI\Opendesign
git add -- apps/desktop-host/src/shell/WindowTitleBar.tsx apps/desktop-host/src/test/WindowTitleBar.test.tsx
git diff --cached --name-only
git commit -m "feat(desktop): add run status titlebar toggle"
```

Expected staged paths: exactly the two files listed above.

---

### Task 4: Integrate Push Layout, Responsive Edge Logic, and Progress Replacement

**Files:**
- Modify: `apps/desktop-host/src/assistant/AssistantShell.tsx:1-76`
- Modify: `apps/desktop-host/src/test/AssistantShell.test.tsx:1-141`
- Delete: `apps/desktop-host/src/assistant/todoList/DeepAgentTodoList.tsx`
- Delete: `apps/desktop-host/src/test/DeepAgentTodoList.test.tsx`

**Interfaces:**
- Consumes: `RUN_STATUS_PANEL_ID`, `RunStatusPanel`, `DeepAgentProgressSection`, and the Task 3 `WindowTitleBarProps`.
- Produces: renderer-local `statusPanelOpen` with default `false`.
- Produces: stable chat-workspace observation with a literal `920px` compact boundary and edge-only auto-close.
- Keeps: existing left sidebar animation, chat/plugin navigation, settings focus return, and Thread switching behavior.

- [ ] **Step 1: Replace the Todo mock and add a controllable ResizeObserver to the shell test**

In `AssistantShell.test.tsx`, import `act`, `afterEach`, and `beforeEach`:

```tsx
import { act, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
```

Replace the old `DeepAgentTodoList` mock with:

```tsx
vi.mock("@/assistant/runStatus/DeepAgentProgressSection", () => ({
  DeepAgentProgressSection: () => <section aria-label="Progress 内容" />,
}));
```

Add this controlled observer setup before the `describe` block:

```tsx
const originalResizeObserver = globalThis.ResizeObserver;
let resizeObserverCallback: ResizeObserverCallback | undefined;

class ControlledResizeObserver {
  constructor(callback: ResizeObserverCallback) {
    resizeObserverCallback = callback;
  }
  observe() {}
  unobserve() {}
  disconnect() {}
}

function emitWorkspaceWidth(width: number) {
  const workspace = document.querySelector('[data-slot="chat-workspace"]');
  if (!(workspace instanceof HTMLElement) || !resizeObserverCallback) {
    throw new Error("Chat workspace observer is not ready");
  }
  act(() => {
    resizeObserverCallback?.(
      [
        {
          target: workspace,
          contentRect: { width } as DOMRectReadOnly,
        } as ResizeObserverEntry,
      ],
      {} as ResizeObserver,
    );
  });
}

beforeEach(() => {
  resizeObserverCallback = undefined;
  Object.assign(globalThis, { ResizeObserver: ControlledResizeObserver });
});

afterEach(() => {
  Object.assign(globalThis, { ResizeObserver: originalResizeObserver });
});
```

- [ ] **Step 2: Add failing integration tests for manual, surface, and responsive behavior**

Append these tests to `AssistantShell.test.tsx` using the same `ThemeProvider -> FontProvider -> AppNavigationProvider -> AssistantShell` wrapper already present:

```tsx
it("pushes the thread when the right panel is toggled", async () => {
  const user = userEvent.setup();
  renderShell();

  const shell = document.querySelector('[data-slot="run-status-panel-shell"]');
  expect(shell).toHaveAttribute("data-state", "closed");
  expect(shell).toHaveClass("w-0");

  await user.click(screen.getByRole("button", { name: "展开任务状态栏" }));
  expect(shell).toHaveAttribute("data-state", "open");
  expect(shell).toHaveClass("w-[var(--run-status-panel-width)]");
  expect(screen.getByLabelText("智能体线程")).toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "折叠任务状态栏" }));
  expect(shell).toHaveAttribute("data-state", "closed");
});

it("hides on plugin surfaces and restores the renderer-session open state", async () => {
  const user = userEvent.setup();
  renderShell();
  await user.click(screen.getByRole("button", { name: "展开任务状态栏" }));
  await user.click(screen.getByRole("button", { name: "连接器" }));

  expect(screen.queryByRole("button", { name: /任务状态栏/ })).not.toBeInTheDocument();
  expect(document.querySelector('[data-slot="run-status-panel-shell"]')).not.toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "新建任务" }));
  expect(screen.getByRole("button", { name: "折叠任务状态栏" })).toBeInTheDocument();
  expect(document.querySelector('[data-slot="run-status-panel-shell"]')).toHaveAttribute(
    "data-state",
    "open",
  );
});

it("auto-closes once on entering compact and never auto-reopens", async () => {
  const user = userEvent.setup();
  renderShell();
  emitWorkspaceWidth(1000);
  await user.click(screen.getByRole("button", { name: "展开任务状态栏" }));

  emitWorkspaceWidth(919);
  expect(screen.getByRole("button", { name: "展开任务状态栏" })).toBeInTheDocument();
  expect(document.querySelector('[data-slot="run-status-panel-shell"]')).toHaveAttribute(
    "data-state",
    "closed",
  );

  emitWorkspaceWidth(1000);
  expect(document.querySelector('[data-slot="run-status-panel-shell"]')).toHaveAttribute(
    "data-state",
    "closed",
  );
});

it("allows a compact user override and closes when the left panel crosses the boundary", async () => {
  const user = userEvent.setup();
  renderShell();
  emitWorkspaceWidth(919);
  await user.click(screen.getByRole("button", { name: "展开任务状态栏" }));
  emitWorkspaceWidth(918);
  expect(document.querySelector('[data-slot="run-status-panel-shell"]')).toHaveAttribute(
    "data-state",
    "open",
  );

  await user.click(screen.getByRole("button", { name: "折叠侧栏" }));
  emitWorkspaceWidth(1000);
  await user.click(screen.getByRole("button", { name: "展开侧栏" }));
  emitWorkspaceWidth(919);
  expect(document.querySelector('[data-slot="run-status-panel-shell"]')).toHaveAttribute(
    "data-state",
    "closed",
  );
});
```

Extract the existing provider wrapper into this exact helper so every test uses one render path:

```tsx
function renderShell() {
  return render(
    <ThemeProvider>
      <FontProvider>
        <AppNavigationProvider>
          <AssistantShell composerToolbar={<div>MCP 工具</div>} />
        </AppNavigationProvider>
      </FontProvider>
    </ThemeProvider>,
  );
}
```

- [ ] **Step 3: Run the shell test and verify RED**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/AssistantShell.test.tsx
```

Expected: FAIL because the shell still renders the fixed `DeepAgentTodoList` and passes no status-panel props to `WindowTitleBar`.

- [ ] **Step 4: Implement renderer state, stable observation, and push composition**

Replace the React import and Todo import in `AssistantShell.tsx` with:

```tsx
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useAui, useAuiState } from "@assistant-ui/react";
import { DeepAgentProgressSection } from "@/assistant/runStatus/DeepAgentProgressSection";
import {
  RUN_STATUS_PANEL_ID,
  RunStatusPanel,
} from "@/assistant/runStatus/RunStatusPanel";
```

Add these refs and state beside the existing settings state:

```tsx
const [statusPanelOpen, setStatusPanelOpen] = useState(false);
const statusPanelButtonRef = useRef<HTMLButtonElement>(null);
const chatWorkspaceRef = useRef<HTMLDivElement>(null);
const compactRef = useRef<boolean | undefined>(undefined);
```

Add this effect after the existing Thread-switching effect:

```tsx
useEffect(() => {
  if (location.surface !== "chat") return;
  const workspace = chatWorkspaceRef.current;
  if (!workspace || typeof ResizeObserver === "undefined") return;

  const observer = new ResizeObserver(([entry]) => {
    if (!entry) return;
    const compact = entry.contentRect.width < 920;
    if (compact && compactRef.current !== true) {
      setStatusPanelOpen(false);
    }
    compactRef.current = compact;
  });

  observer.observe(workspace);
  return () => observer.disconnect();
}, [location.surface]);
```

Replace `<WindowTitleBar />` with:

```tsx
<WindowTitleBar
  statusPanelAvailable={location.surface === "chat"}
  statusPanelOpen={statusPanelOpen}
  statusPanelId={RUN_STATUS_PANEL_ID}
  onToggleStatusPanel={() => setStatusPanelOpen((open) => !open)}
  statusPanelButtonRef={statusPanelButtonRef}
/>
```

Replace the chat workspace containing `ThreadView` and `DeepAgentTodoList` with:

```tsx
<div
  ref={chatWorkspaceRef}
  data-slot="chat-workspace"
  className="flex h-full min-h-0 min-w-0"
>
  <ThreadView composerToolbar={composerToolbar} />
  <RunStatusPanel
    open={statusPanelOpen}
    returnFocusRef={statusPanelButtonRef}
  >
    <DeepAgentProgressSection />
  </RunStatusPanel>
</div>
```

Use `apply_patch` to delete the complete old component and test files:

```text
apps/desktop-host/src/assistant/todoList/DeepAgentTodoList.tsx
apps/desktop-host/src/test/DeepAgentTodoList.test.tsx
```

Do not leave a compatibility export or a second Todo rendering path.

- [ ] **Step 5: Run the integrated focused suite and verify GREEN**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/RunStatusPanel.test.tsx src/test/RunStatusSection.test.tsx src/test/DeepAgentProgressSection.test.tsx src/test/AssistantShell.test.tsx src/test/WindowTitleBar.test.tsx
```

Expected: all five test files pass; no test imports `DeepAgentTodoList`.

- [ ] **Step 6: Commit only the integrated replacement**

```powershell
cd D:\AI\Opendesign
git add -- apps/desktop-host/src/assistant/AssistantShell.tsx apps/desktop-host/src/test/AssistantShell.test.tsx apps/desktop-host/src/assistant/todoList/DeepAgentTodoList.tsx apps/desktop-host/src/test/DeepAgentTodoList.test.tsx
git diff --cached --name-only
git commit -m "feat(desktop): integrate responsive run status panel"
```

Expected staged paths: the two modified files and the two deletions only.

---

### Task 5: Update Stable Renderer Architecture Documentation

**Files:**
- Modify: `docs/architecture/desktop-host-frontend-architecture.md:8-22,36-45,102-106,109-115`
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md:60-84,184-196`
- Modify: `apps/desktop-host/CONTEXT.md:12-31,52-63`

**Interfaces:**
- Consumes: verified behavior from Tasks 1-4.
- Produces: documentation that distinguishes the completed Progress module from future Working folders, Context, Sources, and Usage modules.
- Defers: `docs/current-architecture.md` and the dated validation record until Task 6 has fresh full-suite, build, and visual evidence.
- Must not describe any backend, MCP, persistence, editing, or future module as implemented.

- [ ] **Step 1: Update the Desktop Host frontend module tree and responsibility text**

Replace the old `todoList/DeepAgentTodoList.tsx` tree entry with:

```text
runStatus/
  RunStatusPanel.tsx
  RunStatusSection.tsx
  DeepAgentProgressSection.tsx
```

Replace the old Todo display bullet with this exact architecture statement:

```markdown
- `runStatus/DeepAgentProgressSection.tsx` 通过 `useLangChainState("todos", [])` 直接投影 Deep Agents todo state；`RunStatusPanel.tsx` 和 `RunStatusSection.tsx` 只保存 renderer UI 折叠状态、布局动画与可访问性语义。Todo 内容、状态与顺序仍以 LangGraph state 为唯一事实源。
- 右侧任务状态栏属于 chat surface 的 Run State Display。它以 `320px` 推动式布局展开，在 chat workspace 进入 `<920px` 时按边沿自动收起；不使用 overlay，也不把开关或模块折叠状态写入 thread metadata、runtime context、Tauri 或 Agent Server。
```

- [ ] **Step 2: Update core-loop and context boundaries**

Replace the single core-loop Todo sentence with:

```markdown
- Deep Agents todo list 来自 LangChain stream state 的 `todos`，frontend 不维护自研 todo store。Desktop renderer 将它呈现在 chat surface 右侧的 Cowork 式任务状态栏首个 `Progress` 模块中：整栏与模块可独立折叠，整栏以固定 `320px` 宽度推动 Thread，并在 chat workspace 从宽布局进入 `<920px` 时自动平滑收起。该行为只属于 renderer UI state；关闭状态栏不停止 Run、stream 或 checkpoint，窄布局不切换为 overlay。
```

Add this glossary entry to `apps/desktop-host/CONTEXT.md` after `Run State Display`:

```markdown
**Run Status Panel**:
chat surface 右侧的 renderer-only 状态栏。当前只包含直接投影 Deep Agents `todos` 的 `Progress` 模块；整栏和模块折叠状态不属于 Agent state、thread metadata、runtime context、Tauri process state 或 MCP config。Working folders、Context、Sources 和 Usage 仍未实现。
```

Add this avoid rule:

```markdown
- 不得从 `write_todos` tool-call 参数重建任务进度，也不得让任务状态栏执行工具、管理 Run 或持久化第二份 Todo；只能通过 `@assistant-ui/react-langchain` 的 `useLangChainState("todos", [])` 展示官方 graph state。
```

- [ ] **Step 3: Review the documentation diff for status accuracy**

Run:

```powershell
cd D:\AI\Opendesign
git diff --check -- docs/architecture/desktop-host-frontend-architecture.md docs/architecture/windows-desktop-agent-core-loop.md apps/desktop-host/CONTEXT.md
Select-String -Path docs/architecture/desktop-host-frontend-architecture.md,docs/architecture/windows-desktop-agent-core-loop.md,apps/desktop-host/CONTEXT.md -Pattern 'Working folders|Context|Sources|Usage' -Context 1,1
```

Expected: `git diff --check` exits 0; every future-module match is explicitly described as unimplemented or out of scope.

- [ ] **Step 4: Commit only the stable architecture documentation**

```powershell
cd D:\AI\Opendesign
git add -- docs/architecture/desktop-host-frontend-architecture.md docs/architecture/windows-desktop-agent-core-loop.md apps/desktop-host/CONTEXT.md
git diff --cached --name-only
git commit -m "docs: document desktop run status panel"
```

Expected staged paths: exactly the three documentation files listed above.

---

### Task 6: Run Full Verification, Visual QA, and Refresh Graphify

**Files:**
- Verify: all Desktop Host source and tests changed in Tasks 1-5.
- Modify after verification: `docs/current-architecture.md:24-29,88-106`.
- Modify after verification: `docs/DEVELOPMENT_TESTING.md:129-148,400-end`.
- Update if generated: `graphify-out/**` via the repository's incremental update command.

**Interfaces:**
- Consumes: complete implementation and documentation.
- Produces: fresh evidence for test, build, visual, source-boundary, and graph consistency claims.

- [ ] **Step 1: Run the focused regression suite from a clean process**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/RunStatusPanel.test.tsx src/test/RunStatusSection.test.tsx src/test/DeepAgentProgressSection.test.tsx src/test/AssistantShell.test.tsx src/test/WindowTitleBar.test.tsx
```

Expected: five test files pass with zero failed tests.

- [ ] **Step 2: Run the complete Desktop Host test suite serially**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- --maxWorkers=1
```

Expected: exit code 0 and zero failed tests. Serial execution is intentional because this repository has previously observed parallel Vitest worker pressure on Windows.

- [ ] **Step 3: Run the production build**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run build
```

Expected: TypeScript and Vite both exit 0; no missing icon, ref, `inert`, selector-state, or Tailwind class errors.

- [ ] **Step 4: Verify the architectural exclusions directly in source**

```powershell
cd D:\AI\Opendesign
Get-ChildItem -LiteralPath apps/desktop-host/src/assistant/runStatus -Recurse -File | Select-String -Pattern 'localStorage|sessionStorage|write_todos|useLangChainSubmit|fetch\(|invoke\(|listen\(|@tauri-apps|mcp' -CaseSensitive
Get-ChildItem -LiteralPath apps/desktop-host/src -Recurse -File | Select-String -Pattern 'DeepAgentTodoList'
```

Expected: both commands return no matches. Any match must be removed or justified against the approved spec before continuing.

- [ ] **Step 5: Complete the desktop visual checklist**

Start the normal Desktop Host path:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run tauri dev
```

Verify all of the following in the running app before closing it:

1. At `1280x840`, opening and closing either sidebar pushes the page with the same 220ms rhythm; no content is covered and no flash occurs.
2. Progress appears as the first single long card; collapsing it leaves one long block rather than separate status blocks.
3. Empty, “正在创建计划…”, long Todo, mixed statuses, multiple `in_progress`, and all-completed states remain readable in source order.
4. Only the first `in_progress` row animates; completed rows are dimmed and struck through; pending and unknown rows remain distinguishable without color.
5. Crossing the chat-workspace boundary from `920px` to `919px` closes the full panel; widening does not reopen it; reopening at `919px` remains allowed.
6. At `820x620`, the Thread and Composer remain usable and no horizontal scrollbar appears.
7. Switching to Connectors hides the panel and toggle; returning to chat restores the renderer-session full-panel state.
8. Closing from keyboard focus inside the panel returns focus to the chat main-page toggle.
9. Light, dark, and system themes use semantic colors without Claude-specific assets.
10. With Windows reduced-motion enabled, width, section, spinner, and skeleton animations stop while state remains understandable.

If a check fails, reproduce it in a focused Vitest test where practical, fix it with a RED/GREEN cycle, and rerun Steps 1-5 before continuing.

- [ ] **Step 6: Mark the capability complete and record only the evidence just obtained**

Extend the Desktop renderer completed-capability bullet in `docs/current-architecture.md` with this exact sentence:

```markdown
Deep Agents `todos` 已通过 Cowork 式右侧任务状态栏展示：`Progress` 是首个独立可折叠模块，整栏使用推动式宽度动画、chat 主页面右上角开关和 `<920px` 边沿自动折叠；该 UI 不复制 Todo state，也不改变 Run 或 checkpoint。
```

Do not mention Working folders, Context, Sources, Usage, Todo editing, panel resizing, overlays, or cross-restart persistence as completed.

Append this exact section to `docs/DEVELOPMENT_TESTING.md` only after Steps 1-5 have all succeeded:

````markdown
### 2026-07-19 Desktop Cowork 式任务状态栏

已验证命令：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/RunStatusPanel.test.tsx src/test/RunStatusSection.test.tsx src/test/DeepAgentProgressSection.test.tsx src/test/AssistantShell.test.tsx src/test/WindowTitleBar.test.tsx
npm test -- --maxWorkers=1
npm run build
```

结果：右侧状态栏推动式开关、`<920px` 边沿自动折叠、窄布局手动重开、chat/plugin surface 保持、焦点返回、Progress 空/加载/运行/Todo 状态、Thread 切换、未知状态降级和 reduced-motion class 契约均通过自动化验证。另在 `1280x840`、阈值上下和 `820x620` 完成深浅主题与 reduced-motion 视觉检查；未实现 Working folders、Context、Sources、Usage、Todo 编辑、宽度拖拽、overlay 或跨重启 UI 持久化。
````

Run the documentation gate and commit the two evidence-dependent files:

```powershell
cd D:\AI\Opendesign
git diff --check -- docs/current-architecture.md docs/DEVELOPMENT_TESTING.md
git add -- docs/current-architecture.md docs/DEVELOPMENT_TESTING.md
git diff --cached --name-only
git commit -m "docs: record run status panel verification"
```

Expected staged paths: exactly `docs/current-architecture.md` and `docs/DEVELOPMENT_TESTING.md`.

- [ ] **Step 7: Refresh the code graph without delegation**

```powershell
cd D:\AI\Opendesign
graphify update .
```

Expected: the incremental AST update completes without spawning subagents and records the new `runStatus` files and relationships.

If `graphify` is not on `PATH`, use the interpreter recorded by the project:

```powershell
cd D:\AI\Opendesign
$graphifyPython = Get-Content -LiteralPath graphify-out/.graphify_python -Raw
& $graphifyPython -m graphify update .
```

- [ ] **Step 8: Commit only generated graph changes when present**

```powershell
cd D:\AI\Opendesign
git status --short -- graphify-out
git add -- graphify-out
git diff --cached --name-only
git commit -m "chore: refresh graph for run status panel"
```

Expected: the commit contains only `graphify-out/**`. If `graphify update .` produces no tracked diff, skip this commit.

- [ ] **Step 9: Perform the final verification gate before reporting completion**

Invoke `superpowers:verification-before-completion`, then run:

```powershell
cd D:\AI\Opendesign
git status --short
git log --oneline -6
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/RunStatusPanel.test.tsx src/test/RunStatusSection.test.tsx src/test/DeepAgentProgressSection.test.tsx src/test/AssistantShell.test.tsx src/test/WindowTitleBar.test.tsx
npm test -- --maxWorkers=1
npm run build
```

Expected: all test/build commands exit 0. Report any unrelated pre-existing dirty files separately; do not claim they were created or cleaned by this feature.

## Official References

- Approved design: `docs/superpowers/specs/2026-07-19-desktop-run-status-panel-design.md`
- Deep Agents Todo list: <https://docs.langchain.com/oss/python/deepagents/frontend/todo-list>
- assistant-ui LangChain React Runtime: <https://www.assistant-ui.com/docs/runtimes/langchain>
- Base UI Collapsible: <https://base-ui.com/react/components/collapsible>
