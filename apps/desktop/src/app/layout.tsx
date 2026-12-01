import type { Metadata } from "next";
import type { ReactNode } from "react";

import { AppSidebar } from "@/components/app-sidebar";
import { ApiServerProvider } from "@/lib/backend/lifecycle/api-server-provider";
import { MyAssistantProvider } from "@/features/chat/MyAssistant";
import { PluginRuntimeProvider } from "@/features/plugins/components/plugins/plugin-runtime-provider";
import { ThemeProvider } from "@/components/theme-provider";
import { TitleBar } from "@/components/app-title-bar";
import { DesktopContextMenu } from "@/components/desktop-context-menu";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";
import { Toaster } from "@/components/ui/toast";
import "@/app/globals.css";

export const metadata: Metadata = {
  title: "OpenDesign",
  description: "OpenDesign 本地优先智能体工作台",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html className="antialiased" lang="zh-CN" suppressHydrationWarning>
      <body>
        <ThemeProvider
          attribute="class"
          defaultTheme="system"
          disableTransitionOnChange
          enableSystem
        >
          <Toaster>
            <DesktopContextMenu>
              <TitleBar />
              <ApiServerProvider>
                <PluginRuntimeProvider>
                  <MyAssistantProvider>
                    <SidebarProvider className="min-h-0 flex-1">
                      <AppSidebar />
                      <SidebarInset
                        aria-label="应用内容"
                        className="min-h-0 min-w-0 overflow-hidden"
                      >
                        {children}
                      </SidebarInset>
                    </SidebarProvider>
                  </MyAssistantProvider>
                </PluginRuntimeProvider>
              </ApiServerProvider>
            </DesktopContextMenu>
          </Toaster>
        </ThemeProvider>
      </body>
    </html>
  );
}
