import { useState } from "react";
import { MessageSquarePlus, Plug, Settings } from "lucide-react";
import { useAui } from "@assistant-ui/react";
import { Button } from "@/components/ui/button";
import { DesktopShell } from "@/components/layouts/desktop-shell";
import { PrimarySidebarLayout } from "@/components/layouts/primary-sidebar-layout";
import { TitleBar } from "@/components/layouts/title-bar";
import { ChatSidebar } from "@/features/chat/components/chat-sidebar";

import { WorkspaceRoute } from "./workspace";

export function AppRootRoute() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const api = useAui();

  return (
    <DesktopShell
      isSidebarCollapsed={sidebarCollapsed}
      onSidebarCollapsedChange={setSidebarCollapsed}
      titleBar={
        <TitleBar
          showSidebarToggle
          isSidebarCollapsed={sidebarCollapsed}
          onSidebarToggle={() => setSidebarCollapsed(!sidebarCollapsed)}
        />
      }
      sidebar={
        <PrimarySidebarLayout
          collapsed={sidebarCollapsed}
          onCollapsedChange={setSidebarCollapsed}
          header={
            <div className="flex flex-col gap-2 p-3 border-b border-border-default">
              <Button
                variant="outline"
                className="w-full justify-start"
                onClick={() => api.threads().switchToNewThread()}
              >
                <MessageSquarePlus className="mr-2 h-4 w-4" />
                新对话
              </Button>
              <Button variant="ghost" className="w-full justify-start">
                <Plug className="mr-2 h-4 w-4" />
                插件
              </Button>
            </div>
          }
          footer={
            <div className="p-3 border-t border-border-default">
              <Button variant="ghost" className="w-full justify-start">
                <Settings className="mr-2 h-4 w-4" />
                设置
              </Button>
            </div>
          }
        >
          <ChatSidebar />
        </PrimarySidebarLayout>
      }
    >
      <WorkspaceRoute />
    </DesktopShell>
  );
}
