export default function AdminPage() {
  const panels = [
    {
      title: "知识来源",
      meta: "Dlubal PDF / URL",
      items: ["扫描 D:\\AI\\Dlubal\\知识库合集", "查看来源启用状态", "记录抽取错误"],
    },
    {
      title: "索引任务",
      meta: "Chroma / Embedding",
      items: ["全量重建", "增量更新", "任务进度和失败重试"],
    },
    {
      title: "网页抓取",
      meta: "Registered URLs",
      items: ["批量抓取公众号链接", "失败不阻塞 PDF 索引", "保留来源链接"],
    },
    {
      title: "RFEM MCP",
      meta: "http://127.0.0.1:8000/mcp",
      items: ["连接测试", "工具刷新", "超时和重试配置"],
    },
    {
      title: "工具策略与审计",
      meta: "HITL / Event streaming",
      items: ["风险等级覆盖", "高风险确认记录", "工具调用失败记录"],
    },
  ];

  return (
    <section className="admin-dashboard-page" data-testid="admin-dashboard-page">
      <header className="admin-dashboard-header">
        <div>
          <h2>管理员</h2>
          <p>管理 Dlubal 知识库、RFEM MCP、工具风险策略和审计。</p>
        </div>
        <span>本机管理员</span>
      </header>

      <div className="admin-dashboard-grid">
        {panels.map((panel) => (
          <article key={panel.title} className="admin-panel">
            <header>
              <div>
                <h3>{panel.title}</h3>
                <p>{panel.meta}</p>
              </div>
            </header>
            <ul>
              {panel.items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </article>
        ))}
      </div>
    </section>
  );
}
