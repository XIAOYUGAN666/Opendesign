import type { PropsWithChildren } from "react";

import { useDesktopBootstrap } from "@/app/bootstrap/desktop-bootstrap-context";
import { ConversationRuntimeBoundary } from "@/features/conversation/runtime/conversation-runtime-boundary";

export function AppConversationRuntimeProvider({
  children,
}: PropsWithChildren) {
  const {
    state: bootstrap,
    lastReadyConnection,
    retry,
  } = useDesktopBootstrap();
  const connection =
    bootstrap.phase === "ready" ? bootstrap.connection : lastReadyConnection;

  if (!connection) {
    return (
      <ConversationRuntimeBoundary
        availability={{ status: "unavailable", retry }}
      >
        {children}
      </ConversationRuntimeBoundary>
    );
  }

  return (
    <ConversationRuntimeBoundary
      runtimeConfig={{
        apiUrl: connection.agentServerUrl,
        assistantId: connection.assistantId,
      }}
      availability={
        bootstrap.phase === "ready"
          ? { status: "ready" }
          : { status: "degraded", retry }
      }
    >
      {children}
    </ConversationRuntimeBoundary>
  );
}
