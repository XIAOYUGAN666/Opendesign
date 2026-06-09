import { useEffect, useMemo, useState } from "react";
import {
  Cable,
  CircleAlert,
  KeyRound,
  Loader2,
  Play,
  PlugZap,
  RefreshCw,
  Search,
  ShieldCheck,
  Square,
  Wrench,
} from "lucide-react";

import {
  disableMcpConnector,
  enableMcpConnector,
  fetchMcpConnectorTools,
  fetchMcpConnectors,
  saveMcpConnectorSecret,
  startMcpConnector,
  stopMcpConnector,
  type ConnectorTool,
  type McpConnector,
} from "../api";

type SecretDraft = {
  keyName: string;
  apiKey: string;
};

function statusLabel(status: string): string {
  switch (status) {
    case "running":
      return "运行中";
    case "enabled":
      return "已启用";
    case "dependency_missing":
      return "依赖缺失";
    case "disabled":
      return "未启用";
    default:
      return status || "未知";
  }
}

function statusClass(status: string): string {
  if (status === "running") {
    return "is-running";
  }
  if (status === "enabled") {
    return "is-ready";
  }
  if (status === "dependency_missing") {
    return "is-warning";
  }
  return "is-muted";
}

function toolLabel(tool: ConnectorTool): string {
  return tool.mcp_tool_name || tool.name.replace(/^mcp__[^_]+__/, "");
}

function connectorSummary(connector: McpConnector): string {
  if (!connector.dependency_status.ok) {
    return "依赖未就绪，先安装 RFEM MCP 运行环境";
  }
  if (connector.running) {
    return "本机 MCP 服务正在运行，可以发现工具";
  }
  if (connector.enabled) {
    return "已加入 OpenDesign MCP 配置，等待启动服务";
  }
  return "未启用，不会出现在会话工具列表中";
}

