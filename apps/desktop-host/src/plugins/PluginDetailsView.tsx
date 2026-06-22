import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import {
  McpStatusBadge,
  providerStatusLabel,
  riskLabel,
} from "@/mcp/McpStatusBadge";
import { McpToolList } from "@/mcp/McpToolList";
import { useToolRegistry } from "@/tools/ToolRegistryProvider";
import {
  DownloadIcon,
  PowerIcon,
  RefreshCwIcon,
  SquareIcon,
} from "lucide-react";

type PluginDetailsViewProps = {
  pluginId?: string;
};

export function PluginDetailsView({ pluginId }: PluginDetailsViewProps) {
  const registry = useToolRegistry();
  const plugin =
    registry.catalog.find((candidate) => candidate.id === pluginId) ??
    registry.catalog[0];

  if (!plugin) {
    return (
      <main
        aria-label="插件详情"
        className="flex h-full items-center justify-center text-sm text-muted-foreground"
      >
        暂无可安装插件
      </main>
    );
  }

  const provider = registry.providerById(plugin.id);
  const providerTools = registry.toolsByProvider(plugin.id);
  const enabledProviderToolsCount = providerTools.filter((tool) => tool.enabled).length;
  const isInstalled = plugin.installState === "installed";
  const isInstalling = registry.installingProviderId === plugin.id;
  const isRunning =
    provider?.status === "running" || provider?.status === "starting";
  const history = registry.history.filter(
    (record) => record.providerId === plugin.id,
  );
  const primaryDisabled = registry.isMutating || isInstalling;

  return (
    <main
      aria-label="插件详情"
      className="plugin-details flex h-full min-h-0 flex-col bg-background"
    >
      <div className="border-b px-6 py-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <h1 className="truncate text-2xl font-semibold tracking-tight">
              {plugin.name}
            </h1>
            <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
              {plugin.description}
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <span>Version {plugin.version}</span>
              <span>Provider ID: {plugin.id}</span>
            </div>
          </div>
          <McpStatusBadge provider={provider} />
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-2">
          {!isInstalled ? (
            <Button
              type="button"
              onClick={() => void registry.installProvider(plugin.id)}
              disabled={primaryDisabled}
              aria-label={"安装 " + plugin.name}
            >
              <DownloadIcon className="size-4" />
              {isInstalling ? "安装中" : "安装"}
            </Button>
          ) : isRunning ? (
            <Button
              type="button"
              variant="outline"
              onClick={() => void registry.stopProvider(plugin.id)}
              disabled={primaryDisabled}
            >
              <SquareIcon className="size-4" />
              停止
            </Button>
          ) : (
            <Button
              type="button"
              onClick={() => void registry.startProvider(plugin.id)}
              disabled={primaryDisabled}
            >
              <PowerIcon className="size-4" />
              {provider?.status === "error" ? "重试启动" : "启动"}
            </Button>
          )}
          {isInstalled ? (
            <Button
              type="button"
              variant="outline"
              onClick={() => void registry.refreshHealth(plugin.id)}
              disabled={primaryDisabled}
            >
              <RefreshCwIcon className="size-4" />
              重新检查
            </Button>
          ) : null}
        </div>

        {registry.error || provider?.error ? (
          <p className="mt-4 rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">
            {registry.error || provider?.error}
          </p>
        ) : null}
      </div>

      <div className="min-h-0 flex-1 space-y-6 overflow-y-auto px-6 py-5">
        <section className="grid gap-3 text-sm sm:grid-cols-2 xl:grid-cols-4">
          <Detail label="安装状态" value={isInstalled ? "已安装" : "未安装"} />
          <Detail label="运行状态" value={providerStatusLabel(provider?.status)} />
          <Detail label="Endpoint" value={provider?.endpoint ?? "未连接"} mono />
          <Detail label="工具数量" value={String(providerTools.length)} />
        </section>

        {isInstalled ? (
          <>
            <section className="space-y-2">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-medium">工具</h2>
                <span className="text-xs text-muted-foreground">
                  {enabledProviderToolsCount}/{providerTools.length} 已启用
                </span>
              </div>
              <McpToolList
                tools={providerTools}
                isMutating={registry.isMutating}
                onToggleTool={(toolName, enabled) =>
                  void registry.setToolEnabled(plugin.id, toolName, enabled)
                }
              />
            </section>

            <section className="space-y-2">
              <h2 className="text-sm font-medium">最近调用</h2>
              <ul className="space-y-1.5" aria-label="最近调用">
                {history.map((record) => (
                  <li
                    key={record.id}
                    className="rounded-lg border border-border/60 px-3 py-2 text-xs"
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
                  </li>
                ))}
                {history.length === 0 ? (
                  <li className="rounded-lg border border-dashed px-3 py-6 text-center text-sm text-muted-foreground">
                    暂无调用记录
                  </li>
                ) : null}
              </ul>
            </section>
          </>
        ) : null}
      </div>
    </main>
  );
}

function Detail({
  label,
  value,
  mono = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="min-w-0 rounded-lg border border-border/60 px-3 py-2">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className={cn("mt-1 truncate", mono && "font-mono text-xs")}>
        {value}
      </div>
    </div>
  );
}
