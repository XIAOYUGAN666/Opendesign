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
  uninstallMcpServer,
} from "@/lib/commands";
import {
  createApprovalApi,
  type ApprovalApiClient,
} from "@/assistant/approval/approvalApi";
import {
  policyForVisibleTool,
  toolShouldBeVisible,
} from "@/assistant/approval/toolPolicyMigration";
import type { ToolIdentity, ToolPolicy } from "@/assistant/approval/types";
import { useLangChainStream } from "@assistant-ui/react-langchain";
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
  uninstallServer: (serverId: string) => Promise<void>;
  startServer: (serverId: string) => Promise<void>;
  stopServer: (serverId: string) => Promise<void>;
  refreshHealth: (serverId: string) => Promise<void>;
  visibleToolsForServer: (serverId: string) => McpVisibleTool[];
  logsForServer: (serverId: string) => McpServerLogEntry[];
  refreshTools: (serverId: string) => Promise<void>;
  refreshLogs: (serverId: string) => Promise<void>;
  clearLogs: (serverId: string) => Promise<void>;
  toolPolicyAvailable: boolean;
  toolPolicyForServer: (
    serverId: string,
    toolName: string,
  ) => ToolPolicy | undefined;
  isToolPolicyChangeDisabled: (serverId: string, toolName: string) => boolean;
  setToolPolicy: (
    serverId: string,
    toolName: string,
    policy: ToolPolicy,
  ) => Promise<void>;
  hasPolicyCleanupDebt: boolean;
  retryPolicyCleanup: () => Promise<void>;
  reload: () => Promise<void>;
  serverById: (serverId: string) => McpServerItem | null;
  statusForPlugin: (plugin: PluginCatalogEntry) => McpServerStatus;
};

const McpServerManagerContext =
  createContext<McpServerManagerContextValue | null>(null);

