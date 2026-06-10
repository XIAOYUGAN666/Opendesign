import { useEffect, useMemo, useRef, useState } from "react";
import { Loader2, PlugZap, X } from "lucide-react";

import {
  fetchMcpCapabilities,
  fetchMcpConnectorList,
  fetchThreadMcpSettings,
  saveThreadMcpSettings,
} from "../../connectors/api";
import type {
  McpCapabilityCatalog,
  McpConnector,
  ThreadMcpSettings,
} from "../../connectors/types";

type McpThreadDialogProps = {
  threadId: string | null;
  onSaved: (settings: ThreadMcpSettings) => void;
};

function emptySettings(threadId: string | null): ThreadMcpSettings {
  return {
    catalog_revision: "",
    thread_id: threadId ?? "",
    connectors: {},
    updated_at: "",
  };
}

function connectorToolNames(catalog: McpCapabilityCatalog): string[] {
  return catalog.tools.map((tool) => tool.canonical_name);
}

function defaultToolNames(catalog: McpCapabilityCatalog): string[] {
  return catalog.tools
    .filter((tool) => tool.enabled_by_default)
    .map((tool) => tool.canonical_name);
}

function enabledToolNames(settings: ThreadMcpSettings, connectorId: string): string[] {
  return settings.connectors[connectorId]?.enabled_tools ?? [];
}

function disabledToolNames(settings: ThreadMcpSettings, connectorId: string): string[] {
  return settings.connectors[connectorId]?.disabled_tools ?? [];
}

function connectorProfiles(connector: McpConnector | undefined): string[] {
  return connector?.profiles && connector.profiles.length > 0
    ? connector.profiles
    : ["read_only"];
}

