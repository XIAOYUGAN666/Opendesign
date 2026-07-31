import {
  AssistantRuntimeProvider,
  Tools,
  useAui,
} from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import { Client } from "@langchain/langgraph-sdk";
import { type PropsWithChildren } from "react";
import { ActiveThreadRuntimeLifecycle } from "./ActiveThreadRuntimeLifecycle";
import { ApprovalRuntimeProvider } from "./approval/ApprovalRuntimeProvider";
import { createAgentServerThreadListAdapter } from "./agentServerThreadListAdapter";
import { subagentToolkit } from "./subagents/TaskSubagentToolUI";

const DEFAULT_AGENT_API_URL = "http://127.0.0.1:2024";
const DEFAULT_ASSISTANT_ID = "agent";
const AGENT_SERVER_CATALOG_TIMEOUT_MS = 15_000;

const agentServerClient = new Client({
  apiUrl: DEFAULT_AGENT_API_URL,
  timeoutMs: AGENT_SERVER_CATALOG_TIMEOUT_MS,
});
const agentServerThreadListAdapter = createAgentServerThreadListAdapter(
  agentServerClient.threads,
  { graphId: DEFAULT_ASSISTANT_ID },
);

export function RuntimeProvider({ children }: PropsWithChildren) {
  const runtime = useStreamRuntime({
    apiUrl: DEFAULT_AGENT_API_URL,
    assistantId: DEFAULT_ASSISTANT_ID,
    unstable_threadListAdapter: agentServerThreadListAdapter,
  });
  const aui = useAui({ tools: Tools({ toolkit: subagentToolkit }) });

  return (
    <AssistantRuntimeProvider aui={aui} runtime={runtime}>
      <ActiveThreadRuntimeLifecycle />
      <ApprovalRuntimeProvider>{children}</ApprovalRuntimeProvider>
    </AssistantRuntimeProvider>
  );
}
