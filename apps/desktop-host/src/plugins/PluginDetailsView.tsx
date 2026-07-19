import { policyForVisibleTool } from "@/assistant/approval/toolPolicyMigration";
import type { ToolPolicy } from "@/assistant/approval/types";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { McpStatusBadge, mcpStatusLabel } from "@/mcp/McpStatusBadge";
import { useMcpServerManager } from "@/mcp/McpServerManagerProvider";
import {
  DownloadIcon,
  PauseIcon,
  PlayIcon,
  PowerIcon,
  RefreshCwIcon,
  SquareIcon,
  Trash2Icon,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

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
        aria-label="连接器详情"
        className="flex h-full items-center justify-center text-sm text-muted-foreground"
      >
        暂无可安装连接器
      </main>
    );
  }

  const server = manager.serverById(plugin.id);
  const status = manager.statusForPlugin(plugin);
  const isInstalled = plugin.installState === "installed" || status !== "not_installed";
  const isRunning = status === "running";
  const isMutating = manager.mutatingServerId === plugin.id || manager.isMutating;
  const visibleTools = manager.visibleToolsForServer(plugin.id);
  const logs = manager.logsForServer(plugin.id);
  const refreshLogs = manager.refreshLogs;
  const refreshTools = manager.refreshTools;
  const [isLogPaused, setIsLogPaused] = useState(false);
  const logViewportRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (isInstalled) {
      void refreshLogs(plugin.id);
    }
  }, [isInstalled, plugin.id, refreshLogs]);

  useEffect(() => {
    if (isRunning) {
      void refreshTools(plugin.id);
    }
  }, [isRunning, plugin.id, refreshTools]);

  useEffect(() => {
    if (!isLogPaused) {
      const viewport = logViewportRef.current;
      if (viewport) {
        viewport.scrollTop = viewport.scrollHeight;
      }
    }
  }, [isLogPaused, logs]);

  return (
    <main
      aria-label="连接器详情"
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
          {isInstalled ? (
            <Button
              type="button"
              variant="destructive"
              onClick={() => {
                if (
                  window.confirm(
                    `确定卸载 ${plugin.name} 吗？这会停止连接器并清理其审批策略。`,
                  )
                ) {
                  void manager.uninstallServer(plugin.id);
                }
              }}
              disabled={isMutating}
            >
              <Trash2Icon className="size-4" />
              卸载
            </Button>
          ) : null}
        </div>

        {manager.error || server?.error ? (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">
            <p>{manager.error || server?.error}</p>
            {manager.hasPolicyCleanupDebt ? (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void manager.retryPolicyCleanup()}
                disabled={isMutating}
              >
                重试清理审批策略
              </Button>
            ) : null}
          </div>
        ) : null}
      </div>

      <div className="min-h-0 flex-1 space-y-6 overflow-y-auto px-6 py-5">
        <section className="grid gap-3 text-sm sm:grid-cols-2 xl:grid-cols-3">
          <Detail label="安装状态" value={isInstalled ? "已安装" : "未安装"} />
          <Detail label="运行状态" value={mcpStatusLabel(status)} />
          <Detail label="Endpoint" value={server?.url ?? "未连接"} mono />
        </section>

        {isInstalled ? (
          <section className="space-y-2">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-sm font-medium">MCP 工具</h2>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void manager.refreshTools(plugin.id)}
                disabled={isMutating || !isRunning}
              >
                <RefreshCwIcon className="size-4" />
                刷新工具
              </Button>
            </div>
            <ul className="space-y-1.5" aria-label="MCP 工具">
              {visibleTools.map((tool) => (
                <li
                  key={tool.key}
                  className={cn(
                    "flex items-center justify-between gap-3 rounded-lg border border-border/60 px-3 py-2 text-xs",
                    manager.toolPolicyForServer(plugin.id, tool.name) === "block" &&
                      "bg-muted/30 text-muted-foreground",
                  )}
                >
                  <div className="min-w-0">
                    <div className="truncate font-medium">
                      {tool.title || tool.name}
                    </div>
                    <div className="truncate font-mono text-muted-foreground">
                      {tool.name}
                    </div>
                    {tool.description ? (
                      <div className="mt-1 line-clamp-1 text-muted-foreground">
                        {tool.description}
                      </div>
                    ) : null}
                    <div className="mt-1 flex flex-wrap gap-1 text-muted-foreground">
                      {tool.annotations.readOnlyHint ? (
                        <span className="rounded border px-1 py-0.5">只读</span>
                      ) : (
                        <span className="rounded border px-1 py-0.5">写入</span>
                      )}
                      {tool.annotations.destructiveHint ? (
                        <span className="rounded border px-1 py-0.5">破坏性</span>
                      ) : null}
                    </div>
                  </div>
                  <ToolPolicyControl
                    toolName={tool.name}
                    value={
                      manager.toolPolicyForServer(plugin.id, tool.name) ??
                      policyForVisibleTool(tool)
                    }
                    disabled={
                      isMutating ||
                      !isRunning ||
                      !manager.toolPolicyAvailable ||
                      manager.isToolPolicyChangeDisabled(plugin.id, tool.name)
                    }
                    onValueChange={(policy) =>
                      void manager.setToolPolicy(plugin.id, tool.name, policy)
                    }
                  />
                </li>
              ))}
              {visibleTools.length === 0 ? (
                <li className="rounded-lg border border-dashed px-3 py-6 text-center text-sm text-muted-foreground">
                  {isRunning
                    ? "当前没有可配置工具"
                    : "启动连接器后加载工具策略"}
                </li>
              ) : null}
            </ul>
          </section>
        ) : null}

        {isInstalled ? (
          <section className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-sm font-medium">运行日志</h2>
              <div className="flex flex-wrap items-center justify-end gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setIsLogPaused((value) => !value)}
                >
                  {isLogPaused ? (
                    <PlayIcon className="size-4" />
                  ) : (
                    <PauseIcon className="size-4" />
                  )}
                  {isLogPaused ? "自动滚动" : "暂停滚动"}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void manager.refreshLogs(plugin.id)}
                  disabled={isMutating}
                >
                  <RefreshCwIcon className="size-4" />
                  刷新日志
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void manager.clearLogs(plugin.id)}
                  disabled={isMutating}
                >
                  <Trash2Icon className="size-4" />
                  清空日志
                </Button>
              </div>
            </div>
            <div
              ref={logViewportRef}
              role="log"
              aria-label="MCP 运行日志"
              className="h-64 overflow-y-auto rounded-lg border border-border bg-zinc-950 px-3 py-2 font-mono text-xs leading-5 text-zinc-100"
            >
              {logs.length > 0 ? (
                logs.map((entry) => (
                  <div key={entry.sequence} className="grid grid-cols-[5.5rem_5rem_1fr] gap-2">
                    <span className="text-zinc-500">{formatLogTime(entry.timestamp)}</span>
                    <span
                      className={cn(
                        "uppercase",
                        entry.stream === "stderr" && "text-amber-300",
                        entry.stream === "stdout" && "text-emerald-300",
                        entry.stream === "lifecycle" && "text-sky-300",
                      )}
                    >
                      {entry.stream}
                    </span>
                    <span className="min-w-0 whitespace-pre-wrap break-words">
                      {entry.message}
                    </span>
                  </div>
                ))
              ) : (
                <div className="py-6 text-center text-zinc-500">暂无日志</div>
              )}
            </div>
          </section>
        ) : null}
      </div>
    </main>
  );
}

