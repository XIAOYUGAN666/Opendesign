"use client";

import { useAuiState } from "@assistant-ui/react";
import { LoaderCircle, PanelRight } from "lucide-react";

import { useOptionalAgentServerRuntime } from "@/lib/backend/lifecycle/agent-runtime";
import { useSidePanel } from "./sidepanel/sidepanel-context";
import { SubagentSelector } from "./task-presentation";
import { Button } from "@/components/ui/button";
import { useThreadLoading } from "@/features/chat/components/thread-loading-context";
const NEW_THREAD_TITLE = "新对话";

function ActiveThreadTitle() {
  return useAuiState(
    (state) =>
      state.threads.threadItems.find(
        (thread) => thread.id === state.threads.mainThreadId,
      )?.title || NEW_THREAD_TITLE,
  );
}

function ReadyChatHeader({
  sidePanel,
}: {
  readonly sidePanel: { open: boolean; onOpenChange: (open: boolean) => void };
}) {
  const isEmpty = useAuiState((state) => state.thread.isEmpty);

  if (isEmpty) return null;

  return (
    <header className="flex h-12 shrink-0 items-center border-b border-border px-4">
      <h1 className="min-w-0 truncate text-heading-xxsmall">
        <ActiveThreadTitle />
      </h1>
      <div className="ml-auto flex shrink-0 items-center gap-2">
        <SubagentSelector />
        <Button
          aria-label={sidePanel.open ? "收起右侧栏" : "打开右侧栏"}
          aria-pressed={sidePanel.open}
          onClick={() => sidePanel.onOpenChange(!sidePanel.open)}
          size="icon-sm"
          variant="ghost"
        >
          <PanelRight aria-hidden="true" />
        </Button>
      </div>
    </header>
  );
}

export function ChatHeader() {
  const threadLoading = useThreadLoading();
  const sidePanel = useSidePanel();
  const runtime = useOptionalAgentServerRuntime();

  if (runtime?.state.phase !== "ready") return null;
  if (
    threadLoading &&
    threadLoading.state.phase !== "ready" &&
    !(
      threadLoading.state.phase === "loading" &&
      threadLoading.state.historyReady &&
      !threadLoading.state.showLoading
    )
  )
    return null;

  return <ReadyChatHeader sidePanel={sidePanel} />;
}
