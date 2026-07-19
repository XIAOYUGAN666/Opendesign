import { useEffect, useRef, useState, type ReactNode } from "react";
import { useAui, useAuiState } from "@assistant-ui/react";
import { PanelRightIcon } from "lucide-react";
import { DeepAgentProgressSection } from "@/assistant/runStatus/DeepAgentProgressSection";
import {
  RUN_STATUS_PANEL_ID,
  RunStatusPanel,
} from "@/assistant/runStatus/RunStatusPanel";
import { ThreadView } from "@/assistant/ThreadView";
import { Button } from "@/components/ui/button";
import { PluginCatalogSidebar } from "@/plugins/PluginCatalogSidebar";
import { PluginDetailsView } from "@/plugins/PluginDetailsView";
import { PrimarySidebar } from "@/shell/PrimarySidebar";
import { SettingsDialog } from "@/settings/SettingsDialog";
import { WindowTitleBar } from "@/shell/WindowTitleBar";
import { useMcpServerManager } from "@/mcp/McpServerManagerProvider";
import { useAppNavigation } from "@/navigation/AppNavigation";
import { cn } from "@/lib/utils";

export function AssistantShell({
  composerToolbar,
}: {
  composerToolbar?: ReactNode;
}) {
  const navigation = useAppNavigation();
  const manager = useMcpServerManager();
  const aui = useAui();
  const [settingsOpen, setSettingsOpen] = useState(false);
  const settingsButtonRef = useRef<HTMLButtonElement>(null);
  const [statusPanelOpen, setStatusPanelOpen] = useState(false);
  const statusPanelButtonRef = useRef<HTMLButtonElement>(null);
  const chatWorkspaceRef = useRef<HTMLDivElement>(null);
  const compactRef = useRef<boolean | undefined>(undefined);
  const mainThreadId = useAuiState((s) => s.threads.mainThreadId);
  const location = navigation.location;
  const selectedPluginId =
    location.surface === "plugins"
      ? (location.pluginId ?? manager.catalog[0]?.id)
      : undefined;

  useEffect(() => {
    if (
      location.surface === "chat" &&
      location.threadId &&
      location.threadId !== mainThreadId
    ) {
      aui.threads().switchToThread(location.threadId);
    }
  }, [aui, location, mainThreadId]);

  useEffect(() => {
    if (location.surface !== "chat") return;
    const workspace = chatWorkspaceRef.current;
    if (!workspace || typeof ResizeObserver === "undefined") return;

    const observer = new ResizeObserver(([entry]) => {
      if (!entry) return;
      const compact = entry.contentRect.width < 920;
      if (compact && compactRef.current !== true) {
        setStatusPanelOpen(false);
      }
      compactRef.current = compact;
    });

    observer.observe(workspace);
    return () => observer.disconnect();
  }, [location.surface]);

  return (
    <div className="app-shell bg-background text-foreground flex h-dvh min-h-0 flex-col overflow-hidden">
      <WindowTitleBar />
      <div className="app-body bg-chrome [&_.primary-sidebar]:border-r-0 flex min-h-0 flex-1 overflow-hidden">
        <div
          data-slot="primary-sidebar-shell"
          data-state={navigation.sidebarOpen ? "open" : "closed"}
          aria-hidden={!navigation.sidebarOpen}
          inert={!navigation.sidebarOpen}
          className={cn(
            "shrink-0 overflow-hidden transition-[width] duration-[220ms] ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none",
            navigation.sidebarOpen
              ? "w-[var(--primary-sidebar-width)]"
              : "pointer-events-none w-0",
          )}
        >
          <PrimarySidebar
            settingsOpen={settingsOpen}
            onOpenSettings={() => setSettingsOpen(true)}
            settingsButtonRef={settingsButtonRef}
          />
        </div>
        {location.surface === "plugins" ? (
          <PluginCatalogSidebar
            selectedPluginId={selectedPluginId}
            onSelectPlugin={navigation.openPlugin}
          />
        ) : null}
        <section className="min-w-0 flex-1 overflow-hidden rounded-tl-2xl border-border border-l border-t bg-background">
          {location.surface === "plugins" ? (
            <PluginDetailsView pluginId={selectedPluginId} />
          ) : (
            <div
              ref={chatWorkspaceRef}
              data-slot="chat-workspace"
              className="flex h-full min-h-0 min-w-0"
            >
              <div className="relative flex h-full min-h-0 min-w-0 flex-1">
                <ThreadView composerToolbar={composerToolbar} />
                <Button
                  ref={statusPanelButtonRef}
                  type="button"
                  variant="outline"
                  size="icon"
                  data-slot="run-status-panel-toggle"
                  aria-label={statusPanelOpen ? "折叠任务状态栏" : "展开任务状态栏"}
                  aria-controls={RUN_STATUS_PANEL_ID}
                  aria-expanded={statusPanelOpen}
                  onClick={() => setStatusPanelOpen((open) => !open)}
                  className="absolute top-3 right-3 z-10 size-8 rounded-md bg-background/90 shadow-sm backdrop-blur-sm"
                >
                  <PanelRightIcon aria-hidden="true" className="size-4" />
                </Button>
              </div>
              <RunStatusPanel
                open={statusPanelOpen}
                returnFocusRef={statusPanelButtonRef}
              >
                <DeepAgentProgressSection />
              </RunStatusPanel>
            </div>
          )}
        </section>
      </div>
      <SettingsDialog
        open={settingsOpen}
        onOpenChange={setSettingsOpen}
        returnFocusRef={settingsButtonRef}
      />
    </div>
  );
}