export function McpServerManagerProvider({ children }: PropsWithChildren) {
  const stream = useLangChainStream();
  const approvalClient = stream?.client as unknown as ApprovalApiClient | undefined;
  const approvalApi = useMemo(
    () => (approvalClient ? createApprovalApi(approvalClient) : undefined),
    [approvalClient],
  );
  const [catalog, setCatalog] = useState<PluginCatalogEntry[]>([]);
  const [servers, setServers] = useState<Record<string, McpServerItem>>({});
  const [visibleTools, setVisibleTools] = useState<
    Record<string, McpVisibleTool[]>
  >({});
  const visibleToolsRef = useRef<Record<string, McpVisibleTool[]>>({});
  const [toolPolicies, setToolPolicies] = useState<
    Record<string, Record<string, ToolPolicy>>
  >({});
  const [inconsistentTools, setInconsistentTools] = useState<
    ReadonlySet<string>
  >(new Set());
  const [toolPolicyAvailable, setToolPolicyAvailable] = useState(
    Boolean(approvalApi),
  );
  const [logs, setLogs] = useState<Record<string, McpServerLogEntry[]>>({});
  const [isLoading, setIsLoading] = useState(true);
  const [mutatingServerId, setMutatingServerId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const toolMutationQueues = useRef(new Map<string, Promise<unknown>>());
  const policyCleanupDebt = useRef(new Set<string>());
  const [policyCleanupDebtCount, setPolicyCleanupDebtCount] = useState(0);

  const addPolicyCleanupDebt = useCallback((connectorInstanceId: string) => {
    policyCleanupDebt.current.add(connectorInstanceId);
    setPolicyCleanupDebtCount(policyCleanupDebt.current.size);
  }, []);

  useEffect(() => {
    setToolPolicyAvailable(Boolean(approvalApi));
  }, [approvalApi]);

  const replaceVisibleTools = useCallback(
    (serverId: string, tools: McpVisibleTool[]) => {
      visibleToolsRef.current = { ...visibleToolsRef.current, [serverId]: tools };
      setVisibleTools(visibleToolsRef.current);
    },
    [],
  );

  const replaceToolPolicy = useCallback(
    (serverId: string, toolName: string, policy: ToolPolicy) => {
      setToolPolicies((previous) => ({
        ...previous,
        [serverId]: { ...previous[serverId], [toolName]: policy },
      }));
    },
    [],
  );

  const clearInconsistentTool = useCallback((serverId: string, toolName: string) => {
    const key = toolMutationKey(serverId, toolName);
    setInconsistentTools((previous) => {
      if (!previous.has(key)) return previous;
      const next = new Set(previous);
      next.delete(key);
      return next;
    });
  }, []);

  const markInconsistentTool = useCallback((serverId: string, toolName: string) => {
    const key = toolMutationKey(serverId, toolName);
    setInconsistentTools((previous) => new Set(previous).add(key));
  }, []);

  const enqueueToolMutation = useCallback(
    async <T,>(serverId: string, toolName: string, action: () => Promise<T>) => {
      const key = toolMutationKey(serverId, toolName);
      const previous = toolMutationQueues.current.get(key) ?? Promise.resolve();
      const next = previous.catch(() => undefined).then(action);
      toolMutationQueues.current.set(key, next);
      try {
        return await next;
      } finally {
        if (toolMutationQueues.current.get(key) === next) {
          toolMutationQueues.current.delete(key);
        }
      }
    },
    [],
  );

  const toolIdentity = useCallback(
    (serverId: string, toolName: string): ToolIdentity => {
      const connectorInstanceId = catalog.find((plugin) => plugin.id === serverId)
        ?.connectorInstanceId;
      if (!connectorInstanceId) {
        throw new Error("连接器身份尚未就绪。请刷新连接器后重试。");
      }
      return { connectorInstanceId, toolName };
    },
    [catalog],
  );

  const readPersistedToolPolicy = useCallback(
    async (
      serverId: string,
      tool: McpVisibleTool,
    ): Promise<{ api: NonNullable<typeof approvalApi>; identity: ToolIdentity; policy: ToolPolicy; persisted: boolean }> => {
      if (!approvalApi) {
        setToolPolicyAvailable(false);
        throw new Error("审批策略 Store 暂不可用。请等待 Agent Server 就绪后重试。");
      }
      const identity = toolIdentity(serverId, tool.name);
      const stored = await approvalApi.getToolPolicy(identity);
      if (!stored.available) {
        setToolPolicyAvailable(false);
        throw new Error("审批策略 Store 暂不可用。请等待 Agent Server 就绪后重试。");
      }
      setToolPolicyAvailable(true);
      return {
        api: approvalApi,
        identity,
        policy: stored.policy ?? policyForVisibleTool(tool),
        persisted: stored.policy !== undefined,
      };
    },
    [approvalApi, toolIdentity],
  );

  const reconcileToolPolicies = useCallback(
    async (serverId: string, snapshot: { tools: McpVisibleTool[] }) => {
      for (const tool of snapshot.tools) {
        await enqueueToolMutation(serverId, tool.name, async () => {
          const { api, identity, policy, persisted } = await readPersistedToolPolicy(
            serverId,
            tool,
          );
          if (!persisted) {
            try {
              await api.putToolPolicy(identity, policy);
            } catch {
              setToolPolicyAvailable(false);
              throw new Error("审批策略 Store 暂不可用。请等待 Agent Server 就绪后重试。");
            }
          }
          replaceToolPolicy(serverId, tool.name, policy);
          if (tool.enabled !== toolShouldBeVisible(policy)) {
            const corrected = await setMcpToolVisibility(
              serverId,
              tool.name,
              toolShouldBeVisible(policy),
            );
            replaceVisibleTools(serverId, corrected.tools);
          }
          clearInconsistentTool(serverId, tool.name);
        });
      }
    },
    [
      clearInconsistentTool,
      enqueueToolMutation,
      readPersistedToolPolicy,
      replaceToolPolicy,
      replaceVisibleTools,
    ],
  );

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
      replaceVisibleTools(serverId, snapshot.tools);
      await reconcileToolPolicies(serverId, snapshot);
      setError(null);
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }, [reconcileToolPolicies, replaceVisibleTools]);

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

  const setToolPolicy = useCallback(
    async (serverId: string, toolName: string, nextPolicy: ToolPolicy) => {
      setMutatingServerId(serverId);
      setError(null);
      try {
        await enqueueToolMutation(serverId, toolName, async () => {
          const currentTool = visibleToolsRef.current[serverId]?.find(
            (tool) => tool.name === toolName,
          );
          if (!currentTool) {
            throw new Error("工具清单已过期。请刷新工具后重试。");
          }

          const { api, identity, policy: previousPolicy } =
            await readPersistedToolPolicy(serverId, currentTool);
          if (previousPolicy === nextPolicy) {
            replaceToolPolicy(serverId, toolName, nextPolicy);
            clearInconsistentTool(serverId, toolName);
            return;
          }

          if (nextPolicy === "block") {
            try {
              await api.putToolPolicy(identity, nextPolicy);
            } catch {
              setToolPolicyAvailable(false);
              throw new Error("审批策略 Store 暂不可用。请等待 Agent Server 就绪后重试。");
            }
            try {
              const snapshot = await setMcpToolVisibility(serverId, toolName, false);
              replaceVisibleTools(serverId, snapshot.tools);
              replaceToolPolicy(serverId, toolName, nextPolicy);
              clearInconsistentTool(serverId, toolName);
              return;
            } catch (caught) {
              markInconsistentTool(serverId, toolName);
              try {
                await api.putToolPolicy(identity, previousPolicy);
                const reread = await api.getToolPolicy(identity);
                if (!reread.available || reread.policy !== previousPolicy) {
                  markInconsistentTool(serverId, toolName);
                }
              } catch {
                setToolPolicyAvailable(false);
                markInconsistentTool(serverId, toolName);
              }
              throw new Error(
                `无法阻止 ${toolName}；已尝试恢复原审批策略。${errorMessage(caught)}`,
              );
            }
          }

          try {
            const snapshot = await setMcpToolVisibility(serverId, toolName, true);
            replaceVisibleTools(serverId, snapshot.tools);
          } catch (caught) {
            throw new Error(`无法重新启用 ${toolName}。${errorMessage(caught)}`);
          }

          try {
            await api.putToolPolicy(identity, nextPolicy);
            replaceToolPolicy(serverId, toolName, nextPolicy);
            clearInconsistentTool(serverId, toolName);
          } catch {
            setToolPolicyAvailable(false);
            try {
              const snapshot = await setMcpToolVisibility(serverId, toolName, false);
              replaceVisibleTools(serverId, snapshot.tools);
              const reread = await api.getToolPolicy(identity);
              if (!reread.available || reread.policy !== previousPolicy) {
                markInconsistentTool(serverId, toolName);
              }
            } catch {
              markInconsistentTool(serverId, toolName);
            }
            throw new Error(
              `审批策略未能保存；${toolName} 已重新隐藏。请刷新后重试。`,
            );
          }
        });
      } catch (caught) {
        setError(errorMessage(caught));
      } finally {
        setMutatingServerId(null);
      }
    },
    [
      clearInconsistentTool,
      enqueueToolMutation,
      markInconsistentTool,
      readPersistedToolPolicy,
      replaceToolPolicy,
      replaceVisibleTools,
    ],
  );

  const visibleToolsForServer = useCallback(
    (serverId: string) => visibleTools[serverId] ?? [],
    [visibleTools],
  );

  const toolPolicyForServer = useCallback(
    (serverId: string, toolName: string) => toolPolicies[serverId]?.[toolName],
    [toolPolicies],
  );

  const isToolPolicyChangeDisabled = useCallback(
    (serverId: string, toolName: string) =>
      inconsistentTools.has(toolMutationKey(serverId, toolName)),
    [inconsistentTools],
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
  const retryPolicyCleanup = useCallback(async () => {
    if (!approvalApi || policyCleanupDebt.current.size === 0) return;
    for (const connectorInstanceId of [...policyCleanupDebt.current]) {
      try {
        await approvalApi.deleteConnectorPolicies(connectorInstanceId);
        policyCleanupDebt.current.delete(connectorInstanceId);
      } catch {
        setToolPolicyAvailable(false);
      }
    }
    setPolicyCleanupDebtCount(policyCleanupDebt.current.size);
  }, [approvalApi]);

  useEffect(() => {
    void retryPolicyCleanup();
  }, [retryPolicyCleanup]);

  const uninstallServer = useCallback(
    async (serverId: string) => {
      setMutatingServerId(serverId);
      setError(null);
      try {
        const result = await uninstallMcpServer(serverId);
        setVisibleTools((previous) => {
          const next = { ...previous };
          delete next[serverId];
          visibleToolsRef.current = next;
          return next;
        });
        setToolPolicies((previous) => {
          const next = { ...previous };
          delete next[serverId];
          return next;
        });
        setLogs((previous) => {
          const next = { ...previous };
          delete next[serverId];
          return next;
        });
        if (!approvalApi) {
          addPolicyCleanupDebt(result.connectorInstanceId);
          setToolPolicyAvailable(false);
          setError("连接器已卸载；审批策略将在 Agent Server 恢复后清理。");
        } else {
          try {
            await approvalApi.deleteConnectorPolicies(result.connectorInstanceId);
          } catch {
            addPolicyCleanupDebt(result.connectorInstanceId);
            setToolPolicyAvailable(false);
            setError("连接器已卸载；审批策略清理将在稍后自动重试。");
          }
        }
        await retryPolicyCleanup();
        await reload();
      } catch (caught) {
        setError(errorMessage(caught));
      } finally {
        setMutatingServerId(null);
      }
    },
    [addPolicyCleanupDebt, approvalApi, reload, retryPolicyCleanup],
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
      uninstallServer,
      startServer,
      stopServer,
      refreshHealth,
      visibleToolsForServer,
      logsForServer,
      refreshTools,
      refreshLogs,
      clearLogs,
      toolPolicyAvailable,
      toolPolicyForServer,
      isToolPolicyChangeDisabled,
      setToolPolicy,
      hasPolicyCleanupDebt: policyCleanupDebtCount > 0,
      retryPolicyCleanup,
      reload,
      serverById,
      statusForPlugin,
    }),
    [
      catalog,
      clearLogs,
      error,
      installServer,
      uninstallServer,
      isLoading,
      logsForServer,
      mutatingServerId,
      refreshHealth,
      refreshLogs,
      refreshTools,
      reload,
      serverById,
      toolPolicyAvailable,
      toolPolicyForServer,
      isToolPolicyChangeDisabled,
      setToolPolicy,
      policyCleanupDebtCount,
      retryPolicyCleanup,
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

function toolMutationKey(serverId: string, toolName: string): string {
  return `${serverId}:${toolName}`;
}
