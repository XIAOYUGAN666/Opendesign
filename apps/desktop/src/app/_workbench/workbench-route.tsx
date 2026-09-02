"use client";

import type { ReactNode } from "react";

import { useDesktopBootstrap } from "@/app/_bootstrap/desktop-bootstrap-context";
import { WorkbenchPage } from "@/app/_workbench/workbench-page";
import { Button } from "@/components/ui/button";
import { MyAssistant } from "@/features/chat/MyAssistant";

const BOOTSTRAP_MESSAGES = {
  booting: "正在初始化桌面连接…",
  startingAgentServer: "正在启动 Agent Server…",
  waitingForReadiness: "正在等待 Agent Server 就绪…",
} as const;

export function WorkbenchRoute() {
  const { state, retry } = useDesktopBootstrap();

  let chat: ReactNode;

  if (state.phase === "ready") {
    chat = (
      <MyAssistant
        apiUrl={state.connection.agentServerUrl}
        assistantId={state.connection.assistantId}
      />
    );
  } else if (state.phase === "failed") {
    chat = (
      <div className="grid h-full place-items-center p-6">
        <div
          className="bg-card text-card-foreground flex max-w-md flex-col gap-3 rounded-xl border border-border p-4 text-sm"
          role="alert"
        >
          <p>{state.error.message}</p>
          {state.error.retryable ? (
            <Button
              className="self-start"
              onClick={() => void retry().catch(() => undefined)}
              type="button"
              variant="outline"
            >
              重试
            </Button>
          ) : null}
        </div>
      </div>
    );
  } else {
    chat = (
      <div className="grid h-full place-items-center p-6" role="status">
        <p className="text-sm text-muted-foreground">
          {BOOTSTRAP_MESSAGES[state.phase]}
        </p>
      </div>
    );
  }

  return <WorkbenchPage chat={chat} />;
}
