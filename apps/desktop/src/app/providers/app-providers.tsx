import type { PropsWithChildren } from "react";

import type { AppConfig } from "@/config/env";
import { ChatRuntimeProvider } from "@/features/chat/components/chat-runtime-provider";
import { ThemeProvider } from "@/app/providers/theme-provider";

type AppProvidersProps = PropsWithChildren<{
  readonly config: AppConfig;
}>;

export function AppProviders({ children, config }: AppProvidersProps) {
  return (
    <ThemeProvider>
      <ChatRuntimeProvider config={config}>{children}</ChatRuntimeProvider>
    </ThemeProvider>
  );
}
