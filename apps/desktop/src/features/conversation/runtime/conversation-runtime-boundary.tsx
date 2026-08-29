import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import { type PropsWithChildren, useMemo } from "react";

import { createAgentServerClient } from "@/features/conversation/api/agent-server-client";
import { createAgentServerThreadListAdapter } from "@/features/conversation/api/agent-server-thread-list-adapter";
import {
  ConversationAvailabilityContext,
  type ConversationAvailability,
} from "@/features/conversation/runtime/conversation-availability";

export type ConversationRuntimeConfig = {
  readonly apiUrl: string;
  readonly assistantId: string;
};

type ConversationRuntimeBoundaryProps = PropsWithChildren<{
  readonly runtimeConfig?: ConversationRuntimeConfig;
  readonly availability: ConversationAvailability;
}>;

type ReadyConversationRuntimeProps = PropsWithChildren<{
  readonly runtimeConfig: ConversationRuntimeConfig;
  readonly availability: ConversationAvailability;
}>;

function ReadyConversationRuntime({
  runtimeConfig,
  availability,
  children,
}: ReadyConversationRuntimeProps) {
  const client = useMemo(
    () => createAgentServerClient(runtimeConfig.apiUrl),
    [runtimeConfig.apiUrl],
  );
  const threadListAdapter = useMemo(
    () => createAgentServerThreadListAdapter(client.threads),
    [client],
  );
  const runtime = useStreamRuntime({
    apiUrl: runtimeConfig.apiUrl,
    assistantId: runtimeConfig.assistantId,
    unstable_threadListAdapter: threadListAdapter,
    unstable_allowCancellation: true,
  });

  return (
    <ConversationAvailabilityContext value={availability}>
      <AssistantRuntimeProvider runtime={runtime}>
        {children}
      </AssistantRuntimeProvider>
    </ConversationAvailabilityContext>
  );
}

export function ConversationRuntimeBoundary({
  runtimeConfig,
  availability,
  children,
}: ConversationRuntimeBoundaryProps) {
  if (!runtimeConfig) {
    return (
      <ConversationAvailabilityContext value={availability}>
        {children}
      </ConversationAvailabilityContext>
    );
  }

  return (
    <ReadyConversationRuntime
      key={`${runtimeConfig.apiUrl}|${runtimeConfig.assistantId}`}
      runtimeConfig={runtimeConfig}
      availability={availability}
    >
      {children}
    </ReadyConversationRuntime>
  );
}
