"use client";

import { MessageSquare } from "lucide-react";
import { type PropsWithChildren, type ReactNode, useState } from "react";

import { GlobalOverlays } from "@/app/_shell/global-overlays";
import { PrimarySidebar } from "@/app/_shell/primary-sidebar/primary-sidebar";
import { SidebarHeader } from "@/app/_shell/primary-sidebar/sidebar-header";
import { TitleBar } from "@/app/_shell/title-bar";
import type { WindowControls } from "@/app/_shell/window-controls";

export type AppShellProps = PropsWithChildren<{
  readonly navigation?: ReactNode;
  readonly content?: ReactNode;
  readonly windowControls?: WindowControls;
}>;

export function AppShell({
  children,
  navigation,
  content,
  windowControls,
}: AppShellProps = {}) {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  return (
    <div className="flex h-dvh min-h-0 flex-col overflow-hidden bg-background text-foreground">
      <TitleBar controls={windowControls} />
      <div className="flex min-h-0 flex-1">
        <PrimarySidebar
          collapsed={sidebarCollapsed}
          header={
            <SidebarHeader
              collapsed={sidebarCollapsed}
              onCollapsedChange={setSidebarCollapsed}
            />
          }
          navigation={
            navigation ?? (
              <div className="px-2 pb-2">
                <div
                  aria-current="page"
                  className="bg-sidebar-accent text-sidebar-accent-foreground flex h-8 items-center gap-2 rounded-lg px-2 text-sm font-medium"
                >
                  <MessageSquare
                    aria-hidden="true"
                    className="size-4 shrink-0"
                  />
                  <span className={sidebarCollapsed ? "sr-only" : undefined}>
                    Chat
                  </span>
                </div>
              </div>
            )
          }
          content={content ?? <div aria-hidden="true" />}
        />
        <div className="flex min-h-0 min-w-0 flex-1" data-slot="route-viewport">
          {children}
        </div>
      </div>
      <GlobalOverlays />
    </div>
  );
}
