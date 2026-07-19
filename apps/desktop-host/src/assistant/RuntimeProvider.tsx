import { AssistantRuntimeProvider, Tools, useAui } from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import { useCallback, useMemo, useRef, type PropsWithChildren } from "react";
import { createLangGraphThreadListAdapter } from "./langGraphThreadListAdapter";
import { ApprovalRuntimeProvider } from "./approval/ApprovalRuntimeProvider";
import { subagentToolkit } from "./subagents/TaskSubagentToolUI";

const DEFAULT_AGENT_API_URL = "http://127.0.0.1:2024";
const DEFAULT_ASSISTANT_ID = "agent";

export function RuntimeProvider({ children }: PropsWithChildren) {
  const pendingLangGraphThreadIdRef = useRef<string | undefined>(undefined);
  const consumePendingLangGraphThreadId = useCallback(() => {
    const threadId = pendingLangGraphThreadIdRef.current;
    pendingLangGraphThreadIdRef.current = undefined;
    return threadId;
  }, []);
  const threadListAdapter = useMemo(
    () =>
      createLangGraphThreadListAdapter({
        apiUrl: DEFAULT_AGENT_API_URL,
        assistantId: DEFAULT_ASSISTANT_ID,
        consumePendingLangGraphThreadId,
      }),
    [consumePendingLangGraphThreadId],
  );
  const runtime = useStreamRuntime({
    apiUrl: DEFAULT_AGENT_API_URL,
    assistantId: DEFAULT_ASSISTANT_ID,
    onThreadId: (threadId) => {
      pendingLangGraphThreadIdRef.current = threadId;
    },
    unstable_threadListAdapter: threadListAdapter,
  });
  const aui = useAui({ tools: Tools({ toolkit: subagentToolkit }) });

  return (
    <AssistantRuntimeProvider aui={aui} runtime={runtime}>
      <ApprovalRuntimeProvider>{children}</ApprovalRuntimeProvider>
    </AssistantRuntimeProvider>
  );
}
