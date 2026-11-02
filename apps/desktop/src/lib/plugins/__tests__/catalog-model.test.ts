import {
  buildCatalogEntries,
  getCatalogCategory,
  catalogEntryId,
  catalogEntryStatus,
} from "@/lib/plugins/catalog-model";
import type {
  PluginViewV3,
  AvailableSkillPackageView,
  LocalPackageView,
} from "@/lib/plugins/generated/host-contract.v3";
const plugin = {
  packageId: "connector",
  presentation: { category: "Engineering Design" },
  enabled: true,
  installationState: "installed",
  softwareConnection: { state: "disconnected" },
} as PluginViewV3;
const available = (packageId: string) =>
  ({
    packageId,
    name: packageId,
    installed: false,
    installable: true,
    skills: [],
  }) as unknown as AvailableSkillPackageView;
const installed = (packageId: string, revoked = false) =>
  ({
    packageId,
    source: "official",
    revoked,
    enabled: true,
    skills: [],
  }) as unknown as LocalPackageView;
it("bundled_skills_do_not_duplicate_connector_package", () => {
  const entries = buildCatalogEntries(
    [plugin],
    [available("connector")],
    [installed("connector")],
  );
  expect(entries.map(catalogEntryId)).toEqual(["connector"]);
});
it("pure_skill_package_appears_once", () => {
  const entries = buildCatalogEntries(
    [],
    [available("skill")],
    [installed("skill")],
  );
  expect(entries).toHaveLength(1);
  expect(entries[0].kind).toBe("skill");
});
it("unknown_category_is_not_engineering_by_default", () => {
  const [entry] = buildCatalogEntries([], [available("skill")], []);
  expect(getCatalogCategory(entry)).toBeNull();
  expect(getCatalogCategory({ kind: "plugin", plugin })).toBe(
    "Engineering Design",
  );
});
it("revoked_market_item_is_not_discoverable_but_installed_record_remains_manageable", () => {
  const [entry] = buildCatalogEntries(
    [],
    [available("skill")],
    [installed("skill", true)],
  );
  expect(entry.kind === "skill" && entry.available).toBeNull();
  expect(entry.kind === "skill" && entry.installed?.revoked).toBe(true);
});
it("skill_business_status_does_not_infer_software_connection", () => {
  const [entry] = buildCatalogEntries([], [], [installed("skill")]);
  expect(catalogEntryStatus(entry)?.label).toBe("已启用");
  expect(
    catalogEntryStatus({
      kind: "skill",
      available: null,
      installed: { ...installed("skill"), enabled: false },
    })?.label,
  ).toBe("已停用");
});

it("plugin_status_preserves_unconfirmed_and_activation_states", () => {
  const active = {
    ...plugin,
    installationState: "installed" as const,
    enabled: true,
  };
  expect(
    catalogEntryStatus({
      kind: "plugin",
      plugin: {
        ...active,
        softwareConnection: {
          state: "unconfirmed",
        } as PluginViewV3["softwareConnection"],
      },
    })?.label,
  ).toBe("待确认");
  expect(
    catalogEntryStatus({
      kind: "plugin",
      plugin: { ...active, installationState: "activationPending" },
    })?.label,
  ).toBe("未就绪");
});
