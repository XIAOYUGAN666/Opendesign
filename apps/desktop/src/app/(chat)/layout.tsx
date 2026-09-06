"use client";

import { useCallback, useState, type ReactNode } from "react";

import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "@/components/ui/resizable";
import { ArtifactVisibilityProvider } from "@/components/chat/conversation/conversation-header";

export default function ChatLayout({
  children,
  artifact,
}: {
  children: ReactNode;
  artifact: ReactNode;
}) {
  const [artifactOpen, setArtifactOpen] = useState(true);
  const onArtifactOpenChange = useCallback(
    (open: boolean) => setArtifactOpen(open),
    [],
  );

  return (
    <ArtifactVisibilityProvider
      onOpenChange={onArtifactOpenChange}
      open={artifactOpen}
    >
      <div className="h-full min-h-0 min-w-0 overflow-hidden">
        <ResizablePanelGroup className="h-full" orientation="horizontal">
          <ResizablePanel defaultSize="70%" minSize="40%" maxSize="80%">
            {children}
          </ResizablePanel>
          {artifactOpen ? (
            <>
              <ResizableHandle aria-label="调整对话与产物区域宽度" withHandle />
              <ResizablePanel defaultSize="30%" minSize="20%" maxSize="60%">
                {artifact}
              </ResizablePanel>
            </>
          ) : null}
        </ResizablePanelGroup>
      </div>
    </ArtifactVisibilityProvider>
  );
}
