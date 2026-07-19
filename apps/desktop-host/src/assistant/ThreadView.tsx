import type { ReactNode } from "react";
import { Thread } from "@/components/assistant-ui/thread";
import { LangChainInterruptPanel } from "./interrupts/LangChainInterruptPanel";
import { LangGraphRunConfigProvider } from "./interrupts/LangGraphRunConfigProvider";
import { ThreadModelSelector } from "./ThreadModelSelector";

export function ThreadView({
  composerToolbar,
}: {
  composerToolbar?: ReactNode;
}) {
  return (
    <LangGraphRunConfigProvider>
      <div className="flex h-full min-h-0 w-full min-w-0 flex-1 flex-col">
        <LangChainInterruptPanel />
        <div className="min-h-0 min-w-0 flex-1">
          <Thread
            composerToolbar={composerToolbar}
            composerModelSelector={<ThreadModelSelector />}
          />
        </div>
      </div>
    </LangGraphRunConfigProvider>
  );
}
