import { useLangChainState } from "@assistant-ui/react-langchain";
import { CheckIcon, CircleIcon, LoaderCircleIcon } from "lucide-react";
import type { ReactElement } from "react";

type DeepAgentTodo = {
  content: string;
  status: "pending" | "in_progress" | "completed";
};

const statusIcon = {
  pending: <CircleIcon className="size-3.5" />,
  in_progress: <LoaderCircleIcon className="size-3.5 animate-spin" />,
  completed: <CheckIcon className="size-3.5" />,
} satisfies Record<DeepAgentTodo["status"], ReactElement>;

export function DeepAgentTodoList() {
  const todos = useLangChainState<DeepAgentTodo[]>("todos", []);
  if (todos.length === 0) return null;

  return (
    <aside className="border-border/60 bg-background/95 w-72 shrink-0 border-l p-3">
      <div className="text-muted-foreground mb-2 text-xs font-medium">任务进度</div>
      <ol className="space-y-1.5">
        {todos.map((todo, index) => (
          <li
            key={`${todo.status}-${index}-${todo.content}`}
            className="flex min-w-0 items-start gap-2 text-sm"
          >
            <span className="text-muted-foreground mt-0.5">{statusIcon[todo.status]}</span>
            <span className="min-w-0 flex-1 break-words">{todo.content}</span>
          </li>
        ))}
      </ol>
    </aside>
  );
}
