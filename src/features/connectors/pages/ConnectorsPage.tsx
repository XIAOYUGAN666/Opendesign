import { useEffect, useMemo, useState } from "react";
import {
  Cable,
  CircleAlert,
  FileText,
  Loader2,
  Play,
  RefreshCw,
  Search,
  ShieldCheck,
  Square,
  Wrench,
} from "lucide-react";

import {
  discoverMcpConnector,
  fetchMcpCapabilities,
  fetchMcpConnectorLogs,
  fetchMcpConnectors,
  startMcpConnector,
  stopMcpConnector,
} from "../api";
import type { McpCapabilityCatalog, McpConnector, McpConnectorLogs } from "../types";

function connectorId(connector: McpConnector): string {
  return connector.connector_id;
}

function displayString(connector: McpConnector, key: string): string {
  const value = connector.display[key];
  return typeof value === "string" ? value : "";
}

function statusLabel(connector: McpConnector): string {
  if (connector.status.running) {
    return "运行中";
  }
  if (connector.status.ready) {
    return "已就绪";
  }
  if (connector.status.auth_required) {
    return "需要认证";
  }
  if (connector.status.status === "error") {
    return "异常";
  }
  return connector.status.status || "未知";
}

function statusClass(connector: McpConnector): string {
  if (connector.status.running) {
    return "is-running";
  }
  if (connector.status.ready) {
    return "is-ready";
  }
  if (connector.status.auth_required) {
    return "is-warning";
  }
  if (connector.status.status === "error") {
    return "is-danger";
  }
  return "is-muted";
}

function connectorSummary(connector: McpConnector): string {
  const description = displayString(connector, "description");
  if (description) {
    return description;
  }
  if (connector.status.running) {
    return "MCP connector 已就绪，可以发现能力目录";
  }
  if (connector.status.auth_required) {
    return "需要先完成认证配置";
  }
  return connector.status.status || "等待连接器就绪";
}

function runtimeLabel(connector: McpConnector): string {
  return `${connector.runtime_type} / ${connector.transport}`;
}

function authLabel(connector: McpConnector): string {
  return connector.auth_modes.length > 0 ? connector.auth_modes.join(", ") : "none";
}

function toolRiskLabel(riskLevel?: string): string {
  return riskLevel === "read" ? "只读" : "高风险";
}

