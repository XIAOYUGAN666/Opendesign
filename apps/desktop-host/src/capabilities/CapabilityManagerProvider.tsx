import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";
import {
  getToolRegistry,
  getToolRuntimeState,
  installPlugin,
  listPlugins,
  listRecentToolCalls,
  refreshMcpHealth,
  setRuntimeToolEnabled,
  startAgentServer,
  startMcpServer,
  stopMcpServer,
} from "@/lib/commands";
import {
  buildCapabilityItems,
  type CapabilityItem,
} from "@/lib/capabilityManager";
import type { PluginCatalogEntry } from "@/lib/pluginCatalog";
import type {
  ToolCallHistoryRecord,
  ToolProviderSnapshot,
  ToolRegistrySnapshot,
  ToolSnapshot,
} from "@/lib/toolRegistry";
import type { ToolRuntimeStateSnapshot } from "@/lib/toolRuntimeState";

const DEFAULT_HISTORY_LIMIT = 100;

type CapabilityManagerContextValue = {
  registry: ToolRegistrySnapshot | null;
  runtimeState: ToolRuntimeStateSnapshot | null;
  catalog: PluginCatalogEntry[];
  history: ToolCallHistoryRecord[];
  capabilities: CapabilityItem[];
  tools: ToolSnapshot[];
  enabledCount: number;
  isLoading: boolean;
  isMutating: boolean;
  installingProviderId: string | null;
  error: string | null;
  reload: () => Promise<void>;
  installProvider: (pluginId: string) => Promise<void>;
  startProvider: (providerId: string) => Promise<void>;
  stopProvider: (providerId: string) => Promise<void>;
  refreshHealth: (providerId: string) => Promise<void>;
  refreshHistory: () => Promise<void>;
  setCapabilityEnabled: (
    providerId: string,
    toolName: string,
    enabled: boolean,
  ) => Promise<void>;
  providerById: (providerId: string) => ToolProviderSnapshot | null;
  toolsByProvider: (providerId: string) => ToolSnapshot[];
};

const CapabilityManagerContext =
  createContext<CapabilityManagerContextValue | null>(null);

