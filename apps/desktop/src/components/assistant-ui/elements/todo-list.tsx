"use client";

import {
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ComponentProps,
} from "react";
import { useAuiState } from "@assistant-ui/react";
import {
  useLangChainError,
  useLangChainInterruptState,
  useLangChainState,
} from "@assistant-ui/react-langchain";
import { CheckIcon, ChevronDownIcon, ListTodoIcon, Loader2Icon } from "lucide-react";
import { Card } from "@/components/ui/card";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { Spinner } from "@/components/ui/spinner";
import { cn } from "@/lib/utils";
import { mono } from "./surfaces";

export type TodoStatus = "pending" | "active" | "done";

export interface TodoItem {
  id: string;
  text: string;
  status: TodoStatus;
}

export function TodoList({
  items,
  revision,
  className,
  ...props
}: Omit<ComponentProps<"div">, "children" | "items" | "revision"> & {
  items: readonly TodoItem[];
  revision?: number;
}) {
  const done = items.filter((item) => item.status === "done").length;

  return (
    <div
      data-slot="todo-list"
      className={cn("flex w-full max-w-sm flex-col gap-3", className)}

      {...props}
    >
      <div className="flex items-baseline justify-between">
        <span className="text-body font-medium">Todos</span>
        <span className={cn(mono, "text-[var(--ds-text-subtle)] tabular-nums")}>
          {revision === undefined
            ? `${done}/${items.length}`
            : `${done}/${items.length} · rev ${revision}`}
        </span>
      </div>
      <ul className="flex flex-col gap-1">
        {items.map((item) => (
          <li
            key={item.id}
            className="fade-in slide-in-from-bottom-1 animate-in fill-mode-both flex items-start gap-2.5 py-0.5 text-body duration-300"
          >
            <span className="flex size-4 h-5 shrink-0 items-center justify-center">
              {item.status === "done" ? (
                <span className="border-foreground/20 bg-foreground/[0.06] flex size-3.5 items-center justify-center rounded-[var(--ds-radius-small)] border">
                  <CheckIcon className="text-[var(--ds-text-subtle)] size-2.5" />
                </span>
              ) : item.status === "active" ? (
                <Loader2Icon className="size-3.5 animate-spin text-[var(--ds-icon-brand)] motion-reduce:animate-none" />
              ) : (
                <span
                  aria-hidden
                  className="border-foreground/15 size-3.5 rounded-[var(--ds-radius-small)] border"
                />
              )}
            </span>
            <span
              className={cn(
                "min-w-0 flex-1 leading-5 break-words",
                item.status === "done" &&
                  "text-[var(--ds-text-subtle)] line-through decoration-[1.5px]",
                item.status === "active" && "text-[var(--ds-text)]",
                item.status === "pending" && "text-[var(--ds-text-subtle)]",
              )}
            >
              {item.text}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

// LangChain's official Todo output has content/status, but no persistent row ID.
// These keys identify display rows only; the graph remains the source of truth.
export function readTodoItems(value: unknown): TodoItem[] | undefined {
  if (value == null) return [];
  if (!Array.isArray(value)) return undefined;

  const occurrences = new Map<string, number>();
  const items: TodoItem[] = [];
  for (const todo of value) {
    if (
      todo == null ||
      typeof todo !== "object" ||
      typeof todo.content !== "string"
    ) {
      return undefined;
    }
    let status: TodoStatus;
    switch (todo.status) {
      case "pending":
        status = "pending";
        break;
      case "in_progress":
        status = "active";
        break;
      case "completed":
        status = "done";
        break;
      default:
        return undefined;
    }
    const occurrence = occurrences.get(todo.content) ?? 0;
    occurrences.set(todo.content, occurrence + 1);
    items.push({
      id: JSON.stringify([todo.content, occurrence]),
      text: todo.content,
      status,
    });
  }
  return items;
}

// Product composition lives beside the registry element by design. Do not add
// a second todo store: this hook follows the active LangGraph thread's values.
export function TodoListCard() {
  const rawTodos = useLangChainState<unknown>("todos");
  const threadId = useAuiState((s) => s.threads.mainThreadId);
  const isLoading = useAuiState((s) => s.thread.isLoading);
  const isRunning = useAuiState((s) => s.thread.isRunning);
  const error = useLangChainError();
  const interrupt = useLangChainInterruptState();
  const items = useMemo(() => readTodoItems(rawTodos), [rawTodos]);

  if (isLoading) return null;
  if (!items) {
    return (
      <span role="status" className="text-body-small text-muted-foreground mx-auto">
        任务列表暂不可用
      </span>
    );
  }
  if (items.length === 0) return null;

  const done = items.filter((item) => item.status === "done").length;
  const current =
    items.find((item) => item.status === "active") ??
    items.find((item) => item.status === "pending");
  return (
    <TodoCard
      key={threadId}
      items={items}
      done={done}
      summary={current?.text ?? "任务已完成"}
      running={isRunning && !error && !interrupt && Boolean(current)}
      status={error ? "更新中断" : !isRunning && current && !interrupt ? "未完成" : undefined}
    />
  );
}

const VISIBLE_TASK_LIMIT = 6;

function TodoTitle({ id, text }: { id?: string; text: string }) {
  const viewportRef = useRef<HTMLSpanElement>(null);
  const textRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const viewport = viewportRef.current;
    const title = textRef.current;
    if (!viewport || !title) return;

    let timer: number | undefined;
    let animation: Animation | undefined;
    const reset = () => {
      window.clearTimeout(timer);
      animation?.cancel();
      title.removeAttribute("data-reading");
    };

    const start = (event: PointerEvent) => {
      if (event.pointerType === "touch") return;
      timer = window.setTimeout(() => {
        const distance = title.scrollWidth - title.clientWidth;
        if (distance <= 0) return;
        const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        title.setAttribute("data-reading", "");
        animation = title.animate(
          [{ transform: "translateX(0)" }, { transform: `translateX(-${distance}px)` }],
          { duration: reducedMotion ? 0 : (distance / 40) * 1000, fill: "forwards" },
        );
      }, 450);
    };

    viewport.addEventListener("pointerenter", start);
    viewport.addEventListener("pointerleave", reset);
    return () => {
      reset();
      viewport.removeEventListener("pointerenter", start);
      viewport.removeEventListener("pointerleave", reset);
    };
  }, [text]);

  return (
    <span ref={viewportRef} className="block min-w-0 flex-1 overflow-hidden">
      <span
        ref={textRef}
        id={id}
        className="block truncate data-[reading]:overflow-visible data-[reading]:text-clip"
      >
        {text}
      </span>
    </span>
  );
}

function TodoCard({
  items,
  done,
  summary,
  running,
  status,
}: {
  items: readonly TodoItem[];
  done: number;
  summary: string;
  running: boolean;
  status: string | undefined;
}) {
  const [open, setOpen] = useState(true);
  const summaryId = useId();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const revealOnOpen = useRef(true);
  const scrollable = items.length > VISIBLE_TASK_LIMIT;

  useLayoutEffect(() => {
    const scroller = scrollRef.current;
    const list = listRef.current;
    if (!open || !scroller || !list) return;
    const firstRows = Array.from(list.children).slice(0, VISIBLE_TASK_LIMIT);
    const lastVisible = firstRows.at(-1);
    function measure() {
      if (!scroller || !list || !lastVisible) return;
      if (scrollable) {
        const height =
          lastVisible.getBoundingClientRect().bottom - list.getBoundingClientRect().top;
        scroller.style.maxBlockSize = `min(${height}px, 45dvh)`;
      }
      if (scroller.scrollHeight > scroller.clientHeight) {
        scroller.tabIndex = 0;
      } else {
        scroller.removeAttribute("tabindex");
      }
    }
    measure();

    if (revealOnOpen.current) {
      revealOnOpen.current = false;
      const active = list.querySelector('[aria-current="step"]');
      if (active) {
        const viewport = scroller.getBoundingClientRect();
        const row = active.getBoundingClientRect();
        if (row.top < viewport.top) scroller.scrollTop += row.top - viewport.top;
        else if (row.bottom > viewport.bottom)
          scroller.scrollTop += row.bottom - viewport.bottom;
      }
    }
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(scroller);
    observer.observe(list);
    if (scrollable) firstRows.forEach((row) => observer.observe(row));
    return () => observer.disconnect();
  }, [items, open, scrollable]);

  return (
    <Card
      data-slot="todo-list-card"
      className="mx-auto w-9/10 gap-0 p-0 ring-inset"
    >
      <Collapsible
        open={open}
        onOpenChange={(next) => {
          revealOnOpen.current = next;
          setOpen(next);
        }}
        onKeyDown={(event) => {
          if (event.key !== "Escape" || !open) return;
          event.stopPropagation();
          setOpen(false);
          triggerRef.current?.focus();
        }}
      >
        <CollapsibleTrigger
          ref={triggerRef}
          aria-label={`${open ? "收起" : "查看"}任务列表，${done}/${items.length} 项已完成${!open && running ? "，执行中" : ""}`}
          aria-describedby={open ? undefined : summaryId}
          className="text-body grid min-h-11 w-full cursor-pointer grid-cols-[var(--ds-space-200)_minmax(0,1fr)_auto_var(--ds-space-150)] items-center gap-(--ds-space-100) rounded-[var(--ds-radius-large)] px-(--ds-space-150) py-(--ds-space-075) text-start font-semibold hover:bg-[var(--ds-background-neutral-subtle-hovered)] focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[var(--ds-border-focused)]"
        >
          {!open && running ? (
            <Spinner role="presentation" aria-hidden="true" aria-label={undefined} className="text-[var(--ds-icon-brand)]" />
          ) : (
            <ListTodoIcon aria-hidden="true" className="size-4 text-[var(--ds-icon-subtle)]" />
          )}
          {open ? <span>任务列表</span> : <TodoTitle id={summaryId} text={summary} />}
          <span className="text-body-small min-w-9 rounded-[var(--ds-radius-large)] bg-muted px-(--ds-space-075) text-center font-medium tabular-nums text-muted-foreground">
            {done}/{items.length}
          </span>
          <ChevronDownIcon aria-hidden="true" className={cn("size-3 text-[var(--ds-icon-subtle)]", open && "rotate-180")} />
        </CollapsibleTrigger>
        {status && <span role="status" className="sr-only">{status}</span>}
        <CollapsibleContent className="border-t border-border py-(--ds-space-050)">
          <div
            ref={scrollRef}
            role="region"
            aria-label="任务列表内容"
            style={!scrollable ? { maxBlockSize: "45dvh" } : undefined}
            className="overflow-y-auto overscroll-y-contain [scrollbar-color:var(--ds-border-input)_transparent] [scrollbar-width:thin] focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[var(--ds-border-focused)]"
          >
            <ul ref={listRef} aria-label="任务列表" className="px-(--ds-space-050)">
              {items.map(({ id, text, status: itemStatus }) => (
                <li
                  key={id}
                  aria-current={itemStatus === "active" ? "step" : undefined}
                  className={cn(
                    "relative flex min-h-8 items-start gap-(--ds-space-100) rounded-[var(--ds-radius-large)] px-(--ds-space-100) py-(--ds-space-075) leading-5 text-muted-foreground",
                    itemStatus === "active" &&
                      "bg-[var(--ds-background-selected)] font-semibold text-foreground before:absolute before:inset-y-(--ds-space-075) before:start-0 before:w-0.5 before:rounded-full before:bg-[var(--ds-icon-brand)]",
                  )}
                >
                  <span className="flex size-4 h-5 shrink-0 items-center justify-center" role="img" aria-label={itemStatus === "done" ? "已完成" : itemStatus === "active" ? "当前步骤" : "待执行"}>
                    {itemStatus === "active" ? (
                      <Loader2Icon aria-hidden="true" className={cn("size-3.5 text-[var(--ds-icon-brand)]", running && "animate-spin motion-reduce:animate-none")} />
                    ) : (
                      <span aria-hidden="true" className={cn("flex size-3.5 items-center justify-center rounded-[var(--ds-radius-small)] border border-[var(--ds-border-input)]", itemStatus === "done" && "border-border bg-muted")}>
                        {itemStatus === "done" && <CheckIcon className="size-2.5 text-[var(--ds-icon-subtle)]" />}
                      </span>
                    )}
                  </span>
                  <TodoTitle text={text} />
                </li>
              ))}
            </ul>
          </div>
        </CollapsibleContent>
      </Collapsible>
    </Card>
  );
}
