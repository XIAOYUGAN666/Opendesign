import { invoke, isTauri } from "@tauri-apps/api/core";
import { listen, type UnlistenFn } from "@tauri-apps/api/event";
import Ajv2020 from "ajv/dist/2020";

import hostSchema from "./generated/host-contract.schema.json";
import type {
  ConnectorRequest,
  InstallRequest,
  PluginOperationV1,
  PluginViewV1,
  SecretRequest,
  StopRequest,
} from "./generated/host-contract";
import {
  browserPluginCatalog,
  createE2EPluginFixture,
} from "./browser-fixture";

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
const isPlugin = ajv.compile<PluginViewV1>({
  $ref: "host-contract#/$defs/PluginViewV1",
});
const isOperation = ajv.compile<PluginOperationV1>({
  $ref: "host-contract#/$defs/PluginOperationV1",
});

export type PluginClientError = { readonly category: string };
export type PluginLifecycleHint = {
  readonly connectorInstanceId?: string;
  readonly generation?: number;
  readonly revision: number;
  readonly operationId?: string;
};

export type PluginHostClient = {
  list(): Promise<readonly PluginViewV1[]>;
  get(packageId: string): Promise<PluginViewV1>;
  install(request: InstallRequest): Promise<PluginOperationV1>;
  setSecret(request: SecretRequest): Promise<PluginViewV1>;
  deleteSecret(request: ConnectorRequest): Promise<PluginViewV1>;
  start(request: ConnectorRequest): Promise<PluginViewV1>;
  stop(request: StopRequest): Promise<PluginViewV1>;
  reassignPort(request: ConnectorRequest): Promise<PluginViewV1>;
  subscribe(listener: (hint: PluginLifecycleHint) => void): Promise<UnlistenFn>;
};

type ClientOptions = {
  readonly invokeImpl?: typeof invoke;
  readonly listenImpl?: typeof listen;
  readonly isTauriRuntime?: () => boolean;
  readonly e2eEnabled?: boolean;
};

function error(category: string): PluginClientError {
  return Object.freeze({ category });
}

function parsePlugin(value: unknown): PluginViewV1 {
  if (!isPlugin(value)) throw error("contractViolation");
  return value;
}

function parseOperation(value: unknown): PluginOperationV1 {
  if (!isOperation(value)) throw error("contractViolation");
  return value;
}

function parseHint(value: unknown): PluginLifecycleHint {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw error("contractViolation");
  }
  const hint = value as Record<string, unknown>;
  if (!Number.isSafeInteger(hint.revision) || Number(hint.revision) <= 0) {
    throw error("contractViolation");
  }
  return {
    revision: Number(hint.revision),
    ...(typeof hint.connectorInstanceId === "string"
      ? { connectorInstanceId: hint.connectorInstanceId }
      : {}),
    ...(Number.isSafeInteger(hint.generation)
      ? { generation: Number(hint.generation) }
      : {}),
    ...(typeof hint.operationId === "string"
      ? { operationId: hint.operationId }
      : {}),
  };
}

function requestId() {
  return globalThis.crypto.randomUUID();
}

function createE2EClient(): PluginHostClient {
  let plugin = createE2EPluginFixture();
  const update = (changes: Partial<PluginViewV1>) => {
    plugin = { ...plugin, ...changes, revision: plugin.revision + 1 };
    return plugin;
  };
  const expectRevision = (revision: number) => {
    if (revision !== plugin.revision) throw error("revisionConflict");
  };
  return {
    async list() {
      return [plugin];
    },
    async get(packageId) {
      if (packageId !== plugin.packageId) throw error("invalidContract");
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
      if (request.value.length === 0) throw error("invalidContract");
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
      if (!plugin.credentialConfigured) throw error("missingSecret");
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
    async subscribe() {
      return () => undefined;
    },
  };
}

export function createPluginHostClient({
  invokeImpl = invoke,
  listenImpl = listen,
  isTauriRuntime = isTauri,
  e2eEnabled = process.env.NEXT_PUBLIC_E2E === "1",
}: ClientOptions = {}): PluginHostClient {
  if (!isTauriRuntime()) {
    if (e2eEnabled) return createE2EClient();
    return {
      async list() {
        return browserPluginCatalog;
      },
      async get(packageId) {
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
      async subscribe() {
        return () => undefined;
      },
    };
  }

  const call = async <T>(command: string, args: Record<string, unknown>) => {
    try {
      return await invokeImpl<T>(command, args);
    } catch (caught) {
      throw error(typeof caught === "string" ? caught : "hostUnavailable");
    }
  };
  return {
    async list() {
      const value = await call<unknown[]>("list_plugins", {});
      if (!Array.isArray(value)) throw error("contractViolation");
      return value.map(parsePlugin);
    },
    async get(packageId) {
      return parsePlugin(await call("get_plugin", { packageId }));
    },
    async install(request) {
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
    async subscribe(listener) {
      return listenImpl<unknown>("plugin-lifecycle", (event) => {
        try {
          listener(parseHint(event.payload));
        } catch {
          // A malformed refresh hint cannot change authoritative state.
        }
      });
    },
  };
}

export const newRequestId = requestId;
export const isPluginNativeRuntime = () =>
  isTauri() || process.env.NEXT_PUBLIC_E2E === "1";
