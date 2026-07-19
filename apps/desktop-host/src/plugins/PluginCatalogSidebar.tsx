import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { mcpStatusLabel } from "@/mcp/McpStatusBadge";
import { useMcpServerManager } from "@/mcp/McpServerManagerProvider";
import { BoxesIcon } from "lucide-react";

type PluginCatalogSidebarProps = {
  selectedPluginId?: string;
  onSelectPlugin: (pluginId: string) => void;
};

export function PluginCatalogSidebar({
  selectedPluginId,
  onSelectPlugin,
}: PluginCatalogSidebarProps) {
  const manager = useMcpServerManager();

  return (
    <nav
      aria-label="连接器目录"
      className="plugin-catalog-sidebar flex w-[var(--plugin-sidebar-width)] shrink-0 flex-col border-r bg-chrome text-chrome-foreground"
    >
      <div className="border-b px-4 py-3">
        <h2 className="text-sm font-medium">连接器</h2>
        <p className="mt-1 text-xs text-muted-foreground">本地可安装连接器</p>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto p-2">
        {manager.catalog.map((plugin) => {
          const selected = plugin.id === selectedPluginId;
          const status =
            manager.mutatingServerId === plugin.id
              ? "安装中"
              : plugin.installState === "not_installed"
                ? "未安装"
                : mcpStatusLabel(manager.statusForPlugin(plugin));

          return (
            <Button
              key={plugin.id}
              type="button"
              variant="ghost"
              aria-current={selected ? "page" : undefined}
              className={cn(
                "h-auto w-full items-start justify-start rounded-lg px-3 py-2 text-left",
                selected && "bg-muted",
              )}
              onClick={() => onSelectPlugin(plugin.id)}
            >
              <BoxesIcon className="mt-0.5 size-4 shrink-0" />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-medium">
                  {plugin.name}
                </span>
                <span className="mt-1 line-clamp-2 block text-xs font-normal text-muted-foreground">
                  {plugin.description}
                </span>
                <span className="mt-2 inline-flex rounded-full bg-muted px-1.5 py-0.5 text-[11px] font-normal text-muted-foreground">
                  {status}
                </span>
              </span>
            </Button>
          );
        })}
      </div>
    </nav>
  );
}
