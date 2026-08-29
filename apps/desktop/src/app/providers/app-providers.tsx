import type { PropsWithChildren } from "react";

import type { AgentServerControlPlane } from "@/app/bootstrap/agent-server-control-plane";
import { DesktopBootstrapProvider } from "@/app/bootstrap/desktop-bootstrap-provider";
import { AppConversationRuntimeProvider } from "@/app/providers/conversation-runtime-provider";
import { ThemeProvider } from "@/app/providers/theme-provider";

type AppProvidersProps = PropsWithChildren<{
  readonly controlPlane: AgentServerControlPlane;
}>;

export function AppProviders({ children, controlPlane }: AppProvidersProps) {
  return (
    <ThemeProvider>
      <DesktopBootstrapProvider controlPlane={controlPlane}>
        <AppConversationRuntimeProvider>
          {children}
        </AppConversationRuntimeProvider>
      </DesktopBootstrapProvider>
    </ThemeProvider>
  );
}
