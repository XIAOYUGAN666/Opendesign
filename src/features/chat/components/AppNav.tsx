export type AppRole = "user" | "admin";

type NavItem = {
  path: string;
  label: string;
  adminOnly?: boolean;
};

type AppNavProps = {
  role: AppRole;
  currentPath: string;
};

const NAV_ITEMS: NavItem[] = [
  { path: "/", label: "助手会话" },
  { path: "/admin", label: "管理员", adminOnly: true },
  { path: "/admin/knowledge", label: "知识库", adminOnly: true },
  { path: "/admin/mcp", label: "MCP", adminOnly: true },
];

export default function AppNav({ role, currentPath }: AppNavProps) {
  const visibleItems = NAV_ITEMS.filter((item) => (item.adminOnly ? role === "admin" : true));

  return (
    <nav data-testid="app-nav">
      <ul>
        {visibleItems.map((item) => {
          const active = currentPath === item.path;
          const navId = item.path.replace(/\//g, "_") || "root";
          return (
            <li key={item.path} data-testid={`app-nav-item-${navId}`}>
              <a href={item.path} aria-current={active ? "page" : undefined}>
                {item.label}
              </a>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
