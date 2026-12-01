import { invoke } from "@tauri-apps/api/core";
import { openDesktopUrl } from "@/lib/desktop/window";
import { createTauriAgentServerLifecycleClient } from "@/lib/backend/lifecycle/agent-server-lifecycle";
import {
  createPluginRequest,
  parsePluginDiagnostic,
  parsePluginSettingsActions,
  parsePluginSettingsActionResult,
  parsePluginServers,
  parsePluginSubagent,
  parsePluginSubagents,
} from "./agent-client";
import type { components } from "./generated/agent-contract";
import type { PluginClient } from "./client";
import type { PluginOperationV3, PluginViewV3 } from "./view-types";

type Package = {
  id: string;
  recommendedVersion?: string;
  installedVersion?: string;
  versions: string[];
  enabled?: boolean;
  enablePending?: boolean;
  componentsPrepared?: boolean;
  kind?: PluginViewV3["catalogKind"];
  hasSkills?: boolean;
  servers?: PluginViewV3["servers"];
  credentialFields?: { fieldId: string; componentId: string }[];
  operation?: Operation;
  interface?: Record<string, unknown>;
};
type Operation = {
  id: string;
  pluginId: string;
  action: "install" | "update" | "uninstall";
  version: string;
  discarding?: boolean;
  pauseRequested?: boolean;
  versionSelected?: boolean;
  progress?: components["schemas"]["PluginOperationView"]["progress"];
  state:
    | "running"
    | "completed"
    | "failed"
    | "selection"
    | "cancelled"
    | "discarded";
  stage: components["schemas"]["PluginOperationView"]["stage"];
  result?: {
    reason?: string;
    message?: string;
    selectionRequestId?: string;
    options?: { id: string; label: string }[];
  };
};
export type InstalledSkill = {
  id: string;
  title: string;
  description?: string;
  pluginId: string;
  enabled: boolean;
  packageEnabled: boolean;
  content?: string;
};
export type ServerSettings = components["schemas"]["PluginServerSettings"];
export type ApprovalMode = ServerSettings["approval"];

const assetRoles = ["logo", "composerIcon", "logoDark", "composerIconDark"];
const operationStage = {
  download: "downloading",
  commit: "verifying",
  install: "publishing",
  prepare: "activating",
  enable: "activating",
  uninstall: "removing",
} as const;

