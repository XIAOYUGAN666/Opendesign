"use client";

import { Thread } from "@/components/assistant-ui/elements/thread.aui";
import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";

export type MyAssistantProps = {
  apiUrl: string;
  assistantId: string;
};

export function MyAssistant({ apiUrl, assistantId }: MyAssistantProps) {
  const runtime = useStreamRuntime({ apiUrl, assistantId });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <Thread />
    </AssistantRuntimeProvider>
  );
}
