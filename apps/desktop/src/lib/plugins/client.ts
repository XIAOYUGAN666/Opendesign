import { invoke, isTauri } from "@tauri-apps/api/core";
import { listen, type UnlistenFn } from "@tauri-apps/api/event";
import Ajv2020 from "ajv/dist/2020";

import hostSchema from "./generated/host-contract.schema.json";
import type {
  ConnectorRequest,
  InstallRequest,
  PluginError,
  PluginLifecycleHintV1,
  PluginOperationV2,
  PluginViewV1,
  RefreshPluginRequestV1,
  RetryPluginRequestV1,
  SecretRequest,
  StopRequest,
  UninstallRequest,
} from "./generated/host-contract";
import { browserPluginCatalog } from "./browser-fixture";

const ajv = new Ajv2020({ allErrors: false, strict: true });
ajv.addFormat("uuid", {
  type: "string",
  validate: (value: string) =>
    /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu.test(
      value,
    ),
});
ajv.addFormat("uint32", {
  type: "number",
  validate: (value: number) => Number.isSafeInteger(value) && value >= 0,
});
ajv.addFormat("uint64", {
  type: "number",
  validate: (value: number) => Number.isSafeInteger(value) && value >= 0,
});
ajv.addSchema(hostSchema, "host-contract");

export type PluginPackageId = InstallRequest["packageId"];
export type PluginClientError = { readonly category: string };
export type PluginLifecycleHint = {
  readonly packageId: PluginPackageId;
  readonly connectorInstanceId?: string;
  readonly generation?: number;
  readonly revision: number;
  readonly operationId?: string;
};

export type PluginHostClient = {
  list(): Promise<readonly PluginViewV1[]>;
  get(packageId: PluginPackageId): Promise<PluginViewV1>;
  install(request: InstallRequest): Promise<PluginOperationV2>;
  setSecret(request: SecretRequest): Promise<PluginViewV1>;
  deleteSecret(request: ConnectorRequest): Promise<PluginViewV1>;
  start(request: ConnectorRequest): Promise<PluginViewV1>;
  stop(request: StopRequest): Promise<PluginViewV1>;
  reassignPort(request: ConnectorRequest): Promise<PluginViewV1>;
  uninstall(request: UninstallRequest): Promise<PluginViewV1>;
  refresh(packageId: PluginPackageId): Promise<PluginViewV1>;
  retry(request: RetryPluginRequestV1): Promise<PluginViewV1>;
  getOperation(operationId: string): Promise<PluginOperationV2>;
  cancelOperation(operationId: string): Promise<PluginOperationV2>;
  subscribe(listener: (hint: PluginLifecycleHint) => void): Promise<UnlistenFn>;
  subscribeOperations(
    listener: (operation: PluginOperationV2) => void,
  ): Promise<UnlistenFn>;
};

type ClientOptions = {
  readonly invokeImpl?: typeof invoke;
  readonly listenImpl?: typeof listen;
  readonly isTauriRuntime?: () => boolean;
};

type HostCommand =
  | "list_plugins"
  | "get_plugin"
  | "install_plugin"
  | "set_plugin_secret"
  | "delete_plugin_secret"
  | "start_plugin"
  | "stop_plugin"
  | "reassign_plugin_port"
  | "uninstall_plugin"
  | "refresh_plugin"
  | "retry_plugin"
  | "get_plugin_operation"
  | "cancel_plugin_operation";

const isPackageId = (value: unknown): value is PluginPackageId =>
  value === "dlubal-rfem" || value === "rhino";

const isPlugin = ajv.compile<PluginViewV1>({
  $ref: "host-contract#/$defs/PluginViewV1",
});
const isOperation = ajv.compile<PluginOperationV2>({
  $ref: "host-contract#/$defs/PluginOperationV2",
});
const isInstallRequest = ajv.compile<InstallRequest>({
  $ref: "host-contract#/$defs/InstallRequest",
});
const isRefreshRequest = ajv.compile<RefreshPluginRequestV1>({
  $ref: "host-contract#/$defs/RefreshPluginRequestV1",
});
const isRetryRequest = ajv.compile<RetryPluginRequestV1>({
  $ref: "host-contract#/$defs/RetryPluginRequestV1",
});
const isLifecycleHint = ajv.compile<PluginLifecycleHintV1>({
  $ref: "host-contract#/$defs/PluginLifecycleHintV1",
});
const pluginErrorValues = new Set(
  (hostSchema as { $defs: Record<string, { enum?: unknown }> }).$defs
    .PluginError.enum as string[],
);

function error(category: string): PluginClientError {
  return Object.freeze({ category });
}

function parsePlugin(value: unknown): PluginViewV1 {
  if (!isPlugin(value)) throw error("contractViolation");
  if (
    !isPackageId(value.packageId) ||
    (value.packageId === "rhino") !== (value.detail.kind === "rhino") ||
    (value.packageId === "rhino") !==
      (value.presentation.iconKey === "rhino") ||
    !value.presentation.summary.trim() ||
    value.presentation.overview.some((item) => !item.trim()) ||
    value.presentation.links.some((link) => {
      try {
        const url = new URL(link.url);
        return (
          !link.label.trim() ||
          link.url.length > 2048 ||
          url.protocol !== "https:" ||
          !url.hostname ||
          !!url.username ||
          !!url.password
        );
      } catch {
        return true;
      }
    })
  ) {
    throw error("contractViolation");
  }
  return value;
}

function parseOperation(value: unknown): PluginOperationV2 {
  if (!isOperation(value)) throw error("contractViolation");
  return value;
}

