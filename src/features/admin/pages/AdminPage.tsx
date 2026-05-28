import { Activity, BookOpen, Cable, Database, Server, Settings, ShieldCheck } from "lucide-react";

const ADMIN_ENTRY_ITEMS = [
  {
    href: "/admin/knowledge",
    title: "知识库",
    description: "管理用户提供的 PDF、URL、链接清单和索引任务。",
    icon: BookOpen,
  },
  {
    href: "/admin/mcp",
    title: "MCP",
    description: "管理 RFEM MCP 连接、工具风险策略和审计记录。",
    icon: Cable,
  },
];

export default function AdminPage() {
  return (
    <section className="admin-dashboard-page" data-testid="admin-home-page">
      <header className="admin-dashboard-header">
        <div>
          <h2>管理员</h2>
          <p>本机 OpenDesign Agent 的知识库、MCP 连接、工具审计与运行治理。</p>
        </div>
        <div className="admin-header-actions">
          <span>本机管理员</span>
        </div>
      </header>

      <section className="admin-health-strip" aria-label="System health">
        <header>
          <Activity size={15} />
          <span>System health</span>
        </header>
        <div className="admin-health-grid">
          <article>
            <Server size={16} />
            <div>
              <span>Agent Server</span>
              <strong>Local / ready</strong>
            </div>
          </article>
          <article>
            <Database size={16} />
            <div>
              <span>Knowledge Index</span>
              <strong>RAG managed</strong>
            </div>
          </article>
          <article>
            <Cable size={16} />
            <div>
              <span>RFEM MCP</span>
              <strong>policy gated</strong>
            </div>
          </article>
          <article>
            <ShieldCheck size={16} />
            <div>
              <span>Audit</span>
              <strong>HITL tracked</strong>
            </div>
          </article>
        </div>
      </section>

      <div className="admin-home-grid">
        {ADMIN_ENTRY_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <a className="admin-home-link" href={item.href} aria-label={item.title} key={item.href}>
              <div className="admin-home-icon">
                <Icon size={18} />
              </div>
              <div>
                <h3>{item.title}</h3>
                <p>{item.description}</p>
              </div>
            </a>
          );
        })}
        <article className="admin-home-placeholder">
          <div className="admin-home-icon">
            <Settings size={18} />
          </div>
          <div>
            <h3>更多管理项</h3>
            <p>预留入口，后续接入模型配置、提示词版本和实验配置。</p>
          </div>
        </article>
      </div>
    </section>
  );
}
