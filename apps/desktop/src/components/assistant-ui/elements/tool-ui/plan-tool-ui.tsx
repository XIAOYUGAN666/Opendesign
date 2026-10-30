"use client";
import type { ToolCallMessagePartComponent } from "@assistant-ui/react";
import {
  TodoList,
  readTodoItems,
} from "@/components/assistant-ui/elements/todo-list";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import { ToolCallFrame } from "./tool-call-frame";
export const TodoToolUI: ToolCallMessagePartComponent = (part) => {
  const items = readTodoItems(part.args.todos);
  return (
    <ToolCallFrame part={part}>
      {items ? (
        <TodoList items={items} />
      ) : (
        <ToolFallback.Args argsText={part.argsText} />
      )}
      <ToolFallback.Result
        result={part.isError && part.artifact == null ? undefined : part.result}
        artifact={part.artifact}
      />
    </ToolCallFrame>
  );
};
