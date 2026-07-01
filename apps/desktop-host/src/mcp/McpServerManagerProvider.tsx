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
  installMcpServer,
  listMcpTools,
  listPlugins,
  listRecentToolCalls,
  refreshMcpHealth,
  setMcpToolVisibility,
  startMcpServer,
  stopMcpServer,
} from "@/lib/commands";
import type {
  McpVisibleTool,
  PluginCatalogEntry,
} from "@/lib/pluginCatalog";
import type { ToolCallHistoryRecord } from "@/lib/toolHistory";

const DEFAULT_HISTORY_LIMIT = 100;

export type McpServerStatus = "not_installed" | "stopped" | "running" | "error";

export type McpServerItem = {
  serverId: string;
  status: Exclude<McpServerStatus, "not_installed">;
  url?: string;
  error?: string;
};

type McpServerManagerContextValue = {
  catalog: PluginCatalogEntry[];
  history: ToolCallHistoryRecord[];
  isLoading: boolean;
  isMutating: boolean;
  mutatingServerId: string | null;
  error: string | null;
  installServer: (serverId: string) => Promise<void>;
  startServer: (serverId: string) => Promise<void>;
  stopServer: (serverId: string) => Promise<void>;
  refreshHealth: (serverId: string) => Promise<void>;
  visibleToolsForServer: (serverId: string) => McpVisibleTool[];
  refreshTools: (serverId: string) => Promise<void>;
  setToolVisibility: (
    serverId: string,
    toolName: string,
    enabled: boolean,
  ) => Promise<void>;
  reload: () => Promise<void>;
  serverById: (serverId: string) => McpServerItem | null;
  statusForPlugin: (plugin: PluginCatalogEntry) => McpServerStatus;
};

const McpServerManagerContext =
  createContext<McpServerManagerContextValue | null>(null);

export function McpServerManagerProvider({ children }: PropsWithChildren) {
  const [catalog, setCatalog] = useState<PluginCatalogEntry[]>([]);
  const [servers, setServers] = useState<Record<string, McpServerItem>>({});
  const [visibleTools, setVisibleTools] = useState<
    Record<string, McpVisibleTool[]>
  >({});
  const [history, setHistory] = useState<ToolCallHistoryRecord[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [mutatingServerId, setMutatingServerId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setIsLoading(true);
    try {
      const [plugins, records] = await Promise.all([
        listPlugins(),
        listRecentToolCalls(DEFAULT_HISTORY_LIMIT),
      ]);
      setCatalog(plugins);
      setHistory(records);
      setServers((previous) => reconcileServerItems(previous, plugins));
      setError(null);
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const refreshTools = useCallback(async (serverId: string) => {
    try {
      const snapshot = await listMcpTools(serverId);
      setVisibleTools((previous) => ({
        ...previous,
        [serverId]: snapshot.tools,
      }));
      setError(null);
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }, []);

  const setToolVisibility = useCallback(
    async (serverId: string, toolName: string, enabled: boolean) => {
      setMutatingServerId(serverId);
      setError(null);
      try {
        const snapshot = await setMcpToolVisibility(serverId, toolName, enabled);
        setVisibleTools((previous) => ({
          ...previous,
          [serverId]: snapshot.tools,
        }));
      } catch (caught) {
        setError(errorMessage(caught));
      } finally {
        setMutatingServerId(null);
      }
    },
    [],
  );

  const visibleToolsForServer = useCallback(
    (serverId: string) => visibleTools[serverId] ?? [],
    [visibleTools],
  );

  const applyServerAction = useCallback(
    async (
      serverId: string,
      action: () => Promise<void>,
      nextStatus: Exclude<McpServerStatus, "not_installed">,
    ) => {
      setMutatingServerId(serverId);
      setError(null);
      try {
        await action();
        setCatalog((previous) =>
          previous.map((plugin) =>
            plugin.id === serverId ? { ...plugin, installState: "installed" } : plugin,
          ),
        );
        setServers((previous) => ({
          ...previous,
          [serverId]: {
            ...previous[serverId],
            serverId,
            status: nextStatus,
            error: undefined,
          },
        }));
        if (nextStatus === "running") {
          void refreshTools(serverId);
        }
        void reload();
      } catch (caught) {
        const message = errorMessage(caught);
        setError(message);
        setServers((previous) => ({
          ...previous,
          [serverId]: {
            ...previous[serverId],
            serverId,
            status: "error",
            error: message,
          },
        }));
      } finally {
        setMutatingServerId(null);
      }
    },
    [refreshTools, reload],
  );

  const installServer = useCallback(
    (serverId: string) =>
      applyServerAction(serverId, () => installMcpServer(serverId), "stopped"),
    [applyServerAction],
  );
  const startServer = useCallback(
    (serverId: string) =>
      applyServerAction(serverId, () => startMcpServer(serverId), "running"),
    [applyServerAction],
  );
  const stopServer = useCallback(
    (serverId: string) =>
      applyServerAction(serverId, () => stopMcpServer(serverId), "stopped"),
    [applyServerAction],
  );
  const refreshHealth = useCallback(
    (serverId: string) =>
      applyServerAction(
        serverId,
        () => refreshMcpHealth(serverId),
        servers[serverId]?.status ?? "stopped",
      ),
    [applyServerAction, servers],
  );
  const serverById = useCallback(
    (serverId: string) => servers[serverId] ?? null,
    [servers],
  );
  const statusForPlugin = useCallback(
    (plugin: PluginCatalogEntry): McpServerStatus =>
      servers[plugin.id]?.status ??
      (plugin.installState === "installed" ? "stopped" : "not_installed"),
    [servers],
  );

  const value = useMemo<McpServerManagerContextValue>(
    () => ({
      catalog,
      history,
      isLoading,
      isMutating: mutatingServerId !== null,
      mutatingServerId,
      error,
      installServer,
      startServer,
      stopServer,
      refreshHealth,
      visibleToolsForServer,
      refreshTools,
      setToolVisibility,
      reload,
      serverById,
      statusForPlugin,
    }),
    [
      catalog,
      error,
      history,
      installServer,
      isLoading,
      mutatingServerId,
      refreshHealth,
      refreshTools,
      reload,
      serverById,
      setToolVisibility,
      startServer,
      statusForPlugin,
      stopServer,
      visibleToolsForServer,
    ],
  );

  return (
    <McpServerManagerContext.Provider value={value}>
      {children}
    </McpServerManagerContext.Provider>
  );
}

export function useMcpServerManager() {
  const context = useContext(McpServerManagerContext);
  if (!context) {
    throw new Error("useMcpServerManager must be used inside McpServerManagerProvider");
  }
  return context;
}

function reconcileServerItems(
  previous: Record<string, McpServerItem>,
  plugins: PluginCatalogEntry[],
): Record<string, McpServerItem> {
  const next: Record<string, McpServerItem> = {};
  for (const plugin of plugins) {
    if (plugin.installState === "installed") {
      next[plugin.id] = previous[plugin.id] ?? {
        serverId: plugin.id,
        status: "stopped",
      };
    }
  }
  return next;
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : String(error);
}