function parseHint(value: unknown): PluginLifecycleHint {
  if (!isLifecycleHint(value) || !isPackageId(value.packageId)) {
    throw error("contractViolation");
  }
  return {
    packageId: value.packageId,
    revision: value.revision,
    ...(typeof value.connectorInstanceId === "string"
      ? { connectorInstanceId: value.connectorInstanceId }
      : {}),
    ...(typeof value.generation === "number"
      ? { generation: value.generation }
      : {}),
    ...(typeof value.operationId === "string"
      ? { operationId: value.operationId }
      : {}),
  };
}

function parseHostError(caught: unknown): PluginClientError {
  const candidate =
    typeof caught === "string"
      ? caught
      : typeof caught === "object" && caught !== null && "category" in caught
        ? (caught as { category: unknown }).category
        : undefined;
  if (typeof candidate === "string" && pluginErrorValues.has(candidate)) {
    return error(candidate as PluginError);
  }
  if (typeof candidate === "string") return error("contractViolation");
  return error("hostUnavailable");
}

function requestId() {
  return globalThis.crypto.randomUUID();
}

export function createPluginHostClient({
  invokeImpl = invoke,
  listenImpl = listen,
  isTauriRuntime = isTauri,
}: ClientOptions = {}): PluginHostClient {
  if (!isTauriRuntime()) {
    return {
      async list() {
        return browserPluginCatalog;
      },
      async get(packageId) {
        if (!isPackageId(packageId)) throw error("invalidContract");
        const plugin = browserPluginCatalog.find(
          (item) => item.packageId === packageId,
        );
        if (!plugin) throw error("invalidContract");
        return plugin;
      },
      async install() {
        throw error("nativeUnavailable");
      },
      async setSecret() {
        throw error("nativeUnavailable");
      },
      async deleteSecret() {
        throw error("nativeUnavailable");
      },
      async start() {
        throw error("nativeUnavailable");
      },
      async stop() {
        throw error("nativeUnavailable");
      },
      async reassignPort() {
        throw error("nativeUnavailable");
      },
      async uninstall() {
        throw error("nativeUnavailable");
      },
      async refresh(packageId) {
        if (!isPackageId(packageId)) throw error("invalidContract");
        const plugin = browserPluginCatalog.find(
          (item) => item.packageId === packageId,
        );
        if (!plugin) throw error("invalidContract");
        return plugin;
      },
      async retry() {
        throw error("nativeUnavailable");
      },
      async getOperation() {
        throw error("nativeUnavailable");
      },
      async cancelOperation() {
        throw error("nativeUnavailable");
      },
      async subscribe() {
        return () => undefined;
      },
      async subscribeOperations() {
        return () => undefined;
      },
    };
  }

  const call = async <T>(
    command: HostCommand,
    args: Record<string, unknown>,
  ) => {
    try {
      return await invokeImpl<T>(command, args);
    } catch (caught) {
      throw parseHostError(caught);
    }
  };
  return {
    async list() {
      const value = await call<unknown>("list_plugins", {});
      if (!Array.isArray(value)) throw error("contractViolation");
      return value.map(parsePlugin);
    },
    async get(packageId) {
      if (!isPackageId(packageId)) throw error("invalidContract");
      return parsePlugin(await call("get_plugin", { packageId }));
    },
    async install(request) {
      if (!isInstallRequest(request)) throw error("contractViolation");
      return parseOperation(await call("install_plugin", { request }));
    },
    async setSecret(request) {
      return parsePlugin(await call("set_plugin_secret", { request }));
    },
    async deleteSecret(request) {
      return parsePlugin(await call("delete_plugin_secret", { request }));
    },
    async start(request) {
      return parsePlugin(await call("start_plugin", { request }));
    },
    async stop(request) {
      return parsePlugin(await call("stop_plugin", { request }));
    },
    async reassignPort(request) {
      return parsePlugin(await call("reassign_plugin_port", { request }));
    },
    async uninstall(request) {
      return parsePlugin(await call("uninstall_plugin", { request }));
    },
    async refresh(packageId) {
      const request: RefreshPluginRequestV1 = { packageId };
      if (!isPackageId(packageId) || !isRefreshRequest(request)) {
        throw error("contractViolation");
      }
      return parsePlugin(await call("refresh_plugin", { request }));
    },
    async retry(request) {
      if (!isPackageId(request.packageId) || !isRetryRequest(request)) {
        throw error("contractViolation");
      }
      return parsePlugin(await call("retry_plugin", { request }));
    },
    async getOperation(operationId) {
      if (typeof operationId !== "string" || operationId.length === 0) {
        throw error("invalidContract");
      }
      return parseOperation(
        await call("get_plugin_operation", { operationId }),
      );
    },
    async cancelOperation(operationId) {
      if (typeof operationId !== "string" || operationId.length === 0) {
        throw error("invalidContract");
      }
      return parseOperation(
        await call("cancel_plugin_operation", { operationId }),
      );
    },
    async subscribe(listener) {
      return listenImpl<unknown>("plugin-lifecycle", (event) => {
        try {
          listener(parseHint(event.payload));
        } catch {
          // Invalid hints cannot change authoritative Host state.
        }
      });
    },
    async subscribeOperations(listener) {
      return listenImpl<unknown>("plugin-operation", (event) => {
        try {
          listener(parseOperation(event.payload));
        } catch {
          // Invalid operation events cannot change authoritative Host state.
        }
      });
    },
  };
}

export const newRequestId = requestId;
export const isPluginNativeRuntime = () => isTauri();
export const pluginFixtureLabel: string | null = null;