export function createPluginManagementClient() {
  const lifecycle = createTauriAgentServerLifecycleClient();
  const operations = new Map<
    string,
    { value: Operation; started: number; revision: number }
  >();
  const listeners = new Set<(value: PluginOperationV3) => void>();
  let knownVersion = 0;
  let hydrationAttempted = false;
  let lastConnection:
    { agentServerUrl: string; uiAccessToken: string } | undefined;
  const packages = new Map<string, Package>();
  const uninstallPreviews = new Map<string, string>();

  async function request<T>(
    path: string,
    method = "GET",
    body?: unknown,
    signal?: AbortSignal,
  ): Promise<T> {
    const state = await lifecycle.getStatus();
    if (state.phase !== "ready") throw { category: "agentUnavailable" };
    if (
      lastConnection?.agentServerUrl !== state.connection.agentServerUrl ||
      lastConnection.uiAccessToken !== state.connection.uiAccessToken
    ) {
      knownVersion = 0;
      hydrationAttempted = false;
      packages.clear();
      operations.clear();
      uninstallPreviews.clear();
      lastConnection = state.connection;
    }
    return (await createPluginRequest(state.connection)(
      `/plugin-runtime${path}`,
      {
        method,
        signal,
        body:
          body === undefined
            ? undefined
            : JSON.stringify(typeof body === "function" ? body() : body),
      },
    )) as T;
  }

  function project(item: Package): PluginViewV3 {
    const presentation = item.interface ?? {};
    const name =
      typeof presentation.displayName === "string"
        ? presentation.displayName
        : item.id;
    const version = item.installedVersion ?? item.recommendedVersion;
    const signature = `${item.id}/${version ?? ""}`;
    const pendingOperation = [...operations.values()]
      .reverse()
      .find(({ value }) => value.pluginId === item.id);
    return {
      schemaVersion: 3,
      packageId: item.id,
      catalogKind: item.kind,
      inMarketplace: !!item.recommendedVersion,
      hasSkills: item.hasSkills,
      servers: item.servers,
      displayName: name,
      pluginVersion: version,
      enabled: !!item.enabled,
      engineeringReady: !!item.componentsPrepared,
      mcpReady: false,
      installationState: !item.installedVersion
        ? "notInstalled"
        : item.enablePending
          ? "activationPending"
          : item.componentsPrepared
            ? "installed"
            : "repairRequired",
      revision: knownVersion,
      secretSlots: (item.credentialFields ?? []).map((slot) => ({
        ...slot,
        configured: false,
        requiredForEngineering: true,
        revision: knownVersion,
      })),
      operationId: pendingOperation?.value.id,
      presentation: {
        name,
        author:
          typeof presentation.developerName === "string"
            ? presentation.developerName
            : undefined,
        iconKey: item.id,
        version,
        category:
          typeof presentation.category === "string"
            ? presentation.category
            : "",
        description:
          typeof presentation.shortDescription === "string"
            ? presentation.shortDescription
            : undefined,
        interface: {
          presentationDigest: signature,
          capabilities: Array.isArray(presentation.capabilities)
            ? presentation.capabilities.filter(
                (value): value is string => typeof value === "string",
              )
            : [],
          longDescription:
            typeof presentation.longDescription === "string"
              ? presentation.longDescription
              : undefined,
          assets: Object.fromEntries(
            assetRoles
              .filter((role) => typeof presentation[role] === "string")
              .map((role) => [
                role,
                { assetId: role, mimeType: "image/png", sha256: signature },
              ]),
          ),
          links: Object.fromEntries(
            ["websiteURL", "supportURL"].flatMap((role) => {
              const value = presentation[role];
              return typeof value === "string" && value.startsWith("https://")
                ? [[role, value]]
                : [];
            }),
          ),
        },
      },
    };
  }

  async function list(refresh = false) {
    const result = await request<{
      configurationVersion: number;
      packages: Package[];
    }>(refresh ? "/catalog/refresh" : "/catalog", refresh ? "POST" : "GET");
    if (
      !Number.isSafeInteger(result.configurationVersion) ||
      !Array.isArray(result.packages)
    )
      throw { category: "contractViolation" };
    knownVersion = Math.max(knownVersion, result.configurationVersion);
    packages.clear();
    result.packages.forEach((item) => {
      if (item.operation) projectOperation(item.operation);
      packages.set(item.id, item);
    });
    return result.packages.map(project);
  }

  async function get(packageId: string) {
    const item = await request<Package>(
      `/packages/${encodeURIComponent(packageId)}`,
    );
    if (item.id !== packageId) throw { category: "contractViolation" };
    if (item.operation) projectOperation(item.operation);
    packages.set(packageId, item);
    return project(item);
  }

  function projectOperation(value: Operation): PluginOperationV3 {
    const old = operations.get(value.id);
    const now = Date.now();
    const changed = !old || JSON.stringify(old.value) !== JSON.stringify(value);
    const revision = changed ? (old?.revision ?? 0) + 1 : old.revision;
    const started = old?.started ?? now;
    const downloadStatus = value.progress?.downloadStatus;
    operations.set(value.id, { value, revision, started });
    return {
      schemaVersion: 3,
      packageId: value.pluginId,
      operationId: value.id,
      kind: value.action,
      versionSelected: value.versionSelected,
      targetVersion: value.version,
      bytesCompleted: value.progress?.bytesCompleted,
      bytesTotal: value.progress?.bytesTotal,
      downloadStatus:
        downloadStatus === "reconnecting" || downloadStatus === "restarting"
          ? downloadStatus
          : undefined,
      discarded: value.state === "discarded",
      discarding: value.discarding,
      canDiscard:
        value.action !== "uninstall" &&
        value.stage !== "enable" &&
        ["cancelled", "failed", "selection"].includes(value.state),
      state:
        value.state === "completed"
          ? "succeeded"
          : value.state === "discarded"
            ? "cancelled"
            : value.state === "selection"
              ? "running"
              : value.state,
      stage:
        value.state === "completed" ? "completed" : operationStage[value.stage],
      canCancel:
        !value.discarding &&
        value.action !== "uninstall" &&
        value.state === "running" &&
        (value.stage === "download" ||
          value.stage === "commit" ||
          value.stage === "prepare"),
      cancelRequested: value.pauseRequested === true,
      revision,
      startedAtMs: started,
      updatedAtMs: now,
      message:
        value.state === "failed"
          ? (value.result?.message ??
            (
              {
                pluginRestoreFailed: "未能恢复操作前的插件状态，请重试退出。",
                "pluginOperationFailed.download":
                  "无法下载插件包，请检查网络后重试。",
                "pluginOperationFailed.commit": "无法校验插件包，请重试。",
                "pluginOperationFailed.install": "无法安装插件包，请重试。",
                "pluginOperationFailed.prepare": "插件组件准备失败，请重试。",
                pluginCacheCleanupFailed:
                  "旧版本文件暂时无法清理，请稍后继续。",
                releaseUnavailable:
                  "该版本已不在可安装目录中，请选择其他版本。",
                archiveDigestMismatch: "插件包校验失败，请重新下载。",
                pluginOperationInterrupted: "安装过程已中断，可以继续。",
                elevationCancelled: "已取消 Windows 管理员授权。",
                elevationUnavailable: "无法打开 Windows 管理员授权。",
                initialEnableFailed: "插件已安装，启用未完成。",
              } as Record<string, string>
            )[value.result?.reason ?? ""])
          : undefined,
      error:
        value.state === "failed" && !value.result?.message
          ? "resultUnknown"
          : null,
    };
  }

  const getOperation = async (id: string) =>
    projectOperation(
      await request<Operation>(`/operations/${encodeURIComponent(id)}`),
    );
  const start = async (
    packageId: string,
    action: Operation["action"],
    version?: string,
  ) => {
    const previewId =
      action === "uninstall" ? uninstallPreviews.get(packageId) : undefined;
    return projectOperation(
      await request<Operation>(
        `/packages/${encodeURIComponent(packageId)}/operations`,
        "POST",
        { action, version, previewId },
      ),
    );
  };

  let preferenceWrites = Promise.resolve();
  function savePreference(
    packageId: string,
    target: string[],
    value: boolean | ApprovalMode | null,
  ) {
    const save = preferenceWrites.then(async () => {
      const reply = await request<{ version: number; value: typeof value }>(
        `/packages/${encodeURIComponent(packageId)}/configuration`,
        "PATCH",
        () => ({ target, value, expectedVersion: knownVersion }),
      );
      knownVersion = Math.max(knownVersion, reply.version);
      return reply;
    });
    preferenceWrites = save.then(
      () => undefined,
      () => undefined,
    );
    return save;
  }

  async function setPreference(
    packageId: string,
    target: string[],
    enabled: boolean,
  ) {
    const reply = await savePreference(packageId, target, enabled);
    return {
      packageId,
      enabled: reply.value === true,
      revision: reply.version,
    };
  }

  const skillList = () =>
    request<{ skills: InstalledSkill[]; configurationVersion: number }>(
      "/skills",
    );
  const writeSecret = async (
    packageId: string,
    slotId: string,
    value?: string,
  ) => {
    await invoke("write_plugin_credential", {
      packageId,
      slotId,
      value: value ?? null,
    });
    const view = await get(packageId);
    return {
      ...view,
      secretSlots: view.secretSlots.map((slot) =>
        slot.fieldId === slotId
          ? { ...slot, configured: value !== undefined }
          : slot,
      ),
    };
  };
  const base: Omit<
    PluginClient,
    | "serverSettings"
    | "saveServerSetting"
    | "authorizeServer"
    | "startVersion"
    | "versions"
    | "setupResult"
    | "selectSetupOption"
    | "previewUninstall"
  > = {
    list: async () => {
      const result = await list();
      if (!result.length) return await list(true);
      if (
        !hydrationAttempted &&
        result.some((item) => item.inMarketplace && !item.catalogKind)
      ) {
        hydrationAttempted = true;
        return await list(true).catch(() => result);
      }
      return result;
    },
    refreshMarketplace: () => list(true),
    get,
    install: ({ packageId }) => start(packageId, "install"),
    async update({ packageId }) {
      await list(true);
      return start(packageId, "update");
    },
    uninstall: ({ packageId }) => start(packageId, "uninstall"),
    purge: ({ packageId }) => start(packageId, "uninstall"),
    setEnabled: ({ packageId, enabled }) =>
      setPreference(packageId, ["plugin", "official", packageId], enabled),
    setSkillEnabled: ({ packageId, skillId, enabled }) =>
      setPreference(
        packageId,
        ["skill", `${packageId}@official`, skillId],
        enabled,
      ),
    async listSkills(packageId) {
      const result = await skillList();
      return {
        packageId,
        revision: result.configurationVersion,
        skills: result.skills
          .filter((item) => item.pluginId === `${packageId}@official`)
          .map((item) => ({
            skillId: item.id,
            title: item.title,
            description: item.description ?? "",
            enabled: item.enabled,
          })),
      };
    },
    async readSkill({ packageId, skillId }) {
      const item = await request<InstalledSkill>(
        `/skills/${encodeURIComponent(skillId)}`,
      );
      return {
        packageId,
        skillId,
        revision: knownVersion,
        markdown: item.content ?? "",
      };
    },
    async getConfiguration(packageId) {
      const result = await request<{
        version: number;
        schema: unknown;
        ordinarySchema: unknown;
        diagnosticsAvailable?: boolean;
        settingsActions?: unknown;
        settingsRevision: number;
        values: unknown;
        secretSlots: PluginViewV3["secretSlots"];
      }>(`/packages/${encodeURIComponent(packageId)}/configuration`);
      return {
        packageId,
        schemaVersion: 1,
        revision: result.settingsRevision,
        effectiveResourceRevision: result.settingsRevision,
        pendingApply: false,
        configurationSchema: result.schema,
        ordinarySchema: result.ordinarySchema,
        diagnosticsAvailable: result.diagnosticsAvailable === true,
        settingsActions: result.settingsActions
          ? parsePluginSettingsActions(result.settingsActions)
          : undefined,
        values: result.values,
        secretSlots: result.secretSlots,
      };
    },
    async runSettingsAction(packageId, action, signal) {
      return parsePluginSettingsActionResult(
        await request(
          `/packages/${encodeURIComponent(packageId)}/settings-actions`,
          "POST",
          action,
          signal,
        ),
      );
    },
    async setConfiguration({ packageId, values, expectedRevision }) {
      await request(
        `/packages/${encodeURIComponent(packageId)}/configuration`,
        "PATCH",
        {
          values,
          expectedRevision,
        },
      );
      return get(packageId);
    },
    setSecret: ({ packageId, fieldId, value }) =>
      writeSecret(packageId, fieldId, value),
    deleteSecret: ({ packageId, fieldId }) => writeSecret(packageId, fieldId),
    connect: ({ packageId }) => get(packageId),
    async retry({ packageId }) {
      const latest = [...operations.values()]
        .reverse()
        .find(
          ({ value }) =>
            value.pluginId === packageId &&
            (value.state === "failed" || value.state === "cancelled"),
        );
      if (!latest) throw { category: "operationUnavailable" };
      const operation = projectOperation(
        await request<Operation>(
          `/operations/${latest.value.id}/actions`,
          "POST",
          { action: "retry" },
        ),
      );
      listeners.forEach((listener) => listener(operation));
      return { ...(await get(packageId)), operationId: operation.operationId };
    },
    getOperation,
    async discardOperation(id) {
      const operation = projectOperation(
        await request<Operation>(
          `/operations/${encodeURIComponent(id)}/actions`,
          "POST",
          { action: "discard" },
        ),
      );
      listeners.forEach((listener) => listener(operation));
      return operation;
    },
    async cancelOperation(id) {
      return projectOperation(
        await request<Operation>(
          `/operations/${encodeURIComponent(id)}/actions`,
          "POST",
          { action: "cancel" },
        ),
      );
    },
    async readAsset({ packageId, assetId, presentationDigest }) {
      const result = await request<{ dataUri: string }>(
        `/packages/${encodeURIComponent(packageId)}/assets/${encodeURIComponent(assetId)}`,
      );
      if (
        !/^data:image\/(png|svg\+xml|jpeg|webp);base64,[A-Za-z0-9+/=]+$/u.test(
          result.dataUri,
        )
      )
        throw { category: "contractViolation" };
      return {
        packageId,
        assetId,
        presentationDigest,
        dataUri: result.dataUri,
      };
    },
    async openLink({ packageId, linkRole }) {
      const url = project(
        packages.get(packageId) ?? { id: packageId, versions: [] },
      ).presentation.interface?.links[linkRole];
      if (!url || new URL(url).protocol !== "https:")
        throw { category: "invalidLink" };
      await openDesktopUrl(url);
    },
    async subscribe(listener) {
      return lifecycle.subscribe((state) => {
        if (state.phase === "ready")
          listener({ packageId: "", revision: knownVersion });
      });
    },
    async subscribeOperations(listener) {
      listeners.add(listener);
      const delivered = new Map<string, number>();
      const polling = new Set<string>();
      const deliver = (operation: PluginOperationV3) => {
        if ((delivered.get(operation.operationId) ?? 0) >= operation.revision)
          return;
        delivered.set(operation.operationId, operation.revision);
        listener(operation);
      };
      const timer = setInterval(() => {
        for (const [id, entry] of operations) {
          if (entry.value.state === "running" && !polling.has(id)) {
            polling.add(id);
            void getOperation(id)
              .then(deliver)
              .catch(() => undefined)
              .finally(() => polling.delete(id));
          } else if (
            entry.value.state !== "running" &&
            delivered.has(id) &&
            (delivered.get(id) ?? 0) < entry.revision
          ) {
            // A catalog read can observe completion before the next poll.
            deliver(projectOperation(entry.value));
          }
        }
      }, 500);
      return () => {
        clearInterval(timer);
        listeners.delete(listener);
      };
    },
  };
  return {
    ...base,
    async listSubagents(id: string, signal?: AbortSignal) {
      const result = parsePluginSubagents(
        await request(
          `/packages/${encodeURIComponent(id)}/subagents`,
          "GET",
          undefined,
          signal,
        ),
      );
      knownVersion = Math.max(knownVersion, result.configurationVersion);
      return result;
    },
    async readSubagent(id: string, name: string, signal?: AbortSignal) {
      return parsePluginSubagent(
        await request(
          `/packages/${encodeURIComponent(id)}/subagents/${encodeURIComponent(name)}`,
          "GET",
          undefined,
          signal,
        ),
      );
    },
    setSubagentEnabled(id: string, name: string, enabled: boolean) {
      return setPreference(id, ["subagent", `${id}@official`, name], enabled);
    },
    async diagnose(id: string) {
      return parsePluginDiagnostic(
        await request(
          `/packages/${encodeURIComponent(id)}/diagnostics`,
          "POST",
        ),
      );
    },
    async serverSettings(id: string) {
      const result = parsePluginServers(
        await request(`/packages/${encodeURIComponent(id)}/servers`),
      );
      knownVersion = Math.max(knownVersion, result.configurationVersion);
      return result.servers;
    },
    async saveServerSetting(
      id: string,
      target: string[],
      value: boolean | ApprovalMode | null,
    ) {
      await savePreference(id, target, value);
    },
    async authorizeServer(id: string, server: string) {
      return await request(
        `/packages/${encodeURIComponent(id)}/servers/${encodeURIComponent(server)}/oauth`,
        "POST",
      );
    },
    startVersion: (id: string, version: string) =>
      start(
        id,
        packages.get(id)?.installedVersion ? "update" : "install",
        version,
      ),
    versions: (id: string) => packages.get(id)?.versions ?? [],
    setupResult: (operationId: string) =>
      operations.get(operationId)?.value.result,
    async selectSetupOption(
      id: string,
      selectionRequestId: string,
      optionId: string,
    ) {
      const result = await request<Operation>(
        `/operations/${encodeURIComponent(id)}/actions`,
        "POST",
        { action: "select", selectionRequestId, optionId },
      );
      return projectOperation(result);
    },
    async previewUninstall(id: string) {
      const result = await request<{
        previewId: string;
        components?: { label: string; version?: string }[];
        retained?: { label: string; reason: string }[];
      }>(`/packages/${encodeURIComponent(id)}/uninstall-preview`);
      if (typeof result.previewId !== "string")
        throw { category: "uninstallPreviewUnavailable" };
      uninstallPreviews.set(id, result.previewId);
      return result;
    },
  };
}

export async function readInstalledPluginSkills(
  connection?: import("@/lib/backend/lifecycle/agent-server-contract").AgentServerConnection,
) {
  if (!connection) {
    const state = await createTauriAgentServerLifecycleClient().getStatus();
    if (state.phase !== "ready") throw { category: "agentUnavailable" };
    connection = state.connection;
  }
  const reply = await createPluginRequest(connection)("/plugin-runtime/skills");
  if (
    !reply ||
    typeof reply !== "object" ||
    !("skills" in reply) ||
    !Array.isArray(reply.skills)
  )
    throw { category: "contractViolation" };
  return reply.skills as InstalledSkill[];
}
