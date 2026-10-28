import { invoke, isTauri } from "@tauri-apps/api/core";
import { listen, type UnlistenFn } from "@tauri-apps/api/event";
import Ajv2020 from "ajv/dist/2020";
import hostSchema from "./generated/host-contract.v3.schema.json";
import type {
  PluginViewV2,
  PluginOperationV3,
  PluginConfigurationV1,
  PluginLifecycleHintV2,
  InstallPluginRequestV3,
  SetPluginEnabledRequestV1,
  SetPluginSkillEnabledRequestV1,
  ReadPluginSkillRequestV1,
  PluginSkillsV1,
  PluginSkillPreviewV1,
  SetPluginConfigurationRequestV1,
  SetPluginSecretRequestV1,
  DeletePluginSecretRequestV1,
  VerifyPluginConnectionRequestV1,
  ReconnectPluginRequestV1,
  UpdatePluginRequestV1,
  UninstallPluginRequestV2,
  PurgePluginRequestV1,
  RetryPluginRequestV2,
  ReadPluginAssetRequestV1,
  OpenPluginLinkRequestV1,
  PluginAssetDataV1,
} from "./generated/host-contract.v3";
import { browserPluginCatalog } from "./browser-fixture";

export type PluginPackageId = string;
export type PluginClientError = { readonly category: string };
export type PluginLifecycleHint = PluginLifecycleHintV2;
export interface PluginHostClient {
  readAsset(request: ReadPluginAssetRequestV1): Promise<PluginAssetDataV1>;
  openLink(request: OpenPluginLinkRequestV1): Promise<void>;
  list(): Promise<readonly PluginViewV2[]>;
  refreshMarketplace(): Promise<readonly PluginViewV2[]>;
  get(packageId: string): Promise<PluginViewV2>;
  install(request: InstallPluginRequestV3): Promise<PluginOperationV3>;
  setEnabled(request: SetPluginEnabledRequestV1): Promise<PluginViewV2>;
  setSkillEnabled(
    request: SetPluginSkillEnabledRequestV1,
  ): Promise<PluginViewV2>;
  listSkills(packageId: string): Promise<PluginSkillsV1>;
  readSkill(request: ReadPluginSkillRequestV1): Promise<PluginSkillPreviewV1>;
  getConfiguration(packageId: string): Promise<PluginConfigurationV1>;
  setConfiguration(
    request: SetPluginConfigurationRequestV1,
  ): Promise<PluginViewV2>;
  setSecret(request: SetPluginSecretRequestV1): Promise<PluginViewV2>;
  deleteSecret(request: DeletePluginSecretRequestV1): Promise<PluginViewV2>;
  verifyConnection(
    request: VerifyPluginConnectionRequestV1,
  ): Promise<PluginViewV2>;
  reconnect(request: ReconnectPluginRequestV1): Promise<PluginViewV2>;
  update(request: UpdatePluginRequestV1): Promise<PluginOperationV3>;
  uninstall(request: UninstallPluginRequestV2): Promise<PluginOperationV3>;
  purge(request: PurgePluginRequestV1): Promise<PluginOperationV3>;
  retry(request: RetryPluginRequestV2): Promise<PluginViewV2>;
  getOperation(operationId: string): Promise<PluginOperationV3>;
  cancelOperation(operationId: string): Promise<PluginOperationV3>;
  subscribe(
    listener: (hint: PluginLifecycleHintV2) => void,
  ): Promise<UnlistenFn>;
  subscribeOperations(
    listener: (operation: PluginOperationV3) => void,
  ): Promise<UnlistenFn>;
}
const ajv = new Ajv2020({ strict: true });
for (const format of ["uuid", "password", "uri", "email"])
  ajv.addFormat(format, true);
for (const format of ["uint32", "uint64"])
  ajv.addFormat(format, {
    type: "number",
    validate: (v: number) => Number.isSafeInteger(v) && v >= 0,
  });
