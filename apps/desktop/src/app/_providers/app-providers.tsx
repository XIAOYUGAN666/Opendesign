"use client";

import type { PropsWithChildren } from "react";

import type { AgentServerControlPlane } from "@/app/_bootstrap/agent-server-control-plane";
import { DesktopBootstrapProvider } from "@/app/_bootstrap/desktop-bootstrap-provider";
import { ThemeProvider } from "@/app/_providers/theme-provider";

type AppProvidersProps = PropsWithChildren<{
  readonly controlPlane: AgentServerControlPlane;
}>;

export function AppProviders({ children, controlPlane }: AppProvidersProps) {
  return (
    <ThemeProvider>
      <DesktopBootstrapProvider controlPlane={controlPlane}>
        {children}
      </DesktopBootstrapProvider>
    </ThemeProvider>
  );
}
