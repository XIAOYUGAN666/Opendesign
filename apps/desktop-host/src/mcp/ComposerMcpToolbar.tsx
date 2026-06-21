import { Button } from "@/components/ui/button";
import {
  Popover,
  PopoverContent,
  PopoverDescription,
  PopoverHeader,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover";
import { cn } from "@/lib/utils";
import {
  ChevronRightIcon,
  PlugZapIcon,
  PowerIcon,
  RefreshCwIcon,
  SquareIcon,
} from "lucide-react";
import { RFEM_PROVIDER_ID, useToolRegistry } from "./ToolRegistryProvider";
import { McpStatusBadge, providerStatusLabel } from "./McpStatusBadge";
import { McpToolList } from "./McpToolList";

type ComposerMcpToolbarProps = {
  onOpenDetails?: (providerId: string) => void;
  className?: string;
};

export function ComposerMcpToolbar({
  onOpenDetails,
  className,
}: ComposerMcpToolbarProps) {
  const registry = useToolRegistry();
  const provider = registry.provider;
  const status = provider?.status;
  const statusLabel = providerStatusLabel(status);
  const totalTools = registry.tools.length;
  const enabledTools = registry.enabledToolsCount;
  const canStart = status !== "running" && status !== "starting";
  const hasError = status === "error";

  return (
    <Popover>
      <div
        className={cn(
          "flex min-h-7 items-center justify-between gap-2 border-t border-border/50 px-1 pt-2",
          className,
        )}
      >
        <PopoverTrigger
          aria-label={`MCP 工具状态：RFEM ${statusLabel}`}
          className="hover:bg-muted focus-visible:ring-ring/50 flex min-w-0 items-center gap-2 rounded-full px-2 py-1 text-xs text-muted-foreground outline-none focus-visible:ring-2"
        >
          <PlugZapIcon className="size-3.5 shrink-0" />
          <span className="font-medium text-foreground">RFEM</span>
          <span>{statusLabel}</span>
          <span className="rounded-full bg-muted px-1.5 py-0.5">
            {enabledTools}/{totalTools || 0} 工具
          </span>
        </PopoverTrigger>
        {registry.approvalToolsCount > 0 ? (
          <span className="hidden rounded-full bg-muted px-2 py-1 text-xs text-muted-foreground sm:inline-flex">
            {registry.approvalToolsCount} 个需确认
          </span>
        ) : null}
      </div>

      <PopoverContent
        side="top"
        align="start"
        sideOffset={10}
        className="w-[min(92vw,28rem)] gap-3 p-3"
      >
        <PopoverHeader>
          <div className="flex items-start justify-between gap-3">
            <div>
              <PopoverTitle render={<h2 />} className="text-sm">
                Dlubal RFEM
              </PopoverTitle>
              <PopoverDescription>
                固定 MCP provider，工具由 OpenDesign 管理。
              </PopoverDescription>
            </div>
            <McpStatusBadge provider={provider} />
          </div>
        </PopoverHeader>

        <div className="rounded-lg border border-border/60 bg-background px-2.5 py-2 text-xs">
          <div className="flex items-center justify-between gap-3">
            <span className="text-muted-foreground">Endpoint</span>
            <span className="truncate font-mono">
              {provider?.endpoint ?? "未连接"}
            </span>
          </div>
          {provider?.version ? (
            <div className="mt-1 flex items-center justify-between gap-3">
              <span className="text-muted-foreground">Version</span>
              <span>{provider.version}</span>
            </div>
          ) : null}
          {registry.error || provider?.error ? (
            <p className="mt-2 rounded-md bg-destructive/10 px-2 py-1.5 text-destructive">
              {registry.error || provider?.error}
            </p>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canStart ? (
            <Button
              type="button"
              size="sm"
              onClick={() => void registry.startProvider()}
              disabled={registry.isLoading || registry.isMutating}
            >
              <PowerIcon className="size-3.5" />
              {hasError ? "重试" : "启动"}
            </Button>
          ) : (
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => void registry.stopProvider()}
              disabled={registry.isLoading || registry.isMutating}
            >
              <SquareIcon className="size-3.5" />
              停止
            </Button>
          )}
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => void registry.refreshHealth()}
            disabled={registry.isLoading || registry.isMutating}
          >
            <RefreshCwIcon className="size-3.5" />
            重新检查
          </Button>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            className="ml-auto"
            onClick={() => onOpenDetails?.(RFEM_PROVIDER_ID)}
          >
            进入详情
            <ChevronRightIcon className="size-3.5" />
          </Button>
        </div>

        <McpToolList
          tools={registry.tools}
          isMutating={registry.isMutating}
          onToggleTool={(toolName, enabled) =>
            void registry.setToolEnabled(toolName, enabled)
          }
        />
      </PopoverContent>
    </Popover>
  );
}
