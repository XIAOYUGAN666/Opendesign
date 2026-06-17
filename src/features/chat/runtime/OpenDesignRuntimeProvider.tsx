import type { ReactNode } from "react";
import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";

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
  const runtime = useStreamRuntime({
    apiUrl: "http://127.0.0.1:2024",
    assistantId: "agent",
    threadId,
    onThreadId,
    messagesKey: "messages",
  });

  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}
