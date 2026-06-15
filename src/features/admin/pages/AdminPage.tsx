import { Activity, BookOpen, Database, Server, Settings, ShieldCheck } from "lucide-react";

const ADMIN_ENTRY_ITEMS = [
  {
    href: "/admin/knowledge",
    title: "知识库",
    description: "管理文件、目录、网址来源，以及解析、检索测试和知识库配置。",
    icon: BookOpen,
  },
];

export default function AdminPage() {
  return (
    <section className="admin-dashboard-page" data-testid="admin-home-page">
      <header className="admin-dashboard-header">
        <div>
          <h2>管理员</h2>
          <p>本机 OpenDesign Agent 的知识库、工具审批与运行治理。</p>
        </div>
        <div className="admin-header-actions">
          <span>本机管理员</span>
        </div>
      </header>

      <section className="admin-health-strip" aria-label="系统状态">
        <header>
          <Activity size={15} />
          <span>系统状态</span>
        </header>
        <div className="admin-health-grid">
          <article>
            <Server size={16} />
            <div>
              <span>智能体服务</span>
              <strong>本机 / 就绪</strong>
            </div>
          </article>
          <article>
            <Database size={16} />
            <div>
              <span>知识库索引</span>
              <strong>RAG 管理</strong>
            </div>
          </article>
          <article>
            <ShieldCheck size={16} />
            <div>
              <span>审计</span>
              <strong>人工审批已记录</strong>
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
