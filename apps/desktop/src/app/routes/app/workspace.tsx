import { BottomDockLayout } from "@/components/layouts/bottom-dock-layout";
import { WorkbenchLayout } from "@/components/layouts/workbench-layout";
import {
  ChatComposer,
  ChatSubmissionProvider,
} from "@/features/chat/components/chat-composer";
import { ChatWorkspace } from "@/features/chat/components/chat-workspace";

export function WorkspaceRoute() {
  return (
    <ChatSubmissionProvider>
      <WorkbenchLayout
        main={<ChatWorkspace />}
        bottomDock={
          <BottomDockLayout>
            <ChatComposer />
          </BottomDockLayout>
        }
      />
    </ChatSubmissionProvider>
  );
}
