import { browserPluginCatalog } from "./browser-fixture";
import type { PluginClient, PluginLifecycleHint } from "./client";
import type { ServerSettings } from "./management-client";
import type {
  PluginConfigurationV1,
  PluginOperationV3,
  PluginViewV3,
  SoftwareConnectionStateV1,
} from "./view-types";
export const pluginFixtureLabel =
  "PLUGIN_E2E_FIXTURE_ONLY：确定性浏览器夹具不会执行原生安装、凭据、MCP 或工程软件操作。";
export const isPluginNativeRuntime = () => true;
const plugins = new Map<string, PluginViewV3>(
  browserPluginCatalog.map((p) => [
    p.packageId,
    {
      ...structuredClone(p),
      description:
        p.packageId === "dlubal-rfem"
          ? "RFEM 6 structural modeling, calculation and results tools."
          : "Rhino 8 geometry and Grasshopper tools.",
      presentation: {
        ...p.presentation,
        category: "Engineering Design",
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
const serverApprovals = new Map<
  string,
  Pick<ServerSettings, "approval" | "toolApprovals">
>();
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
let connectionState: SoftwareConnectionStateV1 = "disconnected";
let skillReadDelayMs = 0;
if (typeof window !== "undefined") {
  Object.assign(window, {
    __pluginE2E: {
      commands,
      delaySkillReads(milliseconds: number) {
        skillReadDelayMs = milliseconds;
      },
      setBusy(id: string, value: boolean) {
        if (value) busy.add(id);
        else busy.delete(id);
      },
      setConnectionState(state: SoftwareConnectionStateV1) {
        connectionState = state;
      },
      patch,
      view(id: string) {
        return structuredClone(get(id));
      },
      skillEnabled(packageId: string, skillId: string) {
        return fixtureSkills
          .get(packageId)
          ?.find((skill) => skill.skillId === skillId)?.enabled;
      },
      failOperation(id: string) {
        const current = operations.get(id) ?? fail("invalidContract");
        const next: PluginOperationV3 = {
          ...current,
          revision: current.revision + 1,
          state: "failed",
          canCancel: false,
          error: "downloadFailed",
          updatedAtMs: Date.now(),
        };
        operations.set(id, next);
        operationListeners.forEach((listener) =>
          listener(structuredClone(next)),
        );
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
function get(id: string): PluginViewV3 {
  return plugins.get(id) ?? fail("invalidContract");
}
function patch(id: string, update: Partial<PluginViewV3>) {
  const current = get(id);
  const next = { ...current, ...update, revision: current.revision + 1 };
  plugins.set(id, next);
  lifecycleListeners.forEach((listener) =>
    listener({ packageId: id, revision: next.revision }),
  );
  return structuredClone(next);
}
function resetSoftwareConnection(view: PluginViewV3) {
  return view.softwareConnection
    ? {
        ...view.softwareConnection,
        state: "disconnected" as const,
        reason: "none" as const,
        retryDisposition: "none" as const,
        lastCheckedAt: null,
        lastVerifiedAt: null,
      }
    : null;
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
    secretSlots: p.secretSlots,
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
    if (current.state !== "queued" && current.state !== "running") return;
    const completed: PluginOperationV3 = {
      ...current,
      revision: current.revision + 1,
      state: "succeeded",
      stage: "completed",
      canCancel: false,
      updatedAtMs: Date.now(),
    };
    operations.set(op.operationId, completed);
    const installedPlugin = get(r.packageId);
    const secretSlots =
      r.packageId === "dlubal-rfem" && installedPlugin.secretSlots.length === 0
        ? [
            {
              componentId: "connector",
              fieldId: "dlubal-api-key",
              configured: false,
              requiredForEngineering: true,
              revision: 0,
            },
          ]
        : installedPlugin.secretSlots;
    const softwareConnection = installedPlugin.softwareConnection;
    const connectionAfterInstall =
      r.packageId === "dlubal-rfem" &&
      secretSlots.every((slot) => !slot.configured) &&
      softwareConnection
        ? {
            ...softwareConnection,
            reason: "credentialMissing" as const,
            retryDisposition: "userAction" as const,
          }
        : softwareConnection;
    patch(r.packageId, {
      installationState:
        kind === "uninstall" || kind === "purge"
          ? "notInstalled"
          : r.packageId === "rhino"
            ? "activationPending"
            : "installed",
      enabled:
        kind === "install"
          ? false
          : kind === "update"
            ? get(r.packageId).enabled
            : false,
      secretSlots,
      softwareConnection: connectionAfterInstall,
      engineeringReady: false,
      mcpReady: false,
    });
    operationListeners.forEach((listener) => listener(completed));
  }, 1000);
  return structuredClone(op);
}
export function createPluginClient(): PluginClient {
  return {
    async serverSettings(id) {
      const plugin = get(id);
      return (plugin.servers ?? []).map((server) => {
        const toolsDiscovered = plugin.enabled && server.enabled;
        return {
          ...server,
          displayName: plugin.displayName,
          ...(serverApprovals.get(JSON.stringify([id, server.id])) ?? {
            approval: "auto",
            toolApprovals: {},
          }),
          oauth: false,
          authorization: null,
          toolsDiscovered,
          tools: [
            {
              id: "inspect",
              readOnly: true,
              description: "",
              enabled: true,
            },
            ...(toolsDiscovered
              ? [
                  {
                    id: "modify",
                    readOnly: false,
                    description: "",
                    enabled: true,
                  },
                ]
              : []),
          ],
        };
      });
    },
    async saveServerSetting(id, target, value) {
      const plugin = get(id);
      if (typeof value === "string" && target.at(-1) === "approval") {
        const key = JSON.stringify([id, target[2]]);
        const current = serverApprovals.get(key) ?? {
          approval: "auto" as const,
          toolApprovals: {},
        };
        serverApprovals.set(
          key,
          target[0] === "server"
            ? { approval: value, toolApprovals: {} }
            : {
                ...current,
                toolApprovals: { ...current.toolApprovals, [target[3]]: value },
              },
        );
        patch(id, { revision: plugin.revision + 1 });
        return;
      }
      if (
        target.length !== 3 ||
        target[0] !== "server" ||
        typeof value !== "boolean"
      )
        return;
      patch(id, {
        revision: plugin.revision + 1,
        servers: plugin.servers?.map((server) =>
          server.id === target[2] ? { ...server, enabled: value } : server,
        ),
      });
    },
    async authorizeServer() {
      return;
    },
    async startVersion(id) {
      return begin(
        {
          packageId: id,
          expectedRevision: get(id).revision,
          requestId: crypto.randomUUID(),
        },
        "update",
      );
    },
    versions() {
      return [];
    },
    setupResult() {
      return undefined;
    },
    async selectSetupOption() {
      throw { category: "operationUnavailable" };
    },
    async previewUninstall() {
      return { previewId: "fixture-preview", components: [] };
    },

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
      const { packageId, revision } = patch(r.packageId, {
        enabled: r.enabled,
      });
      return { packageId, revision, enabled: r.enabled };
    },
    async setSkillEnabled(request) {
      check(request);
      const skill = fixtureSkills
        .get(request.packageId)
        ?.find((item) => item.skillId === request.skillId);
      if (!skill) return fail("invalidContract");
      skill.enabled = request.enabled;
      const { packageId, revision } = patch(request.packageId, {});
      return { packageId, revision, enabled: request.enabled };
    },
    async listSkills(packageId) {
      commands.push({ command: "listSkills", packageId });
      if (
        packageId === "rhino" &&
        typeof sessionStorage !== "undefined" &&
        sessionStorage.getItem("composer-menu-e2e-overflow") === "1" &&
        !fixtureSkills
          .get(packageId)
          ?.some(({ skillId }) => skillId === "fixture-first")
      ) {
        fixtureSkills.set(
          packageId,
          Array.from({ length: 8 }, (_, index) => ({
            skillId: index === 0 ? "fixture-first" : `fixture-${index}`,
            description:
              index === 0
                ? "Fixture First"
                : index === 2
                  ? "A long skill title used to verify that the menu scrolls the full title on hover"
                  : `Fixture ${index}`,
            enabled: true,
          })),
        );
      }
      return {
        packageId,
        revision: get(packageId).revision,
        skills: structuredClone(fixtureSkills.get(packageId) ?? []),
      };
    },
    async readSkill(request) {
      if (skillReadDelayMs > 0)
        await new Promise((resolve) => setTimeout(resolve, skillReadDelayMs));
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
      const slots = current.secretSlots.filter((s) => s.fieldId !== r.fieldId);
      return patch(r.packageId, {
        secretSlots: [
          ...slots,
          {
            componentId: "connector",
            fieldId: r.fieldId,
            configured: true,
            requiredForEngineering: true,
            revision: current.revision + 1,
          },
        ],
        engineeringReady: false,
        softwareConnection: resetSoftwareConnection(current),
      });
    },
    async deleteSecret(r) {
      check(r);
      commands.push({ command: "deleteSecret", packageId: r.packageId });
      if (busy.has(r.packageId)) fail("pluginBusy");
      const current = get(r.packageId);
      return patch(r.packageId, {
        secretSlots: current.secretSlots.map((s) =>
          s.fieldId === r.fieldId ? { ...s, configured: false } : s,
        ),
        engineeringReady: false,
        softwareConnection: resetSoftwareConnection(current),
      });
    },
    async retry(r) {
      check(r);
      return patch(r.packageId, {});
    },
    async connect(r) {
      check(r);
      commands.push({ command: "connect", packageId: r.packageId });
      const current = get(r.packageId);
      const reason = {
        connected: "none",
        connecting: "none",
        disconnected: "softwareNotRunning",
        unconfirmed: "unknown",
      }[connectionState] as NonNullable<
        PluginViewV3["softwareConnection"]
      >["reason"];
      return patch(r.packageId, {
        softwareConnection: {
          state: connectionState,
          reason,
          retryDisposition:
            connectionState === "disconnected" ? "userAction" : "automatic",
          lastCheckedAt: Math.floor(Date.now() / 1000),
          lastVerifiedAt:
            connectionState === "connected"
              ? Math.floor(Date.now() / 1000)
              : (current.softwareConnection?.lastVerifiedAt ?? null),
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
