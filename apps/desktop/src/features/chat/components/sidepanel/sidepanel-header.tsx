"use client";
import { Button } from "@/components/ui/button";
import { Bot, X } from "lucide-react";
import { useSidePanel } from "./sidepanel-context";
import { useTaskIndex } from "@/features/chat/components/task-presentation";
export function SidePanelHeader() {
  const panel = useSidePanel();
  const index = useTaskIndex();
  const selected = index.entries.find((entry) =>
    panel.selection?.taskId
      ? entry.selection.taskId === panel.selection.taskId
      : entry.selection.toolCallId === panel.selection?.toolCallId,
  );
  return (
    <header className="flex h-12 shrink-0 items-center gap-2 border-b px-4">
      <div
        className="flex min-w-0 flex-1 items-center"
        role="tablist"
        aria-label="右侧栏"
      >
        {selected && (
          <div className="flex min-w-0 items-center gap-1.5 rounded-full bg-muted pl-2">
            <span
              role="tab"
              aria-selected="true"
              className="flex items-center gap-1.5 text-xs"
            >
              <Bot aria-hidden="true" className="size-3.5" />
              子智能体
            </span>
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label="关闭子智能体标签"
              onClick={() => {
                panel.clearSelection();
                panel.onOpenChange(false);
                queueMicrotask(() =>
                  document
                    .querySelector<HTMLButtonElement>(
                      "[data-subagent-selector-trigger]",
                    )
                    ?.focus(),
                );
              }}
            >
              <X aria-hidden="true" className="size-3" />
            </Button>
          </div>
        )}
      </div>
      {selected?.delegated && (
        <span className="truncate text-xs text-muted-foreground">
          {[
            selected.delegated.model.split(":").at(-1),
            selected.delegated.reasoningEffort,
          ]
            .filter(Boolean)
            .join(" · ")}
        </span>
      )}
    </header>
  );
}
