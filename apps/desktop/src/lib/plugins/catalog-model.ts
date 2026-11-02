import type {
  AvailableSkillPackageView,
  LocalPackageView,
  PluginViewV3,
} from "./generated/host-contract.v3";

export type CatalogKind = "plugin" | "skill";
export type CatalogEntry =
  | { kind: "plugin"; plugin: PluginViewV3 }
  | {
      kind: "skill";
      available: AvailableSkillPackageView | null;
      installed: LocalPackageView | null;
    };

export function buildCatalogEntries(
  plugins: readonly PluginViewV3[],
  available: readonly AvailableSkillPackageView[],
  installed: readonly LocalPackageView[],
): readonly CatalogEntry[] {
  const entries = new Map<string, CatalogEntry>();
  for (const plugin of plugins)
    entries.set(plugin.packageId, { kind: "plugin", plugin });
  for (const item of available) {
    if (!entries.has(item.packageId))
      entries.set(item.packageId, {
        kind: "skill",
        available: item,
        installed: null,
      });
  }
  for (const item of installed) {
    const previous = entries.get(item.packageId);
    if (previous?.kind === "plugin") continue;
    entries.set(item.packageId, {
      kind: "skill",
      available: item.revoked ? null : (previous?.available ?? null),
      installed: item,
    });
  }
  return [...entries.values()];
}

export function catalogEntryId(entry: CatalogEntry): string {
  return entry.kind === "plugin"
    ? entry.plugin.packageId
    : (entry.installed?.packageId ?? entry.available!.packageId);
}
export function catalogEntryTitle(entry: CatalogEntry): string {
  return entry.kind === "plugin"
    ? entry.plugin.displayName
    : (entry.available?.name ??
        entry.installed?.skills[0]?.name ??
        catalogEntryId(entry));
}
export function catalogEntryDescription(entry: CatalogEntry): string {
  return entry.kind === "plugin"
    ? (entry.plugin.description ?? entry.plugin.presentation.description ?? "")
    : (entry.available?.description ??
        entry.installed?.skills[0]?.description ??
        "");
}
export function catalogEntryInstalled(entry: CatalogEntry): boolean {
  return entry.kind === "plugin"
    ? entry.plugin.installationState !== "notInstalled"
    : entry.installed !== null;
}
export function getCatalogCategory(entry: CatalogEntry): string | null {
  const category =
    entry.kind === "plugin"
      ? entry.plugin.presentation.category
      : (entry.available?.category ?? entry.installed?.category);
  return category?.trim() || null;
}
export function catalogCategoryPresentation(id: string): {
  name: string;
  description: string;
} {
  return id === "Engineering Design"
    ? { name: "工程设计", description: "用于工程设计与分析的插件和技能。" }
    : { name: id, description: "" };
}
export function catalogEntryStatus(
  entry: CatalogEntry,
): { label: string; tone: "muted" | "success" | "warning" } | null {
  if (!catalogEntryInstalled(entry)) return null;
  if (entry.kind === "skill")
    return {
      label: entry.installed?.enabled ? "已启用" : "已停用",
      tone: entry.installed?.enabled ? "success" : "muted",
    };
  const plugin = entry.plugin;
  if (!plugin.enabled) return { label: "已停用", tone: "muted" };
  if (
    plugin.installationState === "activationPending" ||
    plugin.installationState === "repairRequired"
  )
    return { label: "未就绪", tone: "warning" };
  if (plugin.softwareConnection?.state === "connected")
    return { label: "已连接", tone: "success" };
  return {
    label:
      plugin.softwareConnection?.state === "unconfirmed" ? "待确认" : "未连接",
    tone:
      plugin.softwareConnection?.state === "unconfirmed" ? "warning" : "muted",
  };
}
