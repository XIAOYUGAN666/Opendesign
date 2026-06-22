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
      <DeepAgentApprovalPanel />
      <div className="min-h-0 flex-1">
        <Thread
          composerToolbar={composerToolbar}
          composerModelSelector={<ThreadModelSelector />}
        />
      </div>
    </div>
  );
}
