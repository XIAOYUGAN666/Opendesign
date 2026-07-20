import {
  AssistantRuntimeProvider,
  Tools,
  useAui,
  useRemoteThreadListRuntime,
} from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import { useMemo, type PropsWithChildren } from "react";
import { createLangGraphThreadListAdapter } from "./langGraphThreadListAdapter";
import { ApprovalRuntimeProvider } from "./approval/ApprovalRuntimeProvider";
import { subagentToolkit } from "./subagents/TaskSubagentToolUI";

const DEFAULT_AGENT_API_URL = "http://127.0.0.1:2024";
const DEFAULT_ASSISTANT_ID = "agent";

export function RuntimeProvider({ children }: PropsWithChildren) {
  const initialThreadId = useMemo(() => crypto.randomUUID(), []);
  const threadListAdapter = useMemo(
    () =>
      createLangGraphThreadListAdapter({
        apiUrl: DEFAULT_AGENT_API_URL,
        assistantId: DEFAULT_ASSISTANT_ID,
      }),
    [],
  );
  const runtime = useRemoteThreadListRuntime({
    adapter: threadListAdapter,
    threadId: initialThreadId,
    runtimeHook: () =>
      useStreamRuntime({
        apiUrl: DEFAULT_AGENT_API_URL,
        assistantId: DEFAULT_ASSISTANT_ID,
      }),
  });
  const aui = useAui({ tools: Tools({ toolkit: subagentToolkit }) });

  return (
    <AssistantRuntimeProvider aui={aui} runtime={runtime}>
      <ApprovalRuntimeProvider>{children}</ApprovalRuntimeProvider>
    </AssistantRuntimeProvider>
  );
}
