import {
  getCatalogCategory,
  catalogEntryStatus,
} from "@/features/plugins/catalog-model";
import type { PluginViewV3 } from "@/features/plugins/view-types";

const plugin = {
  packageId: "connector",
  presentation: { category: "Engineering Design" },
  enabled: true,
  installationState: "installed",
} as PluginViewV3;

it("displays installed preference without inferring a Thread connection", () => {
  expect(getCatalogCategory({ kind: "plugin", plugin })).toBe(
    "Engineering Design",
  );
  expect(catalogEntryStatus({ kind: "plugin", plugin })?.label).toBe("已启用");
  expect(
    catalogEntryStatus({
      kind: "plugin",
      plugin: { ...plugin, enabled: false },
    })?.label,
  ).toBe("已停用");
  expect(
    catalogEntryStatus({
      kind: "plugin",
      plugin: { ...plugin, installationState: "activationPending" },
    })?.label,
  ).toBe("未就绪");
});
