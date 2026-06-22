import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";
import {
  getToolRegistry,
  installPlugin,
  listPlugins,
  listRecentToolCalls,
  refreshMcpHealth,
  setMcpToolEnabled,
  startAgentServer,
  startMcpServer,
  stopMcpServer,
} from "@/lib/commands";
import type { PluginCatalogEntry } from "@/lib/pluginCatalog";
import {
  findProvider,
  toolsForProvider,
  type ToolCallHistoryRecord,
  type ToolProviderSnapshot,
  type ToolRegistrySnapshot,
  type ToolSnapshot,
} from "@/lib/toolRegistry";

export const RFEM_PROVIDER_ID = "dlubal-rfem-mcp_server";
const DEFAULT_HISTORY_LIMIT = 100;

type ToolRegistryContextValue = {
  registry: ToolRegistrySnapshot | null;
  catalog: PluginCatalogEntry[];
  provider: ToolProviderSnapshot | null;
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
  startProvider: () => Promise<void>;
  stopProvider: () => Promise<void>;
  refreshHealth: () => Promise<void>;
  refreshHistory: () => Promise<void>;
  setToolEnabled: (toolName: string, enabled: boolean) => Promise<void>;
};

const ToolRegistryContext = createContext<ToolRegistryContextValue | null>(null);

export function ToolRegistryProvider({ children }: PropsWithChildren) {
  const [registry, setRegistry] = useState<ToolRegistrySnapshot | null>(null);
  const [catalog, setCatalog] = useState<PluginCatalogEntry[]>([]);
  const [history, setHistory] = useState<ToolCallHistoryRecord[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isMutating, setIsMutating] = useState(false);
  const [installingProviderId, setInstallingProviderId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const registryRequestSeq = useRef(0);

  const applyRegistryRequest = useCallback(
    async (request: () => Promise<ToolRegistrySnapshot>) => {
      const requestSeq = registryRequestSeq.current + 1;
      registryRequestSeq.current = requestSeq;
      setIsLoading(true);
      setError(null);
      try {
        const snapshot = await request();
        if (registryRequestSeq.current === requestSeq) {
          setRegistry(snapshot);
          setError(null);
        }
      } catch (requestError) {
        if (registryRequestSeq.current === requestSeq) {
          setError(errorMessage(requestError));
        }
      } finally {
        if (registryRequestSeq.current === requestSeq) {
          setIsLoading(false);
        }
      }
    },
    [],
  );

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
    await applyRegistryRequest(getToolRegistry);
  }, [applyRegistryRequest]);

  useEffect(() => {
    let active = true;
    async function initialize() {
      try {
        await startAgentServer();
      } catch (startupError) {
        if (active) setError(errorMessage(startupError));
      }
      if (!active) return;
      await Promise.all([
        applyRegistryRequest(getToolRegistry),
        refreshCatalog(),
        refreshHistory(),
      ]);
    }

    void initialize();
    return () => {
      active = false;
    };
  }, [applyRegistryRequest, refreshCatalog, refreshHistory]);

  const installProvider = useCallback(
    async (pluginId: string) => {
      setIsMutating(true);
      setInstallingProviderId(pluginId);
      setError(null);
      try {
        await applyRegistryRequest(() => installPlugin(pluginId));
        await refreshCatalog();
      } catch (installError) {
        setError(errorMessage(installError));
      } finally {
        setInstallingProviderId(null);
        setIsMutating(false);
      }
    },
    [applyRegistryRequest, refreshCatalog],
  );

  const startProvider = useCallback(async () => {
    setIsMutating(true);
    await applyRegistryRequest(() => startMcpServer(RFEM_PROVIDER_ID));
    setIsMutating(false);
  }, [applyRegistryRequest]);

  const stopProvider = useCallback(async () => {
    setIsMutating(true);
    await applyRegistryRequest(() => stopMcpServer(RFEM_PROVIDER_ID));
    setIsMutating(false);
  }, [applyRegistryRequest]);

  const refreshHealth = useCallback(async () => {
    setIsMutating(true);
    await applyRegistryRequest(() => refreshMcpHealth(RFEM_PROVIDER_ID));
    setIsMutating(false);
  }, [applyRegistryRequest]);

  const setToolEnabled = useCallback(
    async (toolName: string, enabled: boolean) => {
      if (!registry) return;
      const previous = registry;
      setIsMutating(true);
      setError(null);
      setRegistry(toggleTool(previous, toolName, enabled));
      try {
        const next = await setMcpToolEnabled(RFEM_PROVIDER_ID, toolName, enabled);
        setRegistry(next);
      } catch (toggleError) {
        setRegistry(previous);
        setError(errorMessage(toggleError));
      } finally {
        setIsMutating(false);
      }
    },
    [registry],
  );

  const provider = findProvider(registry, RFEM_PROVIDER_ID);
  const tools = toolsForProvider(registry, RFEM_PROVIDER_ID);
  const enabledToolsCount = tools.filter((tool) => tool.enabled).length;
  const approvalToolsCount = tools.filter(
    (tool) => tool.enabled && tool.interrupt.required,
  ).length;

  const value = useMemo<ToolRegistryContextValue>(
    () => ({
      registry,
      catalog,
      provider,
      tools,
      history,
      isLoading,
      isMutating,
      installingProviderId,
      error,
      enabledToolsCount,
      approvalToolsCount,
      reload,
      installProvider,
      startProvider,
      stopProvider,
      refreshHealth,
      refreshHistory,
      setToolEnabled,
    }),
    [
      registry,
      catalog,
      provider,
      tools,
      history,
      isLoading,
      isMutating,
      installingProviderId,
      error,
      enabledToolsCount,
      approvalToolsCount,
      reload,
      installProvider,
      startProvider,
      stopProvider,
      refreshHealth,
      refreshHistory,
      setToolEnabled,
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

function toggleTool(
  snapshot: ToolRegistrySnapshot,
  toolName: string,
  enabled: boolean,
): ToolRegistrySnapshot {
  return {
    ...snapshot,
    tools: snapshot.tools.map((tool) =>
      tool.provider === RFEM_PROVIDER_ID && tool.name === toolName
        ? { ...tool, enabled }
        : tool,
    ),
  };
}

function errorMessage(error: unknown) {
  if (error instanceof Error) return error.message;
  return String(error);
}
