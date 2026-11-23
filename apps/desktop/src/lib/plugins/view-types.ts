// Desktop views composed from the Agent management API.
import type { components } from "./generated/agent-contract";

export type PluginError =
  | "revisionConflict"
  | "missingSecret"
  | "secretStoreUnavailable"
  | "secretStateUnknown"
  | "invalidContract"
  | "untrustedRelease"
  | "releaseExpired"
  | "releaseRevoked"
  | "downgradeRejected"
  | "artifactMismatch"
  | "unsafeArchive"
  | "tampered"
  | "storageUnavailable"
  | "downloadFailed"
  | "downloadRejected"
  | "operationCancelled"
  | "operationInterrupted"
  | "hostAlreadyRunning"
  | "connectorStartFailed"
  | "connectorExited"
  | "portInUse"
  | "pluginBusy"
  | "agentUnavailable"
  | "attachmentRejected"
  | "catalogUnavailable"
  | "unsupportedOperation"
  | "unsupportedRhinoVersion"
  | "yakUnavailable"
  | "nativePackageFailed"
  | "bridgeRejected"
  | "bridgeIncompatible"
  | "toolCatalogMismatch"
  | "resultUnknown";

export type PluginOperationKindV2 =
  "install" | "update" | "uninstall" | "purge";

export type PluginOperationStageV2 =
  | "queued"
  | "validating"
  | "downloading"
  | "extracting"
  | "verifying"
  | "publishing"
  | "activating"
  | "reconciling"
  | "removing"
  | "purging"
  | "completed";

export type PluginOperationStateV2 =
  "queued" | "running" | "succeeded" | "failed" | "cancelled";

export type PluginInstallationStateV1 =
  "notInstalled" | "activationPending" | "installed" | "repairRequired";

export type ConnectionReasonV1 =
  | "none"
  | "softwareNotRunning"
  | "credentialMissing"
  | "credentialInvalid"
  | "nativeComponentUnavailable"
  | "unsupportedVersion"
  | "trustFailure"
  | "softwareStarting"
  | "transportUnavailable"
  | "softwareBusy"
  | "timeout"
  | "unknown";

export type ConnectionRetryDispositionV1 = "none" | "automatic" | "userAction";

export type SoftwareConnectionStateV1 =
  "disconnected" | "connecting" | "connected" | "unconfirmed";

export interface ConnectPluginRequestV1 {
  expectedRevision: number;
  packageId: string;
  requestId: string;
}

export interface DeletePluginSecretRequestV1 {
  expectedRevision: number;
  fieldId: string;
  packageId: string;
  requestId: string;
}

export interface SetPluginEnabledRequestV1 {
  enabled: boolean;
  expectedRevision: number;
  packageId: string;
  requestId: string;
}

export interface InstallPluginRequestV3 {
  expectedRevision: number;
  packageId: string;
  requestId: string;
}

export interface PluginLifecycleHintV2 {
  operationId?: string | null;
  packageId: string;
  revision: number;
}

export interface OpenPluginLinkRequestV1 {
  linkRole: string;
  packageId: string;
  presentationDigest: string;
}

export interface PluginOperationV3 {
  targetVersion?: string;
  versionSelected?: boolean;
  discarded?: boolean;
  discarding?: boolean;
  canDiscard?: boolean;
  message?: string;
  bytesCompleted?: number | null;
  bytesTotal?: number | null;
  downloadStatus?: "reconnecting" | "restarting";
  canCancel: boolean;
  cancelRequested: boolean;
  error?: PluginError | null;
  kind: PluginOperationKindV2;
  operationId: string;
  packageId: string;
  revision: number;
  schemaVersion: number;
  stage: PluginOperationStageV2;
  startedAtMs: number;
  state: PluginOperationStateV2;
  updatedAtMs: number;
}

export interface PluginViewV3 {
  catalogKind?: "plugin" | "skill";
  inMarketplace?: boolean;
  hasSkills?: boolean;
  servers?: readonly { id: string; enabled: boolean }[];
  description?: string | null;
  displayName: string;
  enabled: boolean;
  engineeringReady: boolean;
  error?: PluginError | null;
  installationState: PluginInstallationStateV1;
  mcpReady: boolean;
  operationId?: string | null;
  packageId: string;
  pluginVersion?: string | null;
  presentation: PluginPresentationV2;
  revision: number;
  schemaVersion: number;
  secretSlots: SecretPresenceV1[];
  softwareConnection?: SoftwareConnectionViewV1 | null;
}

