import type { ReactNode } from "react";
import { Thread } from "@/components/assistant-ui/thread";
import { DeepAgentApprovalPanel } from "./interrupts/DeepAgentApprovalPanel";
import { ThreadModelSelector } from "./ThreadModelSelector";

export function ThreadView({
  composerToolbar,
}: {
  composerToolbar?: ReactNode;
}) {
  return (
    <div className="flex h-full min-h-0 flex-col">
      <header className="flex h-12 shrink-0 items-center justify-end border-b px-4">
        <ThreadModelSelector />
      </header>
      <DeepAgentApprovalPanel />
      <div className="min-h-0 flex-1">
        <Thread composerToolbar={composerToolbar} />
      </div>
    </div>
  );
}
