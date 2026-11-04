"use client";

import type { ComponentProps } from "react";
import { useAuiState } from "@assistant-ui/react";
import {
  useLangChainError,
  useLangChainInterruptState,
  useLangChainState,
} from "@assistant-ui/react-langchain";
import { CheckIcon, ListTodoIcon, Loader2Icon } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Popover,
  PopoverContent,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover";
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
export function TodoListPopover() {
  const rawTodos = useLangChainState<unknown>("todos");
  const threadId = useAuiState((s) => s.threads.mainThreadId);
  const isLoading = useAuiState((s) => s.thread.isLoading);
  const isRunning = useAuiState((s) => s.thread.isRunning);
  const error = useLangChainError();
  const interrupt = useLangChainInterruptState();
  const items = readTodoItems(rawTodos);

  if (isLoading) return null;
  if (!items) {
    return (
      <span role="status" className="text-muted-foreground truncate text-xs">
        任务列表暂不可用
      </span>
    );
  }
  if (items.length === 0) return null;

  const done = items.filter((item) => item.status === "done").length;
  const current =
    items.find((item) => item.status === "active") ??
    items.find((item) => item.status === "pending");
  const stateLabel = error
    ? "更新中断"
    : interrupt
      ? "等待确认"
      : !isRunning && done < items.length
        ? "未完成"
        : undefined;

  return (
    <Popover key={threadId}>
      <PopoverTrigger
        openOnHover
        delay={200}
        closeDelay={150}
        render={<Button variant="outline" size="sm" />}
        aria-label={`查看任务列表，${done}/${items.length} 项已完成`}
        className="h-9 min-w-0 max-w-full gap-2 rounded-full"
      >
        <ListTodoIcon data-icon="inline-start" />
        <span className="min-w-0 truncate">
          {stateLabel ?? current?.text ?? "任务已完成"}
        </span>
        <span className="shrink-0 tabular-nums">
          {done}/{items.length}
        </span>
      </PopoverTrigger>
      <PopoverContent
        side="top"
        align="start"
        sideOffset={8}
        className="max-h-(--available-height) w-80 max-w-[calc(100vw-2rem)] overflow-y-auto p-4"
      >
        <PopoverTitle className="sr-only">任务列表</PopoverTitle>
        {stateLabel && (
          <p role="status" className="text-muted-foreground text-xs">
            {stateLabel}
          </p>
        )}
        <TodoList
          items={items}
          className={cn(
            "max-w-none",
            !isRunning && "[&_svg.animate-spin]:animate-none",
          )}
        />
      </PopoverContent>
    </Popover>
  );
}
