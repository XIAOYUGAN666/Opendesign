import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useLangGraphRuntime } from "@assistant-ui/react-langgraph";
import { Client } from "@langchain/langgraph-sdk";
import type { PropsWithChildren } from "react";
import { createAgentLangGraphStream } from "./langGraphStream";

const client = new Client({ apiUrl: "http://127.0.0.1:2024" });
const stream = createAgentLangGraphStream({
  client,
  assistantId: "agent",
});

export function RuntimeProvider({ children }: PropsWithChildren) {
  const runtime = useLangGraphRuntime({
    stream,
  });

  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}
