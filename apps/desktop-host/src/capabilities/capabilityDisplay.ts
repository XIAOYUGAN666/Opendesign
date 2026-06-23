import type { CapabilityItem } from "@/lib/capabilityManager";

export function groupCapabilitiesByDomain(items: CapabilityItem[]) {
  return items.reduce<Record<string, CapabilityItem[]>>((groups, item) => {
    const domain = item.domain || "system";
    groups[domain] = [...(groups[domain] ?? []), item];
    return groups;
  }, {});
}

export function statusLabel(status: string) {
  if (status === "running") return "运行中";
  if (status === "stopped") return "已停止";
  if (status === "error") return "错误";
  return "未知";
}
