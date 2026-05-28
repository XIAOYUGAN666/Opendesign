import { useEffect, useState } from "react";
import { Cable, Loader2, RefreshCw, ShieldCheck } from "lucide-react";

import {
  fetchRfemMcpConfig,
  fetchToolAuditLogs,
  fetchToolPolicies,
  testRfemMcpConnection,
  type RfemConnectionResult,
  type RfemMcpConfig,
  type ToolAuditLog,
  type ToolPolicy,
} from "../api";

type McpLoadState = {
  rfemConfig: RfemMcpConfig | null;
  toolPolicies: ToolPolicy[];
  auditLogs: ToolAuditLog[];
};

const EMPTY_STATE: McpLoadState = {
  rfemConfig: null,
  toolPolicies: [],
  auditLogs: [],
};

function riskLabel(policy: ToolPolicy): string {
  if (policy.requires_confirmation) {
    return `${policy.risk_level} / 需确认`;
  }
  return `${policy.risk_level} / 直接执行`;
}

function riskClass(policy: ToolPolicy): string {
  if (!policy.enabled) {
    return "is-muted";
  }
  if (policy.requires_confirmation || policy.risk_level === "high") {
    return "is-warning";
  }
  return "is-ready";
}

function AdminEmpty({ children }: { children: string }) {
  return <div className="admin-empty">{children}</div>;
}

export default function McpAdminPage() {
  const [state, setState] = useState<McpLoadState>(EMPTY_STATE);
  const [isLoading, setIsLoading] = useState(true);
  const [isTestingRfem, setIsTestingRfem] = useState(false);
  const [error, setError] = useState("");
  const [rfemTest, setRfemTest] = useState<RfemConnectionResult | null>(null);

  async function loadMcpData(): Promise<void> {
    setIsLoading(true);
    setError("");
    try {
      const [rfemConfig, toolPolicies, auditLogs] = await Promise.all([
        fetchRfemMcpConfig(),
        fetchToolPolicies(),
        fetchToolAuditLogs(),
      ]);
      setState({ rfemConfig, toolPolicies, auditLogs });
    } catch (loadError) {
      const message = loadError instanceof Error ? loadError.message : "MCP 数据加载失败";
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    void loadMcpData();
  }, []);

  async function onTestRfem(): Promise<void> {
    setIsTestingRfem(true);
    setError("");
    setRfemTest(null);
    try {
      setRfemTest(await testRfemMcpConnection());
    } catch (testError) {
      const message = testError instanceof Error ? testError.message : "RFEM 连接测试失败";
      setError(message);
    } finally {
      setIsTestingRfem(false);
    }
  }

  return (
    <section className="admin-dashboard-page" data-testid="admin-mcp-page">
      <header className="admin-dashboard-header">
        <div>
          <h2>MCP</h2>
          <p>管理 RFEM MCP 连接、工具风险策略和审计。</p>
        </div>
        <div className="admin-header-actions">
          <button type="button" className="admin-secondary-button" onClick={() => void loadMcpData()}>
            <RefreshCw size={15} className={isLoading ? "admin-spin" : ""} />
            <span>刷新</span>
          </button>
        </div>
      </header>

      {error ? <div className="admin-error">{error}</div> : null}

      <div className="admin-summary-grid">
        <article className="admin-summary-item">
          <Cable size={18} />
          <div>
            <span>RFEM MCP</span>
            <strong>
              <span className={`status-badge ${state.rfemConfig?.enabled ? "is-ready" : "is-muted"}`}>
                {state.rfemConfig?.enabled ? "已配置" : "未启用"}
              </span>
            </strong>
          </div>
        </article>
        <article className="admin-summary-item">
          <ShieldCheck size={18} />
          <div>
            <span>高风险工具</span>
            <strong>
              {state.toolPolicies.filter((policy) => policy.requires_confirmation).length} 个需确认
            </strong>
          </div>
        </article>
      </div>

      <div className="admin-workbench-grid">
        <section className="admin-section">
          <header className="admin-section-header">
            <div>
              <h3>RFEM MCP</h3>
              <p>{state.rfemConfig?.transport ?? "http"} transport</p>
            </div>
            <button
              type="button"
              className="admin-secondary-button"
              onClick={() => void onTestRfem()}
              disabled={isTestingRfem}
            >
              {isTestingRfem ? <Loader2 size={15} className="admin-spin" /> : <Cable size={15} />}
              <span>测试连接</span>
            </button>
          </header>
          {state.rfemConfig ? (
            <dl className="admin-definition-list">
              <div>
                <dt>URL</dt>
                <dd>{state.rfemConfig.url}</dd>
              </div>
              <div>
                <dt>超时</dt>
                <dd>{state.rfemConfig.timeout_seconds}s</dd>
              </div>
              <div>
                <dt>重试</dt>
                <dd>{state.rfemConfig.retries}</dd>
              </div>
            </dl>
          ) : (
            <AdminEmpty>{isLoading ? "正在加载 RFEM 配置" : "未读取到 RFEM 配置"}</AdminEmpty>
          )}
          {rfemTest ? (
            <div className={rfemTest.ok ? "admin-success is-compact" : "admin-error is-compact"}>
              {rfemTest.ok ? "连接可达" : rfemTest.error ?? "连接不可达"}
            </div>
          ) : null}
        </section>

        <section className="admin-section">
          <header className="admin-section-header">
            <div>
              <h3>工具策略与审计</h3>
              <p>HITL / Event streaming</p>
            </div>
          </header>
          <div className="admin-two-column">
            <div>
              <h4>Risk policy</h4>
              <div className="admin-list">
                {state.toolPolicies.map((policy) => (
                  <div className="admin-list-row" key={`${policy.server}-${policy.tool_name}`}>
                    <div>
                      <strong>{policy.tool_name}</strong>
                      <span>{policy.server}</span>
                    </div>
                    <div>
                      <strong>
                        <span className={`status-badge ${riskClass(policy)}`}>{riskLabel(policy)}</span>
                      </strong>
                      <span>{policy.enabled ? "启用" : "停用"}</span>
                    </div>
                  </div>
                ))}
                {state.toolPolicies.length === 0 ? (
                  <AdminEmpty>{isLoading ? "正在加载工具策略" : "暂无工具策略"}</AdminEmpty>
                ) : null}
              </div>
            </div>
            <div>
              <h4>Audit trail</h4>
              <div className="admin-list">
                {state.auditLogs.map((log) => (
                  <div className="admin-list-row" key={log.id}>
                    <div>
                      <strong>{log.tool_name}</strong>
                      <span>{log.created_at}</span>
                    </div>
                    <div>
                      <strong>
                        <span className={`status-badge ${log.decision === "approved" ? "is-ready" : "is-warning"}`}>
                          {log.decision}
                        </span>
                      </strong>
                      <span>{log.server}</span>
                    </div>
                  </div>
                ))}
                {state.auditLogs.length === 0 ? (
                  <AdminEmpty>{isLoading ? "正在加载审计日志" : "暂无审计记录"}</AdminEmpty>
                ) : null}
              </div>
            </div>
          </div>
        </section>
      </div>
    </section>
  );
}
