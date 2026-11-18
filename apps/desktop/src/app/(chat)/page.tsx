"use client";

import { MyAssistant, useAgentServerRuntime } from "@/components/MyAssistant";
import { useApiServerRuntime } from "@/components/api-server-provider";
import { ThreadLoadView } from "@/components/chat/thread-load-view";

export default function ChatPage() {
  const { state, retry } = useAgentServerRuntime();
  const api = useApiServerRuntime();

  if (state.phase === "ready") {
    return (
      <div className="h-full min-h-0 min-w-0">
        <MyAssistant />
      </div>
    );
  }

  if (state.phase === "failed") {
    const needsApiRecovery =
      state.error.category === "runtimeReconciliationFailed" &&
      api.state.phase !== "ready";
    return (
      <ThreadLoadView
        failed
        reason={
          needsApiRecovery
            ? "本地服务未就绪。请确认 PostgreSQL 和 Qdrant 已就绪后重新加载。"
            : undefined
        }
        onRetry={
          state.error.retryable
            ? () => {
                const recovery = needsApiRecovery
                  ? api.retry().then(retry)
                  : retry();
                void recovery.catch(() => undefined);
              }
            : undefined
        }
      />
    );
  }
  return <ThreadLoadView />;
}
