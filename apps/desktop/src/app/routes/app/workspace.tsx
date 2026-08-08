import { useState } from "react";
import { PanelRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { BottomDockLayout } from "@/components/layouts/bottom-dock-layout";
import { WorkbenchLayout } from "@/components/layouts/workbench-layout";
import { AuxiliaryPaneLayout } from "@/components/layouts/auxiliary-pane-layout";
import {
  ChatComposer,
  ChatSubmissionProvider,
} from "@/features/chat/components/chat-composer";
import { ChatWorkspace } from "@/features/chat/components/chat-workspace";

export function WorkspaceRoute() {
  const [auxiliaryPaneOpen, setAuxiliaryPaneOpen] = useState(false);

  return (
    <ChatSubmissionProvider>
      <WorkbenchLayout
        isAuxiliaryPaneOpen={auxiliaryPaneOpen}
        onAuxiliaryPaneOpenChange={setAuxiliaryPaneOpen}
        header={
          <div className="flex h-10 items-center justify-end px-3">
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8"
              onClick={() => setAuxiliaryPaneOpen((prev) => !prev)}
              aria-label="Toggle Auxiliary Pane"
            >
              <PanelRight className="h-4 w-4" />
            </Button>
          </div>
        }
        main={<ChatWorkspace />}
        auxiliaryPane={
          <AuxiliaryPaneLayout
            open={auxiliaryPaneOpen}
            onClose={() => setAuxiliaryPaneOpen(false)}
          >
            <div className="p-4 text-sm text-muted-foreground">
              辅助面板内容区
            </div>
          </AuxiliaryPaneLayout>
        }
        bottomDock={
          <BottomDockLayout>
            <ChatComposer />
          </BottomDockLayout>
        }
      />
    </ChatSubmissionProvider>
  );
}