ajv.addSchema(hostSchema, "host");
const validators = new Map<string, ReturnType<typeof ajv.compile>>();
const failure = (category: string) => Object.freeze({ category });
function parse<T>(name: string, value: unknown): T {
  let validator = validators.get(name);
  if (!validator) {
    validator = ajv.compile({ $ref: `host#/$defs/${name}` });
    validators.set(name, validator);
  }
  if (!validator(value)) throw failure("contractViolation");
  return value as T;
}
const packageIdValid = (id: string) => /^[a-z0-9][a-z0-9_.-]{0,127}$/u.test(id);
function identity(id: string) {
  if (typeof id !== "string" || !packageIdValid(id))
    throw failure("contractViolation");
}
const categories = new Set(hostSchema.$defs.PluginError.enum);
function safeError(value: unknown) {
  const category =
    typeof value === "string"
      ? value
      : value && typeof value === "object" && "category" in value
        ? value.category
        : undefined;
  return failure(
    typeof category === "string" && categories.has(category as never)
      ? category
      : "hostUnavailable",
  );
}
type Options = {
  invokeImpl?: typeof invoke;
  listenImpl?: typeof listen;
  isTauriRuntime?: () => boolean;
};
export function createPluginHostClient({
  invokeImpl = invoke,
  listenImpl = listen,
  isTauriRuntime = isTauri,
}: Options = {}): PluginHostClient {
  const native = isTauriRuntime();
  const call = async (command: string, args: Record<string, unknown>) => {
    if (!native) throw failure("nativeUnavailable");
    try {
      return await invokeImpl<unknown>(command, args);
    } catch (caught) {
      throw safeError(caught);
    }
  };
  const mutation = async <T>(
    command: string,
    input: string,
    output: string,
    request: { packageId: string },
  ) => {
    parse(input, request);
    identity(request.packageId);
    const result = parse<T & { packageId: string }>(
      output,
      await call(command, { request }),
    );
    if (result.packageId !== request.packageId)
      throw failure("contractViolation");
    return result;
  };
  const get = async (packageId: string) => {
    identity(packageId);
    const result = native
      ? parse<PluginViewV2>(
          "PluginViewV2",
          await call("get_plugin", { packageId }),
        )
      : browserPluginCatalog.find((p) => p.packageId === packageId);
    if (!result || result.packageId !== packageId)
      throw failure("contractViolation");
    return result;
  };
  const operation = async (command: string, operationId: string) => {
    if (typeof operationId !== "string" || !operationId)
      throw failure("contractViolation");
    const result = parse<PluginOperationV3>(
      "PluginOperationV3",
      await call(command, { operationId }),
    );
    if (result.operationId !== operationId) throw failure("contractViolation");
    return result;
  };
  const subscribe = async <T>(
    event: string,
    name: string,
    listener: (value: T) => void,
  ) =>
    native
      ? listenImpl<unknown>(event, (e) => {
          try {
            listener(parse<T>(name, e.payload));
          } catch {
            /* Invalid events never enter the projection. */
          }
        })
      : () => undefined;
  const catalog = async (command: string): Promise<readonly PluginViewV2[]> => {
    if (!native) return browserPluginCatalog;
    const value = await call(command, {});
    if (!Array.isArray(value)) throw failure("contractViolation");
    const result = value.map((v) => parse<PluginViewV2>("PluginViewV2", v));
    if (new Set(result.map((p) => p.packageId)).size !== result.length)
      throw failure("contractViolation");
    return result;
  };
  return {
    async readAsset(request) {
      parse("ReadPluginAssetRequestV1", request);
      const result = parse<PluginAssetDataV1>(
        "PluginAssetDataV1",
        await call("read_plugin_asset", { request }),
      );
      if (
        result.packageId !== request.packageId ||
        result.presentationDigest !== request.presentationDigest ||
        result.assetId !== request.assetId ||
        !/^data:image\/png;base64,[A-Za-z0-9+/=]+$/u.test(result.dataUri) ||
        result.dataUri.length > 1500000
      )
        throw failure("contractViolation");
      return result;
    },
    async openLink(request) {
      parse("OpenPluginLinkRequestV1", request);
      await call("open_plugin_link", { request });
    },
    list: () => catalog("list_plugins"),
    refreshMarketplace: () => catalog("refresh_plugin_marketplace"),
    get,
    install: (r) =>
      mutation(
        "install_plugin",
        "InstallPluginRequestV3",
        "PluginOperationV3",
        r,
      ),
    setEnabled: (r) =>
      mutation(
        "set_plugin_enabled",
        "SetPluginEnabledRequestV1",
        "PluginViewV2",
        r,
      ),
    setSkillEnabled: (r) =>
      mutation(
        "set_plugin_skill_enabled",
        "SetPluginSkillEnabledRequestV1",
        "PluginViewV2",
        r,
      ),
    async listSkills(packageId) {
      const request = parse("ListPluginSkillsRequestV1", { packageId });
      const result = parse<PluginSkillsV1>(
        "PluginSkillsV1",
        await call("list_plugin_skills", { request }),
      );
      if (result.packageId !== packageId) throw failure("contractViolation");
      return result;
    },
    async readSkill(request) {
      parse("ReadPluginSkillRequestV1", request);
      const result = parse<PluginSkillPreviewV1>(
        "PluginSkillPreviewV1",
        await call("read_plugin_skill", { request }),
      );
      if (
        result.packageId !== request.packageId ||
        result.skillId !== request.skillId ||
        result.revision !== request.expectedRevision
      )
        throw failure("contractViolation");
      return result;
    },
    async getConfiguration(packageId) {
      identity(packageId);
      const result = parse<PluginConfigurationV1>(
        "PluginConfigurationV1",
        await call("get_plugin_configuration", { packageId }),
      );
      if (result.packageId !== packageId) throw failure("contractViolation");
      return result;
    },
    setConfiguration: (r) =>
      mutation(
        "set_plugin_config",
        "SetPluginConfigurationRequestV1",
        "PluginViewV2",
        r,
      ),
    setSecret: (r) =>
      mutation(
        "set_plugin_secret",
        "SetPluginSecretRequestV1",
        "PluginViewV2",
        r,
      ),
    deleteSecret: (r) =>
      mutation(
        "delete_plugin_secret",
        "DeletePluginSecretRequestV1",
        "PluginViewV2",
        r,
      ),
    verifyConnection: (r) =>
      mutation(
        "verify_plugin_connection",
        "VerifyPluginConnectionRequestV1",
        "PluginViewV2",
        r,
      ),
    reconnect: (r) =>
      mutation(
        "reconnect_plugin",
        "ReconnectPluginRequestV1",
        "PluginViewV2",
        r,
      ),
    update: (r) =>
      mutation(
        "update_plugin_generic",
        "UpdatePluginRequestV1",
        "PluginOperationV3",
        r,
      ),
    uninstall: (r) =>
      mutation(
        "uninstall_plugin",
        "UninstallPluginRequestV2",
        "PluginOperationV3",
        r,
      ),
    purge: (r) =>
      mutation("purge_plugin", "PurgePluginRequestV1", "PluginOperationV3", r),
    retry: (r) =>
      mutation("retry_plugin", "RetryPluginRequestV2", "PluginViewV2", r),
    getOperation: (id) => operation("get_plugin_operation", id),
    cancelOperation: (id) => operation("cancel_plugin_operation", id),
    subscribe: (listener) =>
      subscribe("plugin-lifecycle", "PluginLifecycleHintV2", listener),
    subscribeOperations: (listener) =>
      subscribe("plugin-operation", "PluginOperationV3", listener),
  };
}
export const newRequestId = () => globalThis.crypto.randomUUID();
export const isPluginNativeRuntime = () => isTauri();
export const pluginFixtureLabel: string | null = null;
