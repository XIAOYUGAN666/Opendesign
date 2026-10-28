import { browserPluginCatalog } from "./browser-fixture";
import type { PluginHostClient, PluginLifecycleHint } from "./client";
import type {
  PluginConfigurationV1,
  PluginOperationV3,
  PluginViewV2,
  PluginConnectionStateV1,
} from "./generated/host-contract.v3";
export const pluginFixtureLabel =
  "PLUGIN_E2E_FIXTURE_ONLY：确定性浏览器夹具不会执行原生安装、凭据、MCP 或工程软件操作。";
export const isPluginNativeRuntime = () => true;
const plugins = new Map<string, PluginViewV2>(
  browserPluginCatalog.map((p) => [
    p.packageId,
    {
      ...structuredClone(p),
      presentation: {
        ...p.presentation,
        interface: {
          presentationDigest: `sha256:${"a".repeat(64)}`,
          capabilities: ["Synthetic fixture"],
          links: {},
          assets: Object.fromEntries(
            ["logo", "logoDark", "composerIcon", "composerIconDark"].map(
              (role) => [
                role,
                {
                  assetId: role,
                  sha256: `sha256:${"b".repeat(64)}`,
                  mimeType: "image/png",
                },
              ],
            ),
          ),
        },
      },
    },
  ]),
);
const configurations = new Map<string, PluginConfigurationV1>();
const fixtureSkills = new Map([
  [
    "dlubal-rfem",
    [
      {
        skillId: "rfem-workflow",
        description: "Synthetic RFEM workflow",
        enabled: true,
      },
    ],
  ],
  [
    "rhino",
    [
      {
        skillId: "rhino-workflow",
        description: `Synthetic Rhino workflow ${"long description for checking layout and truncation ".repeat(20)}`,
        enabled: true,
      },
    ],
  ],
]);
const operations = new Map<string, PluginOperationV3>();
const lifecycleListeners = new Set<(hint: PluginLifecycleHint) => void>();
const operationListeners = new Set<(operation: PluginOperationV3) => void>();
// This module is selected only by the explicit NEXT_PUBLIC_E2E build alias.
// It models Host replies, never native credentials, signed installation or MCP.
const commands: { command: string; packageId: string }[] = [];
const busy = new Set<string>();
let verificationState: PluginConnectionStateV1 = "softwareUnavailable";
if (typeof window !== "undefined") {
  Object.assign(window, {
    __pluginE2E: {
      commands,
      setBusy(id: string, value: boolean) {
        if (value) busy.add(id);
        else busy.delete(id);
      },
      setVerificationState(state: PluginConnectionStateV1) {
        verificationState = state;
      },
      patch,
      view(id: string) {
        return structuredClone(get(id));
      },
      emitOperation(operation: PluginOperationV3) {
        operationListeners.forEach((listener) =>
          listener(structuredClone(operation)),
        );
      },
      operation(id: string) {
        return structuredClone(operations.get(id));
      },
    },
  });
}
function fail(category: string): never {
  throw Object.freeze({ category });
}
function get(id: string): PluginViewV2 {
  return plugins.get(id) ?? fail("invalidContract");
}
function patch(id: string, update: Partial<PluginViewV2>) {
  const current = get(id);
  const next = { ...current, ...update, revision: current.revision + 1 };
  plugins.set(id, next);
  lifecycleListeners.forEach((listener) =>
    listener({ packageId: id, revision: next.revision }),
  );
  return structuredClone(next);
}
function check(r: { packageId: string; expectedRevision: number }) {
  if (get(r.packageId).revision !== r.expectedRevision)
    fail("revisionConflict");
}
function configuration(id: string): PluginConfigurationV1 {
  const p = get(id);
  const secretProperties =
    id === "dlubal-rfem"
      ? {
          "dlubal-api-key": {
            type: "string",
            title: "Dlubal API Key",
            format: "password",
            writeOnly: true,
            minLength: 1,
            maxLength: 4096,
            description:
              "[Dlubal API Key 获取指南](https://apidocs.dlubal.com/access_control.html)",
          },
        }
      : {};
  const current = configurations.get(id) ?? {
    packageId: id,
    schemaVersion: 1,
    configurationSchema: {
      type: "object",
      additionalProperties: false,
      properties: secretProperties,
      ...(id === "dlubal-rfem"
        ? {
            title: "Dlubal RFEM",
            description:
              "RFEM 插件已安装。使用建模、计算和结果读取功能前，需要配置 Dlubal API Key。",
            required: ["dlubal-api-key"],
          }
        : {}),
    },
    ordinarySchema: { type: "object", additionalProperties: false },
    effectiveResourceRevision: 0,
    pendingApply: false,
    values: {},
  };
  return {
    ...current,
    revision: p.revision,
    secretSlots: p.connectionSettings.secretSlots,
  };
}
function begin(
  r: { packageId: string; requestId: string; expectedRevision: number },
  kind: PluginOperationV3["kind"],
): PluginOperationV3 {
  check(r);
  commands.push({ command: kind, packageId: r.packageId });
  if (kind !== "install" && busy.has(r.packageId)) fail("pluginBusy");
  const now = Date.now();
  const op: PluginOperationV3 = {
    schemaVersion: 3,
    operationId: r.requestId,
    packageId: r.packageId,
    kind,
    state: "queued",
    stage: "queued",
    revision: 1,
    bytesCompleted: null,
    bytesTotal: null,
    canCancel: true,
    cancelRequested: false,
    startedAtMs: now,
    updatedAtMs: now,
    error: null,
  };
  operations.set(op.operationId, op);
  patch(r.packageId, { operationId: op.operationId });
  operationListeners.forEach((listener) => listener(op));
  setTimeout(() => {
    const current = operations.get(op.operationId)!;
    if (current.state === "cancelled") return;
    const completed: PluginOperationV3 = {
      ...current,
      revision: current.revision + 1,
      state: "succeeded",
      stage: "completed",
      canCancel: false,
      updatedAtMs: Date.now(),
    };
    operations.set(op.operationId, completed);
    patch(r.packageId, {
      installationState:
        kind === "uninstall" || kind === "purge"
          ? "notInstalled"
          : r.packageId === "rhino"
            ? "activationPending"
            : "installed",
      enabled:
        kind === "install"
          ? true
          : kind === "update"
            ? get(r.packageId).enabled
            : false,
      connectionSettings:
        r.packageId === "dlubal-rfem"
          ? {
              state: get(r.packageId).connectionSettings.secretSlots.some(
                (slot) => slot.configured,
              )
                ? "storedUnverified"
                : "missingSecret",
              secretSlots: get(r.packageId).connectionSettings.secretSlots
                .length
                ? get(r.packageId).connectionSettings.secretSlots
                : [
                    {
                      componentId: "provider",
                      fieldId: "dlubal-api-key",
                      configured: false,
                      requiredForEngineering: true,
                      revision: 0,
                      status: "missingSecret",
                    },
                  ],
            }
          : get(r.packageId).connectionSettings,
      engineeringReady: false,
      mcpReady: false,
    });
    operationListeners.forEach((listener) => listener(completed));
  }, 1000);
  return structuredClone(op);
}
export function createPluginHostClient(): PluginHostClient {
  return {
    async readAsset(request) {
      const ui = get(request.packageId).presentation.interface;
      if (!ui || ui.presentationDigest !== request.presentationDigest)
        fail("revisionConflict");
      if (
        !Object.values(ui.assets).some(
          (asset) => asset.assetId === request.assetId,
        )
      )
        fail("invalidContract");
      return {
        ...request,
        dataUri:
          "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAAZElEQVR4nO3PMQ0AIADAMNShBIn4AxEcDcmO/d2Ya5+fGxrQgAY0oAENaEADGtCABjSgAQ1oQAMa0IAGNKABDWhAAxrQgAY0oAENaEADGtCABjSgAQ1oQAMa0IAGNKABDWjAaxcADEY8UUhrOwAAAABJRU5ErkJggg==",
      };
    },
    async openLink() {
      throw { category: "invalidContract" };
    },
    async list() {
      return [...plugins.values()].map((p) => structuredClone(p));
    },
    async refreshMarketplace() {
      return [...plugins.values()].map((p) => structuredClone(p));
    },
    async get(id) {
      return structuredClone(get(id));
    },
    async install(r) {
      return begin(r, "install");
    },
    async update(r) {
      return begin(r, "update");
    },
    async uninstall(r) {
      return begin(r, "uninstall");
    },
    async purge(r) {
      return begin(r, "purge");
    },
    async setEnabled(r) {
      check(r);
      return patch(r.packageId, { enabled: r.enabled });
    },
    async setSkillEnabled(request) {
      check(request);
      const skill = fixtureSkills
        .get(request.packageId)
        ?.find((item) => item.skillId === request.skillId);
      if (!skill) return fail("invalidContract");
      skill.enabled = request.enabled;
      return patch(request.packageId, {});
    },
    async listSkills(packageId) {
      return {
        packageId,
        revision: get(packageId).revision,
        skills: structuredClone(fixtureSkills.get(packageId) ?? []),
      };
    },
    async readSkill(request) {
      check(request);
      if (
        !fixtureSkills
          .get(request.packageId)
          ?.some((item) => item.skillId === request.skillId)
      )
        return fail("invalidContract");
      return {
        packageId: request.packageId,
        skillId: request.skillId,
        revision: request.expectedRevision,
        markdown: `# ${request.skillId}\n\nSynthetic browser fixture.`,
      };
    },
    async getConfiguration(id) {
      return structuredClone(configuration(id));
    },
    async setConfiguration(r) {
      check(r);
      const current = configuration(r.packageId);
      configurations.set(r.packageId, {
        ...current,
        revision: current.revision + 1,
        values: structuredClone(r.values),
        pendingApply: true,
      });
      return patch(r.packageId, {});
    },
    async setSecret(r) {
      check(r);
      commands.push({ command: "setSecret", packageId: r.packageId });
      if (busy.has(r.packageId)) fail("pluginBusy");
      const current = get(r.packageId);
      const slots = current.connectionSettings.secretSlots.filter(
        (s) => s.fieldId !== r.fieldId,
      );
      return patch(r.packageId, {
        connectionSettings: {
          state: "storedUnverified",
          secretSlots: [
            ...slots,
            {
              componentId: "provider",
              fieldId: r.fieldId,
              configured: true,
              requiredForEngineering: true,
              revision: current.revision + 1,
              status: "storedUnverified",
            },
          ],
        },
        engineeringReady: false,
      });
    },
    async deleteSecret(r) {
      check(r);
      commands.push({ command: "deleteSecret", packageId: r.packageId });
      if (busy.has(r.packageId)) fail("pluginBusy");
      const current = get(r.packageId);
      return patch(r.packageId, {
        connectionSettings: {
          state: "missingSecret",
          secretSlots: current.connectionSettings.secretSlots.map((s) =>
            s.fieldId === r.fieldId
              ? { ...s, configured: false, status: "missingSecret" }
              : s,
          ),
        },
        engineeringReady: false,
      });
    },
    async verifyConnection(r) {
      check(r);
      commands.push({ command: "verifyConnection", packageId: r.packageId });
      if (
        get(r.packageId).connectionSettings.secretSlots.some(
          (slot) => slot.requiredForEngineering && !slot.configured,
        )
      )
        fail("missingSecret");
      return patch(r.packageId, {
        engineeringReady: false,
        connectionSettings: {
          ...get(r.packageId).connectionSettings,
          state: verificationState,
        },
      });
    },
    async retry(r) {
      check(r);
      return patch(r.packageId, {});
    },
    async reconnect(r) {
      check(r);
      commands.push({ command: "reconnect", packageId: r.packageId });
      const current = get(r.packageId);
      if (!current.enabled) fail("unsupportedOperation");
      if (
        current.connectionSettings.secretSlots.some(
          (slot) => slot.requiredForEngineering && !slot.configured,
        )
      )
        fail("missingSecret");
      if (r.packageId === "rhino") return patch(r.packageId, {});
      return patch(r.packageId, {
        engineeringReady: false,
        connectionSettings: {
          ...current.connectionSettings,
          state: verificationState,
        },
      });
    },
    async getOperation(id) {
      return structuredClone(operations.get(id) ?? fail("invalidContract"));
    },
    async cancelOperation(id) {
      const current = operations.get(id) ?? fail("invalidContract");
      if (!current.canCancel) fail("unsupportedOperation");
      const next: PluginOperationV3 = {
        ...current,
        revision: current.revision + 1,
        state: "cancelled",
        cancelRequested: true,
        canCancel: false,
      };
      operations.set(id, next);
      operationListeners.forEach((listener) => listener(next));
      return structuredClone(next);
    },
    async subscribe(listener) {
      lifecycleListeners.add(listener);
      return () => {
        lifecycleListeners.delete(listener);
      };
    },
    async subscribeOperations(listener) {
      operationListeners.add(listener);
      return () => {
        operationListeners.delete(listener);
      };
    },
  };
}
