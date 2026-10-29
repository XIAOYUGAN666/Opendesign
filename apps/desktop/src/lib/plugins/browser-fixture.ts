import type { PluginViewV3 } from "./generated/host-contract.v3";
export const browserPluginCatalog: readonly PluginViewV3[] = Object.freeze(
  [
    ["dlubal-rfem", "Dlubal RFEM"],
    ["rhino", "Rhino"],
  ].map(([packageId, displayName]) =>
    Object.freeze({
      schemaVersion: 3,
      packageId,
      displayName,
      description: null,
      pluginVersion: null,
      operationId: null,
      enabled: false,
      engineeringReady: false,
      mcpReady: false,
      installationState: "notInstalled" as const,
      revision: 1,
      error: null,
      secretSlots: [],
      presentation: Object.freeze({
        name: displayName,
        category: "engineering",
        iconKey: packageId,
      }),
      softwareConnection: Object.freeze({
        state: "disconnected" as const,
        reason: "softwareNotRunning" as const,
        retryDisposition: "none" as const,
        lastCheckedAt: null,
        lastVerifiedAt: null,
      }),
    }),
  ),
);
