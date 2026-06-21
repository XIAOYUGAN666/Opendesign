import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { cn } from "@/lib/utils";
import { PowerIcon, RefreshCwIcon, SquareIcon } from "lucide-react";
import { McpStatusBadge, providerStatusLabel, riskLabel } from "./McpStatusBadge";
import { McpToolList } from "./McpToolList";
import { RFEM_PROVIDER_ID, useToolRegistry } from "./ToolRegistryProvider";

type McpProviderSheetProps = {
  open: boolean;
  providerId?: string;
  onOpenChange: (open: boolean) => void;
};

export function McpProviderSheet({
  open,
  providerId = RFEM_PROVIDER_ID,
  onOpenChange,
}: McpProviderSheetProps) {
  const registry = useToolRegistry();
  const provider = registry.provider;
  const status = provider?.status;
  const history = registry.history.filter(
    (record) => record.providerId === providerId,
  );
  const canStart = status !== "running" && status !== "starting";
  const startLabel = status === "error" ? "重试启动" : "启动";

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="w-[min(92vw,42rem)] sm:max-w-xl">
        <SheetHeader className="border-b">
          <div className="flex items-start justify-between gap-4 pr-10">
            <div>
              <SheetTitle>Dlubal RFEM</SheetTitle>
              <SheetDescription>
                固定安装的 RFEM MCP provider。用户可查看状态、启停连接和禁用单个工具。
              </SheetDescription>
            </div>
            <McpStatusBadge provider={provider} />
          </div>
        </SheetHeader>

        <div className="min-h-0 flex-1 space-y-5 overflow-y-auto px-4 pb-4">
          <section className="space-y-3">
            <div className="grid grid-cols-2 gap-3 text-sm">
              <DetailRow label="Provider ID" value={provider?.id ?? providerId} />
              <DetailRow label="状态" value={providerStatusLabel(status)} />
              <DetailRow label="Version" value={provider?.version ?? "-"} />
              <DetailRow label="Endpoint" value={provider?.endpoint ?? "未连接"} mono />
            </div>
            {registry.error || provider?.error ? (
              <p className="rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {registry.error || provider?.error}
              </p>
            ) : null}
            <div className="flex flex-wrap gap-2">
              {canStart ? (
                <Button
                  type="button"
                  size="sm"
                  onClick={() => void registry.startProvider()}
                  disabled={registry.isMutating}
                >
                  <PowerIcon className="size-3.5" />
                  {startLabel}
                </Button>
              ) : (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => void registry.stopProvider()}
                  disabled={registry.isMutating}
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
                disabled={registry.isMutating}
              >
                <RefreshCwIcon className="size-3.5" />
                重新检查
              </Button>
            </div>
          </section>

          <section className="space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-medium">工具</h3>
              <span className="text-xs text-muted-foreground">
                {registry.enabledToolsCount}/{registry.tools.length} 已启用，
                {registry.approvalToolsCount} 个需确认
              </span>
            </div>
            <McpToolList
              tools={registry.tools}
              isMutating={registry.isMutating}
              onToggleTool={(toolName, enabled) =>
                void registry.setToolEnabled(toolName, enabled)
              }
            />
          </section>

          <section className="space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-medium">最近调用</h3>
              <Button
                type="button"
                variant="ghost"
                size="xs"
                onClick={() => void registry.refreshHistory()}
              >
                刷新
              </Button>
            </div>
            <ul className="space-y-1.5" aria-label="最近工具调用">
              {history.map((record) => (
                <li
                  key={record.id}
                  className="rounded-lg border border-border/60 bg-background px-2.5 py-2 text-xs"
                >
                  <div className="flex items-center justify-between gap-3">
                    <span className="truncate font-mono">{record.toolName}</span>
                    <span
                      className={cn(
                        "rounded-full px-1.5 py-0.5",
                        record.status === "complete"
                          ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                          : "bg-destructive/10 text-destructive",
                      )}
                    >
                      {record.status === "complete" ? "完成" : "错误"}
                    </span>
                  </div>
                  <div className="mt-1 flex flex-wrap gap-2 text-muted-foreground">
                    <span>{riskLabel(record.risk)}</span>
                    <span>{record.durationMs} ms</span>
                    <span>{record.startedAt}</span>
                  </div>
                  {record.error ? (
                    <div className="mt-1 text-destructive">{record.error}</div>
                  ) : null}
                </li>
              ))}
              {history.length === 0 ? (
                <li className="rounded-lg border border-dashed px-3 py-6 text-center text-sm text-muted-foreground">
                  暂无调用记录
                </li>
              ) : null}
            </ul>
          </section>
        </div>
      </SheetContent>
    </Sheet>
  );
}

function DetailRow({
  label,
  value,
  mono = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="min-w-0 rounded-lg border border-border/60 bg-background px-2.5 py-2">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className={cn("mt-1 truncate", mono && "font-mono text-xs")}>
        {value}
      </div>
    </div>
  );
}
