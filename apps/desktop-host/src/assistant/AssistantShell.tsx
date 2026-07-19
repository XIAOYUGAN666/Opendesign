import { useEffect, useRef, useState, type ReactNode } from "react";
import { useAui, useAuiState } from "@assistant-ui/react";
import { DeepAgentTodoList } from "@/assistant/todoList/DeepAgentTodoList";
import { ThreadView } from "@/assistant/ThreadView";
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
            <div className="flex h-full min-h-0">
              <ThreadView composerToolbar={composerToolbar} />
              <DeepAgentTodoList />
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
