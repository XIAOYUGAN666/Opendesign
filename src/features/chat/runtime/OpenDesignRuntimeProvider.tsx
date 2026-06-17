import type { ReactNode } from "react";
import { useMemo } from "react";
import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";

import { createOpenDesignAttachmentAdapter } from "../features/attachments/OpenDesignAttachmentAdapter";

type OpenDesignRuntimeProviderProps = {
  children: ReactNode;
  threadId: string | null;
  onThreadId: (threadId: string) => void;
};

export function OpenDesignRuntimeProvider({
  children,
  threadId,
  onThreadId,
}: OpenDesignRuntimeProviderProps) {
  const attachments = useMemo(
    () => createOpenDesignAttachmentAdapter({ threadId: threadId || "thread-local" }),
    [threadId],
  );
  const runtime = useStreamRuntime({
    apiUrl: "http://127.0.0.1:2024",
    assistantId: "agent",
    threadId,
    onThreadId,
    messagesKey: "messages",
    adapters: {
      attachments,
    },
  });

  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}
