"use client";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { MyAssistant } from "@/components/MyAssistant";
import { Spinner } from "@/components/ui/spinner";
import { useAgentServerLifecycle } from "@/hooks/use-agent-server-lifecycle";

const STATUS_MESSAGES = {
  selectingClient: "正在初始化桌面连接…",
  booting: "正在初始化 Agent Server…",
  startingAgentServer: "正在启动 Agent Server…",
  waitingForReadiness: "正在等待 Agent Server 就绪…",
} as const;

export default function ConversationPage() {
  const { state, retry } = useAgentServerLifecycle();

  if (state.phase === "ready") {
    return (
      <div className="h-full min-h-0 min-w-0">
        <MyAssistant
          apiUrl={state.connection.agentServerUrl}
          assistantId={state.connection.assistantId}
        />
      </div>
    );
  }

  if (state.phase === "failed") {
    return (
      <div className="grid h-full place-items-center p-6">
        <Alert className="max-w-md" variant="destructive">
          <AlertDescription>{state.error.message}</AlertDescription>
          {state.error.retryable ? (
            <Button
              className="mt-2"
              onClick={() => void retry().catch(() => undefined)}
              type="button"
              variant="outline"
            >
              重试
            </Button>
          ) : null}
        </Alert>
      </div>
    );
  }

  return (
    <div className="grid h-full place-items-center gap-2 p-6" role="status">
      <Spinner aria-hidden="true" />
      <span className="text-sm text-muted-foreground">
        {STATUS_MESSAGES[state.phase]}
      </span>
    </div>
  );
}