export interface PluginPresentationV2 {
  author?: string | null;
  category: string;
  description?: string | null;
  iconKey: string;
  interface?: PluginInterfaceV1 | null;
  name: string;
  version?: string | null;
}

export interface PluginInterfaceV1 {
  assets: {
    [k: string]: PluginAssetV1;
  };
  brandColor?: string | null;
  brandColorDark?: string | null;
  capabilities: string[];
  links: {
    [k: string]: string;
  };
  longDescription?: string | null;
  presentationDigest: string;
}

export interface PluginAssetV1 {
  assetId: string;
  mimeType: string;
  sha256: string;
}

export interface SecretPresenceV1 {
  componentId: string;
  configured: boolean;
  fieldId: string;
  requiredForEngineering: boolean;
  revision: number;
}

export interface SoftwareConnectionViewV1 {
  lastCheckedAt?: number | null;
  lastVerifiedAt?: number | null;
  reason: ConnectionReasonV1;
  retryDisposition: ConnectionRetryDispositionV1;
  state: SoftwareConnectionStateV1;
}

export interface PluginAssetDataV1 {
  assetId: string;
  dataUri: string;
  packageId: string;
  presentationDigest: string;
}
/**
 * Ordinary values are accepted only after validation against the derived schema.
 */

export interface PluginConfigurationV1 {
  diagnosticsAvailable?: boolean;
  settingsActions?: components["schemas"]["SettingsActions"];
  configurationSchema: unknown;
  effectiveResourceRevision: number;
  ordinarySchema: unknown;
  packageId: string;
  pendingApply: boolean;
  revision: number;
  schemaVersion: number;
  secretSlots: SecretSlotStatusV1[];
  values: unknown;
}
/**
 * Safe credential presence only. Secret values and software connection state stay separate.
 */

export interface SecretSlotStatusV1 {
  componentId: string;
  configured: boolean;
  fieldId: string;
  requiredForEngineering: boolean;
  revision: number;
}

export interface PluginSkillPreviewV1 {
  markdown: string;
  packageId: string;
  revision: number;
  skillId: string;
}

export interface PluginSkillsV1 {
  packageId: string;
  revision: number;
  skills: PluginSkillV1[];
}

export interface PluginSkillV1 {
  description: string;
  enabled: boolean;
  skillId: string;
  title?: string;
}

export interface PurgePluginRequestV1 {
  expectedRevision: number;
  packageId: string;
  requestId: string;
}

export interface ReadPluginAssetRequestV1 {
  assetId: string;
  packageId: string;
  presentationDigest: string;
}

export interface ReadPluginSkillRequestV1 {
  expectedRevision: number;
  packageId: string;
  skillId: string;
}

export interface RetryPluginRequestV2 {
  expectedRevision: number;
  packageId: string;
  requestId: string;
}

export interface SetPluginConfigurationRequestV1 {
  expectedRevision: number;
  packageId: string;
  requestId: string;
  values: unknown;
}

export interface SetPluginSecretRequestV1 {
  expectedRevision: number;
  fieldId: string;
  packageId: string;
  requestId: string;
  value: string;
}
/**
 * One signed binding for the official discovery file and its generated views.
 * Runtime verification and origin policy are owned by the later marketplace task.
 */

export interface SetPluginSkillEnabledRequestV1 {
  enabled: boolean;
  expectedRevision: number;
  packageId: string;
  requestId: string;
  skillId: string;
}
/**
 * Machine-readable schema for plugin.json in Agent Plugins 1.0.0. The Agent Plugins specification defines additional semantic and operational requirements.
 */

export interface PluginToggleReceiptV1 {
  enabled: boolean;
  packageId: string;
  revision: number;
}

export interface UninstallPluginRequestV2 {
  expectedRevision: number;
  packageId: string;
  requestId: string;
}

export interface UpdatePluginRequestV1 {
  expectedRevision: number;
  packageId: string;
  requestId: string;
}
