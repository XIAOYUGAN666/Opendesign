import {
  AssistantRuntimeProvider,
  CompositeAttachmentAdapter,
  SimpleImageAttachmentAdapter,
  SimpleTextAttachmentAdapter,
} from "@assistant-ui/react";
import { DevToolsModal } from "@assistant-ui/react-devtools";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import { type PropsWithChildren, useMemo } from "react";

import { createAgentServerClient } from "@/features/chat/api/agent-server-client";
import { createAgentServerThreadListAdapter } from "@/features/chat/api/agent-server-thread-list-adapter";

export type ChatRuntimeConfig = {
  readonly apiUrl: string;
  readonly assistantId: string;
};

type ChatRuntimeProviderProps = PropsWithChildren<{
  readonly config: ChatRuntimeConfig;
}>;

export function ChatRuntimeProvider({
  children,
  config,
}: ChatRuntimeProviderProps) {
  const client = useMemo(
    () => createAgentServerClient(config.apiUrl),
    [config.apiUrl],
  );
  const adapter = useMemo(
    () => createAgentServerThreadListAdapter(client.threads),
    [client],
  );
  const attachmentAdapter = useMemo(
    () =>
      new CompositeAttachmentAdapter([
        new SimpleImageAttachmentAdapter(),
        new SimpleTextAttachmentAdapter(),
      ]),
    [],
  );
  const runtime = useStreamRuntime({
    apiUrl: config.apiUrl,
    assistantId: config.assistantId,
    unstable_threadListAdapter: adapter,
    adapters: {
      attachments: attachmentAdapter,
    },
  });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <DevToolsModal />
      {children}
    </AssistantRuntimeProvider>
  );
}
