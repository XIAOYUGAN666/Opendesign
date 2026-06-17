import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { unstable_createLangGraphStream, useLangGraphRuntime } from "@assistant-ui/react-langgraph";
import { Client } from "@langchain/langgraph-sdk";
import type { PropsWithChildren } from "react";

const client = new Client({ apiUrl: "http://127.0.0.1:2024" });
const stream = unstable_createLangGraphStream({
  client,
  assistantId: "agent",
});

export function RuntimeProvider({ children }: PropsWithChildren) {
  const runtime = useLangGraphRuntime({
    stream,
  });

  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}
