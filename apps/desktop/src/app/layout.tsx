import type { Metadata } from "next";
import type { ReactNode } from "react";

import { PrimarySidebar } from "@/components/app/primary-sidebar";
import { ThemeProvider } from "@/components/theme-provider";
import { TitleBar } from "@/components/app/title-bar";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";
import "@/app/globals.css";

export const metadata: Metadata = {
  title: "OpenDesign",
  description: "OpenDesign 本地优先智能体工作台",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="zh-CN" suppressHydrationWarning>
      <body>
        <ThemeProvider
          attribute="class"
          defaultTheme="system"
          disableTransitionOnChange
          enableSystem
        >
          <div className="flex h-dvh min-h-0 flex-col overflow-hidden bg-background text-foreground">
            <TitleBar />
            <SidebarProvider className="min-h-0 flex-1">
              <PrimarySidebar />
              <SidebarInset
                aria-label="应用内容"
                className="min-h-0 min-w-0 overflow-hidden"
              >
                {children}
              </SidebarInset>
            </SidebarProvider>
          </div>
        </ThemeProvider>
      </body>
    </html>
  );
}
