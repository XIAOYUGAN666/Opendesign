import { BookOpen, MessageSquare, PlugZap, Shield } from "lucide-react";

import openDesignAgentIcon from "../../../assets/opendesign-agent-icon.png";

export type AppRole = "user" | "admin";

type NavItem = {
  path: string;
  label: string;
  icon: typeof MessageSquare;
  adminOnly?: boolean;
};

type AppNavProps = {
  role: AppRole;
  currentPath: string;
};

const NAV_ITEMS: NavItem[] = [
  { path: "/", label: "助手会话", icon: MessageSquare },
  { path: "/connectors", label: "连接器", icon: PlugZap },
  { path: "/admin", label: "管理员", icon: Shield, adminOnly: true },
  { path: "/admin/knowledge", label: "知识库", icon: BookOpen, adminOnly: true },
];

export default function AppNav({ role, currentPath }: AppNavProps) {
  const visibleItems = NAV_ITEMS.filter((item) => (item.adminOnly ? role === "admin" : true));

  return (
    <nav data-testid="app-nav" aria-label="OpenDesign 工作台导航">
      <div className="app-nav-brand">
        <img
          className="app-nav-brand-logo"
          data-testid="app-nav-brand-logo"
          src={openDesignAgentIcon}
          alt=""
          aria-hidden="true"
        />
        <div>
          <strong>OpenDesign</strong>
        </div>
      </div>
      <ul>
        {visibleItems.map((item) => {
          const active = currentPath === item.path;
          const navId = item.path.replace(/\//g, "_") || "root";
          const Icon = item.icon;
          return (
            <li key={item.path} data-testid={`app-nav-item-${navId}`}>
              <a href={item.path} aria-current={active ? "page" : undefined}>
                <Icon size={15} />
                {item.label}
              </a>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
