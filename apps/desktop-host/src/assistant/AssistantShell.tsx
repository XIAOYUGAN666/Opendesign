import { useEffect, type ReactNode } from "react";
import { useAui, useAuiState } from "@assistant-ui/react";
import { ThreadView } from "@/assistant/ThreadView";
import { PluginCatalogSidebar } from "@/plugins/PluginCatalogSidebar";
import { PluginDetailsView } from "@/plugins/PluginDetailsView";
import { PrimarySidebar } from "@/shell/PrimarySidebar";
import { WindowTitleBar } from "@/shell/WindowTitleBar";
import { useCapabilityManager } from "@/capabilities/CapabilityManagerProvider";
import { useAppNavigation } from "@/navigation/AppNavigation";

export function AssistantShell({
  composerToolbar,
}: {
  composerToolbar?: ReactNode;
}) {
  const navigation = useAppNavigation();
  const manager = useCapabilityManager();
  const aui = useAui();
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
      <div className="app-body flex min-h-0 flex-1 overflow-hidden">
        {navigation.sidebarOpen ? <PrimarySidebar /> : null}
        {location.surface === "plugins" ? (
          <PluginCatalogSidebar
            selectedPluginId={selectedPluginId}
            onSelectPlugin={navigation.openPlugin}
          />
        ) : null}
        <section className="min-w-0 flex-1">
          {location.surface === "plugins" ? (
            <PluginDetailsView pluginId={selectedPluginId} />
          ) : (
            <ThreadView composerToolbar={composerToolbar} />
          )}
        </section>
      </div>
    </div>
  );
}
