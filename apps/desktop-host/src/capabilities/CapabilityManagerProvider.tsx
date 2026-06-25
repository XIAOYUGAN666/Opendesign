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
  getCapabilityRegistry,
  getToolRuntimeState,
  installProvider as installProviderCommand,
  listPlugins,
  listRecentToolCalls,
  refreshProviderHealth as refreshProviderHealthCommand,
  setRuntimeToolEnabled,
  startAgentServer,
  startProvider as startProviderCommand,
  stopProvider as stopProviderCommand,
} from "@/lib/commands";
import {
  buildCapabilityProviders,
  buildCapabilityItems,
  buildCapabilityTools,
  type CapabilityItem,
  type CapabilityProviderItem,
  type CapabilityToolItem,
} from "@/lib/capabilityManager";
import type { CapabilityRegistrySnapshot } from "@/lib/capabilityRegistry";
import type { PluginCatalogEntry } from "@/lib/pluginCatalog";
import type { ToolCallHistoryRecord } from "@/lib/toolHistory";
import type { ToolRuntimeStateSnapshot } from "@/lib/toolRuntimeState";
import type { ProviderConnectionRequest } from "./ProviderConnectionDialog";

const DEFAULT_HISTORY_LIMIT = 100;

type CapabilityManagerContextValue = {
  capabilityRegistry: CapabilityRegistrySnapshot | null;
  runtimeState: ToolRuntimeStateSnapshot | null;
  catalog: PluginCatalogEntry[];
  history: ToolCallHistoryRecord[];
  capabilities: CapabilityItem[];
  providers: CapabilityProviderItem[];
  tools: CapabilityToolItem[];
  enabledCount: number;
  isLoading: boolean;
  isMutating: boolean;
  installingProviderId: string | null;
  error: string | null;
  reload: () => Promise<void>;
  connectProvider: (request: ProviderConnectionRequest) => Promise<void>;
  installProvider: (providerId: string) => Promise<void>;
  startProvider: (providerId: string) => Promise<void>;
  stopProvider: (providerId: string) => Promise<void>;
  refreshHealth: (providerId: string) => Promise<void>;
  refreshHistory: () => Promise<void>;
  setCapabilityEnabled: (
    providerId: string,
    toolName: string,
    enabled: boolean,
  ) => Promise<void>;
  providerById: (providerId: string) => CapabilityProviderItem | null;
  toolsByProvider: (providerId: string) => CapabilityToolItem[];
};

const CapabilityManagerContext =
  createContext<CapabilityManagerContextValue | null>(null);

export function CapabilityManagerProvider({ children }: PropsWithChildren) {
  const [capabilityRegistry, setCapabilityRegistry] =
    useState<CapabilityRegistrySnapshot | null>(null);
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

  const refreshGovernanceState = useCallback(async () => {
    const [nextCapabilities, nextRuntime] = await Promise.all([
      getCapabilityRegistry(),
      getToolRuntimeState(),
    ]);
    setCapabilityRegistry(nextCapabilities);
    setRuntimeState(nextRuntime);
    return { nextCapabilities, nextRuntime };
  }, []);

  const reload = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [nextCapabilities, nextRuntime, nextCatalog, nextHistory] =
        await Promise.all([
          getCapabilityRegistry(),
          getToolRuntimeState(),
          listPlugins(),
          listRecentToolCalls(DEFAULT_HISTORY_LIMIT),
        ]);
      setCapabilityRegistry(nextCapabilities);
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

  const applyProviderMutation = useCallback(
    async (request: () => Promise<void>) => {
      setIsMutating(true);
      setError(null);
      try {
        await request();
        await refreshGovernanceState();
      } catch (mutationError) {
        setError(errorMessage(mutationError));
      } finally {
        setIsMutating(false);
      }
    },
    [refreshGovernanceState],
  );

  const installProvider = useCallback(
    async (providerId: string) => {
      setInstallingProviderId(providerId);
      try {
        await applyProviderMutation(() => installProviderCommand(providerId));
        await refreshCatalog();
      } finally {
        setInstallingProviderId(null);
      }
    },
    [applyProviderMutation, refreshCatalog],
  );

  const connectProvider = useCallback(
    async (request: ProviderConnectionRequest) => {
      if (request.mode === "managed-local") {
        await installProvider(request.providerId);
        return;
      }
      setError(
        "Remote MCP provider connections require a provider manifest and secret reference registered through Tauri.",
      );
    },
    [installProvider],
  );

  const startProvider = useCallback(
    async (providerId: string) => {
      await applyProviderMutation(() => startProviderCommand(providerId));
    },
    [applyProviderMutation],
  );

  const stopProvider = useCallback(
    async (providerId: string) => {
      await applyProviderMutation(() => stopProviderCommand(providerId));
    },
    [applyProviderMutation],
  );

  const refreshHealth = useCallback(
    async (providerId: string) => {
      await applyProviderMutation(() => refreshProviderHealthCommand(providerId));
    },
    [applyProviderMutation],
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

  const capabilities = useMemo(
    () => buildCapabilityItems(capabilityRegistry, runtimeState),
    [capabilityRegistry, runtimeState],
  );
  const providers = useMemo(
    () => buildCapabilityProviders(capabilityRegistry, runtimeState),
    [capabilityRegistry, runtimeState],
  );
  const tools = useMemo(
    () => buildCapabilityTools(capabilityRegistry, runtimeState),
    [capabilityRegistry, runtimeState],
  );
  const enabledCount = capabilities.filter((item) => item.enabled).length;

  const providerById = useCallback(
    (providerId: string) =>
      providers.find((provider) => provider.id === providerId) ?? null,
    [providers],
  );

  const toolsByProvider = useCallback(
    (providerId: string) => tools.filter((tool) => tool.provider === providerId),
    [tools],
  );

  const value = useMemo<CapabilityManagerContextValue>(
    () => ({
      capabilityRegistry,
      runtimeState,
      catalog,
      history,
      capabilities,
      providers,
      tools,
      enabledCount,
      isLoading,
      isMutating,
      installingProviderId,
      error,
      reload,
      connectProvider,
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
      capabilityRegistry,
      runtimeState,
      catalog,
      history,
      capabilities,
      providers,
      tools,
      enabledCount,
      isLoading,
      isMutating,
      installingProviderId,
      error,
      reload,
      connectProvider,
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
