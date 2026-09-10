"use client";

import { useAuiState } from "@assistant-ui/react";
import { useCallback, useState, type ReactNode } from "react";

import { useOptionalAgentServerRuntime } from "@/components/MyAssistant";
import { ArtifactVisibilityProvider } from "@/components/chat/conversation/conversation-header";
import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "@/components/ui/resizable";

type ChatPanelsProps = {
  readonly artifact: ReactNode;
  readonly artifactVisible: boolean;
  readonly children: ReactNode;
};

type ReadyChatPanelsProps = Omit<ChatPanelsProps, "artifactVisible"> & {
  readonly artifactOpen: boolean;
};

function ChatPanels({ artifact, artifactVisible, children }: ChatPanelsProps) {
  return (
    <ResizablePanelGroup className="h-full" orientation="horizontal">
      <ResizablePanel defaultSize="70%" minSize="40%" maxSize="80%">
        {children}
      </ResizablePanel>
      {artifactVisible ? (
        <>
          <ResizableHandle aria-label="调整对话与产物区域宽度" withHandle />
          <ResizablePanel defaultSize="30%" minSize="20%" maxSize="60%">
            {artifact}
          </ResizablePanel>
        </>
      ) : null}
    </ResizablePanelGroup>
  );
}

function ReadyChatPanels({
  artifact,
  artifactOpen,
  children,
}: ReadyChatPanelsProps) {
  const isEmpty = useAuiState((state) => state.thread.isEmpty);

  return (
    <ChatPanels artifact={artifact} artifactVisible={artifactOpen && !isEmpty}>
      {children}
    </ChatPanels>
  );
}

export default function ChatLayout({
  children,
  artifact,
}: {
  children: ReactNode;
  artifact: ReactNode;
}) {
  const [artifactOpen, setArtifactOpen] = useState(true);
  const runtime = useOptionalAgentServerRuntime();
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
        {runtime?.state.phase === "ready" ? (
          <ReadyChatPanels artifact={artifact} artifactOpen={artifactOpen}>
            {children}
          </ReadyChatPanels>
        ) : (
          <ChatPanels artifact={artifact} artifactVisible={artifactOpen}>
            {children}
          </ChatPanels>
        )}
      </div>
    </ArtifactVisibilityProvider>
  );
}