function ToolPolicyControl({
  toolName,
  value,
  disabled,
  onValueChange,
}: {
  toolName: string;
  value: ToolPolicy;
  disabled: boolean;
  onValueChange: (policy: ToolPolicy) => void;
}) {
  const options: readonly { value: ToolPolicy; label: string }[] = [
    { value: "always_allow", label: "始终允许" },
    { value: "ask", label: "询问" },
    { value: "block", label: "阻止" },
  ];
  const optionRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const moveFocus = (index: number, direction: 1 | -1) => {
    const nextIndex = (index + direction + options.length) % options.length;
    optionRefs.current[nextIndex]?.focus();
    onValueChange(options[nextIndex].value);
  };

  return (
    <div
      role="radiogroup"
      aria-label={`${toolName} 审批策略`}
      className="flex shrink-0 overflow-hidden rounded-md border border-border/70 bg-background"
    >
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          role="radio"
          aria-checked={value === option.value}
          aria-label={`${toolName}：${option.label}`}
          disabled={disabled}
          onClick={() => onValueChange(option.value)}
          onKeyDown={(event) => {
            if (event.key === "ArrowRight" || event.key === "ArrowDown") {
              event.preventDefault();
              moveFocus(options.indexOf(option), 1);
            }
            if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
              event.preventDefault();
              moveFocus(options.indexOf(option), -1);
            }
          }}
          ref={(element) => {
            optionRefs.current[options.indexOf(option)] = element;
          }}
          className={cn(
            "border-r border-border/70 px-2 py-1 text-xs last:border-r-0 hover:bg-muted disabled:pointer-events-none disabled:opacity-50",
            value === option.value && "bg-primary text-primary-foreground hover:bg-primary",
          )}
        >
          {option.label}
        </button>
      ))}
    </div>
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

function formatLogTime(timestamp: string): string {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) {
    return "--:--:--";
  }
  return date.toLocaleTimeString("zh-CN", {
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}
