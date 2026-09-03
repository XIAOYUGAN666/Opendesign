import type { ReactNode } from "react";

import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "@/components/ui/resizable";

export default function ChatLayout({
  children,
  artifact,
}: {
  children: ReactNode;
  artifact: ReactNode;
}) {
  return (
    <div className="h-full min-h-0 min-w-0 overflow-hidden">
      <ResizablePanelGroup className="h-full" orientation="horizontal">
        <ResizablePanel defaultSize={70} minSize={40}>
          {children}
        </ResizablePanel>
        <ResizableHandle aria-label="调整对话与产物区域宽度" withHandle />
        <ResizablePanel defaultSize={30} minSize={20}>
          {artifact}
        </ResizablePanel>
      </ResizablePanelGroup>
    </div>
  );
}
