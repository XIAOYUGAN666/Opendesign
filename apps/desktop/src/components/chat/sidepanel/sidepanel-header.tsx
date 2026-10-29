"use client";
import { Button } from "@/components/ui/button";
import { useSidePanel } from "./sidepanel-context";
import { useTaskIndex } from "@/components/chat/task-presentation";
export function SidePanelHeader() {
  const panel = useSidePanel();
  const index = useTaskIndex();
  return (
    <header className="flex h-12 shrink-0 items-center gap-2 border-b px-4">
      <h2 className="min-w-0 flex-1 truncate text-sm font-medium">
        {index.entries.find(
          (e) => e.selection.toolCallId === panel.selection?.toolCallId,
        )?.snapshot.name ?? "子智能体会话"}
      </h2>
      <span className="text-xs text-muted-foreground">只读</span>
      <Button
        variant="ghost"
        size="icon-sm"
        aria-label="关闭右侧栏"
        onClick={() => {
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
        ×
      </Button>
    </header>
  );
}