export function CapabilityManagerProvider({ children }: PropsWithChildren) {
  const [registry, setRegistry] = useState<ToolRegistrySnapshot | null>(null);
  const [runtimeState, setRuntimeState] =
    useState<ToolRuntimeStateSnapshot | null>(null);
  const [catalog, setCatalog] = useState<PluginCatalogEntry[]>([]);
  const [history, setHistory] = useState<ToolCallHistoryRecord[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isMutating, setIsMutating] = useState(false);
  const [installingProviderId, setInstallingProviderId] = useState<string | null>(
    null,
  );
  const [error, setError] = useState<string | null>(null);

  const refreshHistory = useCallback(async () => {
    try {
      const records = await listRecentToolCalls(DEFAULT_HISTORY_LIMIT);
      setHistory(records);
    } catch (historyError) {
      setError(errorMessage(historyError));
    }
  }, []);

  const refreshCatalog = useCallback(async () => {
    try {
      const plugins = await listPlugins();
      setCatalog(plugins);
    } catch (catalogError) {
      setError(errorMessage(catalogError));
    }
  }, []);

  const reload = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [nextRegistry, nextRuntime, nextCatalog, nextHistory] =
        await Promise.all([
          getToolRegistry(),
          getToolRuntimeState(),
          listPlugins(),
          listRecentToolCalls(DEFAULT_HISTORY_LIMIT),
        ]);
      setRegistry(nextRegistry);
      setRuntimeState(nextRuntime);
      setCatalog(nextCatalog);
      setHistory(nextHistory);
    } catch (reloadError) {
      setError(errorMessage(reloadError));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;

    async function initialize() {
      try {
        await startAgentServer();
      } catch (startupError) {
        if (active) setError(errorMessage(startupError));
      }
      if (active) await reload();
    }

    void initialize();
    return () => {
      active = false;
    };
  }, [reload]);

  const refreshRuntimeState = useCallback(async () => {
    const nextRuntime = await getToolRuntimeState();
    setRuntimeState(nextRuntime);
    return nextRuntime;
  }, []);

  const applyRegistryMutation = useCallback(
    async (request: () => Promise<ToolRegistrySnapshot>) => {
      setIsMutating(true);
      setError(null);
      try {
        const nextRegistry = await request();
        setRegistry(nextRegistry);
        await refreshRuntimeState();
      } catch (mutationError) {
        setError(errorMessage(mutationError));
      } finally {
        setIsMutating(false);
      }
    },
    [refreshRuntimeState],
  );

  const installProvider = useCallback(
    async (pluginId: string) => {
      setInstallingProviderId(pluginId);
      try {
        await applyRegistryMutation(() => installPlugin(pluginId));
        await refreshCatalog();
      } finally {
        setInstallingProviderId(null);
      }
    },
    [applyRegistryMutation, refreshCatalog],
  );

  const startProvider = useCallback(
    async (providerId: string) => {
      await applyRegistryMutation(() => startMcpServer(providerId));
    },
    [applyRegistryMutation],
  );

  const stopProvider = useCallback(
    async (providerId: string) => {
      await applyRegistryMutation(() => stopMcpServer(providerId));
    },
    [applyRegistryMutation],
  );

  const refreshHealth = useCallback(
    async (providerId: string) => {
      await applyRegistryMutation(() => refreshMcpHealth(providerId));
    },
    [applyRegistryMutation],
  );

  const setCapabilityEnabled = useCallback(
    async (providerId: string, toolName: string, enabled: boolean) => {
      const previous = runtimeState;
      setIsMutating(true);
      setError(null);
      if (previous) {
        setRuntimeState(toggleRuntimeTool(previous, providerId, toolName, enabled));
      }
      try {
        const next = await setRuntimeToolEnabled(providerId, toolName, enabled);
        setRuntimeState(next);
      } catch (toggleError) {
        if (previous) setRuntimeState(previous);
        setError(errorMessage(toggleError));
      } finally {
        setIsMutating(false);
      }
    },
    [runtimeState],
  );

  const tools = useMemo(
    () => mergeRuntimeEnabledTools(registry, runtimeState),
    [registry, runtimeState],
  );
  const capabilities = useMemo(
    () => buildCapabilityItems(registry, runtimeState),
    [registry, runtimeState],
  );
  const enabledCount = capabilities.filter((item) => item.enabled).length;

  const providerById = useCallback(
    (providerId: string) =>
      registry?.providers.find((provider) => provider.id === providerId) ?? null,
    [registry],
  );

  const toolsByProvider = useCallback(
    (providerId: string) => tools.filter((tool) => tool.provider === providerId),
    [tools],
  );

  const value = useMemo<CapabilityManagerContextValue>(
    () => ({
      registry,
      runtimeState,
      catalog,
      history,
      capabilities,
      tools,
      enabledCount,
      isLoading,
      isMutating,
      installingProviderId,
      error,
      reload,
      installProvider,
      startProvider,
      stopProvider,
      refreshHealth,
      refreshHistory,
      setCapabilityEnabled,
      providerById,
      toolsByProvider,
    }),
    [
      registry,
      runtimeState,
      catalog,
      history,
      capabilities,
      tools,
      enabledCount,
      isLoading,
      isMutating,
      installingProviderId,
      error,
      reload,
      installProvider,
      startProvider,
      stopProvider,
      refreshHealth,
      refreshHistory,
      setCapabilityEnabled,
      providerById,
      toolsByProvider,
    ],
  );

  return (
    <CapabilityManagerContext.Provider value={value}>
      {children}
    </CapabilityManagerContext.Provider>
  );
}

export function useCapabilityManager() {
  const context = useContext(CapabilityManagerContext);
  if (!context) {
    throw new Error(
      "useCapabilityManager must be used inside CapabilityManagerProvider",
    );
  }
  return context;
}

function mergeRuntimeEnabledTools(
  registry: ToolRegistrySnapshot | null,
  runtimeState: ToolRuntimeStateSnapshot | null,
): ToolSnapshot[] {
  if (!registry) return [];
  return registry.tools.map((tool) => {
    const runtimeTool = runtimeState?.tools.find(
      (candidate) =>
        candidate.providerId === tool.provider && candidate.toolName === tool.name,
    );
    return runtimeTool ? { ...tool, enabled: runtimeTool.enabled } : tool;
  });
}

function toggleRuntimeTool(
  snapshot: ToolRuntimeStateSnapshot,
  providerId: string,
  toolName: string,
  enabled: boolean,
): ToolRuntimeStateSnapshot {
  return {
    ...snapshot,
    tools: snapshot.tools.map((tool) =>
      tool.providerId === providerId && tool.toolName === toolName
        ? { ...tool, enabled }
        : tool,
    ),
  };
}

function errorMessage(error: unknown) {
  if (error instanceof Error) return error.message;
  return String(error);
}
