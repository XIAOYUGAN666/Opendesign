"use client";

import { useAuiState } from "@assistant-ui/react";
import { PanelRight } from "lucide-react";
import {
  createContext,
  useContext,
  useState,
  type PropsWithChildren,
} from "react";

import { useOptionalAgentServerRuntime } from "@/components/MyAssistant";
import { Button } from "@/components/ui/button";

const NEW_THREAD_TITLE = "新对话…";

type ArtifactVisibilityContextValue = {
  readonly open: boolean;
  readonly onOpenChange: (open: boolean) => void;
};

const ArtifactVisibilityContext = createContext<
  ArtifactVisibilityContextValue | undefined
>(undefined);

export function ArtifactVisibilityProvider({
  children,
  open,
  onOpenChange,
}: PropsWithChildren<ArtifactVisibilityContextValue>) {
  return (
    <ArtifactVisibilityContext.Provider value={{ onOpenChange, open }}>
      {children}
    </ArtifactVisibilityContext.Provider>
  );
}

function useArtifactVisibilityState(): ArtifactVisibilityContextValue {
  const context = useContext(ArtifactVisibilityContext);
  const [localOpen, setLocalOpen] = useState(true);

  return (
    context ?? {
      onOpenChange: setLocalOpen,
      open: localOpen,
    }
  );
}

function ActiveThreadTitle() {
  return useAuiState(
    (state) =>
      state.threads.threadItems.find(
        (thread) => thread.id === state.threads.mainThreadId,
      )?.title || NEW_THREAD_TITLE,
  );
}

function ReadyConversationHeader({
  artifactVisibility,
}: {
  readonly artifactVisibility: ArtifactVisibilityContextValue;
}) {
  const isEmpty = useAuiState((state) => state.thread.isEmpty);

  if (isEmpty) return null;

  return (
    <header className="flex h-12 shrink-0 items-center border-b border-border px-4">
      <h1 className="min-w-0 truncate text-sm font-medium">
        <ActiveThreadTitle />
      </h1>
      <Button
        aria-label={artifactVisibility.open ? "收起产物区域" : "打开产物区域"}
        aria-pressed={artifactVisibility.open}
        className="ml-auto"
        onClick={() =>
          artifactVisibility.onOpenChange(!artifactVisibility.open)
        }
        size="icon-sm"
        variant="ghost"
      >
        <PanelRight aria-hidden="true" />
      </Button>
    </header>
  );
}

export function ConversationHeader() {
  const artifactVisibility = useArtifactVisibilityState();
  const runtime = useOptionalAgentServerRuntime();

  if (runtime?.state.phase !== "ready") return null;

  return <ReadyConversationHeader artifactVisibility={artifactVisibility} />;
}
