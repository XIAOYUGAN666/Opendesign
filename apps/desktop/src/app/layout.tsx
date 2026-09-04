import type { Metadata } from "next";
import type { ReactNode } from "react";

import { Geist_Mono, Noto_Sans_SC } from "next/font/google";

import { AppSidebar } from "@/components/app-sidebar";
import { AgentServerRuntimeProvider } from "@/components/app/agent-server-runtime-provider";
import { ThemeProvider } from "@/components/theme-provider";
import { TitleBar } from "@/components/app-title-bar";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";
import "@/app/globals.css";

const notoSansSC = Noto_Sans_SC({
  display: "swap",
  preload: false,
  variable: "--font-noto-sans-sc",
});

const geistMono = Geist_Mono({
  display: "swap",
  preload: true,
  subsets: ["latin"],
  variable: "--font-geist-mono",
});

export const metadata: Metadata = {
  title: "OpenDesign",
  description: "OpenDesign 本地优先智能体工作台",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html
      className={`${notoSansSC.variable} ${geistMono.variable} antialiased`}
      lang="zh-CN"
      suppressHydrationWarning
    >
      <body>
        <ThemeProvider
          attribute="class"
          defaultTheme="system"
          disableTransitionOnChange
          enableSystem
        >
          <div className="flex h-dvh min-h-0 flex-col overflow-hidden bg-background text-foreground">
            <TitleBar />
            <AgentServerRuntimeProvider>
              <SidebarProvider className="min-h-0 flex-1">
                <AppSidebar />
                <SidebarInset
                  aria-label="应用内容"
                  className="min-h-0 min-w-0 overflow-hidden"
                >
                  {children}
                </SidebarInset>
              </SidebarProvider>
            </AgentServerRuntimeProvider>
          </div>
        </ThemeProvider>
      </body>
    </html>
  );
}
