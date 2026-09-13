import { browserPluginCatalog } from "./browser-fixture";
import type { PluginHostClient } from "./client";
import type { PluginViewV1 } from "./generated/host-contract";

export const pluginFixtureLabel =
  "确定性浏览器夹具：不会执行原生安装、Credential Manager、MCP 或 RFEM 操作。";
export const isPluginNativeRuntime = () => true;

function failure(category: string): never {
  throw Object.freeze({ category });
}

export function createPluginHostClient(): PluginHostClient {
  let plugin: PluginViewV1 = {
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
  const update = (changes: Partial<PluginViewV1>) => {
    plugin = { ...plugin, ...changes, revision: plugin.revision + 1 };
    return plugin;
  };
  const expectRevision = (revision: number) => {
    if (revision !== plugin.revision) failure("revisionConflict");
  };
  return {
    async list() {
      return [plugin];
    },
    async get(packageId) {
      if (packageId !== plugin.packageId) failure("invalidContract");
      return plugin;
    },
    async install(request) {
      expectRevision(request.expectedRevision);
      const operationId = request.requestId;
      update({
        installationState: "installed",
        connectorInstanceId: `ci_${"e".repeat(32)}`,
        operationId,
      });
      return { schemaVersion: 1, operationId, state: "completed", error: null };
    },
    async setSecret(request) {
      expectRevision(request.expectedRevision);
      if (request.value.length === 0) failure("invalidContract");
      return update({
        credentialConfigured: true,
        secretRevision: plugin.secretRevision + 1,
      });
    },
    async deleteSecret(request) {
      expectRevision(request.expectedRevision);
      return update({ credentialConfigured: false });
    },
    async start(request) {
      expectRevision(request.expectedRevision);
      if (!plugin.credentialConfigured) failure("missingSecret");
      return update({ processState: "running", attachmentState: "attached" });
    },
    async stop(request) {
      expectRevision(request.expectedRevision);
      return update({ processState: "stopped", attachmentState: "detached" });
    },
    async reassignPort(request) {
      expectRevision(request.expectedRevision);
      return update({});
    },
    async uninstall(request) {
      expectRevision(request.expectedRevision);
      return update({
        installationState: "notInstalled",
        processState: "stopped",
        attachmentState: "detached",
        credentialConfigured: request.deleteConfiguration
          ? false
          : plugin.credentialConfigured,
        connectorInstanceId: request.deleteConfiguration
          ? null
          : plugin.connectorInstanceId,
        generation: null,
      });
    },
    async subscribe() {
      return () => undefined;
    },
  };
}