export default function ConnectorsPage() {
  const [connectors, setConnectors] = useState<McpConnector[]>([]);
  const [selectedConnectorId, setSelectedConnectorId] = useState("");
  const [catalogs, setCatalogs] = useState<Record<string, McpCapabilityCatalog>>({});
  const [logsByConnector, setLogsByConnector] = useState<Record<string, McpConnectorLogs>>({});
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState("");
  const [error, setError] = useState("");

  const selectedConnector = useMemo(
    () =>
      connectors.find((connector) => connectorId(connector) === selectedConnectorId) ||
      connectors[0],
    [connectors, selectedConnectorId],
  );

  async function refreshConnectors(): Promise<void> {
    setLoading(true);
    setError("");
    try {
      const items = await fetchMcpConnectors();
      setConnectors(items);
      setCatalogs({});
      const firstConnectorId = items[0]?.connector_id ?? "";
      setSelectedConnectorId((current) =>
        current && items.some((connector) => connectorId(connector) === current)
          ? current
          : firstConnectorId,
      );
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "连接器加载失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void refreshConnectors();
  }, []);

  async function loadCapabilities(nextConnectorId: string): Promise<void> {
    setBusyAction(`${nextConnectorId}:capabilities`);
    setError("");
    try {
      const catalog = await fetchMcpCapabilities(nextConnectorId);
      setCatalogs((current) => ({ ...current, [nextConnectorId]: catalog }));
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "能力目录加载失败");
    } finally {
      setBusyAction("");
    }
  }

  async function startConnector(nextConnectorId: string): Promise<void> {
    setBusyAction(`${nextConnectorId}:start`);
    setError("");
    try {
      await startMcpConnector(nextConnectorId);
      await refreshConnectors();
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "连接器启动失败");
    } finally {
      setBusyAction("");
    }
  }

  async function stopConnector(nextConnectorId: string): Promise<void> {
    setBusyAction(`${nextConnectorId}:stop`);
    setError("");
    try {
      await stopMcpConnector(nextConnectorId);
      await refreshConnectors();
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "连接器停止失败");
    } finally {
      setBusyAction("");
    }
  }

  async function discoverConnector(nextConnectorId: string): Promise<void> {
    setBusyAction(`${nextConnectorId}:discover`);
    setError("");
    try {
      const catalog = await discoverMcpConnector(nextConnectorId);
      await refreshConnectors();
      setCatalogs((current) => ({ ...current, [nextConnectorId]: catalog }));
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "能力目录发现失败");
    } finally {
      setBusyAction("");
    }
  }

  async function loadLogs(nextConnectorId: string): Promise<void> {
    setBusyAction(`${nextConnectorId}:logs`);
    setError("");
    try {
      const logs = await fetchMcpConnectorLogs(nextConnectorId);
      setLogsByConnector((current) => ({ ...current, [nextConnectorId]: logs }));
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "连接器日志加载失败");
    } finally {
      setBusyAction("");
    }
  }

  return (
    <section className="connectors-page" data-testid="connectors-page">
      <header className="connectors-header">
        <div>
          <h2>连接器</h2>
        </div>
        <button
          type="button"
          className="connector-secondary-button"
          onClick={() => void refreshConnectors()}
          disabled={loading}
        >
          {loading ? <Loader2 size={14} className="admin-spin" /> : <RefreshCw size={14} />}
          <span>刷新</span>
        </button>
      </header>

      {error ? <div className="admin-error">{error}</div> : null}

      <div className="connectors-settings-layout">
        <aside className="connectors-list-panel" aria-label="已安装连接器">
          <div className="connectors-list-header">
            <span>已安装连接器</span>
            <strong>{connectors.length}</strong>
          </div>
          <div className="connectors-list">
            {connectors.map((connector) => {
              const id = connectorId(connector);
              const isSelected = id === connectorId(selectedConnector ?? connector);
              return (
                <button
                  type="button"
                  className={`connector-list-item ${isSelected ? "is-selected" : ""}`}
                  key={id}
                  aria-current={isSelected ? "true" : undefined}
                  onClick={() => setSelectedConnectorId(id)}
                >
                  <span className="connector-list-icon">
                    <Cable size={17} />
                  </span>
                  <span className="connector-list-copy">
                    <strong>{connector.display_name}</strong>
                    <span>{connector.vendor}</span>
                  </span>
                  <span className={`connector-state-dot ${statusClass(connector)}`} />
                </button>
              );
            })}
          </div>
        </aside>

        {selectedConnector ? (() => {
          const connector = selectedConnector;
          const id = connectorId(connector);
          const catalog = catalogs[id];
          const logs = logsByConnector[id];
          const isCatalogLoading = busyAction === `${id}:capabilities`;
          const isStartLoading = busyAction === `${id}:start`;
          const isStopLoading = busyAction === `${id}:stop`;
          const isDiscoverLoading = busyAction === `${id}:discover`;
          const isLogsLoading = busyAction === `${id}:logs`;
          return (
            <article className="connector-detail-panel">
              <header className="connector-detail-hero">
                <div className="connector-title">
                  <div className="connector-icon">
                    <Cable size={19} />
                  </div>
                  <div>
                    <span>{connector.vendor}</span>
                    <h3>{connector.display_name}</h3>
                    <p>{connectorSummary(connector)}</p>
                  </div>
                </div>
                <div className="connector-hero-actions">
                  <button
                    type="button"
                    className="connector-secondary-button"
                    disabled={Boolean(busyAction)}
                    onClick={() => void startConnector(id)}
                  >
                    {isStartLoading ? (
                      <Loader2 size={14} className="admin-spin" />
                    ) : (
                      <Play size={14} />
                    )}
                    <span>启动</span>
                  </button>
                  <button
                    type="button"
                    className="connector-secondary-button"
                    disabled={Boolean(busyAction)}
                    onClick={() => void stopConnector(id)}
                  >
                    {isStopLoading ? (
                      <Loader2 size={14} className="admin-spin" />
                    ) : (
                      <Square size={14} />
                    )}
                    <span>停止</span>
                  </button>
                  <button
                    type="button"
                    className="connector-secondary-button"
                    disabled={Boolean(busyAction)}
                    onClick={() => void discoverConnector(id)}
                  >
                    {isDiscoverLoading ? (
                      <Loader2 size={14} className="admin-spin" />
                    ) : (
                      <RefreshCw size={14} />
                    )}
                    <span>重新发现</span>
                  </button>
                  <button
                    type="button"
                    className="connector-secondary-button"
                    disabled={Boolean(busyAction)}
                    onClick={() => void loadLogs(id)}
                  >
                    {isLogsLoading ? (
                      <Loader2 size={14} className="admin-spin" />
                    ) : (
                      <FileText size={14} />
                    )}
                    <span>查看日志</span>
                  </button>
                  <button
                    type="button"
                    className="connector-secondary-button"
                    disabled={Boolean(busyAction)}
                    onClick={() => void loadCapabilities(id)}
                  >
                    {isCatalogLoading ? (
                      <Loader2 size={14} className="admin-spin" />
                    ) : (
                      <Search size={14} />
                    )}
                    <span>查看能力目录</span>
                  </button>
                </div>
              </header>

              <div className="connector-status-strip">
                <div className={`status-badge ${statusClass(connector)}`}>
                  {statusLabel(connector)}
                </div>
                <div className="status-badge is-ready">
                  tools {connector.capability_counts.tools}
                </div>
                <div className="status-badge is-muted">
                  resources {connector.capability_counts.resources}
                </div>
                <div className="status-badge is-muted">
                  prompts {connector.capability_counts.prompts}
                </div>
              </div>

              {connector.status.error ? (
                <div className="connector-warning">
                  <CircleAlert size={16} />
                  <div>
                    <strong>连接器异常</strong>
                    <code>{connector.status.error}</code>
                  </div>
                </div>
              ) : null}

              <section className="connector-section">
                <div className="connector-section-header">
                  <div>
                    <h4>运行与接入</h4>
                    <p>后端统一配置的运行时、传输和认证模式。</p>
                  </div>
                  <Wrench size={16} />
                </div>
                <dl className="connector-kv-grid">
                  <div>
                    <dt>Connector ID</dt>
                    <dd>{id}</dd>
                  </div>
                  <div>
                    <dt>运行时</dt>
                    <dd>{runtimeLabel(connector)}</dd>
                  </div>
                  <div>
                    <dt>认证</dt>
                    <dd>{authLabel(connector)}</dd>
                  </div>
                  <div>
                    <dt>用户自定义</dt>
                    <dd>{connector.custom_server_supported ? "支持" : "不支持"}</dd>
                  </div>
                </dl>
                {logs ? (
                  <pre className="connector-log-output">
                    {[...logs.server_log, ...logs.runtime_log].join("\n") || "暂无日志"}
                  </pre>
                ) : null}
              </section>

              <section className="connector-section">
                <div className="connector-section-header">
                  <div>
                    <h4>能力目录</h4>
                    <p>工具、资源和 Prompt 由后端 adapter 发现并规范化。</p>
                  </div>
                  <ShieldCheck size={16} />
                </div>

                {catalog ? (
                  <div className="connector-tools-list">
                    {catalog.tools.map((tool) => (
                      <div key={tool.canonical_name}>
                        <strong>{tool.display?.title || tool.name}</strong>
                        <span>{toolRiskLabel(tool.risk_level)}</span>
                      </div>
                    ))}
                    {catalog.resources.map((resource) => (
                      <div key={`resource:${resource.name}`}>
                        <strong>{resource.name}</strong>
                        <span>resource</span>
                      </div>
                    ))}
                    {catalog.prompts.map((prompt) => (
                      <div key={`prompt:${prompt.name}`}>
                        <strong>{prompt.name}</strong>
                        <span>prompt</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="connector-empty-state">尚未加载能力目录。</div>
                )}
              </section>
            </article>
          );
        })() : (
          <div className="connector-empty-state">暂无连接器。</div>
        )}
      </div>
    </section>
  );
}
