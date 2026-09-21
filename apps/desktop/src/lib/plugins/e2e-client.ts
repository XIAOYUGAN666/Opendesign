import { browserPluginCatalog } from "./browser-fixture";
import type { PluginHostClient, PluginPackageId } from "./client";
import type {
  ConnectorRequest,
  InstallRequest,
  PluginOperationV1,
  PluginViewV1,
  RetryPluginRequestV1,
  SecretRequest,
  StopRequest,
  UninstallRequest,
} from "./generated/host-contract";

type RfemDetail = Extract<PluginViewV1["detail"], { kind: "dlubalRfem" }>;
type RhinoDetail = Extract<PluginViewV1["detail"], { kind: "rhino" }>;

export const pluginFixtureLabel =
  "RHINO_E2E_FIXTURE_ONLY：确定性浏览器夹具不会执行原生安装、凭据、MCP 或 Rhino 操作。";
export const isPluginNativeRuntime = () => true;

const connectorId = `ci_${"e".repeat(32)}`;
const rhinoConnectorId = `ci_${"f".repeat(32)}`;
let revision = 1;
let plugins = new Map<PluginPackageId, PluginViewV1>(
  browserPluginCatalog.map((plugin) => [
    plugin.packageId as PluginPackageId,
    plugin,
  ]),
);

const initialRfem = browserPluginCatalog.find(
  (plugin) => plugin.packageId === "dlubal-rfem",
)!;
plugins.set("dlubal-rfem", {
  ...initialRfem,
  detail: {
    ...(initialRfem.detail as RfemDetail),
    softwareState: "compatible",
    detectedSoftware: {
      identities: [
        {
          architecture: "x86_64",
          compatibility: "compatible",
          displayName: "Dlubal RFEM 6 (deterministic fixture)",
          exactBuild: "6.14.0013.249",
          product: "RFEM",
          safeIdentity: "si_eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
        },
      ],
    },
  },
});

function failure(category: string): never {
  throw Object.freeze({ category });
}

function requirePlugin(packageId: string): PluginViewV1 {
  if (packageId !== "dlubal-rfem" && packageId !== "rhino") {
    return failure("invalidContract");
  }
  const plugin = plugins.get(packageId);
  if (!plugin) return failure("invalidContract");
  return plugin;
}

function snapshot(plugin: PluginViewV1): PluginViewV1 {
  return { ...plugin, detail: { ...plugin.detail } };
}

function update(
  packageId: PluginPackageId,
  transform: (plugin: PluginViewV1) => PluginViewV1,
): PluginViewV1 {
  const target = requirePlugin(packageId);
  revision += 1;
  const next = new Map<PluginPackageId, PluginViewV1>();
  for (const [key, plugin] of plugins) {
    next.set(
      key,
      key === packageId
        ? { ...transform(target), revision }
        : { ...plugin, revision },
    );
  }
  plugins = next;
  return requirePlugin(packageId);
}

function applyRhinoFixtureEvent(
  event: "bridge-registered" | "disconnected" | "repair-required",
) {
  update("rhino", (plugin) => {
    if (plugin.detail.kind !== "rhino") failure("invalidContract");
    if (event === "bridge-registered") {
      return {
        ...plugin,
        connectorInstanceId: rhinoConnectorId,
        generation: 7,
        error: null,
        detail: {
          ...plugin.detail,
          installationState: "installed",
          connectionState: "connected",
          providerState: "running",
          attachmentState: "attached",
          nativePackageVersion: "0.1.0",
          activationRequired: false,
          ready: true,
        },
      };
    }
    if (event === "disconnected") {
      return {
        ...plugin,
        generation: null,
        error: null,
        detail: {
          ...plugin.detail,
          installationState: "installed",
          connectionState: "waitingForRhino",
          providerState: "stopped",
          attachmentState: "detached",
          activationRequired: false,
          ready: false,
        },
      };
    }
    return {
      ...plugin,
      generation: null,
      error: "tampered",
      detail: {
        ...plugin.detail,
        installationState: "repairRequired",
        connectionState: "error",
        providerState: "stopped",
        attachmentState: "error",
        activationRequired: false,
        ready: false,
      },
    };
  });
}

if (typeof window !== "undefined") {
  window.addEventListener("rhino-e2e:bridge-registered", () =>
    applyRhinoFixtureEvent("bridge-registered"),
  );
  window.addEventListener("rhino-e2e:disconnected", () =>
    applyRhinoFixtureEvent("disconnected"),
  );
  window.addEventListener("rhino-e2e:repair-required", () =>
    applyRhinoFixtureEvent("repair-required"),
  );
}

function expectRevision(plugin: PluginViewV1, expected: number) {
  if (expected !== plugin.revision) failure("revisionConflict");
}

function completed(operationId: string): PluginOperationV1 {
  return { schemaVersion: 1, operationId, state: "completed", error: null };
}

