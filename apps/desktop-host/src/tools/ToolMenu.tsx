import { Button } from "@/components/ui/button";
import {
  Popover,
  PopoverContent,
  PopoverDescription,
  PopoverHeader,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover";
import { McpStatusBadge, toolDisplayName } from "@/mcp/McpStatusBadge";
import { useCapabilityManager } from "@/capabilities/CapabilityManagerProvider";
import { PlugZapIcon } from "lucide-react";

export function ToolMenu() {
  const manager = useCapabilityManager();
  const mcpProviders = manager.providers.filter(
    (provider) => provider.kind === "mcp",
  );
  const enabledMcpTools = manager.tools.filter(
    (tool) => tool.kind === "mcp" && tool.enabled,
  ).length;
  const totalMcpTools = manager.tools.filter((tool) => tool.kind === "mcp").length;

  return (
    <Popover>
      <PopoverTrigger
        aria-label="打开 MCP 工具"
        className="hover:bg-muted focus-visible:ring-ring/50 inline-flex h-7 items-center gap-1.5 rounded-md px-2 text-xs text-muted-foreground outline-none focus-visible:ring-2"
      >
        <PlugZapIcon className="size-3.5" />
        MCP 工具
        <span className="rounded-full bg-muted px-1.5 py-0.5">
          {enabledMcpTools}/{totalMcpTools}
        </span>
      </PopoverTrigger>
      <PopoverContent side="top" align="start" sideOffset={10} className="w-[min(92vw,32rem)] p-3">
        <PopoverHeader>
          <PopoverTitle render={<h2 />} className="text-sm">
            MCP 工具
          </PopoverTitle>
          <PopoverDescription>
            按 provider 管理 MCP 工具启用状态。变更会在下一次模型调用生效。
          </PopoverDescription>
        </PopoverHeader>

        <div className="mt-3 space-y-3">
          {mcpProviders.map((provider) => {
            const tools = manager.toolsByProvider(provider.id);
            return (
              <section key={provider.id} className="rounded-lg border border-border/60 p-2.5">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h3 className="truncate text-sm font-medium">
                      {provider.name || provider.id}
                    </h3>
                    <p className="mt-1 truncate text-xs text-muted-foreground">
                      {provider.endpoint ?? provider.id}
                    </p>
                  </div>
                  <McpStatusBadge provider={provider} />
                </div>
                <ul className="mt-2 max-h-64 space-y-1 overflow-y-auto">
                  {tools.map((tool) => (
                    <li
                      key={tool.name}
                      className="flex items-center justify-between gap-3 rounded-md bg-muted/40 px-2 py-1.5 text-xs"
                    >
                      <span className="min-w-0 truncate">{toolDisplayName(tool)}</span>
                      <Button
                        type="button"
                        size="xs"
                        variant={tool.enabled ? "outline" : "secondary"}
                        disabled={manager.isMutating}
                        aria-pressed={tool.enabled}
                        onClick={() =>
                          void manager.setCapabilityEnabled(provider.id, tool.name, !tool.enabled)
                        }
                      >
                        {tool.enabled ? "已启用" : "已禁用"}
                      </Button>
                    </li>
                  ))}
                  {tools.length === 0 ? (
                    <li className="py-3 text-center text-xs text-muted-foreground">
                      暂无工具
                    </li>
                  ) : null}
                </ul>
              </section>
            );
          })}
          {mcpProviders.length === 0 ? (
            <p className="rounded-lg border border-dashed px-3 py-6 text-center text-sm text-muted-foreground">
              暂无 MCP provider
            </p>
          ) : null}
        </div>
      </PopoverContent>
    </Popover>
  );
}
