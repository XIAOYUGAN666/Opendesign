"use client";

import { type PropsWithChildren, useEffect, useState } from "react";

import type { AgentServerControlPlane } from "@/app/_bootstrap/agent-server-control-plane";
import { createAgentServerControlPlane } from "@/app/_bootstrap/control-plane-selection";
import { AppProviders } from "@/app/_providers/app-providers";
import { AppShell } from "@/app/_shell/app-shell";
import { TooltipProvider } from "@/components/ui/tooltip";

type ControlPlaneSelectionState =
  | { readonly status: "selecting" }
  | { readonly status: "ready"; readonly controlPlane: AgentServerControlPlane }
  | { readonly status: "failed" };

const INITIAL_SELECTION: ControlPlaneSelectionState = { status: "selecting" };

export function DesktopClientRoot({ children }: PropsWithChildren) {
  const [selection, setSelection] =
    useState<ControlPlaneSelectionState>(INITIAL_SELECTION);

  useEffect(() => {
    let active = true;

    void createAgentServerControlPlane({
      e2eEnabled: process.env.NEXT_PUBLIC_OPENDESIGN_E2E,
      e2eAgentServerUrl:
        process.env.NEXT_PUBLIC_OPENDESIGN_E2E_AGENT_SERVER_URL,
    }).then(
      (controlPlane) => {
        if (active) setSelection({ status: "ready", controlPlane });
      },
      () => {
        if (active) setSelection({ status: "failed" });
      },
    );

    return () => {
      active = false;
    };
  }, []);

  if (selection.status === "selecting") {
    return (
      <TooltipProvider>
        <AppShell>
          <div className="grid min-h-0 flex-1 place-items-center" role="status">
            <p className="text-sm text-muted-foreground">正在初始化桌面连接…</p>
          </div>
        </AppShell>
      </TooltipProvider>
    );
  }

  if (selection.status === "failed") {
    return (
      <TooltipProvider>
        <AppShell>
          <div className="grid min-h-0 flex-1 place-items-center p-6">
            <p className="text-sm text-destructive" role="alert">
              无法初始化桌面连接。
            </p>
          </div>
        </AppShell>
      </TooltipProvider>
    );
  }

  return (
    <AppProviders controlPlane={selection.controlPlane}>
      <TooltipProvider>
        <AppShell>{children}</AppShell>
      </TooltipProvider>
    </AppProviders>
  );
}
