import {
  AssistantRuntimeProvider,
  CompositeAttachmentAdapter,
  SimpleImageAttachmentAdapter,
  SimpleTextAttachmentAdapter,
} from "@assistant-ui/react";
import { DevToolsModal } from "@assistant-ui/react-devtools";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import { type PropsWithChildren, useMemo } from "react";

import type { AppConfig } from "@/config/env";
import { createAgentServerClient } from "@/features/chat/api/agent-server-client";
import { createAgentServerThreadListAdapter } from "@/features/chat/api/agent-server-thread-list-adapter";

type ChatRuntimeProviderProps = PropsWithChildren<{
  readonly config: AppConfig;
}>;

export function ChatRuntimeProvider({
  children,
  config,
}: ChatRuntimeProviderProps) {
  const client = useMemo(
    () => createAgentServerClient(config.langGraphApiUrl),
    [config.langGraphApiUrl],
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
    apiUrl: config.langGraphApiUrl,
    assistantId: config.langGraphAssistantId,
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

