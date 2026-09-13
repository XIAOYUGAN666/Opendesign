import type { PluginViewV1 } from "./generated/host-contract";

export const browserPluginCatalog: readonly PluginViewV1[] = Object.freeze([
  Object.freeze({
    schemaVersion: 1,
    packageId: "dlubal-rfem",
    displayName: "Dlubal RFEM",
    pluginVersion: "0.1.0",
    connectorInstanceId: null,
    revision: 1,
    installationState: "notInstalled",
    processState: "stopped",
    attachmentState: "detached",
    softwareState: "notDetected",
    credentialConfigured: false,
    secretRevision: 0,
    detectedSoftware: [],
    operationId: null,
    error: null,
  }),
]);

export function createE2EPluginFixture(): PluginViewV1 {
  return {
    ...browserPluginCatalog[0],
    softwareState: "compatible",
    detectedSoftware: [
      {
        architecture: "x86_64",
        compatibility: "compatible",
        displayName: "Dlubal RFEM 6 (deterministic fixture)",
        exactBuild: "6.14.0013.249",
        product: "RFEM",
        safeIdentity: "si_eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
      },
    ],
  };
}
