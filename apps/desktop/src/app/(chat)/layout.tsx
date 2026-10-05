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
import {
  readPersistedArtifactVisibility,
  writePersistedArtifactVisibility,
} from "@/lib/chat/artifact-visibility-preference";

type ChatPanelsProps = {
  readonly artifact: ReactNode;
  readonly artifactVisible: boolean;
  readonly children: ReactNode;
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
  children,
}: {
  readonly artifact: ReactNode;
  readonly children: ReactNode;
}) {
  const isEmpty = useAuiState((state) => state.thread.isEmpty);
  const activeThread = useAuiState((state) =>
    state.threads.threadItems.find(
      (thread) => thread.id === state.threads.mainThreadId,
    ),
  );
  const mainThreadId = useAuiState((state) => state.threads.mainThreadId);
  const threadId = activeThread?.id ?? mainThreadId;
  const remoteId = activeThread?.remoteId;

  const [localVisibility, setLocalVisibility] = useState<
    Record<string, boolean>
  >({});
  const [persistedVisibility, setPersistedVisibility] = useState<
    Record<string, boolean>
  >(readPersistedArtifactVisibility);

  const isCurrentOpen =
    (threadId ? localVisibility[threadId] : undefined) ??
    (remoteId ? localVisibility[remoteId] : undefined) ??
    (threadId ? persistedVisibility[threadId] : undefined) ??
    (remoteId ? persistedVisibility[remoteId] : undefined) ??
    false;

  const onArtifactOpenChange = useCallback(
    (nextOpen: boolean) => {
      const keys = [threadId, remoteId].filter((id): id is string =>
        Boolean(id),
      );
      if (keys.length === 0) return;

      setLocalVisibility((prev) => {
        const next = { ...prev };
        for (const key of keys) {
          next[key] = nextOpen;
        }
        return next;
      });

      setPersistedVisibility((prev) => {
        const next = { ...prev };
        for (const key of keys) {
          next[key] = nextOpen;
        }
        writePersistedArtifactVisibility(next);
        return next;
      });
    },
    [remoteId, threadId],
  );

  return (
    <ArtifactVisibilityProvider
      onOpenChange={onArtifactOpenChange}
      open={isCurrentOpen}
    >
      <ChatPanels
        artifact={artifact}
        artifactVisible={!isEmpty && isCurrentOpen}
      >
        {children}
      </ChatPanels>
    </ArtifactVisibilityProvider>
  );
}

const NOOP_OPEN_CHANGE = () => undefined;

export default function ChatLayout({
  children,
  artifact,
}: {
  children: ReactNode;
  artifact: ReactNode;
}) {
  const runtime = useOptionalAgentServerRuntime();

  return (
    <div className="h-full min-h-0 min-w-0 overflow-hidden">
      {runtime?.state.phase === "ready" ? (
        <ReadyChatPanels artifact={artifact}>{children}</ReadyChatPanels>
      ) : (
        <ArtifactVisibilityProvider
          onOpenChange={NOOP_OPEN_CHANGE}
          open={false}
        >
          <ChatPanels artifact={artifact} artifactVisible={false}>
            {children}
          </ChatPanels>
        </ArtifactVisibilityProvider>
      )}
    </div>
  );
}
