import type { ReactNode } from "react";
import { ThreadList } from "@/components/assistant-ui/thread-list";
import { ThreadView } from "@/assistant/ThreadView";

export function AssistantShell({ toolsPanel }: { toolsPanel?: ReactNode }) {
  return (
    <main className="bg-background text-foreground flex h-dvh min-h-0 overflow-hidden">
      <aside
        aria-label="MCP 与历史会话"
        className="bg-muted/30 flex w-72 shrink-0 flex-col border-r"
      >
        {toolsPanel ? <div className="border-b p-3">{toolsPanel}</div> : null}
        <div className="min-h-0 flex-1 overflow-y-auto p-2">
          <ThreadList />
        </div>
      </aside>
      <section className="min-w-0 flex-1">
        <ThreadView />
      </section>
    </main>
  );
}
