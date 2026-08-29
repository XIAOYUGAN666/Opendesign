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
    <div className="flex h-14 items-center gap-2 px-3">
      <span
        className={collapsed ? "sr-only" : "truncate text-sm font-semibold"}
      >
        OpenDesign
      </span>
      <Button
        aria-label={collapsed ? "展开侧边栏" : "收起侧边栏"}
        className="ml-auto focus-visible:ring-focus-ring"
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
