import { PanelLeftClose, PanelLeftOpen } from "lucide-react";

import { Button } from "@/components/ui/button";

type SidebarHeaderProps = {
  readonly collapsed: boolean;
  readonly onCollapsedChange: (collapsed: boolean) => void;
};

export function SidebarHeader({
  collapsed,
  onCollapsedChange,
}: SidebarHeaderProps) {
  return (
    <div className="flex h-12 items-center gap-1 px-2">
      <Button
        aria-label={collapsed ? "展开侧边栏" : "收起侧边栏"}
        className="focus-visible:ring-sidebar-ring ml-auto"
        onClick={() => onCollapsedChange(!collapsed)}
        size="icon"
        variant="ghost"
      >
        {collapsed ? (
          <PanelLeftOpen aria-hidden="true" />
        ) : (
          <PanelLeftClose aria-hidden="true" />
        )}
      </Button>
    </div>
  );
}
