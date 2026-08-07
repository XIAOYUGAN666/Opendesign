import { DesktopShell } from "@/components/layouts/desktop-shell";
import { PrimarySidebarLayout } from "@/components/layouts/primary-sidebar-layout";
import { TitleBar } from "@/components/layouts/title-bar";
import { ChatSidebar } from "@/features/chat/components/chat-sidebar";

import { WorkspaceRoute } from "./workspace";

export function AppRootRoute() {
  return (
    <DesktopShell
      titleBar={<TitleBar title="OpenDesign Agent Host" />}
      sidebar={
        <PrimarySidebarLayout>
          <ChatSidebar />
        </PrimarySidebarLayout>
      }
    >
      <WorkspaceRoute />
    </DesktopShell>
  );
}
