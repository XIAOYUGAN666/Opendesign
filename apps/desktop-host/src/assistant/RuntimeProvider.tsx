import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import type { PropsWithChildren } from "react";

const DEFAULT_AGENT_API_URL = "http://127.0.0.1:2024";
const DEFAULT_ASSISTANT_ID = "agent";

export function RuntimeProvider({ children }: PropsWithChildren) {
  const runtime = useStreamRuntime({
    apiUrl: DEFAULT_AGENT_API_URL,
    assistantId: DEFAULT_ASSISTANT_ID,
  });

  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}