export default function ConnectorsPage() {
  const [connectors, setConnectors] = useState<McpConnector[]>([]);
  const [selectedConnectorId, setSelectedConnectorId] = useState("");
  const [secretDrafts, setSecretDrafts] = useState<Record<string, SecretDraft>>({});
  const [toolsByConnector, setToolsByConnector] = useState<Record<string, ConnectorTool[]>>({});
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const connectorById = useMemo(
    () => new Map(connectors.map((connector) => [connector.id, connector])),
    [connectors],
  );

  async function refreshConnectors(): Promise<void> {
    setLoading(true);
    setError("");
    try {
      const items = await fetchMcpConnectors();
      setConnectors(items);
      setSelectedConnectorId((current) =>
        current && items.some((connector) => connector.id === current)
          ? current
          : items[0]?.id || "",
      );
      setSecretDrafts((current) => {
        const next = { ...current };
        items.forEach((connector) => {
          next[connector.id] = {
            keyName: next[connector.id]?.keyName || connector.key_name || connector.secret.key_name,
            apiKey: "",
          };
        });
        return next;
      });
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "连接器加载失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void refreshConnectors();
  }, []);

  function replaceConnector(connector: McpConnector): void {
    setConnectors((current) =>
      current.map((item) => (item.id === connector.id ? connector : item)),
    );
  }

  async function runConnectorAction(
    connectorId: string,
    actionName: string,
    action: () => Promise<McpConnector>,
  ): Promise<void> {
    setBusyAction(`${connectorId}:${actionName}`);
    setError("");
    setSuccess("");
    try {
      replaceConnector(await action());
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "连接器操作失败");
    } finally {
      setBusyAction("");
    }
  }

  async function saveSecret(connector: McpConnector): Promise<void> {
    const draft = secretDrafts[connector.id] || { keyName: connector.key_name, apiKey: "" };
    setBusyAction(`${connector.id}:secret`);
    setError("");
    setSuccess("");
    try {
      const secret = await saveMcpConnectorSecret(
        connector.id,
        draft.keyName,
        draft.apiKey,
      );
      setConnectors((current) =>
        current.map((item) =>
          item.id === connector.id
            ? { ...item, key_name: secret.key_name, secret }
            : item,
        ),
      );
      setSecretDrafts((current) => ({
        ...current,
        [connector.id]: { keyName: secret.key_name, apiKey: "" },
      }));
      setSuccess("密钥已配置");
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "密钥保存失败");
    } finally {
      setBusyAction("");
    }
  }

  async function discoverTools(connectorId: string): Promise<void> {
    setBusyAction(`${connectorId}:tools`);
    setError("");
    setSuccess("");
    try {
      const tools = await fetchMcpConnectorTools(connectorId);
      setToolsByConnector((current) => ({
        ...current,
        [connectorId]: tools,
      }));
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "工具发现失败");
    } finally {
      setBusyAction("");
    }
  }

  function updateDraft(connectorId: string, patch: Partial<SecretDraft>): void {
    const connector = connectorById.get(connectorId);
    setSecretDrafts((current) => ({
      ...current,
      [connectorId]: {
        keyName: current[connectorId]?.keyName || connector?.key_name || "default",
        apiKey: current[connectorId]?.apiKey || "",
        ...patch,
      },
    }));
  }

  const selectedConnector =
    connectors.find((connector) => connector.id === selectedConnectorId) || connectors[0];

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
      {success ? <div className="admin-success">{success}</div> : null}

      <div className="connectors-settings-layout">
        <aside className="connectors-list-panel" aria-label="已安装连接器">
          <div className="connectors-list-header">
            <span>已安装连接器</span>
            <strong>{connectors.length}</strong>
          </div>
          <div className="connectors-list">
            {connectors.map((connector) => {
              const isSelected = connector.id === selectedConnector?.id;
              return (
                <button
                  type="button"
                  className={`connector-list-item ${isSelected ? "is-selected" : ""}`}
                  key={connector.id}
                  aria-current={isSelected ? "true" : undefined}
                  onClick={() => setSelectedConnectorId(connector.id)}
                >
                  <span className="connector-list-icon">
                    <Cable size={17} />
                  </span>
                  <span className="connector-list-copy">
                    <strong>{connector.display_name}</strong>
                    <span>{connector.vendor}</span>
                  </span>
                  <span className={`connector-state-dot ${statusClass(connector.status)}`} />
                </button>
              );
            })}
          </div>
        </aside>

        {selectedConnector ? (() => {
          const connector = selectedConnector;
          const draft = secretDrafts[connector.id] || {
            keyName: connector.key_name,
            apiKey: "",
          };
          const isBusy = busyAction.startsWith(`${connector.id}:`);
          const tools = toolsByConnector[connector.id] || [];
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
                    className={connector.enabled ? "connector-secondary-button" : "connector-primary-button"}
                    disabled={isBusy}
                    onClick={() =>
                      void runConnectorAction(connector.id, connector.enabled ? "disable" : "enable", () =>
                        connector.enabled
                          ? disableMcpConnector(connector.id)
                          : enableMcpConnector(connector.id),
                      )
                    }
                  >
                    <PlugZap size={14} />
                    <span>{connector.enabled ? "停用" : "启用"}</span>
                  </button>
                  <button
                    type="button"
                    className="connector-secondary-button"
                    disabled={isBusy || (!connector.running && !connector.dependency_status.ok)}
                    onClick={() =>
                      void runConnectorAction(connector.id, connector.running ? "stop" : "start", () =>
                        connector.running
                          ? stopMcpConnector(connector.id)
                          : startMcpConnector(connector.id),
                      )
                    }
                  >
                    {connector.running ? <Square size={13} /> : <Play size={14} />}
                    <span>{connector.running ? "停止服务" : "启动服务"}</span>
                  </button>
                </div>
              </header>

              <div className="connector-status-strip">
                <div className={`status-badge ${statusClass(connector.status)}`}>
                  {statusLabel(connector.status)}
                </div>
                <div className={`status-badge ${connector.enabled ? "is-ready" : "is-muted"}`}>
                  {connector.enabled ? "已启用" : "未启用"}
                </div>
                <div className={`status-badge ${connector.secret.configured ? "is-ready" : "is-muted"}`}>
                  {connector.secret.configured ? "密钥已配置" : "密钥未配置"}
                </div>
                <div className="status-badge is-muted">
                  脚本工具{connector.enable_script_tool ? "已开启" : "关闭"}
                </div>
              </div>

              {!connector.dependency_status.ok ? (
                <div className="connector-warning">
                  <CircleAlert size={16} />
                  <div>
                    <strong>依赖缺失</strong>
                    <code>{connector.dependency_status.install_command}</code>
                  </div>
                </div>
              ) : null}

              <section className="connector-section">
                <div className="connector-section-header">
                  <div>
                    <h4>连接状态</h4>
                    <p>本机 MCP server 的地址、进程和运行环境。</p>
                  </div>
                  <Wrench size={16} />
                </div>
                <dl className="connector-kv-grid">
                  <div>
                    <dt>MCP URL</dt>
                    <dd>{connector.url}</dd>
                  </div>
                  <div>
                    <dt>服务进程</dt>
                    <dd>{connector.running ? `PID ${connector.pid ?? "未知"}` : "未运行"}</dd>
                  </div>
                  <div>
                    <dt>Python</dt>
                    <dd>{connector.python}</dd>
                  </div>
                  <div>
                    <dt>依赖文件</dt>
                    <dd>{connector.requirements_path}</dd>
                  </div>
                </dl>
              </section>

              <section className="connector-section">
                <div className="connector-section-header">
                  <div>
                    <h4>认证</h4>
                    <p>Dlubal API key 只写入本机配置文件，页面不会回显明文。</p>
                  </div>
                  <ShieldCheck size={16} />
                </div>
                <form
                  className="connector-secret-form"
                  onSubmit={(event) => {
                    event.preventDefault();
                    void saveSecret(connector);
                  }}
                >
                  <label>
                    <span>Key name</span>
                    <input
                      value={draft.keyName}
                      aria-label="Key name"
                      onChange={(event) =>
                        updateDraft(connector.id, { keyName: event.target.value })
                      }
                    />
                  </label>
                  <label>
                    <span>API key</span>
                    <input
                      value={draft.apiKey}
                      aria-label="API key"
                      type="password"
                      onChange={(event) =>
                        updateDraft(connector.id, { apiKey: event.target.value })
                      }
                    />
                  </label>
                  <button
                    type="submit"
                    className="connector-primary-button"
                    disabled={!draft.apiKey.trim() || busyAction === `${connector.id}:secret`}
                  >
                    <KeyRound size={14} />
                    <span>保存密钥</span>
                  </button>
                </form>
                <div className="connector-secret-path">
                  <span>保存位置</span>
                  <code>{connector.secret.config_path}</code>
                </div>
              </section>

              <section className="connector-section">
                <div className="connector-section-header">
                  <div>
                    <h4>工具访问</h4>
                    <p>发现后按工具 annotations 进入只读或高风险确认策略。</p>
                  </div>
                  <button
                    type="button"
                    className="connector-secondary-button"
                    disabled={isBusy || !connector.running}
                    onClick={() => void discoverTools(connector.id)}
                  >
                    <Search size={14} />
                    <span>发现工具</span>
                  </button>
                </div>

                {tools.length > 0 ? (
                  <div className="connector-tools-list">
                    {tools.map((tool) => (
                      <div key={tool.name}>
                        <strong>{toolLabel(tool)}</strong>
                        <span>{tool.risk_level === "read" ? "只读" : "高风险"}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="connector-empty-state">
                    {connector.running ? "尚未发现工具。" : "启动本机服务后可以发现工具。"}
                  </div>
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