export function McpThreadDialog({ threadId, onSaved }: McpThreadDialogProps) {
  const [open, setOpen] = useState(false);
  const [connectors, setConnectors] = useState<McpConnector[]>([]);
  const [catalogs, setCatalogs] = useState<Record<string, McpCapabilityCatalog>>({});
  const [settings, setSettings] = useState<ThreadMcpSettings>(() => emptySettings(threadId));
  const [loading, setLoading] = useState(false);
  const [busyAction, setBusyAction] = useState("");
  const [pendingCatalogCount, setPendingCatalogCount] = useState(0);
  const [error, setError] = useState("");
  const dialogSessionRef = useRef(0);
  const pendingCatalogCountRef = useRef(0);
  const settingsDirtyRef = useRef(false);
  const threadIdRef = useRef(threadId);
  threadIdRef.current = threadId;

  const enabledToolCount = useMemo(
    () =>
      Object.values(settings.connectors).reduce(
        (total, connector) => total + (connector.enabled ? connector.enabled_tools.length : 0),
        0,
      ),
    [settings.connectors],
  );

  useEffect(() => {
    if (!open) {
      return;
    }

    const dialogSession = dialogSessionRef.current + 1;
    dialogSessionRef.current = dialogSession;
    settingsDirtyRef.current = false;
    let cancelled = false;
    setLoading(true);
    pendingCatalogCountRef.current = 0;
    setPendingCatalogCount(0);
    setBusyAction("");
    setError("");
    setConnectors([]);
    setCatalogs({});
    setSettings(emptySettings(threadId));
    void fetchMcpConnectorList()
      .then((response) => {
        if (!cancelled && dialogSessionRef.current === dialogSession) {
          const items = response.items;
          setConnectors(items);
          const catalogRevision = response.catalog_revision ?? "";
          if (catalogRevision) {
            setSettings((current) =>
              current.catalog_revision ? current : { ...current, catalog_revision: catalogRevision },
            );
          }
        }
      })
      .catch((nextError) => {
        if (!cancelled && dialogSessionRef.current === dialogSession) {
          setError(nextError instanceof Error ? nextError.message : "连接器加载失败");
        }
      })
      .finally(() => {
        if (!cancelled && dialogSessionRef.current === dialogSession) {
          setLoading(false);
        }
      });

    if (!threadId) {
      return () => {
        cancelled = true;
      };
    }

    void fetchThreadMcpSettings(threadId)
      .then((nextSettings) => {
        if (
          !cancelled &&
          dialogSessionRef.current === dialogSession &&
          !settingsDirtyRef.current
        ) {
          setSettings(nextSettings);
        }
      })
      .catch(() => {
        if (
          !cancelled &&
          dialogSessionRef.current === dialogSession &&
          !settingsDirtyRef.current
        ) {
          setSettings(emptySettings(threadId));
        }
      });

    return () => {
      cancelled = true;
    };
  }, [open, threadId]);

  useEffect(() => {
    if (!open) {
      return;
    }

    function onDocumentKeyDown(event: globalThis.KeyboardEvent): void {
      if (event.key === "Escape") {
        closeDialog();
      }
    }

    document.addEventListener("keydown", onDocumentKeyDown);
    return () => {
      document.removeEventListener("keydown", onDocumentKeyDown);
    };
  }, [open]);

  function closeDialog(): void {
    dialogSessionRef.current += 1;
    pendingCatalogCountRef.current = 0;
    setPendingCatalogCount(0);
    settingsDirtyRef.current = false;
    setBusyAction("");
    setOpen(false);
  }

  useEffect(() => {
    if (!open || connectors.length === 0) {
      return;
    }

    const configuredConnectorIds = new Set(connectors.map((connector) => connector.connector_id));
    Object.entries(settings.connectors)
      .filter(([, connectorSettings]) => connectorSettings.enabled)
      .map(([connectorId]) => connectorId)
      .filter((connectorId) => configuredConnectorIds.has(connectorId))
      .filter((connectorId) => !catalogs[connectorId])
      .forEach((connectorId) => {
        const dialogSession = dialogSessionRef.current;
        void loadCatalog(connectorId, dialogSession).catch((nextError) => {
          if (dialogSessionRef.current === dialogSession) {
            setError(nextError instanceof Error ? nextError.message : "能力目录加载失败");
          }
        });
      });
  }, [catalogs, connectors, open, settings.connectors]);

  async function loadCatalog(
    connectorId: string,
    dialogSession = dialogSessionRef.current,
  ): Promise<McpCapabilityCatalog | null> {
    const cachedCatalog = catalogs[connectorId];
    if (cachedCatalog) {
      return cachedCatalog;
    }
    pendingCatalogCountRef.current += 1;
    setPendingCatalogCount(pendingCatalogCountRef.current);
    setBusyAction(`${connectorId}:catalog`);
    try {
      const catalog = await fetchMcpCapabilities(connectorId);
      if (dialogSessionRef.current !== dialogSession) {
        return null;
      }
      setCatalogs((current) => ({ ...current, [connectorId]: catalog }));
      return catalog;
    } finally {
      if (dialogSessionRef.current === dialogSession) {
        pendingCatalogCountRef.current = Math.max(0, pendingCatalogCountRef.current - 1);
        setPendingCatalogCount(pendingCatalogCountRef.current);
        if (pendingCatalogCountRef.current === 0) {
          setBusyAction("");
        }
      }
    }
  }

  async function toggleConnector(connectorId: string): Promise<void> {
    const dialogSession = dialogSessionRef.current;
    const requestThreadId = threadIdRef.current;
    const connector = connectors.find((item) => item.connector_id === connectorId);
    settingsDirtyRef.current = true;
    setError("");
    try {
      const catalog = await loadCatalog(connectorId, dialogSession);
      if (
        !catalog ||
        dialogSessionRef.current !== dialogSession ||
        threadIdRef.current !== requestThreadId
      ) {
        return;
      }
      setSettings((current) => {
        const isEnabled = Boolean(current.connectors[connectorId]?.enabled);
        if (isEnabled) {
          const { [connectorId]: _removedConnector, ...remainingConnectors } =
            current.connectors;
          return {
            ...current,
            connectors: remainingConnectors,
          };
        }

        const defaults = defaultToolNames(catalog);
        const disabled = connectorToolNames(catalog).filter(
          (toolName) => !defaults.includes(toolName),
        );
        return {
          ...current,
          connectors: {
            ...current.connectors,
            [connectorId]: {
              enabled: true,
              profile: connectorProfiles(connector)[0],
              enabled_tools: defaults,
              disabled_tools: disabled,
            },
          },
        };
      });
    } catch (nextError) {
      if (dialogSessionRef.current === dialogSession && threadIdRef.current === requestThreadId) {
        setError(nextError instanceof Error ? nextError.message : "能力目录加载失败");
      }
    }
  }

  function toggleTool(connectorId: string, canonicalName: string): void {
    settingsDirtyRef.current = true;
    setSettings((current) => {
      const connectorSettings = current.connectors[connectorId];
      if (!connectorSettings) {
        return current;
      }
      const enabled = new Set(enabledToolNames(current, connectorId));
      const disabled = new Set(disabledToolNames(current, connectorId));
      if (enabled.has(canonicalName)) {
        enabled.delete(canonicalName);
        disabled.add(canonicalName);
      } else {
        enabled.add(canonicalName);
        disabled.delete(canonicalName);
      }
      return {
        ...current,
        connectors: {
          ...current.connectors,
          [connectorId]: {
            ...connectorSettings,
            enabled_tools: [...enabled],
            disabled_tools: [...disabled],
          },
        },
      };
    });
  }

  function changeProfile(connectorId: string, profile: string): void {
    settingsDirtyRef.current = true;
    setSettings((current) => {
      const connectorSettings = current.connectors[connectorId];
      if (!connectorSettings) {
        return current;
      }
      return {
        ...current,
        connectors: {
          ...current.connectors,
          [connectorId]: { ...connectorSettings, profile },
        },
      };
    });
  }

  async function save(): Promise<void> {
    if (!threadId) {
      setError("需要先创建会话。");
      return;
    }
    if (loading || pendingCatalogCountRef.current > 0) {
      setError("能力目录加载中，请稍后保存。");
      return;
    }

    const saveThreadId = threadId;
    const dialogSession = dialogSessionRef.current;
    setBusyAction("save");
    setError("");
    try {
      const saved = await saveThreadMcpSettings(saveThreadId, {
        catalog_revision: settings.catalog_revision ?? "",
        connectors: settings.connectors,
      });
      if (
        dialogSessionRef.current !== dialogSession ||
        threadIdRef.current !== saveThreadId ||
        saved.thread_id !== saveThreadId
      ) {
        return;
      }
      settingsDirtyRef.current = false;
      onSaved(saved);
      setBusyAction("");
      pendingCatalogCountRef.current = 0;
      setPendingCatalogCount(0);
      dialogSessionRef.current += 1;
      setOpen(false);
    } catch (nextError) {
      if (dialogSessionRef.current === dialogSession) {
        setError(nextError instanceof Error ? nextError.message : "连接器设置保存失败");
      }
    } finally {
      if (dialogSessionRef.current === dialogSession) {
        setBusyAction("");
      }
    }
  }

  return (
    <>
      <button
        type="button"
        className="mcp-thread-trigger"
        aria-label="连接器"
        title="连接器"
        onClick={() => setOpen(true)}
      >
        <PlugZap size={16} />
        <span>连接器</span>
      </button>

      {open ? (
        <div className="mcp-thread-dialog-backdrop">
          <section
            role="dialog"
            aria-label="当前会话连接器"
            aria-modal="true"
            className="mcp-thread-dialog"
          >
            <header className="mcp-thread-dialog-header">
              <div>
                <strong>当前会话连接器</strong>
                <span>{enabledToolCount} 个工具已启用</span>
              </div>
              <button
                type="button"
                className="mcp-thread-close-button"
                aria-label="关闭"
                onClick={closeDialog}
              >
                <X size={16} />
              </button>
            </header>

            {error ? <div className="admin-error is-compact">{error}</div> : null}

            <div className="mcp-thread-dialog-body">
              {loading ? (
                <div className="mcp-thread-empty">
                  <Loader2 size={15} className="assistant-spin" />
                  <span>连接器加载中</span>
                </div>
              ) : null}

              {!loading && connectors.length === 0 ? (
                <div className="mcp-thread-empty">暂无可用连接器。</div>
              ) : null}

              {connectors.map((connector) => {
                const connectorId = connector.connector_id;
                const catalog = catalogs[connectorId];
                const connectorSettings = settings.connectors[connectorId];
                const isEnabled = Boolean(connectorSettings?.enabled);
                const isCatalogLoading = busyAction === `${connectorId}:catalog`;
                const isConnectorDisabled = busyAction === "save" || isCatalogLoading;
                const profiles = connectorProfiles(connector);
                return (
                  <section className="mcp-thread-connector" key={connectorId}>
                    <label className="mcp-thread-connector-toggle">
                      <input
                        type="checkbox"
                        checked={isEnabled}
                        disabled={isConnectorDisabled}
                        onChange={() => void toggleConnector(connectorId)}
                      />
                      <span>
                        <strong>{connector.display_name}</strong>
                        <small>{connector.vendor}</small>
                      </span>
                    </label>
                    <div className="mcp-thread-counts">
                      <span>tools {connector.capability_counts.tools}</span>
                      <span>resources {connector.capability_counts.resources}</span>
                      <span>prompts {connector.capability_counts.prompts}</span>
                    </div>
                    {isCatalogLoading ? (
                      <div className="mcp-thread-tool-loading">
                        <Loader2 size={14} className="assistant-spin" />
                        <span>能力目录加载中</span>
                      </div>
                    ) : null}
                    {isEnabled && catalog ? (
                      <>
                        <label className="mcp-thread-profile">
                          <span>Profile</span>
                          <select
                            aria-label={`${connector.display_name} profile`}
                            value={connectorSettings?.profile ?? profiles[0]}
                            onChange={(event) => changeProfile(connectorId, event.target.value)}
                          >
                            {profiles.map((profile) => (
                              <option key={profile} value={profile}>
                                {profile}
                              </option>
                            ))}
                          </select>
                        </label>
                        <div className="mcp-thread-tool-list">
                          {catalog.tools.map((tool) => (
                            <label key={tool.canonical_name}>
                              <input
                                type="checkbox"
                                checked={enabledToolNames(settings, connectorId).includes(
                                  tool.canonical_name,
                                )}
                                onChange={() => toggleTool(connectorId, tool.canonical_name)}
                              />
                              <span>{tool.display?.title || tool.name}</span>
                              <small>{tool.risk_level === "read" ? "只读" : "高风险"}</small>
                            </label>
                          ))}
                        </div>
                      </>
                    ) : null}
                  </section>
                );
              })}
            </div>

            <footer className="mcp-thread-dialog-footer">
              <button type="button" onClick={closeDialog}>
                取消
              </button>
              <button
                type="button"
                className="is-primary"
                disabled={busyAction === "save" || pendingCatalogCount > 0 || loading}
                onClick={() => void save()}
              >
                {busyAction === "save" ? (
                  <Loader2 size={14} className="assistant-spin" />
                ) : null}
                <span>保存</span>
              </button>
            </footer>
          </section>
        </div>
      ) : null}
    </>
  );
}
