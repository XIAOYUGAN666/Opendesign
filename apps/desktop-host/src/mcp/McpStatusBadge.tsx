import { cn } from "@/lib/utils";
import type {
  CapabilityProviderItem,
} from "@/lib/capabilityManager";
import type { RuntimeProviderStatus } from "@/lib/toolRuntimeState";

export function providerStatusLabel(status: RuntimeProviderStatus | undefined) {
  switch (status) {
    case "running":
      return "运行中";
    case "error":
      return "连接错误";
    case "stopped":
      return "未运行";
    default:
      return "未安装";
  }
}

export function riskLabel(risk: string) {
  switch (risk) {
    case "read":
      return "读取";
    case "write":
      return "写入";
    case "execute":
      return "执行";
    case "export":
      return "导出";
    case "external_effect":
      return "外部动作";
    case "destructive":
      return "破坏性";
    default:
      return risk;
  }
}

export function toolDisplayName(tool: {
  displayName?: string;
  name: string;
}) {
  return tool.displayName || tool.name.split(".").at(-1) || tool.name;
}

export function McpStatusBadge({
  provider,
  className,
}: {
  provider: CapabilityProviderItem | null;
  className?: string;
}) {
  const status = provider?.status;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium",
        status === "running" && "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
        status === "error" && "bg-destructive/10 text-destructive",
        (!status || status === "stopped" || status === "unknown") &&
          "bg-muted text-muted-foreground",
        className,
      )}
    >
      <span
        className={cn(
          "size-1.5 rounded-full",
          status === "running" && "bg-emerald-500",
          status === "error" && "bg-destructive",
          (!status || status === "stopped" || status === "unknown") &&
            "bg-muted-foreground/60",
        )}
      />
      {providerStatusLabel(status)}
    </span>
  );
}
