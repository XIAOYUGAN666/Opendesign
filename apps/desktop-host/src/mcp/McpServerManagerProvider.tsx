import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";
import { listen } from "@tauri-apps/api/event";
import {
  clearMcpServerLogs,
  getMcpServerLogs,
  installMcpServer,
  listMcpTools,
  listPlugins,
  refreshMcpHealth,
  setMcpToolVisibility,
  startMcpServer,
  stopMcpServer,
} from "@/lib/commands";
import type {
  McpServerLogEntry,
  McpServerSnapshot,
  McpVisibleTool,
  PluginCatalogEntry,
} from "@/lib/pluginCatalog";

export type McpServerStatus = "not_installed" | McpServerSnapshot["status"];

export type McpServerItem = {
  serverId: string;
  status: Exclude<McpServerStatus, "not_installed">;
  url?: string;
  error?: string;
};

type McpServerManagerContextValue = {
  catalog: PluginCatalogEntry[];
  isLoading: boolean;
  isMutating: boolean;
  mutatingServerId: string | null;
  error: string | null;
  installServer: (serverId: string) => Promise<void>;
  startServer: (serverId: string) => Promise<void>;
  stopServer: (serverId: string) => Promise<void>;
  refreshHealth: (serverId: string) => Promise<void>;
  visibleToolsForServer: (serverId: string) => McpVisibleTool[];
  logsForServer: (serverId: string) => McpServerLogEntry[];
  refreshTools: (serverId: string) => Promise<void>;
  refreshLogs: (serverId: string) => Promise<void>;
  clearLogs: (serverId: string) => Promise<void>;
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
  const [logs, setLogs] = useState<Record<string, McpServerLogEntry[]>>({});
  const [isLoading, setIsLoading] = useState(true);
  const [mutatingServerId, setMutatingServerId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setIsLoading(true);
    try {
      const plugins = await listPlugins();
      setCatalog(plugins);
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

  useEffect(() => {
    let unlisten: (() => void) | undefined;
    let disposed = false;

    void listen<McpServerLogEntry>("mcp-server-log", (event) => {
      const entry = event.payload;
      setLogs((previous) => ({
        ...previous,
        [entry.serverId]: appendLogEntry(previous[entry.serverId] ?? [], entry),
      }));
    })
      .then((nextUnlisten) => {
        if (disposed) {
          nextUnlisten();
        } else {
          unlisten = nextUnlisten;
        }
      })
      .catch(() => undefined);

    return () => {
      disposed = true;
      unlisten?.();
    };
  }, []);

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

  const refreshLogs = useCallback(async (serverId: string) => {
    try {
      const entries = await getMcpServerLogs(serverId);
      setLogs((previous) => ({
        ...previous,
        [serverId]: entries,
      }));
      setError(null);
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }, []);

  const clearLogs = useCallback(async (serverId: string) => {
    try {
      await clearMcpServerLogs(serverId);
      setLogs((previous) => ({
        ...previous,
        [serverId]: [],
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

  const logsForServer = useCallback(
    (serverId: string) => logs[serverId] ?? [],
    [logs],
  );

  const applyServerAction = useCallback(
    async (
      serverId: string,
      action: () => Promise<McpServerSnapshot>,
    ) => {
      setMutatingServerId(serverId);
      setError(null);
      try {
        const snapshot = await action();
        setCatalog((previous) =>
          previous.map((plugin) =>
            plugin.id === serverId ? { ...plugin, installState: "installed" } : plugin,
          ),
        );
        setServers((previous) => ({
          ...previous,
          [serverId]: serverItemFromSnapshot(snapshot),
        }));
        if (snapshot.status === "running") {
          void refreshTools(serverId);
          void refreshLogs(serverId);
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
    [refreshLogs, refreshTools, reload],
  );

  const installServer = useCallback(
    (serverId: string) =>
      applyServerAction(serverId, () => installMcpServer(serverId)),
    [applyServerAction],
  );
  const startServer = useCallback(
    (serverId: string) =>
      applyServerAction(serverId, () => startMcpServer(serverId)),
    [applyServerAction],
  );
  const stopServer = useCallback(
    (serverId: string) =>
      applyServerAction(serverId, () => stopMcpServer(serverId)),
    [applyServerAction],
  );
  const refreshHealth = useCallback(
    (serverId: string) =>
      applyServerAction(serverId, () => refreshMcpHealth(serverId)),
    [applyServerAction],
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
      isLoading,
      isMutating: mutatingServerId !== null,
      mutatingServerId,
      error,
      installServer,
      startServer,
      stopServer,
      refreshHealth,
      visibleToolsForServer,
      logsForServer,
      refreshTools,
      refreshLogs,
      clearLogs,
      setToolVisibility,
      reload,
      serverById,
      statusForPlugin,
    }),
    [
      catalog,
      clearLogs,
      error,
      installServer,
      isLoading,
      logsForServer,
      mutatingServerId,
      refreshHealth,
      refreshLogs,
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

function serverItemFromSnapshot(snapshot: McpServerSnapshot): McpServerItem {
  return {
    serverId: snapshot.serverId,
    status: snapshot.status,
    url: snapshot.url ?? undefined,
    error: snapshot.error ?? undefined,
  };
}

function appendLogEntry(
  previous: McpServerLogEntry[],
  entry: McpServerLogEntry,
): McpServerLogEntry[] {
  const withoutDuplicate = previous.filter(
    (candidate) => candidate.sequence !== entry.sequence,
  );
  return [...withoutDuplicate, entry].sort(
    (left, right) => left.sequence - right.sequence,
  );
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : String(error);
}
