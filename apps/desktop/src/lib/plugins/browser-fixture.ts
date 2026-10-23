import type { PluginViewV2 } from "./generated/host-contract.v3";
export const browserPluginCatalog: readonly PluginViewV2[] = Object.freeze(
  [
    ["dlubal-rfem", "Dlubal RFEM"],
    ["rhino", "Rhino"],
  ].map(([packageId, displayName]) =>
    Object.freeze({
      schemaVersion: 2,
      packageId,
      displayName,
      enabled: false,
      engineeringReady: false,
      mcpReady: false,
      installationState: "notInstalled" as const,
      revision: 1,
      presentation: Object.freeze({
        name: displayName,
        category: "engineering",
        iconKey: packageId,
      }),
      connectionSettings: Object.freeze({
        state: "unverified" as const,
        secretSlots: [],
      }),
    }),
  ),
);
