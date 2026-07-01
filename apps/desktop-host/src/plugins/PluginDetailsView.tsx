import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { McpStatusBadge, mcpStatusLabel, riskLabel } from "@/mcp/McpStatusBadge";
import { useMcpServerManager } from "@/mcp/McpServerManagerProvider";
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
  const manager = useMcpServerManager();
  const plugin =
    manager.catalog.find((candidate) => candidate.id === pluginId) ??
    manager.catalog[0];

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

  const server = manager.serverById(plugin.id);
  const status = manager.statusForPlugin(plugin);
  const isInstalled = plugin.installState === "installed" || status !== "not_installed";
  const isRunning = status === "running";
  const isMutating = manager.mutatingServerId === plugin.id || manager.isMutating;
  const visibleTools = manager.visibleToolsForServer(plugin.id);
  const history = manager.history.filter(
    (record) => record.providerId === plugin.id,
  );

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
              <span>MCP Server ID: {plugin.id}</span>
            </div>
          </div>
          <McpStatusBadge status={status} />
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-2">
          {!isInstalled ? (
            <Button
              type="button"
              onClick={() => void manager.installServer(plugin.id)}
              disabled={isMutating}
              aria-label={"安装 " + plugin.name}
            >
              <DownloadIcon className="size-4" />
              {manager.mutatingServerId === plugin.id ? "安装中" : "安装"}
            </Button>
          ) : isRunning ? (
            <Button
              type="button"
              variant="outline"
              onClick={() => void manager.stopServer(plugin.id)}
              disabled={isMutating}
            >
              <SquareIcon className="size-4" />
              停止
            </Button>
          ) : (
            <Button
              type="button"
              onClick={() => void manager.startServer(plugin.id)}
              disabled={isMutating}
            >
              <PowerIcon className="size-4" />
              {status === "error" ? "重试启动" : "启动"}
            </Button>
          )}
          {isInstalled ? (
            <Button
              type="button"
              variant="outline"
              onClick={() => void manager.refreshHealth(plugin.id)}
              disabled={isMutating}
            >
              <RefreshCwIcon className="size-4" />
              重新检查
            </Button>
          ) : null}
        </div>

        {manager.error || server?.error ? (
          <p className="mt-4 rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">
            {manager.error || server?.error}
          </p>
        ) : null}
      </div>

      <div className="min-h-0 flex-1 space-y-6 overflow-y-auto px-6 py-5">
        <section className="grid gap-3 text-sm sm:grid-cols-2 xl:grid-cols-4">
          <Detail label="安装状态" value={isInstalled ? "已安装" : "未安装"} />
          <Detail label="运行状态" value={mcpStatusLabel(status)} />
          <Detail label="Endpoint" value={server?.url ?? "未连接"} mono />
          <Detail label="最近调用" value={String(history.length)} />
        </section>

        {isInstalled ? (
          <section className="space-y-2">
            {isRunning ? (
              <section className="mb-6 space-y-2">
                <div className="flex items-center justify-between gap-3">
                  <h2 className="text-sm font-medium">MCP 工具</h2>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => void manager.refreshTools(plugin.id)}
                    disabled={isMutating}
                  >
                    <RefreshCwIcon className="size-4" />
                    刷新工具
                  </Button>
                </div>
                <ul className="space-y-1.5" aria-label="MCP 工具">
                  {visibleTools.map((tool) => (
                    <li
                      key={tool.key}
                      className="flex items-center justify-between gap-3 rounded-lg border border-border/60 px-3 py-2 text-xs"
                    >
                      <div className="min-w-0">
                        <div className="truncate font-medium">
                          {tool.title || tool.name}
                        </div>
                        <div className="truncate font-mono text-muted-foreground">
                          {tool.name}
                        </div>
                        <div className="mt-1 flex flex-wrap gap-1 text-muted-foreground">
                          {tool.tags.map((tag) => (
                            <span key={tag} className="rounded border px-1 py-0.5">
                              {tag}
                            </span>
                          ))}
                        </div>
                      </div>
                      <button
                        type="button"
                        role="switch"
                        aria-checked="true"
                        aria-label={"禁用 " + tool.name}
                        disabled={isMutating}
                        onClick={() =>
                          void manager.setToolVisibility(plugin.id, tool.name, false)
                        }
                        className="inline-flex h-6 w-10 shrink-0 items-center rounded-full bg-emerald-600 px-1 disabled:opacity-50"
                      >
                        <span className="size-4 translate-x-4 rounded-full bg-white" />
                      </button>
                    </li>
                  ))}
                  {visibleTools.length === 0 ? (
                    <li className="rounded-lg border border-dashed px-3 py-6 text-center text-sm text-muted-foreground">
                      当前没有可见工具
                    </li>
                  ) : null}
                </ul>
              </section>
            ) : null}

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
