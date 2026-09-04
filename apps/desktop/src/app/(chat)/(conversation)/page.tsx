"use client";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { MyAssistant } from "@/components/MyAssistant";
import { Spinner } from "@/components/ui/spinner";
import { useAgentServerLifecycle } from "@/hooks/use-agent-server-lifecycle";
import type { AgentServerClientError } from "@/lib/agent-server/agent-server-contract";

const STATUS_MESSAGES = {
  selectingClient: "正在初始化桌面连接…",
  booting: "正在初始化 Agent Server…",
  startingAgentServer: "正在启动 Agent Server…",
  waitingForReadiness: "正在等待 Agent Server 就绪…",
} as const;

const ERROR_MESSAGES = {
  developmentEnvironmentUnavailable:
    "Agent Server 开发环境不可用。请完成开发环境配置后重新启动 OpenDesign。",
  portAllocationFailed: "无法为 Agent Server 分配本地端口。",
  spawnFailed: "Agent Server 启动失败。",
  readinessTimeout: "等待 Agent Server 就绪超时。",
  serverExited: "Agent Server 已意外退出。",
  contractViolation: "Desktop 收到了无效的 Agent Server lifecycle 响应。",
} satisfies Record<AgentServerClientError["category"], string>;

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
          <AlertDescription>
            {ERROR_MESSAGES[state.error.category]}
          </AlertDescription>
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
