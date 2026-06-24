import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useLangGraphRuntime } from "@assistant-ui/react-langgraph";
import { Client } from "@langchain/langgraph-sdk";
import type { PropsWithChildren } from "react";
import { createAgentLangGraphStream } from "./langGraphStream";
import {
  createLangGraphThreadListAdapter,
  interruptsFromThreadState,
  messagesFromThreadState,
} from "./langGraphThreads";

const client = new Client({ apiUrl: "http://127.0.0.1:2024" });
const stream = createAgentLangGraphStream({
  client,
  assistantId: "agent",
});
const threadListAdapter = createLangGraphThreadListAdapter({
  assistantId: "agent",
  client,
  titleAssistantId: "title",
});

async function loadThread(externalId: string, config?: { signal: AbortSignal }) {
  const state = await client.threads.getState(
    externalId,
    undefined,
    config ? { signal: config.signal } : undefined,
  );
  return {
    messages: messagesFromThreadState(state),
    interrupts: interruptsFromThreadState(state),
  };
}

export function RuntimeProvider({ children }: PropsWithChildren) {
  const runtime = useLangGraphRuntime({
    load: loadThread,
    stream,
    unstable_allowCancellation: true,
    unstable_threadListAdapter: threadListAdapter,
  });

  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}
