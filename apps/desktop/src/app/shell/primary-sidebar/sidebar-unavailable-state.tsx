import { History } from "lucide-react";

type SidebarUnavailableStateProps = {
  readonly collapsed: boolean;
};

export function SidebarUnavailableState({
  collapsed,
}: SidebarUnavailableStateProps) {
  return (
    <div
      aria-label="对话历史将在 Agent Server 就绪后显示"
      className="flex items-start gap-2 px-3 py-4 text-xs text-content-muted"
    >
      <History aria-hidden="true" className="mt-0.5 shrink-0" />
      <span className={collapsed ? "sr-only" : undefined}>
        对话历史将在 Agent Server 就绪后显示
      </span>
    </div>
  );
}
