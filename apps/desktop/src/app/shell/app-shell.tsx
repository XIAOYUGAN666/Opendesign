import { type ReactNode, useState } from "react";
import { MessageSquarePlus } from "lucide-react";
import { Outlet } from "react-router-dom";

import { PrimarySidebar } from "@/app/shell/primary-sidebar/primary-sidebar";
import { SidebarHeader } from "@/app/shell/primary-sidebar/sidebar-header";
import { SidebarUnavailableState } from "@/app/shell/primary-sidebar/sidebar-unavailable-state";
import { TitleBar } from "@/app/shell/title-bar";
import { Button } from "@/components/ui/button";

export type AppShellProps = {
  readonly navigation?: ReactNode;
  readonly content?: ReactNode;
};

export function AppShell({ navigation, content }: AppShellProps = {}) {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  return (
    <div className="flex h-dvh min-h-0 flex-col overflow-hidden bg-background text-foreground">
      <TitleBar />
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
              <div className="px-3 pb-2">
                <Button
                  aria-label="正在连接…"
                  className="w-full justify-start"
                  disabled
                  variant="ghost"
                >
                  <MessageSquarePlus aria-hidden="true" />
                  <span className={sidebarCollapsed ? "sr-only" : undefined}>
                    正在连接…
                  </span>
                </Button>
              </div>
            )
          }
          content={
            content ?? <SidebarUnavailableState collapsed={sidebarCollapsed} />
          }
        />
        <div className="flex min-h-0 min-w-0 flex-1" data-slot="route-viewport">
          <Outlet />
        </div>
      </div>
    </div>
  );
}
