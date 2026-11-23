import { isTauri } from "@tauri-apps/api/core";
import type { components } from "./generated/agent-contract";
export { createPluginManagementClient as createPluginClient } from "./management-client";
type UnlistenFn = () => void;
import type {
  PluginViewV3,
  PluginOperationV3,
  PluginConfigurationV1,
  PluginLifecycleHintV2,
  InstallPluginRequestV3,
  SetPluginEnabledRequestV1,
  SetPluginSkillEnabledRequestV1,
  PluginToggleReceiptV1,
  ReadPluginSkillRequestV1,
  PluginSkillsV1,
  PluginSkillPreviewV1,
  SetPluginConfigurationRequestV1,
  SetPluginSecretRequestV1,
  DeletePluginSecretRequestV1,
  ConnectPluginRequestV1,
  UpdatePluginRequestV1,
  UninstallPluginRequestV2,
  PurgePluginRequestV1,
  RetryPluginRequestV2,
  ReadPluginAssetRequestV1,
  OpenPluginLinkRequestV1,
  PluginAssetDataV1,
} from "./view-types";

export type PluginPackageId = string;
export type PluginClientError = { readonly category: string };
export type PluginLifecycleHint = PluginLifecycleHintV2;
export interface PluginClient {
  listSubagents?(
    id: string,
    signal?: AbortSignal,
  ): Promise<components["schemas"]["PluginSubagentsView"]>;
  readSubagent?(
    id: string,
    name: string,
    signal?: AbortSignal,
  ): Promise<components["schemas"]["PluginSubagentDetail"]>;
  setSubagentEnabled?(
    id: string,
    name: string,
    enabled: boolean,
  ): Promise<PluginToggleReceiptV1>;
  runSettingsAction?(
    packageId: string,
    action: components["schemas"]["SettingsActionRequest"],
    signal?: AbortSignal,
  ): Promise<components["schemas"]["SettingsActionResult"]>;
  diagnose?(
    id: string,
  ): Promise<ReturnType<typeof import("./agent-client").parsePluginDiagnostic>>;
  serverSettings(
    id: string,
  ): Promise<readonly import("./management-client").ServerSettings[]>;
  saveServerSetting(
    id: string,
    target: string[],
    value: boolean | import("./management-client").ApprovalMode | null,
  ): Promise<void>;
  authorizeServer(id: string, server: string): Promise<unknown>;
  startVersion(id: string, version: string): Promise<PluginOperationV3>;
  versions(id: string): string[];
  setupResult(id: string):
    | {
        reason?: string;
        message?: string;
        selectionRequestId?: string;
        options?: { id: string; label: string }[];
      }
    | undefined;
  selectSetupOption(
    id: string,
    selectionRequestId: string,
    optionId: string,
  ): Promise<PluginOperationV3>;
  previewUninstall(id: string): Promise<{
    previewId: string;
    components?: { label: string; version?: string }[];
    retained?: { label: string; reason: string }[];
  }>;
  readAsset(request: ReadPluginAssetRequestV1): Promise<PluginAssetDataV1>;
  openLink(request: OpenPluginLinkRequestV1): Promise<void>;
  list(): Promise<readonly PluginViewV3[]>;
  refreshMarketplace(): Promise<readonly PluginViewV3[]>;
  get(packageId: string): Promise<PluginViewV3>;
  install(request: InstallPluginRequestV3): Promise<PluginOperationV3>;
  setEnabled(
    request: SetPluginEnabledRequestV1,
  ): Promise<PluginToggleReceiptV1>;
  setSkillEnabled(
    request: SetPluginSkillEnabledRequestV1,
  ): Promise<PluginToggleReceiptV1>;
  listSkills(packageId: string): Promise<PluginSkillsV1>;
  readSkill(request: ReadPluginSkillRequestV1): Promise<PluginSkillPreviewV1>;
  getConfiguration(packageId: string): Promise<PluginConfigurationV1>;
  setConfiguration(
    request: SetPluginConfigurationRequestV1,
  ): Promise<PluginViewV3>;
  setSecret(request: SetPluginSecretRequestV1): Promise<PluginViewV3>;
  deleteSecret(request: DeletePluginSecretRequestV1): Promise<PluginViewV3>;
  connect(request: ConnectPluginRequestV1): Promise<PluginViewV3>;
  update(request: UpdatePluginRequestV1): Promise<PluginOperationV3>;
  uninstall(request: UninstallPluginRequestV2): Promise<PluginOperationV3>;
  purge(request: PurgePluginRequestV1): Promise<PluginOperationV3>;
  retry(request: RetryPluginRequestV2): Promise<PluginViewV3>;
  getOperation(operationId: string): Promise<PluginOperationV3>;
  discardOperation?(operationId: string): Promise<PluginOperationV3>;
  cancelOperation(operationId: string): Promise<PluginOperationV3>;
  subscribe(
    listener: (hint: PluginLifecycleHintV2) => void,
  ): Promise<UnlistenFn>;
  subscribeOperations(
    listener: (operation: PluginOperationV3) => void,
  ): Promise<UnlistenFn>;
}
export const newRequestId = () => globalThis.crypto.randomUUID();
export const isPluginNativeRuntime = () => isTauri();
export const pluginFixtureLabel: string | null = null;
