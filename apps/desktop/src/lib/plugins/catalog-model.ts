import type { PluginViewV3 } from "./view-types";

export type CatalogKind = "plugin" | "skill";
export type CatalogEntry = { kind: CatalogKind; plugin: PluginViewV3 };

export const catalogEntryId = ({ plugin }: CatalogEntry) => plugin.packageId;
export const catalogEntryTitle = ({ plugin }: CatalogEntry) =>
  plugin.displayName;
export const catalogEntryDescription = ({ plugin }: CatalogEntry) =>
  plugin.description ?? plugin.presentation.description ?? "";
export const catalogEntryInstalled = ({ plugin }: CatalogEntry) =>
  plugin.installationState !== "notInstalled";
export const getCatalogCategory = ({ plugin }: CatalogEntry) =>
  plugin.presentation.category?.trim() || null;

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
  const plugin = entry.plugin;
  if (!plugin.enabled) return { label: "已停用", tone: "muted" };
  if (
    plugin.installationState === "activationPending" ||
    plugin.installationState === "repairRequired"
  )
    return { label: "未就绪", tone: "warning" };
  return { label: "已启用", tone: "success" };
}
