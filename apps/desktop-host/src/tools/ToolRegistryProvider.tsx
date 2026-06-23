import {
  createContext,
  useContext,
  useMemo,
  type PropsWithChildren,
} from "react";
import {
  CapabilityManagerProvider,
  useCapabilityManager,
} from "@/capabilities/CapabilityManagerProvider";
import type { PluginCatalogEntry } from "@/lib/pluginCatalog";
import type {
  ToolCallHistoryRecord,
  ToolProviderSnapshot,
  ToolRegistrySnapshot,
  ToolSnapshot,
} from "@/lib/toolRegistry";

type ToolRegistryContextValue = {
  registry: ToolRegistrySnapshot | null;
  catalog: PluginCatalogEntry[];
  providers: ToolProviderSnapshot[];
  tools: ToolSnapshot[];
  history: ToolCallHistoryRecord[];
  isLoading: boolean;
  isMutating: boolean;
  installingProviderId: string | null;
  error: string | null;
  enabledToolsCount: number;
  approvalToolsCount: number;
  reload: () => Promise<void>;
  installProvider: (pluginId: string) => Promise<void>;
  startProvider: (providerId: string) => Promise<void>;
  stopProvider: (providerId: string) => Promise<void>;
  refreshHealth: (providerId: string) => Promise<void>;
  refreshHistory: () => Promise<void>;
  setToolEnabled: (
    providerId: string,
    toolName: string,
    enabled: boolean,
  ) => Promise<void>;
  providerById: (providerId: string) => ToolProviderSnapshot | null;
  toolsByProvider: (providerId: string) => ToolSnapshot[];
};

const ToolRegistryContext = createContext<ToolRegistryContextValue | null>(null);

export function ToolRegistryProvider({ children }: PropsWithChildren) {
  return (
    <CapabilityManagerProvider>
      <ToolRegistryFacadeProvider>{children}</ToolRegistryFacadeProvider>
    </CapabilityManagerProvider>
  );
}

function ToolRegistryFacadeProvider({ children }: PropsWithChildren) {
  const manager = useCapabilityManager();
  const providers = manager.registry?.providers ?? [];
  const tools = manager.tools;
  const enabledToolsCount = tools.filter((tool) => tool.enabled).length;
  const approvalToolsCount = tools.filter(
    (tool) => tool.enabled && tool.interrupt.required,
  ).length;

  const value = useMemo<ToolRegistryContextValue>(
    () => ({
      registry: manager.registry,
      catalog: manager.catalog,
      providers,
      tools,
      history: manager.history,
      isLoading: manager.isLoading,
      isMutating: manager.isMutating,
      installingProviderId: manager.installingProviderId,
      error: manager.error,
      enabledToolsCount,
      approvalToolsCount,
      reload: manager.reload,
      installProvider: manager.installProvider,
      startProvider: manager.startProvider,
      stopProvider: manager.stopProvider,
      refreshHealth: manager.refreshHealth,
      refreshHistory: manager.refreshHistory,
      setToolEnabled: manager.setCapabilityEnabled,
      providerById: manager.providerById,
      toolsByProvider: manager.toolsByProvider,
    }),
    [
      manager,
      providers,
      tools,
      enabledToolsCount,
      approvalToolsCount,
    ],
  );

  return (
    <ToolRegistryContext.Provider value={value}>
      {children}
    </ToolRegistryContext.Provider>
  );
}

export function useToolRegistry() {
  const context = useContext(ToolRegistryContext);
  if (!context) {
    throw new Error("useToolRegistry must be used inside ToolRegistryProvider");
  }
  return context;
}
