"use client";

import { useAuiState } from "@assistant-ui/react";
import { useState, useEffect, useRef, type ReactNode } from "react";

import { useOptionalAgentServerRuntime } from "@/lib/backend/lifecycle/agent-runtime";
import { ChatHeader } from "@/features/chat/components/chat-header";
import { TaskPresentationProvider } from "@/features/chat/components/task-presentation";
import {
  SidePanelProvider,
  useSidePanel,
} from "@/features/chat/components/sidepanel/sidepanel-context";
import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "@/components/ui/resizable";

import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";

type ChatPanelsProps = {
  readonly sidepanel: ReactNode;
  readonly sidepanelVisible: boolean;
  readonly onOpenChange?: (open: boolean) => void;
  readonly children: ReactNode;
};

function ChatPanels({
  sidepanel,
  sidepanelVisible,
  children,
  onOpenChange,
}: ChatPanelsProps) {
  const host = useRef<HTMLDivElement>(null);
  const [wide, setWide] = useState(true);
  useEffect(() => {
    const node = host.current;
    if (!node || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) =>
      setWide(
        entry.contentRect.width >=
          56 *
            (parseFloat(getComputedStyle(document.documentElement).fontSize) ||
              16),
      ),
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);
  return (
    <div ref={host} className="h-full min-w-0">
      <ResizablePanelGroup className="h-full" orientation="horizontal">
        <ResizablePanel defaultSize="60%" minSize="24rem">
          <section
            aria-label="对话区域"
            className="flex h-full min-h-0 min-w-0 flex-col overflow-hidden"
          >
            <ChatHeader />
            <div className="min-h-0 min-w-0 flex-1 overflow-hidden">
              {children}
            </div>
          </section>
        </ResizablePanel>
        {sidepanelVisible && wide ? (
          <>
            <ResizableHandle aria-label="调整对话与右侧栏宽度" withHandle />
            <ResizablePanel defaultSize="40%" minSize="22rem">
              {sidepanel}
            </ResizablePanel>
          </>
        ) : null}
      </ResizablePanelGroup>
      {!wide && (
        <Sheet open={sidepanelVisible} onOpenChange={onOpenChange}>
          <SheetContent
            showCloseButton={false}
            className="data-[side=right]:w-full data-[side=right]:sm:max-w-xl"
          >
            <SheetTitle className="sr-only">子智能体会话</SheetTitle>
            {sidepanel}
          </SheetContent>
        </Sheet>
      )}
    </div>
  );
}

function ReadyChatPanels({
  sidepanel,
  children,
}: {
  readonly sidepanel: ReactNode;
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

  const runtime = useOptionalAgentServerRuntime();
  const connection =
    runtime?.state.phase === "ready" ? runtime.state.connection : undefined;
  const connectionKey = `${connection?.agentServerUrl ?? "default"}|${connection?.assistantId ?? "agent"}`;
  return (
    <SidePanelProvider owner={{ connectionKey, threadId, remoteId }}>
      <TaskPresentationProvider connection={connection}>
        <OwnedPanels sidepanel={sidepanel} isEmpty={isEmpty}>
          {children}
        </OwnedPanels>
      </TaskPresentationProvider>
    </SidePanelProvider>
  );
}

function OwnedPanels({
  sidepanel,
  isEmpty,
  children,
}: {
  sidepanel: ReactNode;
  isEmpty: boolean;
  children: ReactNode;
}) {
  const panel = useSidePanel();
  return (
    <ChatPanels
      sidepanel={sidepanel}
      sidepanelVisible={!isEmpty && panel.open}
      onOpenChange={panel.onOpenChange}
    >
      {children}
    </ChatPanels>
  );
}

const NOOP_OPEN_CHANGE = () => undefined;

export function ChatLayout({
  children,
  sidepanel,
}: {
  children: ReactNode;
  sidepanel: ReactNode;
}) {
  const runtime = useOptionalAgentServerRuntime();

  return (
    <div className="h-full min-h-0 min-w-0 overflow-hidden">
      {runtime?.state.phase === "ready" ? (
        <ReadyChatPanels sidepanel={sidepanel}>{children}</ReadyChatPanels>
      ) : (
        <SidePanelProvider onOpenChange={NOOP_OPEN_CHANGE} open={false}>
          <ChatPanels sidepanel={sidepanel} sidepanelVisible={false}>
            {children}
          </ChatPanels>
        </SidePanelProvider>
      )}
    </div>
  );
}
