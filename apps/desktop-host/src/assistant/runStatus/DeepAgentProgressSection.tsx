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
          aria-label="任务正在执行"
          className="flex items-center gap-2 text-sm text-muted-foreground"
        >
          <LoaderCircleIcon className="size-4 animate-spin motion-reduce:animate-none" />
          <span>任务正在执行…</span>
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
