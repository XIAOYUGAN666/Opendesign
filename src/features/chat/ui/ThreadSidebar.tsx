export function ThreadSidebar() {
  return (
    <aside className="opendesign-chat__sidebar" aria-label="会话侧边栏">
      <div className="opendesign-chat__brand">助理UI用户界面</div>
      <button type="button" className="opendesign-thread-new">新讨论串</button>
      <nav aria-label="会话列表">
        <p>现在</p>
        <button type="button">新聊天</button>
      </nav>
    </aside>
  );
}