export function createPluginHostClient(): PluginHostClient {
  return {
    async list() {
      return [...plugins.values()].map(snapshot);
    },
    async get(packageId) {
      return snapshot(requirePlugin(packageId));
    },
    async install(request: InstallRequest) {
      const current = requirePlugin(request.packageId);
      expectRevision(current, request.expectedRevision);
      if (request.packageId === "rhino") {
        update("rhino", (plugin) => ({
          ...plugin,
          connectorInstanceId: rhinoConnectorId,
          operationId: request.requestId,
          detail: {
            ...(plugin.detail as RhinoDetail),
            installationState: "activationPending",
            activationRequired: true,
            connectionState: "waitingForRhino",
          },
        }));
        return completed(request.requestId);
      }
      if (!request.softwareIdentity) failure("invalidContract");
      update("dlubal-rfem", (plugin) => ({
        ...plugin,
        connectorInstanceId: connectorId,
        operationId: request.requestId,
        detail: {
          ...(plugin.detail as RfemDetail),
          installationState: "installed",
        },
      }));
      return completed(request.requestId);
    },
    async setSecret(request: SecretRequest) {
      const current = requirePlugin("dlubal-rfem");
      expectRevision(current, request.expectedRevision);
      if (request.connectorInstanceId !== current.connectorInstanceId) {
        failure("invalidContract");
      }
      if (!request.value) failure("invalidContract");
      return snapshot(
        update("dlubal-rfem", (plugin) => ({
          ...plugin,
          detail: {
            ...(plugin.detail as RfemDetail),
            credentialConfigured: true,
            secretRevision:
              ((plugin.detail as RfemDetail).secretRevision ?? 0) + 1,
          },
        })),
      );
    },
    async deleteSecret(request: ConnectorRequest) {
      const current = requirePlugin("dlubal-rfem");
      expectRevision(current, request.expectedRevision);
      if (request.connectorInstanceId !== current.connectorInstanceId) {
        failure("invalidContract");
      }
      return snapshot(
        update("dlubal-rfem", (plugin) => ({
          ...plugin,
          detail: {
            ...(plugin.detail as RfemDetail),
            credentialConfigured: false,
          },
        })),
      );
    },
    async start(request: ConnectorRequest) {
      const current = requirePlugin("dlubal-rfem");
      expectRevision(current, request.expectedRevision);
      const detail = current.detail as RfemDetail;
      if (request.connectorInstanceId !== current.connectorInstanceId) {
        failure("invalidContract");
      }
      if (!detail.credentialConfigured) failure("missingSecret");
      return snapshot(
        update("dlubal-rfem", (plugin) => ({
          ...plugin,
          detail: {
            ...(plugin.detail as RfemDetail),
            processState: "running",
            attachmentState: "attached",
          },
        })),
      );
    },
    async stop(request: StopRequest) {
      const current = requirePlugin("dlubal-rfem");
      expectRevision(current, request.expectedRevision);
      if (request.connectorInstanceId !== current.connectorInstanceId) {
        failure("invalidContract");
      }
      return snapshot(
        update("dlubal-rfem", (plugin) => ({
          ...plugin,
          detail: {
            ...(plugin.detail as RfemDetail),
            processState: "stopped",
            attachmentState: "detached",
          },
        })),
      );
    },
    async reassignPort(request: ConnectorRequest) {
      const current = requirePlugin("dlubal-rfem");
      expectRevision(current, request.expectedRevision);
      if (request.connectorInstanceId !== current.connectorInstanceId) {
        failure("invalidContract");
      }
      return snapshot(update("dlubal-rfem", (plugin) => plugin));
    },
    async uninstall(request: UninstallRequest) {
      const current = requirePlugin(
        request.connectorInstanceId === connectorId ? "dlubal-rfem" : "rhino",
      );
      expectRevision(current, request.expectedRevision);
      if (current.connectorInstanceId !== request.connectorInstanceId) {
        failure("invalidContract");
      }
      const packageId = current.packageId as PluginPackageId;
      if (packageId === "rhino") {
        return snapshot(
          update("rhino", (plugin) => ({
            ...plugin,
            connectorInstanceId: null,
            generation: null,
            error: null,
            detail: {
              ...(plugin.detail as RhinoDetail),
              installationState: "notInstalled",
              connectionState: "waitingForRhino",
              providerState: "stopped",
              attachmentState: "detached",
              activationRequired: false,
              ready: false,
            },
          })),
        );
      }
      return snapshot(
        update("dlubal-rfem", (plugin) => ({
          ...plugin,
          ...(request.deleteConfiguration
            ? { connectorInstanceId: null, generation: null }
            : {}),
          detail: {
            ...(plugin.detail as RfemDetail),
            installationState: "notInstalled",
            processState: "stopped",
            attachmentState: "detached",
            ...(request.deleteConfiguration
              ? { credentialConfigured: false }
              : {}),
          },
        })),
      );
    },
    async refresh(packageId) {
      return snapshot(requirePlugin(packageId));
    },
    async retry(request: RetryPluginRequestV1) {
      const current = requirePlugin(request.packageId);
      expectRevision(current, request.expectedRevision);
      if (request.packageId === "rhino") {
        update("rhino", (plugin) => {
          const detail = plugin.detail as RhinoDetail;
          return {
            ...plugin,
            operationId: request.requestId,
            error: null,
            detail: {
              ...detail,
              installationState:
                detail.installationState === "repairRequired"
                  ? "installed"
                  : detail.installationState,
              connectionState: "waitingForRhino",
              providerState: "stopped",
              attachmentState: "detached",
              activationRequired: false,
              ready: false,
            },
          };
        });
      } else {
        update("dlubal-rfem", (plugin) => ({
          ...plugin,
          operationId: request.requestId,
        }));
      }
      return completed(request.requestId);
    },
    async subscribe() {
      return () => undefined;
    },
  };
}
